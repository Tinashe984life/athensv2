from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import date, timedelta
from app import db
from app.models import User, Athlete, Team, Sport, WorkloadSession, WellnessEntry
from app.services.acwr import (
    calculate_acwr as calculate_canonical_acwr,
    calculate_acwr_series,
    calculate_monotony,
    calculate_team_acwr,
    calculate_team_acwr_series,
    get_acwr_thresholds,
)
import uuid

bp = Blueprint('workload', __name__, url_prefix='/api/workload')


def _can_access_athlete(user, athlete):
    if user.role == 'admin':
        return True
    if user.role == 'coach':
        return bool(
            athlete.team_id
            and Team.query.filter_by(id=athlete.team_id, coach_id=user.id).first()
        )
    return user.role == 'athlete' and athlete.user_id == user.id


def _parse_iso_date(value, field_name):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError(f'{field_name} must be a valid YYYY-MM-DD date')


def _session_sport_name(session):
    if session.sport:
        return session.sport.name
    if session.athlete and session.athlete.team and session.athlete.team.sport:
        return session.athlete.team.sport
    return 'Unspecified'


@bp.route('/sessions', methods=['POST'])
@jwt_required()
def create_workload_session():
    """Create a new workload session"""
    current_user_id = get_jwt_identity()
    current_user = User.query.get(current_user_id)
    
    data = request.get_json() or {}
    
    # Validate required fields
    if not data.get('athlete_id'):
        return jsonify({'success': False, 'message': 'Athlete ID is required'}), 400
    
    athlete = Athlete.query.get(data['athlete_id'])
    if not athlete:
        return jsonify({'success': False, 'message': 'Athlete not found'}), 404
    
    if not _can_access_athlete(current_user, athlete):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403

    try:
        session_date = _parse_iso_date(data.get('date', date.today().isoformat()), 'date')
        duration_minutes = int(data.get('duration_minutes', 0))
        perceived_exertion = int(data.get('perceived_exertion', 0))
    except (ValueError, TypeError) as error:
        return jsonify({'success': False, 'message': str(error)}), 400
    if not 1 <= duration_minutes <= 1440:
        return jsonify({'success': False, 'message': 'Duration must be between 1 and 1440 minutes'}), 400
    if not 1 <= perceived_exertion <= 10:
        return jsonify({'success': False, 'message': 'RPE must be between 1 and 10'}), 400

    sport_id = data.get('sport_id')
    if sport_id and not Sport.query.get(sport_id):
        return jsonify({'success': False, 'message': 'Sport not found'}), 400
    
    # Create session
    session = WorkloadSession(
        id=str(uuid.uuid4()),
        athlete_id=data['athlete_id'],
        date=session_date,
        sport_id=sport_id or None,
        session_type=data.get('session_type', 'training'),
        session_name=data.get('session_name'),
        duration_minutes=duration_minutes,
        perceived_exertion=perceived_exertion,
        distance_km=data.get('distance_km'),
        average_hr=data.get('average_hr'),
        max_hr=data.get('max_hr'),
        sprints_count=data.get('sprints_count'),
        high_intensity_distance=data.get('high_intensity_distance'),
        fatigue_level=data.get('fatigue_level'),
        muscle_soreness_post=data.get('muscle_soreness_post'),
        motivation_post=data.get('motivation_post'),
        notes=data.get('notes')
    )
    
    # Calculate workload score
    if session.perceived_exertion and session.duration_minutes:
        session.workload_score = session.perceived_exertion * session.duration_minutes
    
    db.session.add(session)
    db.session.commit()
    
    return jsonify({'success': True, 'session': session.to_dict()}), 201


@bp.route('/sessions', methods=['GET'])
@jwt_required()
def list_workload_sessions():
    """List workload sessions with optional filters"""
    current_user_id = get_jwt_identity()
    current_user = User.query.get(current_user_id)

    query = WorkloadSession.query

    athlete_id = request.args.get('athlete_id')
    team_id = request.args.get('team_id')
    if current_user.role == 'athlete':
        athlete = Athlete.query.filter_by(user_id=current_user_id).first()
        if not athlete:
            return jsonify({'success': True, 'sessions': [], 'count': 0})
        query = query.filter(WorkloadSession.athlete_id == athlete.id)
        if athlete_id and athlete_id != athlete.id:
            return jsonify({'success': False, 'message': 'Unauthorized'}), 403
        if team_id and team_id != athlete.team_id:
            return jsonify({'success': False, 'message': 'Unauthorized'}), 403
    elif current_user.role == 'coach':
        team_ids = [team.id for team in Team.query.filter_by(coach_id=current_user_id).all()]
        query = query.filter(WorkloadSession.athlete.has(Athlete.team_id.in_(team_ids)))
    elif current_user.role != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403

    if athlete_id:
        athlete = Athlete.query.get(athlete_id)
        if not athlete or not _can_access_athlete(current_user, athlete):
            return jsonify({'success': False, 'message': 'Unauthorized'}), 403
        query = query.filter(WorkloadSession.athlete_id == athlete_id)

    if team_id:
        team = Team.query.get(team_id)
        if not team or (current_user.role == 'coach' and team.coach_id != current_user_id):
            return jsonify({'success': False, 'message': 'Unauthorized'}), 403
        query = query.filter(WorkloadSession.athlete.has(Athlete.team_id == team_id))

    session_type = request.args.get('session_type')
    if session_type:
        query = query.filter(WorkloadSession.session_type == session_type)

    start_date = request.args.get('start_date')
    if start_date:
        try:
            start = _parse_iso_date(start_date, 'start_date')
        except ValueError as error:
            return jsonify({'success': False, 'message': str(error)}), 400
        query = query.filter(WorkloadSession.date >= start)
    end_date = request.args.get('end_date')
    if end_date:
        try:
            end = _parse_iso_date(end_date, 'end_date')
        except ValueError as error:
            return jsonify({'success': False, 'message': str(error)}), 400
        query = query.filter(WorkloadSession.date <= end)

    try:
        limit = min(max(int(request.args.get('limit', 50)), 1), 200)
    except ValueError:
        return jsonify({'success': False, 'message': 'limit must be an integer'}), 400

    sessions = query.order_by(
        WorkloadSession.date.desc(), WorkloadSession.created_at.desc()
    ).limit(limit).all()

    return jsonify({
        'success': True,
        'sessions': [session.to_dict() for session in sessions],
        'count': len(sessions)
    })


@bp.route('/sessions/<session_id>', methods=['GET'])
@jwt_required()
def get_workload_session(session_id):
    """Get a specific workload session"""
    current_user_id = get_jwt_identity()
    current_user = User.query.get(current_user_id)
    
    session = WorkloadSession.query.get(session_id)
    if not session:
        return jsonify({'success': False, 'message': 'Session not found'}), 404
    
    athlete = Athlete.query.get(session.athlete_id)
    if not _can_access_athlete(current_user, athlete):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403
    
    return jsonify({'success': True, 'session': session.to_dict()})


@bp.route('/sessions/athlete/<athlete_id>', methods=['GET'])
@jwt_required()
def get_athlete_workload_sessions(athlete_id):
    """Get all workload sessions for an athlete"""
    current_user_id = get_jwt_identity()
    current_user = User.query.get(current_user_id)
    
    athlete = Athlete.query.get(athlete_id)
    if not athlete:
        return jsonify({'success': False, 'message': 'Athlete not found'}), 404
    
    if not _can_access_athlete(current_user, athlete):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403
    
    # Get query parameters
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    session_type = request.args.get('session_type')
    
    query = WorkloadSession.query.filter_by(athlete_id=athlete_id)
    
    if start_date:
        try:
            query = query.filter(WorkloadSession.date >= _parse_iso_date(start_date, 'start_date'))
        except ValueError as error:
            return jsonify({'success': False, 'message': str(error)}), 400
    if end_date:
        try:
            query = query.filter(WorkloadSession.date <= _parse_iso_date(end_date, 'end_date'))
        except ValueError as error:
            return jsonify({'success': False, 'message': str(error)}), 400
    if session_type:
        query = query.filter(WorkloadSession.session_type == session_type)
    
    query = query.order_by(WorkloadSession.date.desc())
    sessions = query.all()
    
    return jsonify({
        'success': True,
        'sessions': [session.to_dict() for session in sessions]
    })


@bp.route('/sessions/<session_id>', methods=['PUT'])
@jwt_required()
def update_workload_session(session_id):
    """Update a workload session"""
    current_user_id = get_jwt_identity()
    current_user = User.query.get(current_user_id)
    
    session = WorkloadSession.query.get(session_id)
    if not session:
        return jsonify({'success': False, 'message': 'Session not found'}), 404
    
    athlete = Athlete.query.get(session.athlete_id)
    if not _can_access_athlete(current_user, athlete):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403
    
    data = request.get_json() or {}
    
    # Update fields
    if 'date' in data:
        try:
            session.date = _parse_iso_date(data['date'], 'date')
        except ValueError as error:
            return jsonify({'success': False, 'message': str(error)}), 400
    if 'sport_id' in data:
        sport_id = data['sport_id']
        if sport_id and not Sport.query.get(sport_id):
            return jsonify({'success': False, 'message': 'Sport not found'}), 400
        session.sport_id = sport_id or None
    if 'session_type' in data:
        session.session_type = data['session_type']
    if 'session_name' in data:
        session.session_name = data['session_name']
    if 'duration_minutes' in data:
        try:
            duration_minutes = int(data['duration_minutes'])
        except (ValueError, TypeError):
            return jsonify({'success': False, 'message': 'Duration must be an integer'}), 400
        if not 1 <= duration_minutes <= 1440:
            return jsonify({'success': False, 'message': 'Duration must be between 1 and 1440 minutes'}), 400
        session.duration_minutes = duration_minutes
    if 'perceived_exertion' in data:
        try:
            perceived_exertion = int(data['perceived_exertion'])
        except (ValueError, TypeError):
            return jsonify({'success': False, 'message': 'RPE must be an integer'}), 400
        if not 1 <= perceived_exertion <= 10:
            return jsonify({'success': False, 'message': 'RPE must be between 1 and 10'}), 400
        session.perceived_exertion = perceived_exertion
    if 'distance_km' in data:
        session.distance_km = data['distance_km']
    if 'average_hr' in data:
        session.average_hr = data['average_hr']
    if 'max_hr' in data:
        session.max_hr = data['max_hr']
    if 'sprints_count' in data:
        session.sprints_count = data['sprints_count']
    if 'high_intensity_distance' in data:
        session.high_intensity_distance = data['high_intensity_distance']
    if 'fatigue_level' in data:
        session.fatigue_level = data['fatigue_level']
    if 'muscle_soreness_post' in data:
        session.muscle_soreness_post = data['muscle_soreness_post']
    if 'motivation_post' in data:
        session.motivation_post = data['motivation_post']
    if 'notes' in data:
        session.notes = data['notes']
    
    # Recalculate workload score
    if session.perceived_exertion and session.duration_minutes:
        session.workload_score = session.perceived_exertion * session.duration_minutes
    
    db.session.commit()
    
    return jsonify({'success': True, 'session': session.to_dict()})


@bp.route('/sessions/<session_id>', methods=['DELETE'])
@jwt_required()
def delete_workload_session(session_id):
    """Delete a workload session"""
    current_user_id = get_jwt_identity()
    current_user = User.query.get(current_user_id)
    
    session = WorkloadSession.query.get(session_id)
    if not session:
        return jsonify({'success': False, 'message': 'Session not found'}), 404
    
    athlete = Athlete.query.get(session.athlete_id)
    if current_user.role == 'athlete' or not _can_access_athlete(current_user, athlete):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403
    
    db.session.delete(session)
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Session deleted'})


@bp.route('/acwr/<athlete_id>', methods=['GET'])
@jwt_required()
def calculate_acwr(athlete_id):
    """Calculate Acute:Chronic Workload Ratio for an athlete"""
    current_user_id = get_jwt_identity()
    current_user = User.query.get(current_user_id)
    
    athlete = Athlete.query.get(athlete_id)
    if not athlete:
        return jsonify({'success': False, 'message': 'Athlete not found'}), 404
    
    if not _can_access_athlete(current_user, athlete):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403

    try:
        result = calculate_canonical_acwr(athlete_id, request.args.get('date'))
    except ValueError as error:
        return jsonify({'success': False, 'message': str(error)}), 400
    return jsonify({'success': True, **result})


@bp.route('/team-acwr/<team_id>', methods=['GET'])
@jwt_required()
def calculate_team_acwr_route(team_id):
    """Calculate the average ACWR for a coach's team."""
    current_user_id = get_jwt_identity()
    current_user = User.query.get(current_user_id)
    team = Team.query.get(team_id)
    if not team:
        return jsonify({'success': False, 'message': 'Team not found'}), 404
    if current_user.role not in ('coach', 'admin') or (
        current_user.role == 'coach' and team.coach_id != current_user_id
    ):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403

    try:
        result = calculate_team_acwr(team_id, request.args.get('date'))
    except ValueError as error:
        return jsonify({'success': False, 'message': str(error)}), 400
    return jsonify({'success': True, **result})


@bp.route('/team-acwr-trends/<team_id>', methods=['GET'])
@jwt_required()
def get_team_acwr_trends(team_id):
    """Return daily team-average ACWR values for a coach-owned team."""
    current_user_id = get_jwt_identity()
    current_user = User.query.get(current_user_id)
    team = Team.query.get(team_id)
    if not team:
        return jsonify({'success': False, 'message': 'Team not found'}), 404
    if current_user.role not in ('coach', 'admin') or (
        current_user.role == 'coach' and team.coach_id != current_user_id
    ):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403

    try:
        end_date = _parse_iso_date(request.args.get('end_date', date.today().isoformat()), 'end_date')
        days = int(request.args.get('days', 30))
    except (ValueError, TypeError) as error:
        return jsonify({'success': False, 'message': str(error)}), 400
    if not 1 <= days <= 90:
        return jsonify({'success': False, 'message': 'days must be between 1 and 90'}), 400

    start_date = end_date - timedelta(days=days - 1)
    try:
        series = calculate_team_acwr_series(team_id, start_date, end_date)
    except ValueError as error:
        return jsonify({'success': False, 'message': str(error)}), 400
    return jsonify({
        'success': True,
        'team_id': team_id,
        'series': series,
        'thresholds': get_acwr_thresholds(),
    })


@bp.route('/monotony/<athlete_id>', methods=['GET'])
@jwt_required()
def get_athlete_monotony(athlete_id):
    """Return a separate seven-day training monotony measure for an athlete."""
    current_user = User.query.get(get_jwt_identity())
    athlete = Athlete.query.get(athlete_id)
    if not athlete:
        return jsonify({'success': False, 'message': 'Athlete not found'}), 404
    if not _can_access_athlete(current_user, athlete):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403
    try:
        result = calculate_monotony(athlete_id, request.args.get('date'))
    except ValueError as error:
        return jsonify({'success': False, 'message': str(error)}), 400
    return jsonify({'success': True, **result})


@bp.route('/workload-trends/<athlete_id>', methods=['GET'])
@jwt_required()
def get_workload_trends(athlete_id):
    """Get workload trends for an athlete over time"""
    current_user_id = get_jwt_identity()
    current_user = User.query.get(current_user_id)
    
    athlete = Athlete.query.get(athlete_id)
    if not athlete:
        return jsonify({'success': False, 'message': 'Athlete not found'}), 404
    
    if not _can_access_athlete(current_user, athlete):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403
    
    try:
        end_date = _parse_iso_date(request.args.get('end_date', date.today().isoformat()), 'end_date')
        days_back = int(request.args.get('days', 30))
    except (ValueError, TypeError) as error:
        return jsonify({'success': False, 'message': str(error)}), 400
    if not 1 <= days_back <= 180:
        return jsonify({'success': False, 'message': 'days must be between 1 and 180'}), 400
    start_date = end_date - timedelta(days=days_back - 1)
    
    # Get all sessions in date range
    sessions = WorkloadSession.query.filter(
        WorkloadSession.athlete_id == athlete_id,
        WorkloadSession.date >= start_date,
        WorkloadSession.date <= end_date
    ).order_by(WorkloadSession.date).all()
    
    # Include zero-load days so charts and rolling totals use calendar days.
    daily_workloads = {}
    daily_sessions = {}
    current_date = start_date
    while current_date <= end_date:
        date_str = current_date.isoformat()
        daily_workloads[date_str] = 0
        daily_sessions[date_str] = []
        current_date += timedelta(days=1)
    
    for session in sessions:
        date_str = session.date.isoformat()
        daily_workloads[date_str] += (
            session.workload_score
            if session.workload_score is not None
            else session.calculate_workload_score() or 0
        )
        daily_sessions[date_str].append({
            'id': session.id,
            'session_name': session.session_name,
            'session_type': session.session_type,
            'sport_id': session.sport_id,
            'sport_name': _session_sport_name(session),
            'duration_minutes': session.duration_minutes,
            'perceived_exertion': session.perceived_exertion,
            'workload_score': (
                session.workload_score
                if session.workload_score is not None
                else session.calculate_workload_score()
            )
        })
    
    # Get wellness scores for same period
    wellness_entries = WellnessEntry.query.filter(
        WellnessEntry.athlete_id == athlete_id,
        WellnessEntry.date >= start_date,
        WellnessEntry.date <= end_date
    ).order_by(WellnessEntry.date).all()
    
    daily_readiness = {}
    for entry in wellness_entries:
        date_str = entry.date.isoformat()
        daily_readiness[date_str] = entry.readiness_score or entry.calculate_readiness_score()
    
    dates = sorted(daily_workloads.keys())
    canonical_series = calculate_acwr_series(athlete_id, start_date, end_date)
    acute_rolling = [canonical_series[key]['acute_workload'] for key in dates]
    chronic_rolling = [canonical_series[key]['chronic_workload'] for key in dates]
    acwr_values = [canonical_series[key]['acwr'] for key in dates]

    sport_breakdown = {}
    for session in sessions:
        sport_name = _session_sport_name(session)
        sport_breakdown[sport_name] = sport_breakdown.get(sport_name, 0) + (
            session.workload_score or session.calculate_workload_score() or 0
        )
    
    return jsonify({
        'success': True,
        'daily_workloads': [
            {
                'date': date_str,
                'total_workload': daily_workloads[date_str],
                'sessions': daily_sessions[date_str],
                'readiness_score': daily_readiness.get(date_str)
            }
            for date_str in dates
        ],
        'trends': {
            'dates': dates,
            'acute_workload': acute_rolling,
            'chronic_workload': chronic_rolling,
            'acwr_values': acwr_values,
            'acwr_status': [canonical_series[key]['data_status'] for key in dates],
        },
        'sport_breakdown': [
            {'sport': name, 'workload': round(load, 1)}
            for name, load in sorted(sport_breakdown.items(), key=lambda item: item[1], reverse=True)
        ],
        'summary': {
            'total_days': len(dates),
            'total_workload': sum(daily_workloads.values()),
            'avg_daily_workload': sum(daily_workloads.values()) / len(dates) if dates else 0,
            'max_daily_workload': max(daily_workloads.values()) if daily_workloads else 0
        }
    })