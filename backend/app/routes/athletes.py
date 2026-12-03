from flask import Blueprint, request, jsonify, send_file
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db
from app.models import User, Athlete, Team
import uuid
from io import BytesIO
from datetime import datetime

bp = Blueprint('athletes', __name__, url_prefix='/api/athletes')


def _serialize_athlete(athlete, include_medical=False):
    payload = athlete.to_dict()
    if include_medical:
        payload['injury_history'] = athlete.injury_history
        payload['medical_notes'] = athlete.medical_notes
    return payload


@bp.route('/', methods=['GET'])
@jwt_required()
def get_athletes():
    """Get athletes based on user role and permissions"""
    try:
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        
        if not user:
            return jsonify({'success': False, 'message': 'User not found'}), 404
        
        athletes = []
        
        if user.role == 'coach':
            # Coaches have school-wide access to all athletes
            athletes = Athlete.query.all()
            
        elif user.role == 'athlete':
            # Athletes can only see themselves
            athlete = Athlete.query.filter_by(user_id=current_user_id).first()
            if athlete:
                athletes = [athlete]
                
        elif user.role == 'admin':
            # Admin can see all athletes
            athletes = Athlete.query.all()
        
        return jsonify({
            'success': True,
            'athletes': [athlete.to_dict() for athlete in athletes],
            'count': len(athletes)
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@bp.route('/', methods=['POST'])
@jwt_required()
def create_athlete():
    """Create a new athlete (coach/admin)"""
    try:
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        
        if user.role not in ('coach', 'admin'):
            return jsonify({'success': False, 'message': 'Only coaches and admins can create athletes'}), 403
        
        data = request.get_json() or {}
        required_fields = ['name', 'surname']
        for field in required_fields:
            if field not in data:
                return jsonify({'success': False, 'message': f'Missing required field: {field}'}), 400
        
        # Validate team if provided (optional)
        team_id = data.get('team_id') or None
        if team_id:
            team = Team.query.get(team_id)
            if not team:
                return jsonify({'success': False, 'message': 'Team not found'}), 404
        
        # Create user account for athlete
        username = f"{data['name'].lower()}.{data['surname'].lower()}"
        # Ensure unique username
        counter = 1
        original_username = username
        while User.query.filter_by(username=username).first():
            username = f"{original_username}{counter}"
            counter += 1
        
        user_id = str(uuid.uuid4())
        athlete_user = User(
            id=user_id,
            username=username,
            name=data['name'],
            surname=data['surname'],
            role='athlete',
            email=data.get('email')
        )
        # Set default password (should be changed on first login)
        athlete_user.set_password('password123')
        
        # Create athlete profile
        athlete_id = f"ATH-{uuid.uuid4().hex[:8].upper()}"

        date_of_birth = None
        if data.get('date_of_birth'):
            date_of_birth = datetime.strptime(data['date_of_birth'], '%Y-%m-%d').date()

        athlete = Athlete(
            id=athlete_id,
            user_id=user_id,
            team_id=team_id,
            jersey_number=data.get('jersey_number'),
            age=data.get('age'),
            date_of_birth=date_of_birth,
            height=data.get('height'),
            weight=data.get('weight'),
            position=data.get('position'),
            summer_sporting_code=data.get('summer_sporting_code'),
            winter_sporting_code=data.get('winter_sporting_code'),
            bleep_score=data.get('bleep_score'),
            sport_attendance=data.get('sport_attendance'),
            gym_attendance=data.get('gym_attendance'),
            dominant_side=data.get('dominant_side'),
            bio_notes=data.get('bio_notes'),
            sex=data.get('sex'),
            grade_level=data.get('grade_level'),
            class_group=data.get('class_group')
        )

        if athlete.date_of_birth:
            athlete.age = athlete.calculate_age()
        
        db.session.add(athlete_user)
        db.session.add(athlete)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Athlete created successfully',
            'athlete': athlete.to_dict(),
            'credentials': {
                'username': username,
                'password': 'password123'  # In production, this should be sent via email
            }
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@bp.route('/<athlete_id>', methods=['GET'])
@jwt_required()
def get_athlete(athlete_id):
    """Get specific athlete details"""
    try:
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        athlete = Athlete.query.get(athlete_id)
        
        if not athlete:
            return jsonify({'success': False, 'message': 'Athlete not found'}), 404
        
        # Check permissions
        can_view = False
        if user.role in ('admin', 'coach'):
            can_view = True
        elif user.role == 'athlete' and athlete.user_id == current_user_id:
            can_view = True
        
        if not can_view:
            return jsonify({'success': False, 'message': 'Unauthorized to view this athlete'}), 403
        
        return jsonify({
            'success': True,
            'athlete': _serialize_athlete(athlete, include_medical=user.role in ('admin', 'coach'))
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/<athlete_id>/export/pdf', methods=['GET'])
@jwt_required()
def export_athlete_profile_pdf(athlete_id):
    try:
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        athlete = Athlete.query.get(athlete_id)
        if not user:
            return jsonify({'success': False, 'message': 'User not found'}), 404
        if not athlete:
            return jsonify({'success': False, 'message': 'Athlete not found'}), 404

        can_export = user.role == 'admin' or (
            user.role == 'athlete' and athlete.user_id == current_user_id
        )
        if user.role == 'coach' and athlete.team_id:
            team = Team.query.get(athlete.team_id)
            can_export = bool(team and team.coach_id == current_user_id)
        if not can_export:
            return jsonify({'success': False, 'message': 'Unauthorized to export this athlete profile'}), 403

        from app.services.pdf_exports import build_athlete_profile_pdf
        pdf = build_athlete_profile_pdf(athlete)
        return send_file(
            BytesIO(pdf),
            mimetype='application/pdf',
            as_attachment=True,
            download_name=f'athlete-profile-{athlete.id}.pdf',
        )
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@bp.route('/<athlete_id>', methods=['PUT'])
@jwt_required()
def update_athlete(athlete_id):
    """Update athlete details"""
    try:
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        athlete = Athlete.query.get(athlete_id)
        
        if not athlete:
            return jsonify({'success': False, 'message': 'Athlete not found'}), 404
        
        # Check permissions
        can_edit = False
        if user.role in ('admin', 'coach'):
            can_edit = True
        elif user.role == 'athlete' and athlete.user_id == current_user_id:
            can_edit = True
        
        if not can_edit:
            return jsonify({'success': False, 'message': 'Unauthorized to edit this athlete'}), 403
        
        data = request.get_json() or {}
        medical_fields = {'injury_history', 'medical_notes'}
        if user.role not in ('admin', 'coach') and medical_fields.intersection(data):
            return jsonify({'success': False, 'message': 'Medical profile fields are editable by staff only'}), 403
        
        # Update athlete fields
        update_fields = [
            'jersey_number', 'age', 'height', 'weight', 'position',
            'summer_sporting_code', 'winter_sporting_code', 'bleep_score',
            'sport_attendance', 'gym_attendance', 'dominant_side', 'photo_url', 'bio_notes'
        ]
        if user.role in ('admin', 'coach'):
            update_fields.extend(medical_fields)
        
        for field in update_fields:
            if field in data:
                setattr(athlete, field, data[field])
        
        # Update user name if provided
        if 'name' in data and data['name']:
            athlete.user.name = data['name']
        if 'surname' in data and data['surname']:
            athlete.user.surname = data['surname']
        
        # Update date of birth and recalculate age
        if 'date_of_birth' in data and data['date_of_birth']:
            athlete.date_of_birth = datetime.strptime(data['date_of_birth'], '%Y-%m-%d').date()
            athlete.age = athlete.calculate_age()

        if 'team_id' in data and user.role in ('admin', 'coach'):
            new_team_id = data['team_id'] or None
            if new_team_id:
                new_team = Team.query.get(new_team_id)
                if not new_team:
                    return jsonify({'success': False, 'message': 'Team not found'}), 404
            athlete.team_id = new_team_id
        
        athlete.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Athlete updated successfully',
            'athlete': _serialize_athlete(athlete, include_medical=user.role in ('admin', 'coach'))
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@bp.route('/<athlete_id>', methods=['DELETE'])
@jwt_required()
def delete_athlete(athlete_id):
    """Delete an athlete (admin/coach only)"""
    try:
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        athlete = Athlete.query.get(athlete_id)
        
        if not athlete:
            return jsonify({'success': False, 'message': 'Athlete not found'}), 404
        
        # Check permissions
        can_delete = False
        if user.role in ('admin', 'coach'):
            can_delete = True
        
        if not can_delete:
            return jsonify({'success': False, 'message': 'Unauthorized to delete this athlete'}), 403
        
        # Delete dependent records first (their athlete_id columns are NOT NULL)
        from app.models import (
            MetricRecord, WorkloadSession, RecoverySession, WellnessEntry,
            PerformanceTest, InjuryRecord, ConcussionSymptomScore,
            PrehabRecommendation, Notification,
        )
        injury_ids = [i.id for i in InjuryRecord.query.filter_by(athlete_id=athlete.id).all()]
        if injury_ids:
            ConcussionSymptomScore.query.filter(
                ConcussionSymptomScore.injury_id.in_(injury_ids)
            ).delete(synchronize_session=False)
        for model in (MetricRecord, WorkloadSession, RecoverySession, WellnessEntry,
                      PerformanceTest, InjuryRecord, PrehabRecommendation):
            model.query.filter_by(athlete_id=athlete.id).delete(synchronize_session=False)
        Notification.query.filter_by(user_id=athlete.user_id).delete(synchronize_session=False)
        
        # Delete associated user
        user_to_delete = User.query.get(athlete.user_id)
        
        db.session.delete(athlete)
        if user_to_delete:
            db.session.delete(user_to_delete)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Athlete deleted successfully'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@bp.route('/search', methods=['GET'])
@jwt_required()
def search_athletes():
    """Search athletes by name or other criteria"""
    try:
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        
        if not user:
            return jsonify({'success': False, 'message': 'User not found'}), 404
        
        search_query = request.args.get('q', '')
        team_id = request.args.get('team_id')
        
        query = Athlete.query.join(User, Athlete.user_id == User.id)
        
        # Apply filters based on user role (coaches have school-wide access)
        if user.role == 'athlete':
            query = query.filter(Athlete.user_id == current_user_id)
        
        # Apply team filter if specified
        if team_id:
            query = query.filter(Athlete.team_id == team_id)
        
        # Apply search query
        if search_query:
            query = query.filter(
                db.or_(
                    User.name.ilike(f'%{search_query}%'),
                    User.surname.ilike(f'%{search_query}%'),
                    Athlete.position.ilike(f'%{search_query}%')
                )
            )
        
        athletes = query.limit(50).all()
        
        return jsonify({
            'success': True,
            'athletes': [athlete.to_dict() for athlete in athletes],
            'count': len(athletes)
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500