"""Team performance and session-log attendance tests."""
import sys
import uuid
from datetime import date

from app import db
from app.models import PerformanceTest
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
    rec = Recorder('TEAM STATISTICS TEST RESULTS')
    app = new_app()
    try:
        with app.test_client() as client:
            coach_token, _, team_id = register_and_login_coach(
                client, 'coach_team_stats', 'CoachPass1!'
            )
            first, first_username, first_password = create_athlete(
                client, coach_token, team_id, 'Alex', 'One'
            )
            second, second_username, second_password = create_athlete(
                client, coach_token, team_id, 'Avery', 'Two'
            )
            first_token, _ = login_athlete(client, first_username, first_password)
            second_token, _ = login_athlete(client, second_username, second_password)

            session_payloads = [
                (first_token, first['id'], 'training', 'Tuesday practice', '2026-03-01'),
                (second_token, second['id'], 'training', 'Tuesday practice', '2026-03-01'),
                (first_token, first['id'], 'match', 'Saturday game', '2026-03-07'),
                (first_token, first['id'], 'gymnasium_training', 'Gym session', '2026-03-08'),
            ]
            for token, athlete_id, session_type, name, session_date in session_payloads:
                response = client.post('/api/workload/sessions', json={
                    'athlete_id': athlete_id,
                    'session_type': session_type,
                    'session_name': name,
                    'date': session_date,
                    'duration_minutes': 45,
                    'perceived_exertion': 5,
                }, headers=auth_header(token))
                rec.check(f'Workload attendance event logged ({session_type}/{name})',
                          response.status_code == 201)

            with app.app_context():
                db.session.add_all([
                    PerformanceTest(
                        id=str(uuid.uuid4()),
                        athlete_id=first['id'],
                        test_date=date(2026, 3, 10),
                        term=1,
                        test_type='aerobic',
                        bleep_level=6,
                    ),
                    PerformanceTest(
                        id=str(uuid.uuid4()),
                        athlete_id=second['id'],
                        test_date=date(2026, 3, 10),
                        term=1,
                        test_type='aerobic',
                        bleep_level=8,
                    ),
                ])
                db.session.commit()

            response = client.get(
                f'/api/teams/{team_id}/stats',
                headers=auth_header(coach_token),
            )
            stats = response.get_json()['stats']
            rec.check('Team average beep score uses each athlete latest score',
                      response.status_code == 200 and stats['average_beep_score'] == 7.0)
            rec.check('Sport attendance divides logged presences by roster event opportunities',
                      stats['average_sport_attendance'] == 75.0)
            rec.check('Gym attendance is calculated separately',
                      stats['average_gym_attendance'] == 50.0)

            other_coach, _, _ = register_and_login_coach(
                client, 'coach_team_stats_other', 'CoachPass2!'
            )
            response = client.get(
                f'/api/teams/{team_id}/stats',
                headers=auth_header(other_coach),
            )
            rec.check('Coach cannot view another team statistics', response.status_code == 403)

            response = client.get(
                f'/api/teams/{team_id}/stats',
                headers=auth_header(first_token),
            )
            rec.check('Team athlete can view their team statistics', response.status_code == 200)
    finally:
        teardown_app(app)

    return rec.report()


if __name__ == '__main__':
    sys.exit(main())
