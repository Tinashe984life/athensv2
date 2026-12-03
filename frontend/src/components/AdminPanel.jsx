import React, { useEffect, useState } from 'react';
import { admin } from '../services/admin';
import { performance } from '../services/performance';
import { PageHeader, PageLoader, EmptyState, Modal, Alert, Avatar } from './ui';

const EMPTY_FORM = { name: '', surname: '', username: '', email: '', password: '', role: 'coach' };
const NORM_HEADERS = ['test_type', 'age_min', 'age_max', 'gender', 'sport', 'rating_label', 'threshold_value', 'direction'];
const MASTER_SHEET_FIELDS = [
  ['height', 'Standing height'],
  ['smm_kg', 'SMM (kg)'],
  ['stiff_arm_jump', 'Stiff-arm jump height'],
  ['stiff_arm_flight_time', 'Stiff-arm flight time'],
  ['cmj', 'CMJ height'],
  ['cmj_flight_time', 'CMJ flight time'],
  ['single_leg_jump_left', 'Single-leg CMJ left height'],
  ['single_leg_jump_left_flight_time', 'Single-leg CMJ left flight time'],
  ['single_leg_jump_right', 'Single-leg CMJ right height'],
  ['single_leg_jump_right_flight_time', 'Single-leg CMJ right flight time'],
  ['stiff_arm_peak_power_w_kg', 'Stiff-arm peak power (W/kg)'],
  ['cmj_peak_power_w_kg', 'CMJ peak power (W/kg)'],
  ['cmj_left_peak_power_w_kg', 'CMJ left peak power (W/kg)'],
  ['cmj_right_peak_power_w_kg', 'CMJ right peak power (W/kg)'],
  ['sit_and_reach', 'Flexibility'],
  ['dorsiflexion_left', 'Knee-to-wall left'],
  ['dorsiflexion_right', 'Knee-to-wall right'],
  ['y_balance_composite_left', 'Y-Balance left (%)'],
  ['y_balance_composite_right', 'Y-Balance right (%)'],
  ['sit_ups_1min', '1-minute sit-ups'],
  ['push_ups_1min', '1-minute push-ups'],
  ['illinois_agility_left', 'Illinois left (seconds)'],
  ['illinois_agility_right', 'Illinois right (seconds)'],
  ['sprint_10m', '10m sprint (seconds)'],
  ['sprint_40m', '40m sprint (seconds)'],
  ['beep_score', 'Beep score'],
  ['bleep_distance_run', 'Distance run (m)'],
  ['bleep_vo2max', 'VO2max'],
];

function parseCsv(text) {
  const rows = [];
  let row = [];
  let field = '';
  let quoted = false;
  for (let index = 0; index < text.length; index += 1) {
    const character = text[index];
    if (quoted && character === '"' && text[index + 1] === '"') {
      field += '"';
      index += 1;
    } else if (character === '"') {
      quoted = !quoted;
    } else if (character === ',' && !quoted) {
      row.push(field);
      field = '';
    } else if ((character === '\n' || character === '\r') && !quoted) {
      if (character === '\r' && text[index + 1] === '\n') index += 1;
      row.push(field);
      if (row.some((cell) => cell.trim())) rows.push(row);
      row = [];
      field = '';
    } else {
      field += character;
    }
  }
  if (quoted) throw new Error('The CSV has an unclosed quoted field.');
  row.push(field);
  if (row.some((cell) => cell.trim())) rows.push(row);
  if (rows.length < 2) throw new Error('The CSV must include a header and at least one norm row.');

  const headers = rows[0].map((header) => header.trim().toLowerCase());
  const missing = NORM_HEADERS.filter((header) => !headers.includes(header));
  if (missing.length) throw new Error(`Missing CSV columns: ${missing.join(', ')}.`);
  return rows.slice(1).map((cells, rowIndex) => {
    if (cells.length !== headers.length) throw new Error(`CSV row ${rowIndex + 2} has the wrong number of columns.`);
    return Object.fromEntries(headers.map((header, index) => [header, cells[index].trim()]));
  });
}

const ROLE_BADGES = {
  admin: 'badge-amber',
  coach: 'badge-accent',
  athlete: 'badge-gray',
};

const ROLE_LABELS = { admin: 'Admin', coach: 'Teacher / Coach', athlete: 'Student' };

const AdminPanel = ({ user }) => {
  const [loading, setLoading] = useState(true);
  const [users, setUsers] = useState([]);
  const [roleFilter, setRoleFilter] = useState('');
  const [query, setQuery] = useState('');
  const [message, setMessage] = useState(null);

  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [confirmDeleteUser, setConfirmDeleteUser] = useState(null);
  const [exporting, setExporting] = useState('');
  const [normFileName, setNormFileName] = useState('');
  const [normRows, setNormRows] = useState([]);
  const [normError, setNormError] = useState('');
  const [normBusy, setNormBusy] = useState(false);
  const [masterSheetFile, setMasterSheetFile] = useState(null);
  const [masterSheetPreview, setMasterSheetPreview] = useState(null);
  const [masterSheetError, setMasterSheetError] = useState('');
  const [masterSheetBusy, setMasterSheetBusy] = useState(false);

  const load = async () => {
    setLoading(true);
    const res = await admin.getUsers();
    if (res.success) setUsers(res.users || []);
    setLoading(false);
  };

  useEffect(() => {
    load();
  }, []);

  const filtered = users.filter((u) => {
    const q = query.trim().toLowerCase();
    const matchesQuery =
      !q || `${u.name} ${u.surname}`.toLowerCase().includes(q) || (u.username || '').toLowerCase().includes(q);
    return matchesQuery && (!roleFilter || u.role === roleFilter);
  });

  const handleCreate = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError('');
    const payload = Object.fromEntries(Object.entries(form).filter(([, v]) => v !== ''));
    const res = await admin.createUser(payload);
    setSaving(false);
    if (res.success) {
      setShowCreate(false);
      setForm(EMPTY_FORM);
      setMessage({ type: 'success', text: `Account created for ${payload.name} ${payload.surname}.` });
      load();
    } else {
      setError(res.message || 'Failed to create user.');
    }
  };

  const handleDelete = async () => {
    const res = await admin.deleteUser(confirmDeleteUser.id);
    setConfirmDeleteUser(null);
    if (res.success) {
      setMessage({ type: 'success', text: 'User removed.' });
      load();
    } else {
      setMessage({ type: 'error', text: res.message || 'Failed to remove user.' });
    }
  };

  const downloadBlob = (blob, filename) => {
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    window.URL.revokeObjectURL(url);
  };

  const handleExport = async (type) => {
    setExporting(type);
    try {
      const res = await admin.exportCsv(type);
      if (res.data) downloadBlob(res.data, `${type}-export.csv`);
    } finally {
      setExporting('');
    }
  };

  const handleDbDownload = async () => {
    setExporting('db');
    try {
      const res = await admin.downloadDatabase();
      if (res.data) downloadBlob(res.data, 'herpace-backup.db');
    } finally {
      setExporting('');
    }
  };

  const handleNormFile = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    setNormError('');
    setNormRows([]);
    setNormFileName(file.name);
    try {
      const rows = parseCsv(await file.text());
      setNormRows(rows);
    } catch (parseError) {
      setNormError(parseError.message || 'Could not read the norms CSV.');
    }
  };

  const handleNormImport = async () => {
    setNormBusy(true);
    setNormError('');
    try {
      const response = await performance.importNorms(normRows);
      setMessage({ type: 'success', text: `Imported ${response.data?.imported || 0} norm rows.` });
      setNormRows([]);
      setNormFileName('');
    } catch (requestError) {
      setNormError(requestError.response?.data?.message || 'Could not import performance norms.');
    } finally {
      setNormBusy(false);
    }
  };

  const handleMasterSheetFile = (event) => {
    const file = event.target.files?.[0] || null;
    event.target.value = '';
    setMasterSheetError('');
    setMasterSheetPreview(null);
    if (file && !file.name.toLowerCase().endsWith('.xlsx')) {
      setMasterSheetFile(null);
      setMasterSheetError('Choose an .xlsx workbook.');
      return;
    }
    setMasterSheetFile(file);
  };

  const handleMasterSheetPreview = async () => {
    if (!masterSheetFile) return;
    setMasterSheetBusy(true);
    setMasterSheetError('');
    try {
      const response = await performance.previewMasterSheet(masterSheetFile);
      setMasterSheetPreview(response.data);
    } catch (requestError) {
      setMasterSheetError(requestError.response?.data?.message || 'Could not preview the master-sheet workbook.');
    } finally {
      setMasterSheetBusy(false);
    }
  };

  const handleMasterSheetCommit = async () => {
    if (!masterSheetFile || !masterSheetPreview?.valid_count) return;
    setMasterSheetBusy(true);
    setMasterSheetError('');
    try {
      const response = await performance.commitMasterSheet(masterSheetFile);
      const skipped = (response.data?.error_count || 0) + (response.data?.already_imported_count || 0);
      setMessage({
        type: 'success',
        text: `Imported ${response.data?.imported || 0} performance rows${skipped ? `; ${skipped} rows were skipped` : ''}.`,
      });
      setMasterSheetPreview(null);
      setMasterSheetFile(null);
    } catch (requestError) {
      setMasterSheetError(requestError.response?.data?.message || 'Could not import the master-sheet workbook.');
    } finally {
      setMasterSheetBusy(false);
    }
  };

  if (loading) return <PageLoader />;

  return (
    <div>
      <PageHeader
        title="Admin"
        subtitle="Manage user accounts and export school data."
        actions={
          <button onClick={() => setShowCreate(true)} className="btn-primary">
            + Create account
          </button>
        }
      />

      {message && (
        <Alert type={message.type === 'success' ? 'success' : 'error'} onDismiss={() => setMessage(null)}>
          {message.text}
        </Alert>
      )}

      {/* Users */}
      <div className="mb-5 flex flex-col gap-3 sm:flex-row">
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search by name or username…"
          className="input-field sm:max-w-xs"
          aria-label="Search users"
        />
        <select
          value={roleFilter}
          onChange={(e) => setRoleFilter(e.target.value)}
          className="input-field sm:max-w-[12rem]"
          aria-label="Filter by role"
        >
          <option value="">All roles</option>
          <option value="admin">Admins</option>
          <option value="coach">Teachers / Coaches</option>
          <option value="athlete">Students</option>
        </select>
      </div>

      {filtered.length === 0 ? (
        <EmptyState icon="👤" title="No users found" message="Try a different search or filter." />
      ) : (
        <div className="card overflow-x-auto !p-0">
          <table className="table-base">
            <thead>
              <tr>
                <th className="pl-6 pt-5">User</th>
                <th className="pt-5">Username</th>
                <th className="pt-5">Email</th>
                <th className="pt-5">Role</th>
                <th className="pr-6 pt-5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((u) => (
                <tr key={u.id}>
                  <td className="pl-6">
                    <div className="flex items-center gap-3">
                      <Avatar name={u.name} surname={u.surname} src={u.avatar_url} size="sm" />
                      <span className="font-medium text-gray-900 dark:text-white">
                        {u.name} {u.surname}
                      </span>
                    </div>
                  </td>
                  <td className="font-mono text-xs">{u.username}</td>
                  <td>{u.email || '-'}</td>
                  <td>
                    <span className={ROLE_BADGES[u.role] || 'badge-gray'}>{ROLE_LABELS[u.role] || u.role}</span>
                  </td>
                  <td className="pr-6 text-right">
                    {u.id !== user.id && (
                      <button
                        onClick={() => setConfirmDeleteUser(u)}
                        className="btn-ghost !px-2 !py-1 !text-xs !text-red-500"
                      >
                        Remove
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Data export */}
      <h2 className="mb-3 mt-10 text-sm font-semibold uppercase tracking-wide text-gray-500 dark:text-gray-400">
        Data export
      </h2>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          ['users', '👤 Users CSV'],
          ['athletes', '🧑‍🎓 Students CSV'],
          ['teams', '🏆 Teams CSV'],
        ].map(([type, label]) => (
          <button key={type} onClick={() => handleExport(type)} disabled={exporting === type} className="btn-secondary">
            {exporting === type ? 'Exporting…' : label}
          </button>
        ))}
        <button onClick={handleDbDownload} disabled={exporting === 'db'} className="btn-secondary">
          {exporting === 'db' ? 'Preparing…' : '💾 Database backup'}
        </button>
      </div>

      <section className="card mt-10">
        <h2 className="text-lg font-semibold text-gray-900 dark:text-white">Performance norms import</h2>
        <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
          Import only verified thresholds. The app does not bundle or infer norm values. CSV columns:
          {' '}{NORM_HEADERS.join(', ')}.
        </p>
        {normError && <div className="mt-4"><Alert onDismiss={() => setNormError('')}>{normError}</Alert></div>}
        <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center">
          <input type="file" accept=".csv,text/csv" className="input-field" aria-label="Upload performance norms CSV" onChange={handleNormFile} />
          {normRows.length > 0 && (
            <button type="button" className="btn-primary" disabled={normBusy} onClick={handleNormImport}>
              {normBusy ? 'Importing…' : `Import ${normRows.length} norm rows`}
            </button>
          )}
        </div>
        {normFileName && <p className="mt-2 text-xs text-gray-500">Selected: {normFileName}</p>}
        {normRows.length > 0 && (
          <div className="mt-4 overflow-x-auto">
            <p className="mb-2 text-sm font-medium text-gray-700 dark:text-gray-300">Preview (first 5 rows of {normRows.length})</p>
            <table className="table-base">
              <thead><tr>{NORM_HEADERS.map((header) => <th key={header}>{header}</th>)}</tr></thead>
              <tbody>
                {normRows.slice(0, 5).map((row, index) => (
                  <tr key={`${row.test_type}-${row.rating_label}-${index}`}>
                    {NORM_HEADERS.map((header) => <td key={header}>{row[header] || '-'}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="card mt-6">
        <h2 className="text-lg font-semibold text-gray-900 dark:text-white">H-SS master-sheet import</h2>
        <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
          Upload an .xlsx file to match existing athletes by ID or exact name, validate the specified result columns,
          and preview row-level errors. Valid rows can be committed; invalid rows are skipped.
        </p>
        {masterSheetError && <div className="mt-4"><Alert onDismiss={() => setMasterSheetError('')}>{masterSheetError}</Alert></div>}
        <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center">
          <input
            key={masterSheetFile?.name || 'master-sheet-file'}
            type="file"
            accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            className="input-field"
            aria-label="Upload H-SS master-sheet workbook"
            onChange={handleMasterSheetFile}
          />
          <button type="button" className="btn-secondary" disabled={!masterSheetFile || masterSheetBusy} onClick={handleMasterSheetPreview}>
            {masterSheetBusy && !masterSheetPreview ? 'Validating…' : 'Preview workbook'}
          </button>
          {masterSheetPreview?.valid_count > 0 && (
            <button type="button" className="btn-primary" disabled={masterSheetBusy} onClick={handleMasterSheetCommit}>
              {masterSheetBusy ? 'Importing…' : `Commit ${masterSheetPreview.valid_count} valid rows`}
            </button>
          )}
        </div>
        {masterSheetFile && <p className="mt-2 text-xs text-gray-500 dark:text-gray-400">Selected: {masterSheetFile.name}</p>}
        {masterSheetPreview && (
          <>
            <div className="mt-4 flex flex-wrap gap-2 text-sm">
              <span className="badge-green">{masterSheetPreview.valid_count} valid</span>
              <span className="badge-red">{masterSheetPreview.error_count} with errors</span>
              <span className="badge-gray">{masterSheetPreview.already_imported_count} already imported</span>
            </div>
            {masterSheetPreview.error_count > 0 && (
              <p className="mt-3 text-sm text-amber-700 dark:text-amber-300">
                Review the errors before committing. Only valid rows will be imported.
              </p>
            )}
            <div className="mt-4 max-h-[34rem] overflow-auto rounded-lg border border-gray-200 dark:border-gray-700">
              <table className="table-base">
                <thead>
                  <tr>
                    <th>Sheet row</th>
                    <th>Athlete</th>
                    <th>Status</th>
                    <th>Date / term</th>
                    <th>Details</th>
                  </tr>
                </thead>
                <tbody>
                  {masterSheetPreview.rows.map((row) => {
                    const values = { ...row.measurements, ...row.master_sheet_metrics };
                    return (
                      <tr key={row.row_number}>
                        <td>{row.row_number}</td>
                        <td>{row.athlete_name || row.athlete_id || '-'}</td>
                        <td>
                          <span className={row.status === 'valid' ? 'badge-green' : row.status === 'error' ? 'badge-red' : 'badge-gray'}>
                            {row.status === 'already_imported' ? 'Already imported' : row.status === 'valid' ? 'Valid' : 'Needs attention'}
                          </span>
                        </td>
                        <td>{row.test_date || '-'}{row.term ? ` · Term ${row.term}` : ''}</td>
                        <td className="min-w-[18rem]">
                          {row.errors.length > 0 && (
                            <ul className="list-inside list-disc text-sm text-red-600 dark:text-red-400">
                              {row.errors.map((item) => <li key={item}>{item}</li>)}
                            </ul>
                          )}
                          {row.warnings.length > 0 && (
                            <ul className="list-inside list-disc text-sm text-amber-700 dark:text-amber-300">
                              {row.warnings.map((item) => <li key={item}>{item}</li>)}
                            </ul>
                          )}
                          {Object.keys(values).length > 0 && (
                            <details className="mt-1">
                              <summary className="cursor-pointer text-xs text-gray-500 dark:text-gray-400">View mapped measurements</summary>
                              <dl className="mt-2 grid grid-cols-2 gap-x-3 gap-y-1 text-xs">
                                {MASTER_SHEET_FIELDS.filter(([field]) => values[field] != null).map(([field, label]) => (
                                  <React.Fragment key={field}>
                                    <dt className="text-gray-500 dark:text-gray-400">{label}</dt>
                                    <dd>{values[field]}</dd>
                                  </React.Fragment>
                                ))}
                              </dl>
                            </details>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>

      {/* Create user modal */}
      <Modal
        open={showCreate}
        onClose={() => {
          setShowCreate(false);
          setError('');
        }}
        title="Create an account"
      >
        <form onSubmit={handleCreate} className="space-y-4">
          {error && <Alert onDismiss={() => setError('')}>{error}</Alert>}
          <div>
            <label className="label">Role *</label>
            <select
              value={form.role}
              onChange={(e) => setForm((p) => ({ ...p, role: e.target.value }))}
              className="input-field"
            >
              <option value="coach">Teacher / Coach</option>
              <option value="athlete">Student</option>
              <option value="admin">Admin</option>
            </select>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="label">First name *</label>
              <input
                value={form.name}
                onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))}
                className="input-field"
                required
              />
            </div>
            <div>
              <label className="label">Surname *</label>
              <input
                value={form.surname}
                onChange={(e) => setForm((p) => ({ ...p, surname: e.target.value }))}
                className="input-field"
                required
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="label">
                Username <span className="font-normal text-gray-400">(auto if blank)</span>
              </label>
              <input
                value={form.username}
                onChange={(e) => setForm((p) => ({ ...p, username: e.target.value }))}
                className="input-field"
              />
            </div>
            <div>
              <label className="label">
                Password <span className="font-normal text-gray-400">(default if blank)</span>
              </label>
              <input
                type="text"
                value={form.password}
                onChange={(e) => setForm((p) => ({ ...p, password: e.target.value }))}
                className="input-field"
              />
            </div>
          </div>
          <div>
            <label className="label">Email</label>
            <input
              type="email"
              value={form.email}
              onChange={(e) => setForm((p) => ({ ...p, email: e.target.value }))}
              className="input-field"
            />
          </div>
          <button type="submit" disabled={saving} className="btn-primary w-full">
            {saving ? 'Creating…' : 'Create account'}
          </button>
        </form>
      </Modal>

      {/* Delete confirmation */}
      <Modal open={!!confirmDeleteUser} onClose={() => setConfirmDeleteUser(null)} title="Remove user?">
        <p className="mb-5 text-sm text-gray-600 dark:text-gray-400">
          This permanently removes{' '}
          <span className="font-semibold text-gray-900 dark:text-white">
            {confirmDeleteUser?.name} {confirmDeleteUser?.surname}
          </span>{' '}
          and their account. This cannot be undone.
        </p>
        <div className="flex gap-3">
          <button onClick={() => setConfirmDeleteUser(null)} className="btn-secondary flex-1">
            Cancel
          </button>
          <button onClick={handleDelete} className="btn-danger flex-1">
            Remove user
          </button>
        </div>
      </Modal>
    </div>
  );
};

export default AdminPanel;
