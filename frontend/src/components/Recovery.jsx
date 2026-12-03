import React, { useEffect, useState } from 'react';
import { athletes } from '../services/athletes';
import { recovery } from '../services/recovery';
import { Alert, EmptyState, PageHeader, PageLoader } from './ui';

const RECOVERY_MODALITIES = [
  'Active Isolated Stretching',
  'Static stretching',
  'Dynamic stretching',
  'Foam roll',
  'Compression socks',
  'Compression boots',
  'Bike ride',
  'Recovery cool down walk',
  'Ice bath',
];

function localDateString() {
  const date = new Date();
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
}

function Recovery() {
  const [athleteId, setAthleteId] = useState('');
  const [sessions, setSessions] = useState([]);
  const [date, setDate] = useState(localDateString);
  const [duration, setDuration] = useState('20');
  const [sessionName, setSessionName] = useState('');
  const [modalities, setModalities] = useState([]);
  const [notes, setNotes] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  useEffect(() => {
    let cancelled = false;
    athletes.getAll()
      .then((response) => {
        if (!cancelled) setAthleteId(response.data?.athletes?.[0]?.id || '');
      })
      .catch((requestError) => {
        if (!cancelled) setError(requestError.response?.data?.message || 'Could not load your athlete profile.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!athleteId) return undefined;
    let cancelled = false;
    recovery.getAthleteSessions(athleteId)
      .then((response) => {
        if (!cancelled) setSessions(response.data?.sessions || []);
      })
      .catch((requestError) => {
        if (!cancelled) setError(requestError.response?.data?.message || 'Could not load recovery history.');
      });
    return () => {
      cancelled = true;
    };
  }, [athleteId]);

  const toggleModality = (modality) => {
    setModalities((current) => (
      current.includes(modality)
        ? current.filter((item) => item !== modality)
        : [...current, modality]
    ));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError('');
    setSuccess('');
    setSaving(true);
    try {
      const response = await recovery.createSession({
        athlete_id: athleteId,
        date,
        duration_minutes: Number(duration),
        session_name: sessionName.trim() || null,
        modalities,
        notes: notes.trim() || null,
      });
      setSessions((current) => [
        response.data.session,
        ...current.filter((session) => session.id !== response.data.session.id),
      ].sort((a, b) => b.date.localeCompare(a.date)));
      setSessionName('');
      setModalities([]);
      setNotes('');
      setSuccess('Recovery session saved.');
    } catch (requestError) {
      setError(requestError.response?.data?.message || 'Could not save your recovery session.');
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <PageLoader />;

  return (
    <div>
      <PageHeader
        overline="Athlete recovery"
        title="Recovery log"
        subtitle="Record the recovery work you complete and review your recent sessions."
      />
      {error && <Alert onDismiss={() => setError('')}>{error}</Alert>}
      {success && <Alert type="success" onDismiss={() => setSuccess('')}>{success}</Alert>}
      {!athleteId ? (
        <EmptyState icon="↗" title="Athlete profile unavailable" message="Ask your coach or administrator to check your profile." />
      ) : (
        <>
          <form onSubmit={handleSubmit} className="card mb-8 space-y-5">
            <h2 className="text-lg font-semibold text-gray-900 dark:text-white">Log a recovery session</h2>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="label" htmlFor="recovery-date">Date</label>
                <input id="recovery-date" className="input-field" type="date" value={date} max={localDateString()} required onChange={(event) => setDate(event.target.value)} />
              </div>
              <div>
                <label className="label" htmlFor="recovery-duration">Duration (minutes)</label>
                <input id="recovery-duration" className="input-field" type="number" min="1" max="600" value={duration} required onChange={(event) => setDuration(event.target.value)} />
              </div>
              <div className="sm:col-span-2">
                <label className="label" htmlFor="recovery-name">Session name (optional)</label>
                <input id="recovery-name" className="input-field" maxLength="100" value={sessionName} onChange={(event) => setSessionName(event.target.value)} placeholder="e.g. Post-match recovery" />
              </div>
            </div>
            <fieldset>
              <legend className="label mb-2">Recovery modalities</legend>
              <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                {RECOVERY_MODALITIES.map((modality) => (
                  <label key={modality} className="flex items-center gap-2 rounded-lg border border-gray-200 px-3 py-2 text-sm text-gray-700 dark:border-gray-700 dark:text-gray-300">
                    <input type="checkbox" checked={modalities.includes(modality)} onChange={() => toggleModality(modality)} />
                    {modality}
                  </label>
                ))}
              </div>
            </fieldset>
            <div>
              <label className="label" htmlFor="recovery-notes">Notes (optional)</label>
              <textarea id="recovery-notes" className="input-field" rows="3" maxLength="1000" value={notes} onChange={(event) => setNotes(event.target.value)} />
            </div>
            <button type="submit" className="btn-primary" disabled={saving || modalities.length === 0}>
              {saving ? 'Saving…' : 'Save recovery session'}
            </button>
            {modalities.length === 0 && <p className="text-xs text-gray-500">Choose at least one modality to save.</p>}
          </form>

          <section>
            <h2 className="mb-4 text-lg font-semibold text-gray-900 dark:text-white">Recent recovery sessions</h2>
            {sessions.length === 0 ? (
              <div className="card">
                <EmptyState icon="↻" title="No recovery sessions yet" message="Your saved recovery sessions will appear here." />
              </div>
            ) : (
              <div className="space-y-3">
                {sessions.map((session) => (
                  <article key={session.id} className="card">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <h3 className="font-semibold text-gray-900 dark:text-white">
                          {session.session_name || 'Recovery session'}
                        </h3>
                        <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
                          {session.date} · {session.duration_minutes} minutes
                        </p>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        {(session.modalities || []).map((modality) => (
                          <span key={modality} className="badge-teal">{modality}</span>
                        ))}
                      </div>
                    </div>
                    {session.notes && <p className="mt-3 whitespace-pre-wrap text-sm text-gray-600 dark:text-gray-300">{session.notes}</p>}
                  </article>
                ))}
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}

export default Recovery;
