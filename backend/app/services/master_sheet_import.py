"""Preview and import performance results from the H-SS master workbook."""
import hashlib
import io
import math
import re
import unicodedata
from datetime import date, datetime

from openpyxl import load_workbook
from openpyxl.utils.cell import column_index_from_string

from app import db
from app.models import Athlete, PerformanceTest


MAX_DATA_ROWS = 5000
MAX_HEADER_ROWS = 50
MASTER_SHEET_COLUMNS = {
    'T': ('height', 'Standing height', 'float'),
    'Y': ('smm_kg', 'SMM (kg)', 'float'),
    'AQ': ('stiff_arm_jump', 'Stiff-arm jump height', 'float'),
    'AR': ('stiff_arm_flight_time', 'Stiff-arm flight time', 'float'),
    'AS': ('cmj', 'CMJ height', 'float'),
    'AT': ('cmj_flight_time', 'CMJ flight time', 'float'),
    'AU': ('single_leg_jump_left', 'Single-leg CMJ left height', 'float'),
    'AV': ('single_leg_jump_left_flight_time', 'Single-leg CMJ left flight time', 'float'),
    'AW': ('single_leg_jump_right', 'Single-leg CMJ right height', 'float'),
    'AX': ('single_leg_jump_right_flight_time', 'Single-leg CMJ right flight time', 'float'),
    'AY': ('stiff_arm_peak_power_w_kg', 'Stiff-arm peak power (W/kg)', 'float'),
    'AZ': ('cmj_peak_power_w_kg', 'CMJ peak power (W/kg)', 'float'),
    'BA': ('cmj_left_peak_power_w_kg', 'CMJ left peak power (W/kg)', 'float'),
    'BB': ('cmj_right_peak_power_w_kg', 'CMJ right peak power (W/kg)', 'float'),
    'BE': ('sit_and_reach', 'Flexibility', 'float'),
    'BF': ('dorsiflexion_left', 'Knee-to-wall left', 'float'),
    'BG': ('dorsiflexion_right', 'Knee-to-wall right', 'float'),
    'BP': ('y_balance_composite_left', 'Y-Balance left (%)', 'float'),
    'BQ': ('y_balance_composite_right', 'Y-Balance right (%)', 'float'),
    'BR': ('sit_ups_1min', '1-minute sit-ups', 'integer'),
    'BT': ('push_ups_1min', '1-minute push-ups', 'integer'),
    'BU': ('illinois_agility_left', 'Illinois left (seconds)', 'float'),
    'BV': ('illinois_agility_right', 'Illinois right (seconds)', 'float'),
    'BW': ('sprint_10m', '10m sprint (seconds)', 'float'),
    'BY': ('sprint_40m', '40m sprint (seconds)', 'float'),
    'CA': ('beep_score', 'Beep score', 'float'),
    'CD': ('bleep_distance_run', 'Distance run (m)', 'float'),
    'CE': ('bleep_vo2max', 'VO2max', 'float'),
}
MASTER_SHEET_METRIC_KEYS = (
    'smm_kg',
    'stiff_arm_flight_time',
    'cmj_flight_time',
    'single_leg_jump_left_flight_time',
    'single_leg_jump_right_flight_time',
    'stiff_arm_peak_power_w_kg',
    'cmj_peak_power_w_kg',
    'cmj_left_peak_power_w_kg',
    'cmj_right_peak_power_w_kg',
    'beep_score',
)
MASTER_SHEET_IMPORT_PREFIX = 'H-SS master sheet import'

_ID_HEADERS = {
    'id', 'athleteid', 'studentid', 'studentnumber', 'learnerid',
    'learnernumber', 'studentno', 'learnerno', 'schoolid', 'schoolnumber',
    'schoolstudentid', 'admissionnumber', 'admissionno',
}
_NAME_HEADERS = {'name', 'firstname', 'givenname', 'athletename', 'studentname', 'learnername'}
_SURNAME_HEADERS = {'surname', 'lastname', 'familyname'}
_FULL_NAME_HEADERS = {'fullname', 'nameandsurname'}
_TERM_HEADERS = {'term', 'testterm'}
_DATE_HEADERS = {'testdate', 'assessmentdate', 'dateoftest'}
_YEAR_HEADERS = {'testdateyear', 'testyear', 'year'}
_MONTH_HEADERS = {'testdatemonth', 'testmonth', 'month'}
_EMPTY_VALUES = {'', '#ref!', '#value!', '#n/a', 'n/a', 'na', 'not completed', 'incomplete', '—', '-'}


def _header_key(value):
    if value is None:
        return ''
    return re.sub(r'[^a-z0-9]', '', str(value).strip().casefold())


def _identity_text(value):
    if value is None:
        return ''
    text = unicodedata.normalize('NFKC', str(value)).strip()
    if isinstance(value, float) and value.is_integer():
        text = str(int(value))
    return ' '.join(text.split()).casefold()


def _number(value, integer=False):
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        parsed = float(value)
    else:
        text = unicodedata.normalize('NFKC', str(value)).strip()
        if text.casefold() in _EMPTY_VALUES:
            return None
        text = re.sub(r"[\s\u00a0']", '', text)
        if ',' in text and '.' in text:
            if text.rfind(',') > text.rfind('.'):
                text = text.replace('.', '').replace(',', '.')
            else:
                text = text.replace(',', '')
        elif ',' in text:
            if re.fullmatch(r'-?\d{1,3}(,\d{3})+', text):
                text = text.replace(',', '')
            else:
                text = text.replace(',', '.')
        elif text.count('.') > 1 and re.fullmatch(r'-?\d{1,3}(\.\d{3})+', text):
            text = text.replace('.', '')
        try:
            parsed = float(text)
        except ValueError as error:
            raise ValueError(f'not a number: {value!r}') from error

    if not math.isfinite(parsed):
        raise ValueError(f'not a finite number: {value!r}')
    if integer:
        if not parsed.is_integer():
            raise ValueError(f'must be a whole number: {value!r}')
        return int(parsed)
    return parsed


def _cell_text(value):
    if value is None:
        return ''
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _name_key(name, surname=None):
    parts = _identity_text(f'{name or ""} {surname or ""}').split()
    parts = [part for part in parts if part]
    return tuple(sorted(parts))


def _build_athlete_indexes():
    id_index = {}
    name_index = {}
    for athlete in Athlete.query.all():
        user = athlete.user
        for value in (athlete.id, athlete.user_id, user.username if user else None,
                      user.email if user else None):
            key = _identity_text(value)
            if key:
                id_index.setdefault(key, []).append(athlete)
        if user:
            key = _name_key(user.name, user.surname)
            if key:
                name_index.setdefault(key, []).append(athlete)
    return id_index, name_index


def _find_header_row(worksheet):
    for row_number, row in enumerate(
        worksheet.iter_rows(min_row=1, max_row=min(MAX_HEADER_ROWS, worksheet.max_row or 1),
                            max_col=83, values_only=True),
        start=1,
    ):
        standing_height = _header_key(row[19] if len(row) > 19 else None)
        smm = _header_key(row[24] if len(row) > 24 else None)
        if 'standingheight' in standing_height and 'smm' in smm:
            return row_number, row
    raise ValueError('Could not find the master-sheet header row (expected Standing height in T and SMM in Y).')


def _column_for(headers, aliases):
    for index, value in enumerate(headers):
        if _header_key(value) in aliases:
            return index
    return None


def _parse_test_date(row, columns, warnings, row_number):
    date_column = columns['date']
    if date_column is not None:
        raw_date = row[date_column] if date_column < len(row) else None
        if isinstance(raw_date, datetime):
            return raw_date.date()
        if isinstance(raw_date, date):
            return raw_date
        if raw_date not in (None, ''):
            for format_string in ('%Y-%m-%d', '%d/%m/%Y', '%Y/%m/%d', '%d-%m-%Y'):
                try:
                    return datetime.strptime(str(raw_date).strip(), format_string).date()
                except ValueError:
                    continue
            raise ValueError(f'Row {row_number}: invalid test date {raw_date!r}.')

    year_column = columns['year']
    month_column = columns['month']
    raw_year = row[year_column] if year_column is not None and year_column < len(row) else None
    raw_month = row[month_column] if month_column is not None and month_column < len(row) else None
    if raw_year not in (None, ''):
        try:
            year = int(_number(raw_year, integer=True))
            if raw_month in (None, ''):
                month = 1
                warnings.append(f'Row {row_number}: test month is blank; January was used.')
            elif isinstance(raw_month, str) and not raw_month.strip().isdigit():
                month_name = raw_month.strip().casefold()
                month_names = (
                    'january', 'february', 'march', 'april', 'may', 'june',
                    'july', 'august', 'september', 'october', 'november', 'december',
                )
                month = next(
                    (index for index, name in enumerate(month_names, start=1)
                     if month_name in (name, name[:3])),
                    None,
                )
                if month is None:
                    raise ValueError(f'Row {row_number}: invalid test month {raw_month!r}.')
            else:
                month = int(_number(raw_month, integer=True))
            return date(year, month, 1)
        except (TypeError, ValueError, OverflowError) as error:
            raise ValueError(f'Row {row_number}: invalid test year or month.') from error

    warnings.append(f'Row {row_number}: no test date column was available; import date was used.')
    return date.today()


def _read_rows(worksheet, file_hash):
    header_row_number, header_row = _find_header_row(worksheet)
    if worksheet.max_row and worksheet.max_row - header_row_number > MAX_DATA_ROWS:
        raise ValueError(f'Workbook exceeds the maximum of {MAX_DATA_ROWS} data rows.')
    headers = list(header_row)
    id_column = _column_for(headers, _ID_HEADERS)
    name_column = _column_for(headers, _NAME_HEADERS)
    surname_column = _column_for(headers, _SURNAME_HEADERS)
    full_name_column = _column_for(headers, _FULL_NAME_HEADERS)
    if name_column is None and full_name_column is None:
        name_column = 0
    if name_column is not None and surname_column is None and full_name_column is None:
        surname_column = 1
    if id_column is None and name_column is None and full_name_column is None:
        raise ValueError('The header row must contain an athlete ID or name column.')

    date_columns = {
        'date': _column_for(headers, _DATE_HEADERS),
        'year': _column_for(headers, _YEAR_HEADERS),
        'month': _column_for(headers, _MONTH_HEADERS),
        'term': _column_for(headers, _TERM_HEADERS),
    }
    id_index, name_index = _build_athlete_indexes()
    column_indexes = {
        column_index_from_string(letter) - 1: (field, label, value_type)
        for letter, (field, label, value_type) in MASTER_SHEET_COLUMNS.items()
    }
    rows = []
    max_column = max(column_indexes) + 1

    for row_number, row in enumerate(
        worksheet.iter_rows(min_row=header_row_number + 1, max_row=worksheet.max_row,
                            max_col=max_column, values_only=True),
        start=header_row_number + 1,
    ):
        if not any(value not in (None, '') for value in row):
            continue
        errors = []
        warnings = []
        measurements = {}
        master_sheet_metrics = {}
        has_values = False
        for column_index, (field, label, value_type) in column_indexes.items():
            raw_value = row[column_index] if column_index < len(row) else None
            try:
                value = _number(raw_value, integer=value_type == 'integer')
            except ValueError as error:
                errors.append(f'{label}: {error}')
                continue
            if value is not None:
                has_values = True
                if field in {
                    'height', 'stiff_arm_jump', 'cmj', 'single_leg_jump_left',
                    'single_leg_jump_right', 'sit_and_reach', 'dorsiflexion_left',
                    'dorsiflexion_right', 'y_balance_composite_left',
                    'y_balance_composite_right', 'sit_ups_1min', 'push_ups_1min',
                    'illinois_agility_left', 'illinois_agility_right', 'sprint_10m',
                    'sprint_40m', 'bleep_distance_run', 'bleep_vo2max',
                }:
                    measurements[field] = value
                else:
                    master_sheet_metrics[field] = value

        if not has_values and not errors:
            continue

        athlete_id_value = (
            _cell_text(row[id_column]) if id_column is not None and id_column < len(row) else ''
        )
        athlete_name = (
            _cell_text(row[full_name_column]) if full_name_column is not None and full_name_column < len(row)
            else ' '.join(filter(None, [
                _cell_text(row[name_column]) if name_column is not None and name_column < len(row) else '',
                _cell_text(row[surname_column]) if surname_column is not None and surname_column < len(row) else '',
            ]))
        )
        athlete = None
        if athlete_id_value:
            matches = id_index.get(_identity_text(athlete_id_value), [])
            unique_matches = {candidate.id: candidate for candidate in matches}
            if len(unique_matches) == 1:
                athlete = next(iter(unique_matches.values()))
            elif len(unique_matches) > 1:
                errors.append(f'Athlete ID {athlete_id_value!r} matches more than one athlete.')
        if athlete is None and athlete_name:
            matches = name_index.get(_name_key(athlete_name), [])
            unique_matches = {candidate.id: candidate for candidate in matches}
            if len(unique_matches) == 1:
                athlete = next(iter(unique_matches.values()))
                if athlete_id_value:
                    warnings.append(f'Athlete ID {athlete_id_value!r} did not match; the row matched by name.')
            elif len(unique_matches) > 1:
                errors.append(f'Athlete name {athlete_name!r} matches more than one athlete.')
        if athlete is None and not any('matches more than one' in error for error in errors):
            errors.append(f'No existing athlete matched ID {athlete_id_value!r} or name {athlete_name!r}.')
        if not has_values and not errors:
            errors.append('No importable performance measurements were found.')

        test_date = None
        try:
            test_date = _parse_test_date(row, date_columns, warnings, row_number)
        except ValueError as error:
            errors.append(str(error))

        term = None
        term_column = date_columns['term']
        if term_column is not None and term_column < len(row) and row[term_column] not in (None, ''):
            try:
                term = int(_number(row[term_column], integer=True))
                if term not in (1, 2, 3, 4):
                    raise ValueError
            except (TypeError, ValueError):
                errors.append(f'Row {row_number}: term must be a whole number from 1 to 4.')

        rows.append({
            'row_number': row_number,
            'athlete_id': athlete.id if athlete else None,
            'athlete_name': athlete_name or (f'{athlete.user.name} {athlete.user.surname}' if athlete else ''),
            'status': 'valid' if athlete and not errors else 'error',
            'errors': errors,
            'warnings': warnings,
            'test_date': test_date.isoformat() if test_date else None,
            'term': term,
            'measurements': measurements,
            'master_sheet_metrics': master_sheet_metrics,
            'import_marker': f'{MASTER_SHEET_IMPORT_PREFIX}:{file_hash}:{row_number}',
        })
        if len(rows) > MAX_DATA_ROWS:
            raise ValueError(f'Workbook exceeds the maximum of {MAX_DATA_ROWS} non-empty data rows.')
    return rows


def preview_master_sheet(file_bytes):
    if not file_bytes:
        raise ValueError('The uploaded workbook is empty.')
    file_hash = hashlib.sha256(file_bytes).hexdigest()
    try:
        workbook = load_workbook(io.BytesIO(file_bytes), read_only=True, data_only=True)
    except Exception as error:
        raise ValueError('Could not read the file as a valid .xlsx workbook.') from error
    try:
        worksheet = workbook.active
        rows = _read_rows(worksheet, file_hash)
    finally:
        workbook.close()

    existing_markers = {
        marker
        for (marker,) in PerformanceTest.query.with_entities(PerformanceTest.notes).filter(
            PerformanceTest.notes.like(f'{MASTER_SHEET_IMPORT_PREFIX}:%')
        ).all()
        if marker
    }
    for row in rows:
        if row['status'] == 'valid' and row['import_marker'] in existing_markers:
            row['status'] = 'already_imported'
            row['warnings'].append('This exact workbook row has already been imported.')

    return {
        'file_hash': file_hash,
        'rows': rows,
        'valid_count': sum(row['status'] == 'valid' for row in rows),
        'error_count': sum(row['status'] == 'error' for row in rows),
        'already_imported_count': sum(row['status'] == 'already_imported' for row in rows),
    }


def commit_master_sheet(file_bytes):
    preview = preview_master_sheet(file_bytes)
    new_tests = []
    for row in preview['rows']:
        if row['status'] != 'valid':
            continue
        new_tests.append(PerformanceTest(
            athlete_id=row['athlete_id'],
            test_date=date.fromisoformat(row['test_date']),
            term=row['term'],
            test_type='master_sheet',
            notes=row['import_marker'],
            master_sheet_metrics=row['master_sheet_metrics'] or None,
            **row['measurements'],
        ))
    if new_tests:
        db.session.add_all(new_tests)
        db.session.commit()
    return {
        'imported': len(new_tests),
        'error_count': preview['error_count'],
        'already_imported_count': preview['already_imported_count'],
        'rows': preview['rows'],
    }
