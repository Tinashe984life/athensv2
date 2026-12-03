import React, { useEffect, useMemo, useState } from 'react';
import { wellness } from '../services/wellness';
import { sports } from '../services/sports';
import { Alert, EmptyState, PageHeader, PageLoader } from './ui';

const SCORE_FIELDS = [
  ['sleep_quality', 'Sleep quality', '10 = excellent'],
  ['upper_body_soreness', 'Upper-body soreness', '10 = very sore'],
  ['lower_body_soreness', 'Lower-body soreness', '10 = very sore'],
  ['motivation_level', 'Motivation', '10 = high energy'],
  ['non_training_stress', 'Non-training stress', '10 = extremely stressed'],
  ['fatigue', 'Fatigue', '10 = extremely fatigued'],
  ['mood', 'Mood', '10 = happy / optimistic'],
  ['nutrition_quality', 'Nutrition', '10 = very healthy'],
];

const SESSION_TYPES = [
  ['training_session', 'Training session'],
  ['gymnasium_session', 'Gymnasium session'],
  ['game', 'Game'],
  ['social_activity', 'Social activity'],
  ['club_training_session', 'Club training session'],
  ['club_game', 'Club game'],
];

const SESSION_TYPE_CODES = {
  training: 'training_session',
  gymnasium: 'gymnasium_session',
  match: 'game',
  social: 'social_activity',
  club_training: 'club_training_session',
  club_match: 'club_game',
};

function todayString() {
  return new Date().toISOString().slice(0, 10);
}

function emptyForm() {
  return {
    menstrual_cycle: '',
    sleep_hours: '',
    sleep_quality: '',
    upper_body_soreness: '',
    lower_body_soreness: '',
    motivation_level: '',
    non_training_stress: '',
    fatigue: '',
    mood: '',
    nutrition_quality: '',
  };
}

function calculatePreview(formula, form) {
  if (!formula) return null;
  const values = formula.scores.map((item) => {
    const raw = form[item.field];
    if (raw === '' || raw == null) return null;
    const score = Number(raw);
    const adjusted = item.direction === 'negative' ? formula.scale_min + formula.scale_max - score : score;
    return adjusted * item.weight;
  });
  if (values.some((value) => value == null)) return null;
  const weightTotal = formula.scores.reduce((total, item) => total + item.weight, 0);
  const mean = values.reduce((total, value) => total + value, 0) / weightTotal;
  return Math.floor(mean + 0.5);
}

const Wellness = () => {
  const [checkinDate, setCheckinDate] = useState(todayString);
  const [entry, setEntry] = useState(null);
  const [formula, setFormula] = useState(null);
  const [form, setForm] = useState(emptyForm);
  const [sessions, setSessions] = useState([]);
  const [availableSports, setAvailableSports] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      setLoading(true);
      setError('');
      try {
        const [todayResponse, formulaResponse, sportsResponse] = await Promise.all([
          wellness.getToday(checkinDate),
          wellness.getReadinessFormula(),
          sports.getAll(),
        ]);
        if (cancelled) return;
        setEntry(todayResponse.data.entry);
        setFormula(formulaResponse.data.formula);
        setAvailableSports(sportsResponse.data?.sports || []);
        if (todayResponse.data.entry) {
          setForm({ ...emptyForm(), ...todayResponse.data.entry });
          setSessions(
            (todayResponse.data.entry.previous_sessions || []).map((session, index) => ({
              id: `${session.id || index}`,
              session_type: SESSION_TYPE_CODES[session.session_type] || '',
              sport_id: session.sport_id || '',
              perceived_exertion: session.perceived_exertion,
              duration_minutes: session.duration_minutes,
            }))
          );
        } else {
          setForm(emptyForm());
          setSessions([]);
        }
      } catch (requestError) {
        if (!cancelled) {
          setError(requestError.response?.data?.message || 'Could not load your wellness check-in.');
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    load();
    return () => {
      cancelled = true;
    };
  }, [checkinDate]);

  const readinessPreview = useMemo(() => calculatePreview(formula, form), [formula, form]);
  const maxDate = todayString();

  const updateForm = (event) => {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  };

  const updateSession = (id, field, value) => {
    setSessions((current) =>
      current.map((session) => (session.id === id ? { ...session, [field]: value } : session))
    );
  };

  const addSession = () => {
    setSessions((current) => [
      ...current,
      {
        id: `${Date.now()}-${Math.random()}`,
        session_type: '',
        sport_id: '',
        perceived_exertion: '',
        duration_minutes: '',
      },
    ]);
  };

  const removeSession = (id) => {
    setSessions((current) => current.filter((session) => session.id !== id));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError('');
    setSuccess('');
    try {
      const response = await wellness.submitCheckin({
        date: checkinDate,
        menstrual_cycle: form.menstrual_cycle === 'yes',
        sleep_hours: Number(form.sleep_hours),
        ...Object.fromEntries(SCORE_FIELDS.map(([field]) => [field, Number(form[field])])),
        previous_sessions: sessions.map(({ session_type, sport_id, perceived_exertion, duration_minutes }) => ({
          session_type,
          sport_id: sport_id || null,
          perceived_exertion: Number(perceived_exertion),
          duration_minutes: Number(duration_minutes),
        })),
      });
      setEntry(response.data.entry);
      setSuccess('Daily wellness check-in submitted.');
    } catch (requestError) {
      setError(requestError.response?.data?.message || 'Could not submit your wellness check-in.');
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <PageLoader />;

  const fieldsetClass = entry ? 'pointer-events-none opacity-70' : '';

  return (
    <div>
      <PageHeader
        title="Daily Wellness Check"
        subtitle="Complete this check-in every day, including weekends and non-training days."
      />

      {error && <Alert type="error">{error}</Alert>}
      {success && <Alert type="success">{success}</Alert>}

      <div className="mb-6 max-w-xs">
        <label className="label" htmlFor="checkin-date">Date</label>
        <input
          id="checkin-date"
          type="date"
          value={checkinDate}
          max={maxDate}
          onChange={(event) => {
            setSuccess('');
            if (event.target.value) setCheckinDate(event.target.value);
          }}
          className="input-field"
          required
        />
      </div>

      {entry ? (
        <div className="space-y-6">
          <div className="card">
            <p className="micro-label">Check-in submitted</p>
            <p className="mt-1 text-3xl font-bold text-gray-900 dark:text-white">
              {entry.readiness_score ?? '-'}<span className="ml-1 text-base font-medium text-gray-500">/ 10 readiness</span>
            </p>
            <p className="mt-3 text-sm text-gray-500 dark:text-gray-400">
              Sleep: {entry.sleep_hours} hours · Menstrual cycle: {entry.menstrual_cycle ? 'Yes' : 'No'}
            </p>
            <p className="mt-2 text-xs text-gray-500 dark:text-gray-400">{formula?.description}</p>
          </div>
          <section>
            <h2 className="mb-3 text-lg font-semibold text-gray-900 dark:text-white">Previous Training Sessions</h2>
            {(entry.previous_sessions || []).length === 0 ? (
              <EmptyState title="No sessions recorded" message="This check-in has no previous training sessions." />
            ) : (
              <ul className="divide-y divide-gray-200 rounded-xl border border-gray-200 bg-white px-5 dark:divide-gray-800 dark:border-gray-800 dark:bg-gray-900">
                {entry.previous_sessions.map((session) => (
                  <li key={session.id} className="flex items-center justify-between gap-4 py-3 text-sm">
                    <span className="font-medium text-gray-900 dark:text-white">{session.session_name}</span>
                    <span className="text-gray-500 dark:text-gray-400">
                      RPE {session.perceived_exertion} · {session.duration_minutes} min · {session.workload_score} AU
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
          <p className="text-xs text-gray-500 dark:text-gray-400">A check-in can only be submitted once per date.</p>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-8">
          <fieldset disabled={saving} className={`space-y-8 ${fieldsetClass}`}>
            <section className="card">
              <h2 className="text-lg font-semibold text-gray-900 dark:text-white">Physical State</h2>
              <div className="mt-5 grid gap-5 sm:grid-cols-2">
                <div>
                  <label className="label" htmlFor="menstrual-cycle">Menstrual cycle</label>
                  <select
                    id="menstrual-cycle"
                    name="menstrual_cycle"
                    value={form.menstrual_cycle}
                    onChange={updateForm}
                    className="input-field"
                    required
                  >
                    <option value="">Select Yes or No</option>
                    <option value="yes">Yes</option>
                    <option value="no">No</option>
                  </select>
                </div>
                <div>
                  <label className="label" htmlFor="sleep-hours">Sleep hours</label>
                  <input
                    id="sleep-hours"
                    name="sleep_hours"
                    type="number"
                    min="0"
                    max="24"
                    step="0.5"
                    value={form.sleep_hours}
                    onChange={updateForm}
                    className="input-field"
                    required
                  />
                </div>
                {SCORE_FIELDS.map(([field, label, hint]) => (
                  <div key={field}>
                    <label className="label" htmlFor={field}>{label} (1-10)</label>
                    <input
                      id={field}
                      name={field}
                      type="number"
                      min="1"
                      max="10"
                      step="1"
                      value={form[field]}
                      onChange={updateForm}
                      className="input-field"
                      required
                    />
                    <p className="mt-1 text-xs text-gray-500 dark:text-gray-400">{hint}</p>
                  </div>
                ))}
              </div>
            </section>

            <section className="card">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="text-lg font-semibold text-gray-900 dark:text-white">Previous Training Sessions</h2>
                  <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
                    Add any sessions from this day. Leave empty on rest days.
                  </p>
                </div>
                <button type="button" onClick={addSession} className="btn-secondary">+ Add session</button>
              </div>
              {sessions.length === 0 ? (
                <p className="mt-5 text-sm text-gray-500 dark:text-gray-400">No sessions added.</p>
              ) : (
                <div className="mt-5 space-y-4">
                  {sessions.map((session, index) => (
                    <div key={session.id} className="grid gap-3 border-t border-gray-200 pt-4 dark:border-gray-800 sm:grid-cols-4">
                      <div className="sm:col-span-2">
                        <label className="label" htmlFor={`session-type-${session.id}`}>Session type</label>
                        <select
                          id={`session-type-${session.id}`}
                          value={session.session_type}
                          onChange={(event) => updateSession(session.id, 'session_type', event.target.value)}
                          className="input-field"
                          required
                        >
                          <option value="">Select type</option>
                          {SESSION_TYPES.map(([type, label]) => <option key={type} value={type}>{label}</option>)}
                        </select>
                      </div>
                      <div className="sm:col-span-2">
                        <label className="label" htmlFor={`session-sport-${session.id}`}>Sport</label>
                        <select
                          id={`session-sport-${session.id}`}
                          value={session.sport_id || ''}
                          onChange={(event) => updateSession(session.id, 'sport_id', event.target.value)}
                          className="input-field"
                        >
                          <option value="">Select sport (optional)</option>
                          {availableSports.map((sport) => (
                            <option key={sport.id} value={sport.id}>{sport.name}</option>
                          ))}
                        </select>
                      </div>
                      <div>
                        <label className="label" htmlFor={`session-rpe-${session.id}`}>RPE (1-10)</label>
                        <input
                          id={`session-rpe-${session.id}`}
                          type="number"
                          min="1"
                          max="10"
                          step="1"
                          value={session.perceived_exertion}
                          onChange={(event) => updateSession(session.id, 'perceived_exertion', event.target.value)}
                          className="input-field"
                          required
                        />
                      </div>
                      <div className="flex items-end gap-2">
                        <div className="min-w-0 flex-1">
                          <label className="label" htmlFor={`session-duration-${session.id}`}>Duration (min)</label>
                          <input
                            id={`session-duration-${session.id}`}
                            type="number"
                            min="1"
                            step="1"
                            value={session.duration_minutes}
                            onChange={(event) => updateSession(session.id, 'duration_minutes', event.target.value)}
                            className="input-field"
                            required
                          />
                        </div>
                        <button
                          type="button"
                          onClick={() => removeSession(session.id)}
                          className="btn-ghost !px-2 text-red-600 dark:text-red-400"
                          aria-label={`Remove session ${index + 1}`}
                        >
                          Remove
                        </button>
                      </div>
                      {session.perceived_exertion && session.duration_minutes && (
                        <p className="text-xs text-gray-500 dark:text-gray-400 sm:col-span-4">
                          Session load: {Number(session.perceived_exertion) * Number(session.duration_minutes)} AU
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </section>

            <section className="card flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="font-semibold text-gray-900 dark:text-white">Readiness preview</h2>
                <p className="text-sm text-gray-500 dark:text-gray-400">{formula?.description}</p>
              </div>
              <p className="text-3xl font-bold tabular-nums text-accent-600 dark:text-accent-400">
                {readinessPreview == null ? '-' : `${readinessPreview}/10`}
              </p>
            </section>
            <p className="text-xs text-gray-500 dark:text-gray-400">
              Readiness formula: equally weighted mean of all eight ratings; soreness, stress, and fatigue are reversed
              (11 − score), then rounded to the nearest whole number (halves up). Sleep duration and menstrual-cycle
              status are recorded for context, not included in the score.
            </p>
            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? 'Submitting…' : 'Submit daily check-in'}
            </button>
          </fieldset>
        </form>
      )}
    </div>
  );
};

export default Wellness;
