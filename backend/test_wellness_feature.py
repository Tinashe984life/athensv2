"""Wellness check-in feature audit — run: python test_wellness_feature.py"""
import sys
from datetime import date, timedelta
from test_helpers import (
    Recorder, new_app, teardown_app, auth_header,
    register_and_login_coach, create_athlete, login_athlete,
)


def main():
    rec = Recorder('WELLNESS FEATURE TEST RESULTS')
    app = new_app()
    try:
        with app.test_client() as c:
            coach_token, _, team_id = register_and_login_coach(c, 'coach_wellness', 'CoachPass1!')
            athlete, ath_username, ath_password = create_athlete(c, coach_token, team_id, 'Wanda', 'Wellness')
            ath_token, _ = login_athlete(c, ath_username, ath_password)

            wellness_payload = {
                'date': date.today().isoformat(),
                'menstrual_cycle': False,
                'sleep_hours': 7.5,
                'sleep_quality': 8,
                'upper_body_soreness': 2,
                'lower_body_soreness': 4,
                'motivation_level': 8,
                'non_training_stress': 2,
                'fatigue': 3,
                'mood': 7,
                'nutrition_quality': 9,
                'previous_sessions': [
                    {'session_type': 'training_session', 'perceived_exertion': 6, 'duration_minutes': 50},
                    {'session_type': 'game', 'perceived_exertion': 9, 'duration_minutes': 20},
                ],
            }

            # Coach cannot submit a wellness entry
            r = c.post('/api/wellness/', json=wellness_payload, headers=auth_header(coach_token))
            rec.check('Coach blocked from submitting wellness entry', r.status_code == 403)

            invalid_payload = {**wellness_payload, 'sleep_hours': 7.25}
            r = c.post('/api/wellness/', json=invalid_payload, headers=auth_header(ath_token))
            rec.check('Sleep duration must use half-hour steps', r.status_code == 400)

            invalid_payload = {**wellness_payload, 'fatigue': 11}
            r = c.post('/api/wellness/', json=invalid_payload, headers=auth_header(ath_token))
            rec.check('Wellness score is validated from 1 to 10', r.status_code == 400)

            # Athlete submits daily wellness entry
            r = c.post('/api/wellness/', json=wellness_payload, headers=auth_header(ath_token))
            rec.check('Athlete submits wellness entry', r.status_code == 201)
            entry = r.get_json().get('entry', {})
            rec.check('Readiness score follows configured formula', entry.get('readiness_score') == 8,
                      detail=str(entry.get('readiness_score')))
            rec.check('Multiple prior sessions are included', len(entry.get('previous_sessions', [])) == 2)
            rec.check('Each session receives its own AU workload score',
                      [session['workload_score'] for session in entry.get('previous_sessions', [])] == [300, 180])

            # One entry per day enforced
            r = c.post('/api/wellness/', json=wellness_payload, headers=auth_header(ath_token))
            rec.check('Duplicate same-day entry rejected', r.status_code == 400)

            # Athlete can view today's entry
            r = c.get('/api/wellness/today', headers=auth_header(ath_token))
            rec.check('Athlete views today\'s entry with related sessions',
                      r.status_code == 200 and len(r.get_json().get('entry', {}).get('previous_sessions', [])) == 2)

            # A rest-day check-in does not require session entries.
            r = c.post('/api/wellness/', json={
                **wellness_payload,
                'date': (date.today() - timedelta(days=1)).isoformat(),
                'previous_sessions': [],
            }, headers=auth_header(ath_token))
            rec.check('Rest-day check-in is accepted without sessions', r.status_code == 201)

            # Coach can view team wellness entries
            r = c.get('/api/wellness/', headers=auth_header(coach_token))
            body = r.get_json()
            rec.check('Coach views team wellness entries', r.status_code == 200 and body['count'] == 2)

            # A second athlete's entries are isolated from the first athlete
            other_athlete, other_username, other_password = create_athlete(c, coach_token, team_id, 'Nia', 'Neutral')
            other_token, _ = login_athlete(c, other_username, other_password)
            r = c.get('/api/wellness/today', headers=auth_header(other_token))
            rec.check('Other athlete has no entry for today yet', r.status_code == 200 and r.get_json().get('entry') is None)

            r = c.get(f"/api/wellness/?athlete_id={athlete['id']}", headers=auth_header(other_token))
            rec.check('Athlete cannot query wellness via athlete_id filter for teammate',
                       r.status_code != 200 or r.get_json().get('count', 0) == 0)
    finally:
        teardown_app(app)

    return rec.report()


if __name__ == '__main__':
    sys.exit(main())
