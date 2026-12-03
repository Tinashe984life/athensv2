"""Canonical acute:chronic workload ratio calculations."""
from collections import defaultdict
from datetime import date, datetime, timedelta

from flask import current_app
from app.models import Athlete, WellnessEntry, WorkloadSession


# Change these bounds together with the configured zone labels.
ACWR_BANDS = {
    'undertraining_upper_bound': 0.8,
    'sweet_spot_upper_bound': 1.3,
    'overtraining_lower_bound': 1.5,
}


def _configured_bands():
    try:
        return current_app.config.get('ACWR_THRESHOLDS', ACWR_BANDS)
    except RuntimeError:
        return ACWR_BANDS


def get_acwr_thresholds():
    return dict(_configured_bands())


def classify_acwr(acwr):
    """Return the client-approved interpretation for an ACWR value."""
    bands = _configured_bands()
    if acwr > bands['overtraining_lower_bound']:
        return 'high'
    if acwr > bands['sweet_spot_upper_bound']:
        return 'moderate'
    if acwr < bands['undertraining_upper_bound']:
        return 'detraining'
    return 'optimal'


def zone_for_acwr(acwr):
    """Return the requested plain-language zone for a numeric ratio."""
    bands = _configured_bands()
    if acwr > bands['overtraining_lower_bound']:
        return 'overtraining'
    if acwr > bands['sweet_spot_upper_bound']:
        return 'moderate_risk'
    if acwr < bands['undertraining_upper_bound']:
        return 'undertraining'
    return 'sweet_spot'


def _target_date(value=None):
    if value is None:
        return date.today()
    if isinstance(value, date):
        return value
    return datetime.strptime(value, '%Y-%m-%d').date()


def _daily_loads(athlete_id, start_date, end_date):
    sessions = WorkloadSession.query.filter(
        WorkloadSession.athlete_id == athlete_id,
        WorkloadSession.date >= start_date,
        WorkloadSession.date <= end_date,
    ).all()
    daily = defaultdict(float)
    for session in sessions:
        workload_score = (
            session.workload_score
            if session.workload_score is not None
            else session.calculate_workload_score()
        )
        daily[session.date] += workload_score or 0
    explicit_dates = {session.date for session in sessions}
    wellness_entries = WellnessEntry.query.filter(
        WellnessEntry.athlete_id == athlete_id,
        WellnessEntry.date >= start_date,
        WellnessEntry.date <= end_date,
    ).all()
    tracked_dates = explicit_dates | {entry.date for entry in wellness_entries}
    for entry in wellness_entries:
        if (
            entry.date not in explicit_dates
            and entry.previous_session_rpe is not None
            and entry.previous_session_duration is not None
        ):
            daily[entry.date] += entry.previous_session_rpe * entry.previous_session_duration
    return daily, sessions, tracked_dates


def _calculate_acwr_from_data(athlete_id, target, daily, sessions, tracked_dates):
    acute_start = target - timedelta(days=6)
    chronic_start = target - timedelta(days=34)

    acute_load = sum(daily[acute_start + timedelta(days=offset)] for offset in range(7))
    weekly_loads = []
    for week in range(4):
        week_start = chronic_start + timedelta(days=week * 7)
        weekly_loads.append(sum(daily[week_start + timedelta(days=offset)] for offset in range(7)))

    chronic_load = sum(weekly_loads) / 4
    available_history_days = sum(
        1 for tracked_date in tracked_dates if chronic_start <= tracked_date <= target
    )
    sufficient_history = available_history_days >= 35
    sufficient_data = sufficient_history and chronic_load > 0
    acwr = acute_load / chronic_load if sufficient_data else None
    risk_level = classify_acwr(acwr) if acwr is not None else 'insufficient_data'

    return {
        'acwr': round(acwr, 2) if acwr is not None else None,
        'risk_level': risk_level,
        'zone': zone_for_acwr(acwr) if acwr is not None else 'insufficient_data',
        'data_status': 'sufficient' if sufficient_data else 'insufficient_data',
        'insufficient_reason': (
            None if sufficient_data
            else 'insufficient_history' if not sufficient_history
            else 'zero_chronic_load'
        ),
        'available_history_days': available_history_days,
        'required_history_days': 35,
        'thresholds': get_acwr_thresholds(),
        'acute_workload': round(acute_load, 1),
        'chronic_workload': round(chronic_load, 1),
        'acute_average': round(acute_load / 7, 1),
        'chronic_average': round(chronic_load / 7, 1),
        'acute_days': 7,
        'chronic_days': 28,
        'acute_sessions_count': sum(
            1 for session in sessions if acute_start <= session.date <= target
        ),
        'chronic_sessions_count': sum(1 for session in sessions if chronic_start <= session.date < acute_start),
        'weekly_chronic_loads': [round(load, 1) for load in weekly_loads],
        'date': target.isoformat(),
    }


def calculate_acwr(athlete_id, target_date=None):
    """Calculate last-7-day load divided by the mean of the prior four weeks.

    All 35 calendar days must be represented by at least one check-in or
    workload session. Missing load days within a represented history count as
    zero; a zero chronic load is reported as insufficient data.
    """
    target = _target_date(target_date)
    history_start = target - timedelta(days=34)
    daily, sessions, tracked_dates = _daily_loads(athlete_id, history_start, target)
    return _calculate_acwr_from_data(athlete_id, target, daily, sessions, tracked_dates)


def calculate_acwr_series(athlete_id, start_date, end_date):
    """Calculate daily ACWR results without issuing one query per chart point."""
    first_date = _target_date(start_date)
    last_date = _target_date(end_date)
    history_start = first_date - timedelta(days=34)
    daily, sessions, tracked_dates = _daily_loads(athlete_id, history_start, last_date)
    results = {}
    target = first_date
    while target <= last_date:
        results[target.isoformat()] = _calculate_acwr_from_data(
            athlete_id, target, daily, sessions, tracked_dates
        )
        target += timedelta(days=1)
    return results


def calculate_team_acwr(team_id, target_date=None):
    """Average ACWR across athletes with sufficient history and non-zero chronic load."""
    athletes = Athlete.query.filter_by(team_id=team_id).all()
    athlete_results = [calculate_acwr(athlete.id, target_date) for athlete in athletes]
    included = [result for result in athlete_results if result['acwr'] is not None]

    if not included:
        return {
            'acwr': None,
            'risk_level': 'insufficient_data',
            'zone': 'insufficient_data',
            'data_status': 'insufficient_data',
            'athlete_count': len(athlete_results),
            'included_athlete_count': 0,
            'thresholds': get_acwr_thresholds(),
            'date': _target_date(target_date).isoformat(),
        }

    team_acwr = sum(result['acwr'] for result in included) / len(included)
    risk_level = classify_acwr(team_acwr)
    return {
        'acwr': round(team_acwr, 2),
        'risk_level': risk_level,
        'zone': zone_for_acwr(team_acwr),
        'data_status': 'sufficient',
        'athlete_count': len(athlete_results),
        'included_athlete_count': len(included),
        'thresholds': get_acwr_thresholds(),
        'acute_workload': round(sum(result['acute_workload'] for result in included) / len(included), 1),
        'chronic_workload': round(sum(result['chronic_workload'] for result in included) / len(included), 1),
        'date': _target_date(target_date).isoformat(),
    }


def calculate_team_acwr_series(team_id, start_date, end_date):
    """Return daily team averages using each athlete with sufficient history."""
    athletes = Athlete.query.filter_by(team_id=team_id).all()
    first_date = _target_date(start_date)
    last_date = _target_date(end_date)
    athlete_series = [
        calculate_acwr_series(athlete.id, first_date, last_date)
        for athlete in athletes
    ]

    result = {}
    target = first_date
    while target <= last_date:
        date_key = target.isoformat()
        ratios = [
            series[date_key]['acwr']
            for series in athlete_series
            if series[date_key]['acwr'] is not None
        ]
        result[date_key] = {
            'date': date_key,
            'acwr': round(sum(ratios) / len(ratios), 2) if ratios else None,
            'zone': zone_for_acwr(sum(ratios) / len(ratios)) if ratios else 'insufficient_data',
            'athlete_count': len(ratios),
            'data_status': 'sufficient' if ratios else 'insufficient_data',
        }
        target += timedelta(days=1)
    return list(result.values())


def calculate_monotony(athlete_id, target_date=None, days=7):
    """Calculate daily-load monotony for a tracked calendar window."""
    target = _target_date(target_date)
    start_date = target - timedelta(days=days - 1)
    daily, _, tracked_dates = _daily_loads(athlete_id, start_date, target)
    loads = [daily[start_date + timedelta(days=offset)] for offset in range(days)]
    available_days = sum(
        1 for tracked_date in tracked_dates if start_date <= tracked_date <= target
    )
    if available_days < days:
        return {
            'monotony': None,
            'data_status': 'insufficient_data',
            'available_history_days': available_days,
            'required_history_days': days,
            'daily_loads': loads,
            'date': target.isoformat(),
        }

    average_load = sum(loads) / days
    variance = sum((load - average_load) ** 2 for load in loads) / days
    standard_deviation = variance ** 0.5
    return {
        'monotony': round(average_load / standard_deviation, 2) if standard_deviation else None,
        'data_status': 'sufficient' if standard_deviation else 'zero_variability',
        'available_history_days': available_days,
        'required_history_days': days,
        'daily_loads': loads,
        'average_daily_load': round(average_load, 1),
        'date': target.isoformat(),
    }
