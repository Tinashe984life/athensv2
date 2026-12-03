"""Injury & concussion RTP protocol audit — run: python test_injuries_concussion.py"""
import sys
import uuid
from datetime import date
from app import db
from test_helpers import (
    Recorder, new_app, teardown_app, auth_header,
    register_and_login_coach, create_athlete, login_athlete,
)


def main():
    rec = Recorder('INJURY & CONCUSSION TEST RESULTS')
    app = new_app()
    try:
        from app.services.bootstrap import ensure_default_injury_mechanisms
        from app.models import User
        with app.app_context():
            ensure_default_injury_mechanisms()
            admin = User(
                id=str(uuid.uuid4()),
                username='admin_injury',
                name='Admin',
                surname='Injury',
                role='admin',
            )
            admin.set_password('AdminPass1!')
            db.session.add(admin)
            db.session.commit()
        with app.test_client() as c:
            coach_token, _, team_id = register_and_login_coach(c, 'coach_injury', 'CoachPass1!')
            _, _, other_team_id = register_and_login_coach(c, 'coach_other_injury', 'CoachPass2!')
            admin_login = c.post('/api/auth/login', json={
                'username': 'admin_injury',
                'password': 'AdminPass1!',
            })
            admin_token = admin_login.get_json()['access_token']
            athlete, ath_username, ath_password = create_athlete(c, coach_token, team_id, 'Ivy', 'Injured')
            ath_token, _ = login_athlete(c, ath_username, ath_password)
            athlete_id = athlete['id']

            r = c.get('/api/injuries/mechanisms', headers=auth_header(ath_token))
            rec.check('Athletes can load active injury mechanisms',
                      r.status_code == 200 and any(item['name'] == 'Fall' for item in r.get_json()['mechanisms']))
            r = c.post('/api/injuries/mechanisms', json={'name': 'Equipment impact'},
                       headers=auth_header(coach_token))
            rec.check('Coach cannot edit the injury mechanism catalog', r.status_code == 403)
            r = c.post('/api/injuries/mechanisms', json={'name': 'Equipment impact'},
                       headers=auth_header(admin_token))
            rec.check('Admin can add an injury mechanism', r.status_code == 201)
            mechanism_id = r.get_json()['mechanism']['id']
            r = c.put(f'/api/injuries/mechanisms/{mechanism_id}', json={'name': 'Equipment collision'},
                      headers=auth_header(admin_token))
            rec.check('Admin can rename an injury mechanism', r.status_code == 200)
            r = c.delete(f'/api/injuries/mechanisms/{mechanism_id}', headers=auth_header(admin_token))
            rec.check('Admin can deactivate an injury mechanism', r.status_code == 200)
            r = c.put(f'/api/injuries/mechanisms/{mechanism_id}', json={'is_active': True},
                      headers=auth_header(admin_token))
            rec.check('Admin can reactivate an injury mechanism', r.status_code == 200)

            # Athlete submits the requested minimal incident report
            r = c.post('/api/injuries/', json={
                'date_occurred': date.today().isoformat(),
                'injury_context': 'sport_training',
                'mechanism': 'Fall',
                'status': 'recovered',
            }, headers=auth_header(ath_token))
            rec.check('Athlete self-reports injury', r.status_code == 201)
            report_id = r.get_json().get('report_id')
            rec.check('Athlete receives only a private report receipt',
                      bool(report_id) and 'injury' not in r.get_json())
            r = c.get('/api/injuries/', headers=auth_header(ath_token))
            rec.check('Athlete cannot list medical injury records', r.status_code == 403)
            r = c.get(f'/api/injuries/{report_id}', headers=auth_header(ath_token))
            rec.check('Athlete cannot read their injury assessment', r.status_code == 403)
            r = c.get(f'/api/injuries/stats/{athlete_id}', headers=auth_header(ath_token))
            rec.check('Athlete cannot read injury statistics', r.status_code == 403)
            r = c.get(f'/api/dashboard/athlete-risk/{athlete_id}', headers=auth_header(ath_token))
            rec.check('Athlete cannot access staff injury-risk reports', r.status_code == 403)

            r = c.put(f'/api/injuries/{report_id}', json={
                'injury_type': 'Ankle sprain',
                'body_part': 'Ankle',
                'side': 'left',
                'severity': 'moderate',
                'date_occurred': date.today().isoformat(),
                'date_reported': date.today().isoformat(),
                'injury_context': 'other',
                'injury_context_other': 'School grounds',
                'mechanism': 'Fall',
                'symptoms': 'Pain and swelling',
                'diagnosis': 'Pending assessment',
                'status': 'active',
            }, headers=auth_header(coach_token))
            rec.check('Coach can assess and complete an athlete report',
                      r.status_code == 200
                      and r.get_json()['injury']['body_part'] == 'Ankle'
                      and r.get_json()['injury']['injury_context_other'] == 'School grounds')

            # Athlete cannot report an injury for a teammate
            other_athlete, other_username, _ = create_athlete(c, coach_token, team_id, 'Leo', 'Lonely')
            r = c.post('/api/injuries/', json={
                'athlete_id': other_athlete['id'], 'injury_type': 'Sprain', 'body_part': 'Knee',
                'severity': 'mild', 'injury_context': 'sport_match', 'mechanism': 'Fall',
            }, headers=auth_header(ath_token))
            rec.check('Athlete blocked from reporting teammate injury', r.status_code == 403)

            # Coach logs a concussion injury
            r = c.post('/api/injuries/', json={
                'athlete_id': athlete_id, 'injury_type': 'Concussion', 'body_part': 'Head',
                'severity': 'severe', 'injury_context': 'sport_match', 'is_concussion': True,
                'mechanism': 'Direct contact or collision',
            }, headers=auth_header(coach_token))
            rec.check('Coach logs concussion injury', r.status_code == 201)
            injury = r.get_json()['injury']
            injury_id = injury['id']
            rec.check('Injury flagged as concussion', injury.get('is_concussion') is True)

            # Athlete cannot advance RTP protocol
            r = c.post('/api/concussion/rtp/advance', json={'injury_id': injury_id}, headers=auth_header(ath_token))
            rec.check('Athlete blocked from advancing RTP stage', r.status_code == 403)

            # Coach starts RTP protocol (stage 1)
            r = c.post('/api/concussion/rtp/advance', json={'injury_id': injury_id}, headers=auth_header(coach_token))
            rec.check('Coach starts RTP protocol (stage 1)', r.status_code == 200
                      and r.get_json()['injury']['rtp_stage'] == 1)

            # Advancing again same day is blocked by the 24-hour minimum-duration rule
            r = c.post('/api/concussion/rtp/advance', json={'injury_id': injury_id}, headers=auth_header(coach_token))
            rec.check('RTP advance enforces 24h minimum stage duration', r.status_code == 400)

            # Coach records SCAT6 symptom assessment
            r = c.post('/api/concussion/symptom-scores', json={
                'injury_id': injury_id, 'assessment_date': injury['date_reported'],
                'headache': 2, 'dizziness': 1,
            }, headers=auth_header(coach_token))
            rec.check('Coach records symptom assessment', r.status_code == 201)
            rec.check('Total symptom score calculated',
                      r.get_json()['symptom_score'].get('total_symptom_score') is not None)
            r = c.get(f'/api/concussion/symptom-scores?injury_id={injury_id}',
                      headers=auth_header(ath_token))
            rec.check('Athlete cannot read concussion symptom assessments', r.status_code == 403)
            r = c.get(f'/api/concussion/progress/{injury_id}', headers=auth_header(ath_token))
            rec.check('Athlete cannot read concussion progress records', r.status_code == 403)
            r = c.get('/api/concussion/athlete-concussions', headers=auth_header(ath_token))
            rec.check('Athlete cannot list concussion medical records', r.status_code == 403)

            # Symptom assessment rejected for non-concussion injury
            r = c.post('/api/injuries/', json={
                'athlete_id': athlete_id, 'injury_type': 'Bruise', 'body_part': 'Arm',
                'severity': 'mild', 'injury_context': 'sport_training', 'mechanism': 'Fall',
            }, headers=auth_header(coach_token))
            plain_injury_id = r.get_json()['injury']['id']
            r = c.post('/api/concussion/symptom-scores', json={
                'injury_id': plain_injury_id, 'assessment_date': injury['date_reported'],
            }, headers=auth_header(coach_token))
            rec.check('Symptom assessment rejected for non-concussion injury', r.status_code == 400)

            # Medical clearance set ahead of stage 5
            r = c.post('/api/concussion/rtp/medical-clearance', json={'injury_id': injury_id},
                       headers=auth_header(coach_token))
            rec.check('Coach sets medical clearance', r.status_code == 200
                      and r.get_json()['injury']['rtp_medical_clearance'] is True)

            # Coach views team injuries; athlete only sees their own
            r = c.get('/api/injuries/', headers=auth_header(coach_token))
            rec.check('Coach views team injuries', r.status_code == 200 and r.get_json()['count'] >= 3)
            r = c.get(f'/api/injuries/?athlete_id={athlete_id}&team_id={other_team_id}',
                      headers=auth_header(coach_token))
            rec.check('Coach cannot combine an athlete filter with another team',
                      r.status_code == 403)
            r = c.get(f'/api/injuries/?athlete_id={athlete_id}', headers=auth_header(admin_token))
            rec.check('Admin athlete filter returns only the selected athlete records',
                      r.status_code == 200 and all(
                          item['athlete_id'] == athlete_id for item in r.get_json()['injuries']
                      ))

            r = c.get('/api/injuries/', headers=auth_header(ath_token))
            rec.check('Medical history remains staff-only after assessment', r.status_code == 403)

            r = c.put(f'/api/athletes/{athlete_id}', json={
                'medical_notes': 'Staff-only medical note',
                'injury_history': 'Staff-only injury history',
            }, headers=auth_header(coach_token))
            rec.check('Staff can maintain athlete medical notes', r.status_code == 200
                      and r.get_json()['athlete']['medical_notes'] == 'Staff-only medical note')
            r = c.get(f'/api/athletes/{athlete_id}', headers=auth_header(ath_token))
            rec.check('Athlete profile omits staff medical fields',
                      r.status_code == 200
                      and 'medical_notes' not in r.get_json()['athlete']
                      and 'injury_history' not in r.get_json()['athlete'])
            r = c.put(f'/api/athletes/{athlete_id}', json={
                'medical_notes': 'Unauthorized change',
            }, headers=auth_header(ath_token))
            rec.check('Athlete cannot edit staff medical fields', r.status_code == 403)
    finally:
        teardown_app(app)

    return rec.report()


if __name__ == '__main__':
    sys.exit(main())
