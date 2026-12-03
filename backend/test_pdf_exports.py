"""Privacy and authorization checks for PDF exports — run: python test_pdf_exports.py"""
import sys
from datetime import date
import uuid
from app import db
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
    rec = Recorder('PDF EXPORT TEST RESULTS')
    app = new_app()
    try:
        with app.app_context():
            from app.models import User
            admin = User(
                id=str(uuid.uuid4()),
                username='pdf_admin',
                name='PDF',
                surname='Admin',
                role='admin',
            )
            admin.set_password('AdminPass1!')
            db.session.add(admin)
            db.session.commit()

        coach_token, _, team_id = register_and_login_coach(
            app.test_client(), 'pdf_coach', 'CoachPass1!'
        )
        other_coach_token, _, other_team_id = register_and_login_coach(
            app.test_client(), 'pdf_other_coach', 'CoachPass2!'
        )
        with app.test_client() as client:
            admin_login = client.post('/api/auth/login', json={
                'username': 'pdf_admin',
                'password': 'AdminPass1!',
            })
            admin_token = admin_login.get_json()['access_token']
            athlete, username, password = create_athlete(
                client, coach_token, team_id, 'Ivy', 'Injured'
            )
            _, other_username, other_password = create_athlete(
                client, other_coach_token, other_team_id, 'Milo', 'Private'
            )
            athlete_token, _ = login_athlete(client, username, password)
            other_athlete_token, _ = login_athlete(client, other_username, other_password)

            with app.app_context():
                from app.models import Athlete, PerformanceTest
                profile = db.session.get(Athlete, athlete['id'])
                profile.medical_notes = 'PRIVATE MEDICAL NOTE'
                profile.injury_history = 'PRIVATE INJURY HISTORY'
                db.session.add(PerformanceTest(
                    athlete_id=athlete['id'],
                    test_date=date.today(),
                    test_type='master_sheet',
                    height=170.5,
                    master_sheet_metrics={'smm_kg': 42.3, 'beep_score': 8.5},
                ))
                db.session.commit()

            r = client.get(
                f"/api/athletes/{athlete['id']}/export/pdf",
                headers=auth_header(athlete_token),
            )
            profile_pdf = r.get_data()
            rec.check(
                'Athlete can download own PDF without clinical data',
                r.status_code == 200
                and r.mimetype == 'application/pdf'
                and profile_pdf.startswith(b'%PDF')
                and b'Ivy Injured' in profile_pdf
                and b'Standing height' in profile_pdf
                and b'SMM' in profile_pdf
                and b'PRIVATE MEDICAL NOTE' not in profile_pdf
                and b'PRIVATE INJURY HISTORY' not in profile_pdf,
            )

            r = client.get(
                f"/api/athletes/{athlete['id']}/export/pdf",
                headers=auth_header(other_athlete_token),
            )
            rec.check('Athlete cannot export another athlete profile', r.status_code == 403)

            r = client.get(
                f"/api/athletes/{athlete['id']}/export/pdf",
                headers=auth_header(admin_token),
            )
            rec.check('Admin can export any athlete profile',
                      r.status_code == 200 and r.mimetype == 'application/pdf')

            r = client.get(
                f"/api/athletes/{athlete['id']}/export/pdf",
                headers=auth_header(coach_token),
            )
            rec.check(
                'Coach can export a roster athlete profile',
                r.status_code == 200 and r.mimetype == 'application/pdf',
            )
            r = client.get(
                f"/api/athletes/{athlete['id']}/export/pdf",
                headers=auth_header(other_coach_token),
            )
            rec.check('Coach cannot export an athlete outside their team', r.status_code == 403)

            r = client.get(
                f'/api/teams/{team_id}/export/pdf',
                headers=auth_header(coach_token),
            )
            team_pdf = r.get_data()
            rec.check(
                'Coach can download an anonymized team PDF',
                r.status_code == 200
                and r.mimetype == 'application/pdf'
                and team_pdf.startswith(b'%PDF')
                and b'Ivy Injured' not in team_pdf
                and b'PRIVATE MEDICAL NOTE' not in team_pdf,
            )
            r = client.get(
                f'/api/teams/{team_id}/export/pdf',
                headers=auth_header(other_coach_token),
            )
            rec.check('Coach cannot export another team report', r.status_code == 403)
            r = client.get(
                f'/api/teams/{other_team_id}/export/pdf',
                headers=auth_header(admin_token),
            )
            rec.check('Admin can export any team report',
                      r.status_code == 200 and r.mimetype == 'application/pdf')
            r = client.get(
                f'/api/teams/{team_id}/export/pdf',
                headers=auth_header(athlete_token),
            )
            rec.check('Athlete cannot export team reports', r.status_code == 403)
    finally:
        teardown_app(app)

    return rec.report()


if __name__ == '__main__':
    sys.exit(main())
