"""Workload session & ACWR calculation audit — run: python test_workload_acwr.py"""
import sys
from datetime import date, timedelta
from test_helpers import (
    Recorder, new_app, teardown_app, auth_header,
    register_and_login_coach, create_athlete, login_athlete,
)


def log_session(client, token, athlete_id, day, perceived_exertion, duration_minutes):
    return client.post('/api/workload/sessions', json={
        'athlete_id': athlete_id,
        'date': day.isoformat(),
        'session_type': 'training',
        'perceived_exertion': perceived_exertion,
        'duration_minutes': duration_minutes,
    }, headers=auth_header(token))


def main():
    rec = Recorder('WORKLOAD & ACWR TEST RESULTS')
    app = new_app()
    try:
        from app.services.bootstrap import ensure_default_sports
        with app.app_context():
            ensure_default_sports()
        with app.test_client() as c:
            coach_token, _, team_id = register_and_login_coach(c, 'coach_workload', 'CoachPass1!')
            athlete, ath_username, ath_password = create_athlete(c, coach_token, team_id, 'Wes', 'Workload')
            ath_token, _ = login_athlete(c, ath_username, ath_password)
            athlete_id = athlete['id']

            today = date.today()

            # Chronic period: 28 days at 300 load/day (perceived_exertion 6 x 50 min)
            all_ok = True
            for offset in range(7, 35):
                r = log_session(c, coach_token, athlete_id, today - timedelta(days=offset), 6, 50)
                all_ok = all_ok and r.status_code == 201
            rec.check('Coach logs 28 chronic-period workload sessions', all_ok)

            # Acute period: last 7 days at 400 load/day (perceived_exertion 8 x 50 min)
            all_ok = True
            session_ids = []
            for offset in range(0, 7):
                r = log_session(c, coach_token, athlete_id, today - timedelta(days=offset), 8, 50)
                all_ok = all_ok and r.status_code == 201
                if r.status_code == 201:
                    session_ids.append(r.get_json()['session']['id'])
            rec.check('Coach logs 7 acute-period workload sessions', all_ok)

            # ACWR calculation matches expected ratio (2800 acute / 2100 chronic avg = 1.33, moderate)
            # Checked before any additional sessions are added below, to keep the load totals deterministic.
            r = c.get(f'/api/workload/acwr/{athlete_id}', headers=auth_header(coach_token))
            body = r.get_json()
            rec.check('ACWR endpoint returns 200', r.status_code == 200)
            rec.check('ACWR value approx 1.33 (within tolerance)',
                       abs(body.get('acwr', 0) - 1.33) < 0.05, detail=str(body.get('acwr')))
            rec.check('ACWR classified as moderate risk', body.get('risk_level') == 'moderate',
                       detail=body.get('risk_level'))
            rec.check('Complete 35-day tracked history is reported',
                      body.get('available_history_days') == 35 and body.get('data_status') == 'sufficient')

            from app import db
            from app.models import Sport, WellnessEntry
            from app.services.acwr import classify_acwr, zone_for_acwr
            with app.app_context():
                rec.check('ACWR 0.79 is undertraining',
                          zone_for_acwr(0.79) == 'undertraining' and classify_acwr(0.79) == 'detraining')
                rec.check('ACWR 0.8 and 1.3 are sweet spot boundaries',
                          zone_for_acwr(0.8) == 'sweet_spot' and zone_for_acwr(1.3) == 'sweet_spot')
                rec.check('ACWR 1.31 and 1.5 are caution',
                          zone_for_acwr(1.31) == 'moderate_risk' and zone_for_acwr(1.5) == 'moderate_risk'
                          and classify_acwr(1.5) == 'moderate')
                rec.check('ACWR above 1.5 is overtraining',
                          zone_for_acwr(1.51) == 'overtraining' and classify_acwr(1.51) == 'high')
                original_thresholds = app.config['ACWR_THRESHOLDS']
                app.config['ACWR_THRESHOLDS'] = {
                    'undertraining_upper_bound': 0.7,
                    'sweet_spot_upper_bound': 1.2,
                    'overtraining_lower_bound': 1.6,
                }
                rec.check('ACWR zone bounds follow app configuration',
                          zone_for_acwr(1.15) == 'sweet_spot' and zone_for_acwr(1.61) == 'overtraining')
                app.config['ACWR_THRESHOLDS'] = original_thresholds
                hockey = Sport.query.filter_by(name='Hockey').first()
                rec.check('Default sports include Hockey and new catalog entries',
                          hockey is not None and Sport.query.filter_by(name='Indoor hockey').first() is not None)

            r = c.post('/api/workload/sessions', json={
                'athlete_id': athlete_id,
                'date': today.isoformat(),
                'session_type': 'field_training',
                'sport_id': hockey.id,
                'perceived_exertion': 2,
                'duration_minutes': 50,
            }, headers=auth_header(coach_token))
            rec.check('Same-day sessions can be attributed to a sport', r.status_code == 201)
            r = c.get(f'/api/workload/acwr/{athlete_id}', headers=auth_header(coach_token))
            body = r.get_json()
            rec.check('Multiple same-day sessions are summed into acute load',
                      body.get('acute_workload') == 2900)

            # Athlete cannot log workload for a teammate
            other_athlete, _, _ = create_athlete(c, coach_token, team_id, 'Zed', 'Zulu')
            r = c.get(f'/api/workload/acwr/{other_athlete["id"]}', headers=auth_header(coach_token))
            rec.check('Insufficient history returns a safe null ratio',
                      r.status_code == 200 and r.get_json().get('acwr') is None
                      and r.get_json().get('data_status') == 'insufficient_data')
            with app.app_context():
                for offset in range(35):
                    db.session.add(WellnessEntry(
                        id=f'zero-load-{offset}',
                        athlete_id=other_athlete['id'],
                        date=today - timedelta(days=offset),
                    ))
                db.session.commit()
            r = c.get(f'/api/workload/acwr/{other_athlete["id"]}', headers=auth_header(coach_token))
            rec.check('Zero chronic load returns insufficient data without division errors',
                      r.status_code == 200 and r.get_json().get('acwr') is None
                      and r.get_json().get('insufficient_reason') == 'zero_chronic_load')
            r = log_session(c, ath_token, other_athlete['id'], today, 5, 30)
            rec.check('Athlete blocked from logging workload for teammate', r.status_code == 403)

            # Athlete can log their own workload session (well outside the ACWR window used above)
            r = log_session(c, ath_token, athlete_id, today - timedelta(days=200), 5, 30)
            rec.check('Athlete logs own workload session', r.status_code == 201)

            # Team ACWR summary accessible to coach
            r = c.get(f'/api/workload/team-acwr/{team_id}', headers=auth_header(coach_token))
            rec.check('Coach views team ACWR summary', r.status_code == 200)
            rec.check('Team ACWR excludes athletes with insufficient history',
                      r.get_json().get('included_athlete_count') == 1)

            r = c.get(f'/api/workload/team-acwr-trends/{team_id}?days=30',
                      headers=auth_header(coach_token))
            rec.check('Coach views 30-day team-average ACWR trend',
                      r.status_code == 200 and len(r.get_json().get('series', [])) == 30)

            r = c.get(f'/api/workload/workload-trends/{athlete_id}?days=30',
                      headers=auth_header(coach_token))
            trend_body = r.get_json()
            rec.check('Athlete workload trend includes sport breakdown and calendar dates',
                      r.status_code == 200
                      and len(trend_body.get('daily_workloads', [])) == 30
                      and any(item.get('sport') == 'Hockey' for item in trend_body.get('sport_breakdown', [])),
                      detail=f"status={r.status_code}, dates={len(trend_body.get('daily_workloads', []))}, "
                      f"sports={trend_body.get('sport_breakdown')}")

            r = c.get(f'/api/workload/monotony/{athlete_id}', headers=auth_header(coach_token))
            rec.check('Monotony is available through its dedicated endpoint',
                      r.status_code == 200 and r.get_json().get('data_status') == 'sufficient')

            # Athlete cannot view another athlete's ACWR
            other_ath_user = other_athlete['user']
            other_token, _ = login_athlete(c, other_ath_user['username'], 'password123')
            r = c.get(f'/api/workload/acwr/{athlete_id}', headers=auth_header(other_token))
            rec.check('Athlete blocked from viewing teammate ACWR', r.status_code == 403)
            r = c.get(f'/api/workload/team-acwr-trends/{team_id}', headers=auth_header(ath_token))
            rec.check('Athlete blocked from coach-only team ACWR trend', r.status_code == 403)
            r = c.get(f'/api/workload/workload-trends/{athlete_id}?end_date=not-a-date',
                      headers=auth_header(coach_token))
            rec.check('Invalid trend dates return a client error', r.status_code == 400)

            # Coach updates and deletes a session
            r = c.put(f'/api/workload/sessions/{session_ids[0]}', json={'duration_minutes': 55},
                      headers=auth_header(coach_token))
            rec.check('Coach updates workload session', r.status_code == 200)

            r = c.delete(f'/api/workload/sessions/{session_ids[0]}', headers=auth_header(coach_token))
            rec.check('Coach deletes workload session', r.status_code == 200)
    finally:
        teardown_app(app)

    return rec.report()


if __name__ == '__main__':
    sys.exit(main())
