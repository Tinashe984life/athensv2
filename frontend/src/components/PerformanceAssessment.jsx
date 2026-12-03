import React, { useEffect, useMemo, useState } from 'react';
import { athletes, teams } from '../services/athletes';
import { performance } from '../services/performance';
import { Alert, PageLoader } from './ui';

const TEST_GROUPS = [
  {
    category: 'Body composition',
    tests: [
      {
        id: 'body_composition',
        title: 'Body composition',
        purpose: 'Shows standing height and skeletal muscle mass measurements from the master sheet.',
        improve: '',
        direction: 'neutral',
        fields: [
          ['height', 'Standing height', 'cm'],
          ['master_sheet_metrics.smm_kg', 'SMM', 'kg'],
        ],
      },
    ],
  },
  {
    category: 'Flexibility',
    tests: [
      {
        id: 'knee_to_wall',
        title: 'Knee to wall',
        purpose: 'Measures ankle dorsiflexion and calf flexibility.',
        improve: 'Use regular calf stretching and ankle dorsiflexion mobility work.',
        direction: 'higher',
        fields: [
          ['dorsiflexion_left', 'Left', 'cm'],
          ['dorsiflexion_right', 'Right', 'cm'],
          ['knee_to_wall', 'Result', 'cm'],
        ],
      },
      {
        id: 'sit_and_reach',
        title: 'Sit and reach',
        purpose: 'Assesses lower-back and hamstring flexibility.',
        improve: 'Build a regular lower-back and hamstring stretching routine.',
        direction: 'higher',
        fields: [['sit_and_reach', 'Result', 'cm'], ['sit_reach_cm', 'Reach', 'cm']],
      },
    ],
  },
  {
    category: 'Balance',
    tests: [
      {
        id: 'y_balance',
        title: 'Y-Balance',
        purpose: 'Measures dynamic balance and can help identify lower-limb injury risk.',
        improve: 'Practise single-leg stability and flexibility work.',
        direction: 'higher',
        fields: [
          ['y_balance_composite_left', 'Left', '%'],
          ['y_balance_composite_right', 'Right', '%'],
        ],
      },
    ],
  },
  {
    category: 'Muscle endurance',
    tests: [
      {
        id: 'push_ups_1min',
        title: '1-minute push-up',
        purpose: 'Measures upper-body muscular endurance.',
        improve: 'Build pressing strength and practise push-ups with consistent form.',
        direction: 'higher',
        fields: [['push_ups_1min', 'Repetitions', 'reps']],
      },
      {
        id: 'sit_ups_1min',
        title: '1-minute sit-up',
        purpose: 'Measures abdominal and hip-flexor endurance.',
        improve: 'Build abdominal and hip-flexor strength and endurance.',
        direction: 'higher',
        fields: [['sit_ups_1min', 'Repetitions', 'reps']],
      },
    ],
  },
  {
    category: 'Agility',
    tests: [
      {
        id: 'illinois_agility',
        title: 'Illinois agility',
        purpose: 'Assesses acceleration, deceleration and change of direction.',
        improve: 'Practise plyometrics and planned agility/change-of-direction drills.',
        direction: 'lower',
        fields: [
          ['illinois_agility_left', 'Left', 's'],
          ['illinois_agility_right', 'Right', 's'],
          ['illinois_agility', 'Result', 's'],
        ],
      },
    ],
  },
  {
    category: 'Lower-body power',
    tests: [
      {
        id: 'stiff_arm_jump',
        title: 'Opto-jump: stiff-arm jump',
        purpose: 'Measures isolated lower-body power without an arm swing.',
        improve: 'Use progressive plyometrics and lower-body strength training.',
        direction: 'higher',
        fields: [
          ['stiff_arm_jump', 'Jump height', 'cm'],
          ['master_sheet_metrics.stiff_arm_flight_time', 'Flight time', ''],
          ['master_sheet_metrics.stiff_arm_peak_power_w_kg', 'Peak power', 'W/kg'],
        ],
      },
      {
        id: 'cmj',
        title: 'Opto-jump: double-leg CMJ',
        purpose: 'Assesses stretch-shortening-cycle efficiency during a countermovement jump.',
        improve: 'Use progressive plyometrics and lower-body strength training.',
        direction: 'higher',
        fields: [
          ['cmj', 'Jump height', 'cm'],
          ['master_sheet_metrics.cmj_flight_time', 'Flight time', ''],
          ['master_sheet_metrics.cmj_peak_power_w_kg', 'Peak power', 'W/kg'],
        ],
      },
      {
        id: 'single_leg_cmj',
        title: 'Opto-jump: single-leg CMJ',
        purpose: 'Compares left/right single-leg power to show side-to-side asymmetry.',
        improve: 'Use single-leg plyometrics and strength work on both sides.',
        direction: 'higher',
        fields: [
          ['single_leg_jump_left', 'Left', 'cm'],
          ['single_leg_jump_right', 'Right', 'cm'],
          ['master_sheet_metrics.single_leg_jump_left_flight_time', 'Left flight time', ''],
          ['master_sheet_metrics.single_leg_jump_right_flight_time', 'Right flight time', ''],
          ['master_sheet_metrics.cmj_left_peak_power_w_kg', 'Left peak power', 'W/kg'],
          ['master_sheet_metrics.cmj_right_peak_power_w_kg', 'Right peak power', 'W/kg'],
        ],
      },
    ],
  },
  {
    category: 'Speed / anaerobic',
    tests: [
      {
        id: 'sprint_10_40m',
        title: '10–40m sprint',
        purpose: 'Assesses acceleration and top speed.',
        improve: 'Build lower-body strength and practise sprint starts and maximal-speed running.',
        direction: 'lower',
        fields: [
          ['sprint_10m', '10m', 's'],
          ['sprint_40m', '40m', 's'],
        ],
      },
    ],
  },
  {
    category: 'Aerobic fitness',
    tests: [
      {
        id: 'beep_test',
        title: 'Beep test',
        purpose: 'Provides a standardised estimate of aerobic capacity / VO₂max.',
        improve: 'Build aerobic capacity through progressive, appropriately paced endurance training.',
        direction: 'higher',
        fields: [
          ['master_sheet_metrics.beep_score', 'Beep score', ''],
          ['bleep_level', 'Level', 'level'],
          ['bleep_distance_run', 'Distance run', 'm'],
          ['bleep_vo2max', 'VO₂max', 'ml/kg/min'],
        ],
      },
    ],
  },
];

const ALL_TESTS = TEST_GROUPS.flatMap((group) => group.tests);

function metricValue(test, field) {
  const raw = field.split('.').reduce((value, key) => value?.[key], test);
  return raw === '' || raw == null || !Number.isFinite(Number(raw)) ? null : Number(raw);
}

function readingsForTest(tests, definition) {
  const readings = Object.fromEntries(definition.fields.map(([field]) => [field, []]));
  [...tests]
    .sort((a, b) => `${a.test_date || ''}${a.created_at || ''}`.localeCompare(`${b.test_date || ''}${b.created_at || ''}`))
    .forEach((test) => {
      definition.fields.forEach(([field]) => {
        const value = metricValue(test, field);
        if (value != null) readings[field].push({ value, date: test.test_date });
      });
    });
  return readings;
}

function formatValue(value, unit) {
  if (value == null) return '-';
  return `${Number.isInteger(value) ? value : Number(value.toFixed(2))}${unit ? ` ${unit}` : ''}`;
}

function normMeaning(readings, norms, definition) {
  const applicable = norms.filter((norm) => norm.test_type === definition.id);
  if (applicable.length === 0) return 'No norm available';
  const summaries = definition.fields.flatMap(([field, label]) => {
    const reading = readings[field]?.at(-1);
    if (!reading) return [];
    const direction = applicable.find((norm) => norm.direction)?.direction || definition.direction;
    const matching = applicable.filter((norm) => (
      direction === 'lower'
        ? reading.value <= norm.threshold_value
        : reading.value >= norm.threshold_value
    ));
    if (matching.length === 0) return [`${label}: outside the imported rating thresholds`];
    const rating = direction === 'lower'
      ? matching.reduce((best, norm) => norm.threshold_value < best.threshold_value ? norm : best)
      : matching.reduce((best, norm) => norm.threshold_value > best.threshold_value ? norm : best);
    return [`${label}: ${rating.rating_label}`];
  });
  return summaries.length
    ? `Result based on norm: ${summaries.join('; ')}`
    : 'Result based on norm: a matching norm exists, but this term has no result.';
}

function changeMeaning(readings, definition) {
  const changes = definition.fields.flatMap(([field, label, unit]) => {
    const values = readings[field] || [];
    if (values.length < 2) return [];
    const previous = values[values.length - 2].value;
    const latest = values[values.length - 1].value;
    const difference = latest - previous;
    const improved = definition.direction === 'lower' ? difference < 0 : difference > 0;
    const state = difference === 0
      ? 'unchanged'
      : definition.direction === 'neutral'
        ? 'changed'
        : improved ? 'improved' : 'declined';
    const sign = difference > 0 ? '+' : '';
    return [`${label}: ${state} by ${sign}${Number(difference.toFixed(2))}${unit ? ` ${unit}` : ''}`];
  });
  return changes.length ? `Change vs last test: ${changes.join('; ')}` : 'No previous result for comparison.';
}

function teamChangeMeaning(averages, definition) {
  const changes = definition.fields.flatMap(([field, label, unit]) => {
    const item = averages[field];
    if (item?.value == null || item.previous_value == null) return [];
    const difference = item.value - item.previous_value;
    const improved = definition.direction === 'lower' ? difference < 0 : difference > 0;
    const state = difference === 0
      ? 'unchanged'
      : definition.direction === 'neutral'
        ? 'changed'
        : improved ? 'improved' : 'declined';
    const sign = difference > 0 ? '+' : '';
    return [`${label}: ${state} by ${sign}${Number(difference.toFixed(2))}${unit ? ` ${unit}` : ''}`];
  });
  return changes.length
    ? `Team-average change vs last test: ${changes.join('; ')}`
    : 'No previous result for comparison.';
}

function PerformanceAssessment({ user }) {
  const isStaff = user.role === 'coach' || user.role === 'admin';
  const [term, setTerm] = useState('');
  const [teamList, setTeamList] = useState([]);
  const [selectedTeam, setSelectedTeam] = useState('');
  const [athleteId, setAthleteId] = useState('');
  const [tests, setTests] = useState([]);
  const [averages, setAverages] = useState({});
  const [norms, setNorms] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    const loadIdentity = async () => {
      try {
        if (isStaff) {
          const response = await teams.getAll();
          const availableTeams = response.data?.teams || [];
          if (!cancelled) {
            setTeamList(availableTeams);
            setSelectedTeam((current) => current || availableTeams[0]?.id || '');
          }
        } else {
          const response = await athletes.getAll();
          if (!cancelled) setAthleteId(response.data?.athletes?.[0]?.id || '');
        }
      } catch (requestError) {
        if (!cancelled) setError(requestError.response?.data?.message || 'Could not load performance access details.');
      }
    };
    loadIdentity();
    return () => {
      cancelled = true;
    };
  }, [isStaff]);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      setLoading(true);
      setError('');
      try {
        if (isStaff) {
          if (!selectedTeam) {
            setAverages({});
            return;
          }
          const response = await performance.getTeamSummary(selectedTeam, term);
          if (!cancelled) setAverages(response.data?.averages || {});
        } else if (athleteId) {
          const params = term ? { term } : {};
          const [testResponse, normResponse] = await Promise.all([
            performance.getTests(params),
            performance.getNorms(athleteId),
          ]);
          if (!cancelled) {
            setTests(testResponse.data?.tests || []);
            setNorms(normResponse.data?.norms || []);
          }
        }
      } catch (requestError) {
        if (!cancelled) setError(requestError.response?.data?.message || 'Could not load performance results.');
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    load();
    return () => {
      cancelled = true;
    };
  }, [athleteId, isStaff, selectedTeam, term]);

  const resultCount = useMemo(() => (
    isStaff
      ? Object.values(averages).filter((item) => item?.value != null).length
      : tests.length
  ), [averages, isStaff, tests]);

  return (
    <section className="mb-10">
      <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-gray-900 dark:text-white">Performance assessments</h2>
          <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
            Imported results, team averages, and guidance for each test.
          </p>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          {isStaff && (
            <div>
              <label className="label" htmlFor="performance-team">Team</label>
              <select id="performance-team" className="input-field" value={selectedTeam} onChange={(event) => setSelectedTeam(event.target.value)}>
                {teamList.map((team) => <option key={team.id} value={team.id}>{team.name}</option>)}
              </select>
            </div>
          )}
          <div>
            <label className="label" htmlFor="performance-term">Term</label>
            <select id="performance-term" className="input-field" value={term} onChange={(event) => setTerm(event.target.value)}>
              <option value="">All terms</option>
              {[1, 2, 3, 4].map((value) => <option key={value} value={value}>Term {value}</option>)}
            </select>
          </div>
        </div>
      </div>

      {error && <Alert onDismiss={() => setError('')}>{error}</Alert>}
      {loading ? <PageLoader label="Loading performance results…" /> : (
        <>
          {resultCount === 0 && (
            <div className="mb-5 rounded-lg border border-gray-200 px-4 py-3 text-sm text-gray-600 dark:border-gray-700 dark:text-gray-300">
              No performance results for this selection. The test guidance remains available below.
            </div>
          )}
          {TEST_GROUPS.map((group) => (
          <section key={group.category} className="mb-8">
            <h3 className="micro-label mb-3">{group.category}</h3>
            <div className="grid gap-4 lg:grid-cols-2">
              {group.tests.map((definition) => {
                const readings = isStaff ? null : readingsForTest(tests, definition);
                const normText = isStaff ? '' : normMeaning(readings, norms, definition);
                const meaning = isStaff ? '' : changeMeaning(readings, definition);
                const teamMeaning = isStaff ? teamChangeMeaning(averages, definition) : '';
                const hasAthleteResult = readings
                  ? definition.fields.some(([field]) => readings[field]?.length)
                  : true;
                return (
                  <article key={definition.id} className="card">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <h4 className="text-base font-semibold text-gray-900 dark:text-white">{definition.title}</h4>
                      <span className="badge-gray">{term ? `Term ${term}` : 'All terms'}</span>
                    </div>
                    <p className="mt-3 text-sm text-gray-600 dark:text-gray-300"><strong>Purpose:</strong> {definition.purpose}</p>
                    <div className="mt-4 grid gap-2 sm:grid-cols-2">
                      {definition.fields.map(([field, label, unit]) => {
                        const studentReading = readings?.[field]?.at(-1);
                        const teamValue = averages[field]?.value;
                        const displayed = isStaff ? teamValue : studentReading?.value;
                        return (
                          <div key={field} className="rounded-lg bg-gray-50 px-3 py-2 dark:bg-gray-800/70">
                            <p className="text-xs text-gray-500 dark:text-gray-400">{label}</p>
                            <p className="mt-0.5 font-semibold text-gray-900 dark:text-white">{formatValue(displayed, unit)}</p>
                            {isStaff && (
                              <p className="mt-1 text-xs text-gray-500 dark:text-gray-400">
                                Team average{averages[field]?.athlete_count ? ` · ${averages[field].athlete_count} athletes` : ''}
                              </p>
                            )}
                          </div>
                        );
                      })}
                    </div>
                    <div className="mt-4 space-y-1 text-sm">
                      {!isStaff && (
                        <>
                          <p className="text-gray-700 dark:text-gray-300">
                            <strong>What the result means:</strong> {hasAthleteResult
                              ? normText
                              : `${normText} · No result recorded for this selection.`}
                          </p>
                          {hasAthleteResult && <p className="text-gray-500 dark:text-gray-400">{meaning}</p>}
                        </>
                      )}
                      {isStaff && (
                        <>
                          <p className="text-gray-700 dark:text-gray-300">
                            <strong>What the result means:</strong> No norm available for a team average; norms are athlete-specific.
                          </p>
                          <p className="text-gray-500 dark:text-gray-400">{teamMeaning}</p>
                        </>
                      )}
                      {definition.improve && (
                        <p className="text-gray-700 dark:text-gray-300"><strong>How to improve:</strong> {definition.improve}</p>
                      )}
                    </div>
                  </article>
                );
              })}
            </div>
          </section>
          ))}
        </>
      )}
    </section>
  );
}

export default PerformanceAssessment;
