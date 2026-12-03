"""Wellness reminder and notification behavior — run: python test_wellness_reminders.py"""
import sys
from datetime import date, datetime
from zoneinfo import ZoneInfo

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
    rec = Recorder('WELLNESS REMINDER TEST RESULTS')
    app = new_app()
    app.config['WELLNESS_REMINDER_TIME'] = '07:45'
    try:
        with app.test_client() as client:
            coach_token, _, team_id = register_and_login_coach(client, 'coach_reminder')
            submitted_athlete, submitted_username, submitted_password = create_athlete(
                client, coach_token, team_id, 'Ada', 'Submitted'
            )
            missing_athlete, missing_username, missing_password = create_athlete(
                client, coach_token, team_id, 'Mia', 'Missing'
            )
            submitted_token, _ = login_athlete(client, submitted_username, submitted_password)
            missing_token, _ = login_athlete(client, missing_username, missing_password)

            target_date = date(2026, 6, 6)
            checkin = {
                'date': target_date.isoformat(),
                'menstrual_cycle': False,
                'sleep_hours': 8,
                'sleep_quality': 8,
                'upper_body_soreness': 2,
                'lower_body_soreness': 2,
                'motivation_level': 8,
                'non_training_stress': 2,
                'fatigue': 2,
                'mood': 8,
                'nutrition_quality': 8,
            }
            response = client.post(
                '/api/wellness/',
                json=checkin,
                headers=auth_header(submitted_token),
            )
            rec.check('Submitted athlete records weekend check-in', response.status_code == 201)

            from app.services.scheduler import run_wellness_reminder_job

            timezone = ZoneInfo('Africa/Johannesburg')
            before_reminder = datetime(2026, 6, 6, 7, 44, tzinfo=timezone)
            at_reminder = datetime(2026, 6, 6, 7, 45, tzinfo=timezone)
            at_cutoff = datetime(2026, 6, 6, 8, 0, tzinfo=timezone)
            with app.app_context():
                rec.check(
                    'Reminder waits until configured time',
                    run_wellness_reminder_job(app, before_reminder) == [],
                )
                reminders = run_wellness_reminder_job(app, at_reminder)
                rec.check('Reminder runs on a weekend before 08:00', len(reminders) == 1)
                rec.check(
                    'Reminder targets only athlete missing check-in',
                    reminders[0].user_id == missing_athlete['user_id'] if reminders else False,
                )
                rec.check(
                    'Reminder does not duplicate during its scheduled window',
                    run_wellness_reminder_job(app, datetime(2026, 6, 6, 7, 59, tzinfo=timezone)) == [],
                )
                rec.check('Reminder does not run at or after 08:00', run_wellness_reminder_job(app, at_cutoff) == [])

            response = client.get('/api/dashboard/notifications', headers=auth_header(missing_token))
            stored = [
                item for item in response.get_json()['notifications']
                if item.get('type') == 'wellness_reminder' and item.get('id')
            ]
            rec.check('Athlete sees stored reminder notification', len(stored) == 1 and not stored[0]['is_read'])

            notification_id = stored[0]['id'] if stored else ''
            response = client.post(
                f'/api/dashboard/notifications/{notification_id}/read',
                headers=auth_header(missing_token),
            )
            rec.check('Athlete can mark own notification read', response.status_code == 200)

            response = client.post(
                f'/api/dashboard/notifications/{notification_id}/read',
                headers=auth_header(submitted_token),
            )
            rec.check('Athlete cannot mark another user notification read', response.status_code == 403)

            response = client.get('/api/dashboard/notifications', headers=auth_header(missing_token))
            read_notification = next(
                (item for item in response.get_json()['notifications'] if item.get('id') == notification_id),
                None,
            )
            rec.check('Read state is persisted', read_notification is not None and read_notification['is_read'])
    finally:
        teardown_app(app)

    return rec.report()


if __name__ == '__main__':
    sys.exit(main())
