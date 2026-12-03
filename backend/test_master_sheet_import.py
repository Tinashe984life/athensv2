"""Admin H-SS master-sheet workbook preview and import tests."""
import io
import sys
import uuid

from openpyxl import Workbook
from openpyxl.utils.cell import column_index_from_string

from app import db
from app.models import PerformanceTest, User
from test_helpers import (
    Recorder,
    auth_header,
    create_athlete,
    login_athlete,
    new_app,
    register_and_login_coach,
    teardown_app,
)


def workbook_bytes(athlete_id, athlete_name, athlete_surname):
    workbook = Workbook()
    sheet = workbook.active
    sheet['A1'] = 'Athlete ID'
    sheet['B1'] = 'Name'
    sheet['C1'] = 'Surname'
    sheet['G1'] = 'TEST DATE YEAR'
    sheet['H1'] = 'TEST DATE MONTH'
    sheet['I1'] = 'TEST TERM'
    sheet['T1'] = 'Standing height (cm)'
    sheet['Y1'] = 'SMM (kg)'
    values = {
        'AQ': '32,5',
        'AR': '0,51',
        'AS': '41.25',
        'AT': '0,62',
        'AU': '20,4',
        'AV': '0,39',
        'AW': '21,2',
        'AX': '0,4',
        'AY': '45,6',
        'AZ': '48,7',
        'BA': '23,4',
        'BB': '24,1',
        'BE': '18,5',
        'BF': '11,2',
        'BG': '12,1',
        'BP': '95,5',
        'BQ': '96,25',
        'BR': '37',
        'BT': '26',
        'BU': '17,2',
        'BV': '16,9',
        'BW': '2,1',
        'BY': '6,8',
        'CA': '10,5',
        'CD': '1240,5',
        'CE': '48,2',
    }

    def add_row(row_number, row_id, name, surname, month):
        sheet.cell(row_number, 1, row_id)
        sheet.cell(row_number, 2, name)
        sheet.cell(row_number, 3, surname)
        sheet.cell(row_number, 7, 2026)
        sheet.cell(row_number, 8, month)
        sheet.cell(row_number, 9, 2)
        for letter, value in values.items():
            sheet.cell(row_number, column_index_from_string(letter), value)
        sheet.cell(row_number, column_index_from_string('T'), '165,5')
        sheet.cell(row_number, column_index_from_string('Y'), '43,25')

    add_row(2, athlete_id, athlete_name, athlete_surname, 'March')
    add_row(3, None, athlete_name, athlete_surname, 'April')
    add_row(4, 'unknown-school-id', 'Unknown', 'Athlete', 'April')
    sheet['BR4'] = '3,5'
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def upload(client, route, token, contents):
    return client.post(
        route,
        data={'file': (io.BytesIO(contents), 'H-SS-MASTER-SHEET.xlsx')},
        headers=auth_header(token),
        content_type='multipart/form-data',
    )


def main():
    rec = Recorder('H-SS MASTER-SHEET IMPORT TEST RESULTS')
    app = new_app()
    try:
        with app.test_client() as client:
            coach_token, _, team_id = register_and_login_coach(
                client, 'coach_master_sheet', 'CoachPass1!'
            )
            athlete, athlete_username, athlete_password = create_athlete(
                client, coach_token, team_id, 'Mina', 'Master'
            )
            athlete_token, _ = login_athlete(client, athlete_username, athlete_password)
            with app.app_context():
                admin = User(
                    id=str(uuid.uuid4()),
                    username='admin_master_sheet',
                    name='Admin',
                    surname='Master Sheet',
                    role='admin',
                )
                admin.set_password('AdminPass1!')
                db.session.add(admin)
                db.session.commit()
            admin_login = client.post('/api/auth/login', json={
                'username': 'admin_master_sheet',
                'password': 'AdminPass1!',
            })
            admin_token = admin_login.get_json()['access_token']
            contents = workbook_bytes(athlete['id'], 'Mina', 'Master')

            response = upload(
                client, '/api/performance/master-sheet/preview', coach_token, contents
            )
            rec.check('Coach is blocked from previewing master-sheet imports',
                      response.status_code == 403)

            response = upload(
                client, '/api/performance/master-sheet/preview', admin_token, contents
            )
            preview = response.get_json()
            rows = preview.get('rows', [])
            rec.check('Preview matches athlete by ID and exact name',
                      response.status_code == 200
                      and preview['valid_count'] == 2
                      and rows[0]['athlete_id'] == athlete['id']
                      and rows[1]['athlete_id'] == athlete['id'])
            rec.check('Preview maps requested Excel columns and comma decimals',
                      rows[0]['measurements']['height'] == 165.5
                      and rows[0]['measurements']['stiff_arm_jump'] == 32.5
                      and rows[0]['measurements']['push_ups_1min'] == 26
                      and rows[0]['master_sheet_metrics']['smm_kg'] == 43.25
                      and rows[0]['master_sheet_metrics']['beep_score'] == 10.5
                      and rows[0]['measurements']['bleep_vo2max'] == 48.2)
            expected_measurements = {
                'height', 'stiff_arm_jump', 'cmj', 'single_leg_jump_left',
                'single_leg_jump_right', 'sit_and_reach', 'dorsiflexion_left',
                'dorsiflexion_right', 'y_balance_composite_left',
                'y_balance_composite_right', 'sit_ups_1min', 'push_ups_1min',
                'illinois_agility_left', 'illinois_agility_right', 'sprint_10m',
                'sprint_40m', 'bleep_distance_run', 'bleep_vo2max',
            }
            expected_master_metrics = {
                'smm_kg', 'stiff_arm_flight_time', 'cmj_flight_time',
                'single_leg_jump_left_flight_time', 'single_leg_jump_right_flight_time',
                'stiff_arm_peak_power_w_kg', 'cmj_peak_power_w_kg',
                'cmj_left_peak_power_w_kg', 'cmj_right_peak_power_w_kg', 'beep_score',
            }
            rec.check('Preview includes all 28 requested measurement columns',
                      set(rows[0]['measurements']) == expected_measurements
                      and set(rows[0]['master_sheet_metrics']) == expected_master_metrics)
            rec.check('Unmatched athlete and fractional repetition receive row errors',
                      preview['error_count'] == 1
                      and rows[2]['status'] == 'error'
                      and any('whole number' in error for error in rows[2]['errors']))

            response = upload(
                client, '/api/performance/master-sheet/commit', admin_token, contents
            )
            result = response.get_json()
            rec.check('Commit imports only valid rows and reports skipped errors',
                      response.status_code == 200
                      and result['imported'] == 2
                      and result['error_count'] == 1)

            with app.app_context():
                imported = PerformanceTest.query.filter_by(
                    athlete_id=athlete['id'], test_type='master_sheet'
                ).order_by(PerformanceTest.test_date.asc()).all()
                rec.check('Imported records preserve mapped values, test term and date',
                          len(imported) == 2
                          and imported[0].test_date.isoformat() == '2026-03-01'
                          and imported[0].term == 2
                          and imported[0].master_sheet_metrics['cmj_left_peak_power_w_kg'] == 23.4)

            response = client.get(
                '/api/performance/', headers=auth_header(athlete_token)
            )
            athlete_results = response.get_json()['tests']
            rec.check('Athlete performance API exposes every imported measurement',
                      response.status_code == 200
                      and athlete_results[0]['master_sheet_metrics']['smm_kg'] == 43.25
                      and athlete_results[0]['master_sheet_metrics']['stiff_arm_flight_time'] == 0.51
                      and athlete_results[0]['master_sheet_metrics']['cmj_right_peak_power_w_kg'] == 24.1
                      and athlete_results[0]['bleep_distance_run'] == 1240.5
                      and athlete_results[0]['bleep_vo2max'] == 48.2)

            response = client.get(
                f'/api/performance/team-summary?team_id={team_id}&term=2',
                headers=auth_header(coach_token),
            )
            rec.check('Team performance summary includes mapped JSON measurements',
                      response.status_code == 200
                      and response.get_json()['averages']['master_sheet_metrics.smm_kg']['value'] == 43.25)
            response = client.get(
                f'/api/teams/{team_id}/stats', headers=auth_header(coach_token)
            )
            rec.check('Team beep average includes imported master-sheet scores',
                      response.status_code == 200
                      and response.get_json()['stats']['average_beep_score'] == 10.5)

            response = upload(
                client, '/api/performance/master-sheet/preview', admin_token, contents
            )
            repeated_preview = response.get_json()
            rec.check('Repeated workbook preview identifies rows already imported',
                      response.status_code == 200
                      and repeated_preview['already_imported_count'] == 2)

            response = upload(
                client, '/api/performance/master-sheet/commit', admin_token, contents
            )
            rec.check('Repeated workbook cannot create duplicate performance records',
                      response.status_code == 400
                      and response.get_json()['imported'] == 0)
    finally:
        teardown_app(app)

    return rec.report()


if __name__ == '__main__':
    sys.exit(main())
