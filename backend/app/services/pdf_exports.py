"""Privacy-aware PDF exports for athlete profiles and team summaries."""
from datetime import date
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models import PerformanceTest


_METRIC_GROUPS = (
    ('Body Composition', (
        ('Standing height', 'height', 'cm'),
        ('SMM', 'master_sheet_metrics.smm_kg', 'kg'),
    )),
    ('Lower Body Power', (
        ('Stiff-arm jump height', 'stiff_arm_jump', 'cm'),
        ('Stiff-arm flight time', 'master_sheet_metrics.stiff_arm_flight_time', 's'),
        ('Stiff-arm peak power', 'master_sheet_metrics.stiff_arm_peak_power_w_kg', 'W/kg'),
        ('CMJ height', 'cmj', 'cm'),
        ('CMJ flight time', 'master_sheet_metrics.cmj_flight_time', 's'),
        ('CMJ peak power', 'master_sheet_metrics.cmj_peak_power_w_kg', 'W/kg'),
        ('Single-leg CMJ left height', 'single_leg_jump_left', 'cm'),
        ('Single-leg CMJ left flight time', 'master_sheet_metrics.single_leg_jump_left_flight_time', 's'),
        ('Single-leg CMJ left peak power', 'master_sheet_metrics.cmj_left_peak_power_w_kg', 'W/kg'),
        ('Single-leg CMJ right height', 'single_leg_jump_right', 'cm'),
        ('Single-leg CMJ right flight time', 'master_sheet_metrics.single_leg_jump_right_flight_time', 's'),
        ('Single-leg CMJ right peak power', 'master_sheet_metrics.cmj_right_peak_power_w_kg', 'W/kg'),
    )),
    ('Flexibility', (
        ('Flexibility', 'sit_and_reach', 'cm'),
        ('Knee-to-wall left', 'dorsiflexion_left', 'cm'),
        ('Knee-to-wall right', 'dorsiflexion_right', 'cm'),
    )),
    ('Muscle Endurance', (
        ('1-minute sit-ups', 'sit_ups_1min', 'reps'),
        ('1-minute push-ups', 'push_ups_1min', 'reps'),
    )),
    ('Agility', (
        ('Illinois left', 'illinois_agility_left', 's'),
        ('Illinois right', 'illinois_agility_right', 's'),
    )),
    ('Speed/Anaerobic', (
        ('10m sprint', 'sprint_10m', 's'),
        ('40m sprint', 'sprint_40m', 's'),
    )),
    ('Aerobic Fitness', (
        ('Beep score', 'master_sheet_metrics.beep_score', ''),
        ('Distance run', 'bleep_distance_run', 'm'),
        ('VO2max', 'bleep_vo2max', ''),
    )),
)


def _styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name='ExportTitle',
        parent=styles['Title'],
        alignment=TA_LEFT,
        textColor=colors.HexColor('#172554'),
        fontSize=20,
        leading=24,
        spaceAfter=5 * mm,
    ))
    styles.add(ParagraphStyle(
        name='ExportSection',
        parent=styles['Heading2'],
        textColor=colors.HexColor('#1e3a8a'),
        fontSize=12,
        leading=15,
        spaceBefore=4 * mm,
        spaceAfter=2 * mm,
    ))
    styles.add(ParagraphStyle(
        name='ExportBody',
        parent=styles['BodyText'],
        fontSize=9,
        leading=12,
    ))
    return styles


def _paragraph(value, style):
    return Paragraph(escape(str(value)), style)


def _table(rows, styles, widths=None):
    data = [
        [_paragraph(label, styles['ExportBody']), _paragraph(value, styles['ExportBody'])]
        for label, value in rows
    ]
    table = Table(data, colWidths=widths, hAlign='LEFT')
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f1f5f9')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#0f172a')),
        ('GRID', (0, 0), (-1, -1), 0.35, colors.HexColor('#cbd5e1')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 7),
        ('RIGHTPADDING', (0, 0), (-1, -1), 7),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    return table


def _build_pdf(title, story):
    output = BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=title,
        author='HER-PACE',
        pageCompression=0,
    )
    document.build(story)
    return output.getvalue()


def _metric_value(test, path):
    value = test
    for part in path.split('.'):
        if part == 'master_sheet_metrics':
            value = value.master_sheet_metrics or {}
        elif isinstance(value, dict):
            value = value.get(part)
        else:
            value = getattr(value, part, None)
        if value is None:
            return None
    return value


def _format_metric(value, unit):
    if isinstance(value, float):
        formatted = f'{value:.2f}'.rstrip('0').rstrip('.')
    else:
        formatted = str(value)
    return f'{formatted} {unit}'.strip()


def build_athlete_profile_pdf(athlete):
    styles = _styles()
    story = [
        _paragraph('HER-PACE Athlete Profile', styles['ExportTitle']),
        _paragraph(f'Generated {date.today().isoformat()}', styles['ExportBody']),
        Spacer(1, 4 * mm),
    ]
    user = athlete.user
    profile_rows = [
        ('Athlete', f'{user.name} {user.surname}' if user else '—'),
        ('Team', athlete.team.name if athlete.team else 'Unassigned'),
        ('Position', athlete.position or '—'),
        ('Summer sporting code', athlete.summer_sporting_code or '—'),
        ('Winter sporting code', athlete.winter_sporting_code or '—'),
        ('Jersey number', athlete.jersey_number if athlete.jersey_number is not None else '—'),
    ]
    story.extend([
        _paragraph('Profile', styles['ExportSection']),
        _table(profile_rows, styles, [55 * mm, 120 * mm]),
    ])

    latest_test = (
        PerformanceTest.query.filter_by(athlete_id=athlete.id)
        .order_by(PerformanceTest.test_date.desc(), PerformanceTest.created_at.desc())
        .first()
    )
    story.append(_paragraph('Performance results', styles['ExportSection']))
    if not latest_test:
        story.append(_paragraph('No imported performance results are available.', styles['ExportBody']))
    else:
        story.append(_paragraph(f'Latest test: {latest_test.test_date.isoformat()}', styles['ExportBody']))
        for section_name, metrics in _METRIC_GROUPS:
            rows = [
                (label, _format_metric(value, unit))
                for label, path, unit in metrics
                if (value := _metric_value(latest_test, path)) is not None
            ]
            if rows:
                story.append(_paragraph(section_name, styles['ExportSection']))
                story.append(_table(rows, styles, [85 * mm, 90 * mm]))

    story.append(Spacer(1, 4 * mm))
    story.append(_paragraph(
        'Medical notes, injury records, date of birth, and other clinical information are not included.',
        styles['ExportBody'],
    ))
    return _build_pdf('HER-PACE Athlete Profile', story)


def build_team_report_pdf(team, stats):
    styles = _styles()
    report_rows = [
        ('Team', team.name),
        ('Sport', team.sport or '—'),
        ('Season', team.season or '—'),
        ('Athlete count', len(team.athletes)),
        ('Average beep score', stats['average_beep_score'] if stats['average_beep_score'] is not None else '—'),
        (
            'Average sport attendance',
            f"{stats['average_sport_attendance']}%" if stats['average_sport_attendance'] is not None else '—',
        ),
        (
            'Average gym attendance',
            f"{stats['average_gym_attendance']}%" if stats['average_gym_attendance'] is not None else '—',
        ),
    ]
    story = [
        _paragraph('HER-PACE Team Report', styles['ExportTitle']),
        _paragraph(f'Generated {date.today().isoformat()}', styles['ExportBody']),
        Spacer(1, 4 * mm),
        _table(report_rows, styles, [65 * mm, 110 * mm]),
        Spacer(1, 4 * mm),
        _paragraph('Attendance calculation', styles['ExportSection']),
        _paragraph(stats['attendance_calculation'], styles['ExportBody']),
        Spacer(1, 4 * mm),
        _paragraph(
            'This report is anonymized and contains aggregate team statistics only. '
            'It excludes athlete names, identifiers, and medical information.',
            styles['ExportBody'],
        ),
    ]
    return _build_pdf('HER-PACE Team Report', story)
