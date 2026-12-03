import React, { useEffect, useMemo, useState } from 'react';
import { athletes, teams } from '../services/athletes';
import { injuries } from '../services/injuries';
import { Alert, EmptyState, Modal, PageHeader, PageLoader } from './ui';

const today = () => {
  const date = new Date();
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
};

const newInjuryForm = (athleteId = '', mechanism = '') => ({
  athlete_id: athleteId,
  injury_type: '',
  body_part: '',
  side: '',
  severity: 'moderate',
  date_occurred: today(),
  date_reported: today(),
  injury_context: 'sport_training',
  injury_context_other: '',
  mechanism,
  symptoms: '',
  diagnosis: '',
  treatment_plan: '',
  status: 'active',
  clearance_notes: '',
  notes: '',
});

function InjuryEditor({ athletes: athleteOptions, mechanisms, form, setForm, onSubmit, saving, onCancel }) {
  const [error, setError] = useState('');
  const update = (field, value) => setForm((current) => ({ ...current, [field]: value }));

  const submit = async (event) => {
    event.preventDefault();
    setError('');
    try {
      await onSubmit();
    } catch (submitError) {
      setError(submitError);
    }
  };

  return (
    <form onSubmit={submit} className="space-y-4">
      {error && <Alert>{error}</Alert>}
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label className="label" htmlFor="injury-athlete">Athlete</label>
          <select id="injury-athlete" className="input-field" value={form.athlete_id} required onChange={(event) => update('athlete_id', event.target.value)}>
            <option value="">Select an athlete</option>
            {athleteOptions.map((athlete) => (
              <option key={athlete.id} value={athlete.id}>{athlete.name} {athlete.surname}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="label" htmlFor="injury-type">Injury type</label>
          <input id="injury-type" className="input-field" maxLength="100" required value={form.injury_type} onChange={(event) => update('injury_type', event.target.value)} />
        </div>
        <div>
          <label className="label" htmlFor="injury-body-part">Body part</label>
          <input id="injury-body-part" className="input-field" maxLength="100" required value={form.body_part} onChange={(event) => update('body_part', event.target.value)} />
        </div>
        <div>
          <label className="label" htmlFor="injury-side">Side</label>
          <select id="injury-side" className="input-field" value={form.side} onChange={(event) => update('side', event.target.value)}>
            <option value="">Not specified</option>
            <option value="left">Left</option>
            <option value="right">Right</option>
            <option value="bilateral">Bilateral</option>
            <option value="central">Central</option>
          </select>
        </div>
        <div>
          <label className="label" htmlFor="injury-severity">Severity</label>
          <select id="injury-severity" className="input-field" required value={form.severity} onChange={(event) => update('severity', event.target.value)}>
            <option value="unassessed">Unassessed</option>
            <option value="mild">Mild</option>
            <option value="moderate">Moderate</option>
            <option value="severe">Severe</option>
          </select>
        </div>
        <div>
          <label className="label" htmlFor="injury-mechanism">Mechanism of injury</label>
          <select id="injury-mechanism" className="input-field" required value={form.mechanism} onChange={(event) => update('mechanism', event.target.value)}>
            <option value="">Select a mechanism</option>
            {form.mechanism && !mechanisms.some((item) => item.name === form.mechanism) && (
              <option value={form.mechanism}>{form.mechanism} (existing record)</option>
            )}
            {mechanisms.filter((item) => item.is_active).map((item) => (
              <option key={item.id} value={item.name}>{item.name}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="label" htmlFor="injury-date-occurred">Date occurred</label>
          <input id="injury-date-occurred" className="input-field" type="date" max={today()} value={form.date_occurred || ''} onChange={(event) => update('date_occurred', event.target.value)} />
        </div>
        <div>
          <label className="label" htmlFor="injury-date-reported">Date reported</label>
          <input id="injury-date-reported" className="input-field" type="date" required max={today()} value={form.date_reported || ''} onChange={(event) => update('date_reported', event.target.value)} />
        </div>
        <div>
          <label className="label" htmlFor="injury-context">Where did it occur?</label>
          <select id="injury-context" className="input-field" required value={form.injury_context} onChange={(event) => update('injury_context', event.target.value)}>
            <option value="sport_training">Sport training</option>
            <option value="sport_match">Sport match</option>
            <option value="other">Other</option>
          </select>
        </div>
        {form.injury_context === 'other' && (
          <div>
            <label className="label" htmlFor="injury-context-other">Where specifically?</label>
            <input id="injury-context-other" className="input-field" maxLength="200" required value={form.injury_context_other} onChange={(event) => update('injury_context_other', event.target.value)} />
          </div>
        )}
        <div>
          <label className="label" htmlFor="injury-status">Status</label>
          <select id="injury-status" className="input-field" value={form.status} onChange={(event) => update('status', event.target.value)}>
            <option value="active">Active</option>
            <option value="recovered">Recovered / cleared</option>
          </select>
        </div>
        <div>
          <label className="label" htmlFor="injury-symptoms">Symptoms</label>
          <textarea id="injury-symptoms" className="input-field" rows="2" value={form.symptoms || ''} onChange={(event) => update('symptoms', event.target.value)} />
        </div>
        <div>
          <label className="label" htmlFor="injury-diagnosis">Diagnosis</label>
          <textarea id="injury-diagnosis" className="input-field" rows="2" value={form.diagnosis || ''} onChange={(event) => update('diagnosis', event.target.value)} />
        </div>
        <div>
          <label className="label" htmlFor="injury-treatment">Treatment plan</label>
          <textarea id="injury-treatment" className="input-field" rows="2" value={form.treatment_plan || ''} onChange={(event) => update('treatment_plan', event.target.value)} />
        </div>
        {form.status === 'recovered' && (
          <div>
            <label className="label" htmlFor="injury-clearance-notes">Clearance notes</label>
            <textarea id="injury-clearance-notes" className="input-field" rows="2" value={form.clearance_notes || ''} onChange={(event) => update('clearance_notes', event.target.value)} />
          </div>
        )}
        <div className="sm:col-span-2">
          <label className="label" htmlFor="injury-notes">Additional notes</label>
          <textarea id="injury-notes" className="input-field" rows="2" value={form.notes || ''} onChange={(event) => update('notes', event.target.value)} />
        </div>
      </div>
      <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <button type="button" className="btn-secondary" onClick={onCancel}>Cancel</button>
        <button type="submit" className="btn-primary" disabled={saving}>{saving ? 'Saving…' : 'Save injury record'}</button>
      </div>
    </form>
  );
}

function MechanismCatalog({ mechanisms, onRefresh }) {
  const [newName, setNewName] = useState('');
  const [drafts, setDrafts] = useState({});
  const [savingId, setSavingId] = useState('');
  const [error, setError] = useState('');

  const create = async (event) => {
    event.preventDefault();
    setError('');
    try {
      await injuries.createMechanism({ name: newName.trim() });
      setNewName('');
      await onRefresh();
    } catch (requestError) {
      setError(requestError.response?.data?.message || 'Could not add the mechanism.');
    }
  };

  const update = async (mechanism, values) => {
    setError('');
    setSavingId(mechanism.id);
    try {
      await injuries.updateMechanism(mechanism.id, values);
      await onRefresh();
    } catch (requestError) {
      setError(requestError.response?.data?.message || 'Could not update the mechanism.');
    } finally {
      setSavingId('');
    }
  };

  return (
    <section className="card mb-8">
      <h2 className="mb-3 text-lg font-semibold text-gray-900 dark:text-white">Injury mechanisms</h2>
      <p className="mb-4 text-sm text-gray-500 dark:text-gray-400">Manage the options available on injury reports. Inactive options remain visible on historical records.</p>
      {error && <Alert>{error}</Alert>}
      <form onSubmit={create} className="mb-4 flex flex-col gap-2 sm:flex-row">
        <input className="input-field flex-1" aria-label="New injury mechanism" maxLength="100" required value={newName} onChange={(event) => setNewName(event.target.value)} placeholder="Add a mechanism" />
        <button className="btn-primary" type="submit">Add mechanism</button>
      </form>
      <ul className="divide-y divide-gray-100 dark:divide-gray-800">
        {mechanisms.map((mechanism) => (
          <li key={mechanism.id} className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center">
            <input
              className="input-field flex-1"
              aria-label={`Mechanism name ${mechanism.name}`}
              maxLength="100"
              value={drafts[mechanism.id] ?? mechanism.name}
              onChange={(event) => setDrafts((current) => ({ ...current, [mechanism.id]: event.target.value }))}
            />
            <span className={mechanism.is_active ? 'badge-green' : 'badge-gray'}>{mechanism.is_active ? 'Active' : 'Inactive'}</span>
            <button type="button" className="btn-secondary" disabled={savingId === mechanism.id} onClick={() => update(mechanism, { name: drafts[mechanism.id] ?? mechanism.name })}>Save</button>
            <button
              type="button"
              className="btn-ghost"
              disabled={savingId === mechanism.id}
              onClick={() => update(mechanism, { is_active: !mechanism.is_active })}
            >
              {mechanism.is_active ? 'Deactivate' : 'Reactivate'}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Injuries({ user }) {
  const isAdmin = user.role === 'admin';
  const [rows, setRows] = useState([]);
  const [athleteOptions, setAthleteOptions] = useState([]);
  const [teamOptions, setTeamOptions] = useState([]);
  const [mechanisms, setMechanisms] = useState([]);
  const [filters, setFilters] = useState({ team_id: '', athlete_id: '', status: 'all', severity: 'all', body_part: 'all' });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [editorOpen, setEditorOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(newInjuryForm());

  const refreshMechanisms = async () => {
    const response = await injuries.getMechanisms(isAdmin);
    setMechanisms(response.data?.mechanisms || []);
  };

  useEffect(() => {
    let cancelled = false;
    Promise.all([teams.getAll(), athletes.getAll(), injuries.getMechanisms(isAdmin)])
      .then(([teamResponse, athleteResponse, mechanismResponse]) => {
        if (cancelled) return;
        setTeamOptions(teamResponse.data?.teams || []);
        setAthleteOptions(athleteResponse.data?.athletes || []);
        setMechanisms(mechanismResponse.data?.mechanisms || []);
      })
      .catch((requestError) => {
        if (!cancelled) setError(requestError.response?.data?.message || 'Could not load injury reporting options.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [isAdmin]);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    const query = { ...filters, limit: 200 };
    if (!query.team_id) delete query.team_id;
    if (!query.athlete_id) delete query.athlete_id;
    injuries.getAll(query)
      .then((response) => {
        if (!cancelled) setRows(response.data?.injuries || []);
      })
      .catch((requestError) => {
        if (!cancelled) setError(requestError.response?.data?.message || 'Could not load injury history.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [filters]);

  const visibleAthletes = useMemo(
    () => filters.team_id
      ? athleteOptions.filter((athlete) => athlete.team_id === filters.team_id)
      : athleteOptions,
    [athleteOptions, filters.team_id]
  );
  const bodyParts = useMemo(
    () => [...new Set(rows.map((injury) => injury.body_part).filter(Boolean))].sort(),
    [rows]
  );
  const stats = [
    { label: 'Records', value: rows.length },
    { label: 'Active', value: rows.filter((row) => row.status === 'active').length },
    { label: 'Unassessed', value: rows.filter((row) => row.severity === 'unassessed').length },
    { label: 'Severe', value: rows.filter((row) => row.severity === 'severe').length },
  ];

  const setFilter = (key, value) => {
    setFilters((current) => ({
      ...current,
      [key]: value,
      ...(key === 'team_id' ? { athlete_id: '' } : {}),
    }));
  };

  const openNew = () => {
    setEditing(null);
    setForm(newInjuryForm('', mechanisms.find((item) => item.is_active)?.name || ''));
    setEditorOpen(true);
  };

  const openEdit = (record) => {
    setEditing(record);
    setForm({
      ...newInjuryForm(record.athlete_id, record.mechanism || ''),
      ...record,
      injury_context_other: record.injury_context_other || '',
      symptoms: record.symptoms || '',
      diagnosis: record.diagnosis || '',
      treatment_plan: record.treatment_plan || '',
      notes: record.notes || '',
      clearance_notes: record.clearance_notes || '',
    });
    setEditorOpen(true);
  };

  const saveRecord = async () => {
    setError('');
    setSaving(true);
    try {
      const payload = { ...form };
      if (!payload.date_occurred) payload.date_occurred = null;
      if (editing) {
        const response = await injuries.update(editing.id, payload);
        setRows((current) => current.map((row) => row.id === editing.id
          ? { ...response.data.injury, athlete_name: row.athlete_name, team_id: row.team_id }
          : row));
      } else {
        await injuries.create(payload);
        const response = await injuries.getAll({ ...filters, limit: 200 });
        setRows(response.data?.injuries || []);
      }
      setEditorOpen(false);
    } catch (requestError) {
      throw requestError.response?.data?.message || 'Could not save the injury record.';
    } finally {
      setSaving(false);
    }
  };

  const removeRecord = async (record) => {
    if (!window.confirm(`Delete the injury record for ${record.athlete_name || 'this athlete'}?`)) return;
    try {
      await injuries.remove(record.id);
      setRows((current) => current.filter((item) => item.id !== record.id));
    } catch (requestError) {
      setError(requestError.response?.data?.message || 'Could not delete the injury record.');
    }
  };

  if (loading && rows.length === 0) return <PageLoader />;

  return (
    <div>
      <PageHeader
        overline="Medical records"
        title="Injury history"
        subtitle="Review incident reports, assess injuries, and maintain medical records."
        actions={<button type="button" className="btn-primary" onClick={openNew}>Log new injury</button>}
      />
      {error && <Alert onDismiss={() => setError('')}>{error}</Alert>}
      {isAdmin && <MechanismCatalog mechanisms={mechanisms} onRefresh={refreshMechanisms} />}
      <div className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {stats.map((stat) => (
          <div key={stat.label} className="card">
            <p className="micro-label">{stat.label}</p>
            <p className="mt-1 text-2xl font-bold text-gray-900 dark:text-white">{stat.value}</p>
          </div>
        ))}
      </div>
      <section className="card mb-5">
        <h2 className="mb-4 text-sm font-semibold text-gray-900 dark:text-white">Filter injury records</h2>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label className="label" htmlFor="injury-team-filter">Team</label>
            <select id="injury-team-filter" className="input-field" value={filters.team_id} onChange={(event) => setFilter('team_id', event.target.value)}>
              <option value="">All teams</option>
              {teamOptions.map((team) => <option key={team.id} value={team.id}>{team.name}</option>)}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="injury-athlete-filter">Athlete</label>
            <select id="injury-athlete-filter" className="input-field" value={filters.athlete_id} onChange={(event) => setFilter('athlete_id', event.target.value)}>
              <option value="">All athletes</option>
              {visibleAthletes.map((athlete) => <option key={athlete.id} value={athlete.id}>{athlete.name} {athlete.surname}</option>)}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="injury-status-filter">Status</label>
            <select id="injury-status-filter" className="input-field" value={filters.status} onChange={(event) => setFilter('status', event.target.value)}>
              <option value="all">All statuses</option>
              <option value="active">Active</option>
              <option value="recovered">Recovered</option>
            </select>
          </div>
          <div>
            <label className="label" htmlFor="injury-severity-filter">Severity</label>
            <select id="injury-severity-filter" className="input-field" value={filters.severity} onChange={(event) => setFilter('severity', event.target.value)}>
              <option value="all">All severities</option>
              <option value="unassessed">Unassessed</option>
              <option value="mild">Mild</option>
              <option value="moderate">Moderate</option>
              <option value="severe">Severe</option>
            </select>
          </div>
          <div>
            <label className="label" htmlFor="injury-body-filter">Body part</label>
            <select id="injury-body-filter" className="input-field" value={filters.body_part} onChange={(event) => setFilter('body_part', event.target.value)}>
              <option value="all">All body parts</option>
              {bodyParts.map((part) => <option key={part} value={part}>{part}</option>)}
            </select>
          </div>
        </div>
      </section>
      {loading ? <PageLoader label="Loading injury history…" /> : rows.length === 0 ? (
        <div className="card"><EmptyState icon="＋" title="No injury records found" message="Reports matching the selected filters will appear here." /></div>
      ) : (
        <div className="space-y-3">
          {rows.map((record) => (
            <article key={record.id} className="card">
              <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-base font-semibold text-gray-900 dark:text-white">{record.injury_type}</h2>
                    <span className={record.status === 'active' ? 'badge-orange' : 'badge-green'}>{record.status}</span>
                    <span className={record.severity === 'severe' ? 'badge-red' : record.severity === 'unassessed' ? 'badge-gray' : 'badge-accent'}>{record.severity}</span>
                  </div>
                  <p className="mt-1 text-sm font-medium text-gray-700 dark:text-gray-300">
                    {record.athlete_name || 'Athlete'}{record.team_name ? ` · ${record.team_name}` : ''}
                  </p>
                  <dl className="mt-3 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2 xl:grid-cols-3">
                    <div><dt className="text-xs text-gray-500">Body part / side</dt><dd className="text-gray-800 dark:text-gray-200">{record.body_part || 'Not assessed'}{record.side ? ` (${record.side})` : ''}</dd></div>
                    <div><dt className="text-xs text-gray-500">Occurred / reported</dt><dd className="text-gray-800 dark:text-gray-200">{record.date_occurred || '-'} / {record.date_reported || '-'}</dd></div>
                    <div><dt className="text-xs text-gray-500">Context / mechanism</dt><dd className="text-gray-800 dark:text-gray-200">{record.injury_context_other || record.injury_context || '-'} · {record.mechanism || '-'}</dd></div>
                    {record.symptoms && <div><dt className="text-xs text-gray-500">Symptoms</dt><dd className="whitespace-pre-wrap text-gray-800 dark:text-gray-200">{record.symptoms}</dd></div>}
                    {record.diagnosis && <div><dt className="text-xs text-gray-500">Diagnosis</dt><dd className="whitespace-pre-wrap text-gray-800 dark:text-gray-200">{record.diagnosis}</dd></div>}
                    {record.clearance_notes && <div><dt className="text-xs text-gray-500">Clearance notes</dt><dd className="whitespace-pre-wrap text-gray-800 dark:text-gray-200">{record.clearance_notes}</dd></div>}
                  </dl>
                </div>
                <div className="flex shrink-0 gap-2">
                  <button type="button" className="btn-secondary" onClick={() => openEdit(record)}>View / assess</button>
                  <button type="button" className="btn-ghost !text-red-600 dark:!text-red-400" onClick={() => removeRecord(record)}>Delete</button>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
      <Modal open={editorOpen} onClose={() => setEditorOpen(false)} title={editing ? 'Assess / edit injury' : 'Log new injury'} wide>
        <InjuryEditor
          athletes={athleteOptions}
          mechanisms={mechanisms}
          form={form}
          setForm={setForm}
          onSubmit={saveRecord}
          saving={saving}
          onCancel={() => setEditorOpen(false)}
        />
      </Modal>
    </div>
  );
}

export default Injuries;
