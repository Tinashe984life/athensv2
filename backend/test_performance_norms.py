"""Performance term, team average, and norm import tests."""
import sys
import uuid
from datetime import date

from app import db
from app.models import Athlete, PerformanceTest, Team, User
from test_helpers import (
    Recorder,
    auth_header,
    create_athlete,
    login_athlete,
    new_app,
    register_and_login_coach,
    teardown_app,
)


def main():
    rec = Recorder('PERFORMANCE TERMS AND NORMS TEST RESULTS')
    app = new_app()
    try:
        with app.test_client() as client:
            coach_token, _, team_id = register_and_login_coach(
                client, 'coach_norms', 'CoachPass1!'
            )
            athlete, athlete_username, athlete_password = create_athlete(
                client, coach_token, team_id, 'Nora', 'Norms'
            )
            athlete_id = athlete['id']
            athlete_token, _ = login_athlete(client, athlete_username, athlete_password)
            other_coach_token, _, _ = register_and_login_coach(
                client, 'coach_norms_other', 'CoachPass2!'
            )

            with app.app_context():
                athlete_model = db.session.get(Athlete, athlete_id)
                athlete_model.sex = 'female'
                athlete_model.age = 15
                db.session.get(Team, team_id).sport = 'Hockey'
                admin = User(
                    id=str(uuid.uuid4()),
                    username='admin_norms',
                    name='Admin',
                    surname='Norms',
                    role='admin',
                )
                admin.set_password('AdminPass1!')
                db.session.add(admin)
                db.session.add_all([
                    PerformanceTest(
                        id=str(uuid.uuid4()),
                        athlete_id=athlete_id,
                        test_date=date(2026, 3, 1),
                        term=1,
                        test_type='assessment',
                        push_ups_1min=10,
                        bleep_level=5,
                    ),
                    PerformanceTest(
                        id=str(uuid.uuid4()),
                        athlete_id=athlete_id,
                        test_date=date(2026, 3, 20),
                        term=1,
                        test_type='assessment',
                        push_ups_1min=16,
                        bleep_level=7,
                    ),
                ])
                db.session.commit()

            admin_login = client.post('/api/auth/login', json={
                'username': 'admin_norms',
                'password': 'AdminPass1!',
            })
            admin_token = admin_login.get_json()['access_token']

            response = client.get('/api/performance/?term=1', headers=auth_header(athlete_token))
            rec.check('Athlete performance results respect the selected term',
                      response.status_code == 200 and response.get_json()['count'] == 2)

            response = client.get(
                f'/api/performance/team-summary?team_id={team_id}&term=1',
                headers=auth_header(coach_token),
            )
            averages = response.get_json()['averages']
            rec.check('Team summary averages each athlete latest test in the selected term',
                      response.status_code == 200
                      and averages['push_ups_1min']['value'] == 16
                      and averages['bleep_level']['value'] == 7
                      and averages['push_ups_1min']['previous_value'] == 10)
            response = client.get(
                f'/api/performance/team-summary?team_id={team_id}&term=2',
                headers=auth_header(coach_token),
            )
            rec.check('Team summary returns empty averages for a term with no results',
                      response.status_code == 200
                      and response.get_json()['averages']['push_ups_1min']['value'] is None)

            norm_rows = [
                {
                    'test_type': 'beep_test',
                    'age_min': 14,
                    'age_max': 16,
                    'gender': 'female',
                    'sport': 'Hockey',
                    'rating_label': 'Expected',
                    'threshold_value': 5,
                    'direction': 'higher',
                },
                {
                    'test_type': 'beep_test',
                    'age_min': 14,
                    'age_max': 16,
                    'gender': 'female',
                    'sport': 'Hockey',
                    'rating_label': 'Strong',
                    'threshold_value': 8,
                    'direction': 'higher',
                },
            ]
            response = client.post(
                '/api/performance/norms/import',
                json={'entries': norm_rows},
                headers=auth_header(coach_token),
            )
            rec.check('Coach cannot import performance norms', response.status_code == 403)
            response = client.post(
                '/api/performance/norms/import',
                json={'entries': norm_rows},
                headers=auth_header(admin_token),
            )
            rec.check('Admin imports provided norms without adding invented values',
                      response.status_code == 200 and response.get_json()['imported'] == 2)
            response = client.get(
                f'/api/performance/norms?athlete_id={athlete_id}',
                headers=auth_header(athlete_token),
            )
            norms = response.get_json()['norms']
            rec.check('Athlete receives only applicable age, gender and sport norms',
                      response.status_code == 200 and len(norms) == 2
                      and all(item['test_type'] == 'beep_test' for item in norms))

            response = client.post(
                '/api/performance/norms/import',
                json={'entries': [{**norm_rows[0], 'age_min': 17, 'age_max': 14}]},
                headers=auth_header(admin_token),
            )
            rec.check('Norm import rejects an inverted age band', response.status_code == 400)
            response = client.get(
                f'/api/performance/norms?athlete_id={athlete_id}',
                headers=auth_header(other_coach_token),
            )
            rec.check('Coach cannot read another team athlete norms', response.status_code == 403)

            response = client.get(
                f'/api/performance/?term=5',
                headers=auth_header(coach_token),
            )
            rec.check('Performance API rejects terms outside 1–4', response.status_code == 400)
    finally:
        teardown_app(app)

    return rec.report()


if __name__ == '__main__':
    sys.exit(main())
