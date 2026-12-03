from flask import Blueprint, request, jsonify, send_file
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db
from app.models import User, Team, Athlete, PerformanceTest, WorkloadSession
import uuid
from io import BytesIO

bp = Blueprint('teams', __name__, url_prefix='/api/teams')


def _session_attendance_category(session_type):
    session_type = (session_type or '').strip().lower()
    if 'gym' in session_type:
        return 'gym'
    if session_type in {
        'training', 'training_session', 'club_training', 'club_training_session',
        'field_training', 'match', 'game', 'club_match', 'club_game',
    }:
        return 'sport'
    return None


def _team_statistics(team, roster):
    roster_ids = {athlete.id for athlete in roster}
    attendance_events = {'sport': {}, 'gym': {}}
    sessions = (
        WorkloadSession.query.filter(WorkloadSession.athlete_id.in_(roster_ids)).all()
        if roster_ids else []
    )
    for session in sessions:
        category = _session_attendance_category(session.session_type)
        if not category:
            continue
        event_key = (
            session.date.isoformat() if session.date else '',
            session.session_type.strip().lower(),
            session.sport_id or (team.sport or '').strip().lower(),
            (session.session_name or '').strip().lower(),
        )
        attendance_events[category].setdefault(event_key, set()).add(session.athlete_id)

    def average_attendance(category):
        events = attendance_events[category]
        denominator = len(roster_ids) * len(events)
        if not denominator:
            return None
        recorded_attendances = sum(len(attendees) for attendees in events.values())
        return round(recorded_attendances * 100 / denominator, 1)

    latest_beep_scores = {}
    for test in (
        PerformanceTest.query
        .join(Athlete, PerformanceTest.athlete_id == Athlete.id)
        .filter(Athlete.team_id == team.id)
        .order_by(PerformanceTest.test_date.desc(), PerformanceTest.created_at.desc())
        .all()
    ):
        beep_score = test.bleep_level
        if beep_score is None:
            beep_score = (test.master_sheet_metrics or {}).get('beep_score')
        if beep_score is not None and test.athlete_id not in latest_beep_scores:
            latest_beep_scores[test.athlete_id] = beep_score

    for athlete in roster:
        if athlete.id not in latest_beep_scores and athlete.bleep_score is not None:
            latest_beep_scores[athlete.id] = athlete.bleep_score

    beep_values = list(latest_beep_scores.values())
    return {
        'average_beep_score': round(sum(beep_values) / len(beep_values), 2) if beep_values else None,
        'average_sport_attendance': average_attendance('sport'),
        'average_gym_attendance': average_attendance('gym'),
        'attendance_calculation': (
            'Logged athlete-session events divided by roster size × distinct team session events, '
            'using date, session type, sport and session name to identify an event.'
        ),
    }

@bp.route('/', methods=['GET'])
@jwt_required()
def get_teams():
    """Get teams for the current user"""
    try:
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        
        if not user:
            return jsonify({'success': False, 'message': 'User not found'}), 404
        
        if user.role == 'coach':
            # Get teams coached by this user
            teams = Team.query.filter_by(coach_id=current_user_id).all()
            return jsonify({
                'success': True,
                'teams': [team.to_dict() for team in teams]
            })
        elif user.role == 'athlete':
            # Get the team the athlete belongs to
            athlete = Athlete.query.filter_by(user_id=current_user_id).first()
            if athlete and athlete.team_id:
                team = Team.query.get(athlete.team_id)
                if team:
                    return jsonify({
                        'success': True,
                        'teams': [team.to_dict()]
                    })
            return jsonify({'success': True, 'teams': []})
        elif user.role == 'admin':
            # Admin can see all teams
            teams = Team.query.all()
            return jsonify({
                'success': True,
                'teams': [team.to_dict() for team in teams]
            })
        else:
            return jsonify({'success': False, 'message': 'Invalid role'}), 403
            
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@bp.route('/', methods=['POST'])
@jwt_required()
def create_team():
    """Create a new team (coach/admin)"""
    try:
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        
        if user.role not in ('coach', 'admin'):
            return jsonify({'success': False, 'message': 'Only coaches and admins can create teams'}), 403
        
        data = request.get_json()
        required_fields = ['name']
        for field in required_fields:
            if field not in data:
                return jsonify({'success': False, 'message': f'Missing required field: {field}'}), 400
        
        # Admins may assign another coach; default to themselves
        coach_id = current_user_id
        if user.role == 'admin' and data.get('coach_id'):
            coach = User.query.get(data['coach_id'])
            if not coach:
                return jsonify({'success': False, 'message': 'Coach not found'}), 404
            coach_id = data['coach_id']
        
        # Create team
        team_id = f"TEAM-{uuid.uuid4().hex[:8].upper()}"
        team = Team(
            id=team_id,
            name=data['name'],
            coach_id=coach_id,
            sport=data.get('sport'),
            season=data.get('season')
        )
        
        db.session.add(team)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Team created successfully',
            'team': team.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@bp.route('/<team_id>', methods=['GET'])
@jwt_required()
def get_team(team_id):
    """Get specific team details"""
    try:
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        team = Team.query.get(team_id)
        
        if not team:
            return jsonify({'success': False, 'message': 'Team not found'}), 404
        
        # Check permissions
        can_view = False
        if user.role == 'admin':
            can_view = True
        elif user.role == 'coach' and team.coach_id == current_user_id:
            can_view = True
        elif user.role == 'athlete':
            athlete = Athlete.query.filter_by(user_id=current_user_id, team_id=team_id).first()
            if athlete:
                can_view = True
        
        if not can_view:
            return jsonify({'success': False, 'message': 'Unauthorized to view this team'}), 403
        
        # Get team athletes
        athletes = Athlete.query.filter_by(team_id=team_id).all()
        team_data = team.to_dict()
        team_data['athletes'] = [athlete.to_dict() for athlete in athletes]
        
        return jsonify({
            'success': True,
            'team': team_data
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/<team_id>/stats', methods=['GET'])
@jwt_required()
def get_team_stats(team_id):
    """Return team performance and log-derived attendance averages."""
    try:
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        team = Team.query.get(team_id)
        if not team:
            return jsonify({'success': False, 'message': 'Team not found'}), 404

        can_view = (
            user.role == 'admin'
            or (user.role == 'coach' and team.coach_id == current_user_id)
            or (
                user.role == 'athlete'
                and Athlete.query.filter_by(user_id=current_user_id, team_id=team_id).first() is not None
            )
        )
        if not can_view:
            return jsonify({'success': False, 'message': 'Unauthorized'}), 403

        roster = Athlete.query.filter_by(team_id=team_id).all()
        return jsonify({
            'success': True,
            'team_id': team_id,
            'stats': _team_statistics(team, roster),
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/<team_id>/export/pdf', methods=['GET'])
@jwt_required()
def export_team_report_pdf(team_id):
    try:
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        team = Team.query.get(team_id)
        if not team:
            return jsonify({'success': False, 'message': 'Team not found'}), 404
        if not user or not (
            user.role == 'admin'
            or (user.role == 'coach' and team.coach_id == current_user_id)
        ):
            return jsonify({'success': False, 'message': 'Unauthorized to export this team report'}), 403

        from app.services.pdf_exports import build_team_report_pdf
        stats = _team_statistics(team, team.athletes)
        pdf = build_team_report_pdf(team, stats)
        return send_file(
            BytesIO(pdf),
            mimetype='application/pdf',
            as_attachment=True,
            download_name=f'team-report-{team.id}.pdf',
        )
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/<team_id>', methods=['PUT'])
@jwt_required()
def update_team(team_id):
    """Update team details"""
    try:
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        team = Team.query.get(team_id)
        
        if not team:
            return jsonify({'success': False, 'message': 'Team not found'}), 404
        
        # Only coach of the team or admin can update
        if not (user.role == 'admin' or (user.role == 'coach' and team.coach_id == current_user_id)):
            return jsonify({'success': False, 'message': 'Unauthorized'}), 403
        
        data = request.get_json()
        
        # Update fields
        if 'name' in data:
            team.name = data['name']
        if 'sport' in data:
            team.sport = data['sport']
        if 'season' in data:
            team.season = data['season']
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Team updated successfully',
            'team': team.to_dict()
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/<team_id>', methods=['DELETE'])
@jwt_required()
def delete_team(team_id):
    """Delete a team (admin only)"""
    try:
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        if user.role != 'admin':
            return jsonify({'success': False, 'message': 'Only admins can delete teams'}), 403

        team = Team.query.get(team_id)
        if not team:
            return jsonify({'success': False, 'message': 'Team not found'}), 404

        athletes = Athlete.query.filter_by(team_id=team.id).all()
        if athletes:
            return jsonify({'success': False, 'message': 'Remove or reassign team athletes before deleting this team'}), 400

        db.session.delete(team)
        db.session.commit()

        return jsonify({'success': True, 'message': 'Team deleted successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500