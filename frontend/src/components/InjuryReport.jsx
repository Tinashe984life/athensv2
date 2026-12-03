import React, { useEffect, useState } from 'react';
import { athletes } from '../services/athletes';
import { injuries } from '../services/injuries';
import { Alert, PageHeader, PageLoader } from './ui';

const CONFIRMATION = 'Thank you for reporting your injury, however you must visit the medical office for an injury assessment and final reporting which happens every day at first break.';

function localDateString() {
  const date = new Date();
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
}

function InjuryReport() {
  const [athleteId, setAthleteId] = useState('');
  const [mechanisms, setMechanisms] = useState([]);
  const [dateOccurred, setDateOccurred] = useState(localDateString);
  const [context, setContext] = useState('sport_training');
  const [contextOther, setContextOther] = useState('');
  const [mechanism, setMechanism] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [submitted, setSubmitted] = useState(false);

  useEffect(() => {
    let cancelled = false;
    Promise.all([athletes.getAll(), injuries.getMechanisms()])
      .then(([athleteResponse, mechanismResponse]) => {
        if (cancelled) return;
        const athlete = athleteResponse.data?.athletes?.[0];
        const options = mechanismResponse.data?.mechanisms || [];
        setAthleteId(athlete?.id || '');
        setMechanisms(options);
        setMechanism(options[0]?.name || '');
      })
      .catch((requestError) => {
        if (!cancelled) setError(requestError.response?.data?.message || 'Could not load the injury report form.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const submit = async (event) => {
    event.preventDefault();
    setError('');
    setSaving(true);
    try {
      await injuries.create({
        date_occurred: dateOccurred,
        injury_context: context,
        injury_context_other: context === 'other' ? contextOther.trim() : null,
        mechanism,
      });
      setSubmitted(true);
    } catch (requestError) {
      setError(requestError.response?.data?.message || 'Could not submit the injury report.');
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <PageLoader />;

  return (
    <div>
      <PageHeader
        overline="Athlete medical support"
        title="Report an injury"
        subtitle="Submit a report so medical staff can assess and complete the injury record."
      />
      {error && <Alert onDismiss={() => setError('')}>{error}</Alert>}
      {submitted ? (
        <Alert type="success">{CONFIRMATION}</Alert>
      ) : !athleteId ? (
        <Alert>Your athlete profile could not be found. Please contact your coach.</Alert>
      ) : (
        <form onSubmit={submit} className="card max-w-2xl space-y-5">
          <div>
            <label className="label" htmlFor="reported-date">Date of injury</label>
            <input id="reported-date" className="input-field" type="date" value={dateOccurred} max={localDateString()} required onChange={(event) => setDateOccurred(event.target.value)} />
          </div>
          <fieldset>
            <legend className="label">Where did the injury occur?</legend>
            <div className="mt-2 space-y-2">
              {[
                ['sport_training', 'During sport training'],
                ['sport_match', 'During a sport match'],
                ['other', 'Other'],
              ].map(([value, label]) => (
                <label key={value} className="flex items-center gap-2 text-sm text-gray-700 dark:text-gray-300">
                  <input type="radio" name="injury-context" value={value} checked={context === value} onChange={(event) => setContext(event.target.value)} />
                  {label}
                </label>
              ))}
            </div>
          </fieldset>
          {context === 'other' && (
            <div>
              <label className="label" htmlFor="injury-other-location">Where did it happen?</label>
              <input id="injury-other-location" className="input-field" maxLength="200" required value={contextOther} onChange={(event) => setContextOther(event.target.value)} />
            </div>
          )}
          <div>
            <label className="label" htmlFor="injury-mechanism-report">Mechanism of injury</label>
            <select id="injury-mechanism-report" className="input-field" required value={mechanism} onChange={(event) => setMechanism(event.target.value)}>
              <option value="">Select what happened</option>
              {mechanisms.map((item) => <option key={item.id} value={item.name}>{item.name}</option>)}
            </select>
          </div>
          <button type="submit" className="btn-primary" disabled={saving || mechanisms.length === 0}>
            {saving ? 'Submitting…' : 'Submit injury report'}
          </button>
          {mechanisms.length === 0 && <p className="text-sm text-amber-700 dark:text-amber-300">No injury mechanisms are available. Please contact medical staff.</p>}
        </form>
      )}
    </div>
  );
}

export default InjuryReport;
