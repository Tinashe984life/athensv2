"""Canonical readiness formula and configuration for wellness check-ins."""

READINESS_FORMULA = {
    'scale_min': 1,
    'scale_max': 10,
    'rounding': 'nearest whole number, halves up',
    'scores': [
        {'field': 'sleep_quality', 'label': 'Sleep quality', 'direction': 'positive', 'weight': 1},
        {'field': 'upper_body_soreness', 'label': 'Upper-body soreness', 'direction': 'negative', 'weight': 1},
        {'field': 'lower_body_soreness', 'label': 'Lower-body soreness', 'direction': 'negative', 'weight': 1},
        {'field': 'motivation_level', 'label': 'Motivation', 'direction': 'positive', 'weight': 1},
        {'field': 'non_training_stress', 'label': 'Non-training stress', 'direction': 'negative', 'weight': 1},
        {'field': 'fatigue', 'label': 'Fatigue', 'direction': 'negative', 'weight': 1},
        {'field': 'mood', 'label': 'Mood', 'direction': 'positive', 'weight': 1},
        {'field': 'nutrition_quality', 'label': 'Nutrition', 'direction': 'positive', 'weight': 1},
    ],
    'description': (
        'Readiness is the equally weighted mean of the eight 1-10 ratings. '
        'Soreness, stress, and fatigue are reversed (11 - rating); the other '
        'ratings are used as entered. Sleep duration and menstrual-cycle status '
        'are recorded for context and are not included in this score.'
    ),
}


def calculate_readiness_score(entry):
    """Return readiness on the 1-10 scale, or None for incomplete check-ins."""
    values = []
    for item in READINESS_FORMULA['scores']:
        score = getattr(entry, item['field'], None)
        if score is None:
            return _calculate_legacy_readiness_score(entry)
        if item['direction'] == 'negative':
            score = READINESS_FORMULA['scale_min'] + READINESS_FORMULA['scale_max'] - score
        values.append(score * item['weight'])

    weight_total = sum(item['weight'] for item in READINESS_FORMULA['scores'])
    mean = sum(values) / weight_total
    return int(mean + 0.5)


def _calculate_legacy_readiness_score(entry):
    """Preserve the previous 1-5 formula for records created before this check-in."""
    scores = [
        entry.sleep_quality,
        entry.stress_level,
        entry.muscle_soreness,
        entry.nutrition_quality,
        entry.mood,
        entry.energy_level,
        entry.motivation_level,
    ]
    if any(score is None for score in scores):
        return None

    adjusted = [
        6 - score if index in (1, 2) else score
        for index, score in enumerate(scores)
    ]
    return int(sum(adjusted) / len(adjusted) * 2 + 0.5)
