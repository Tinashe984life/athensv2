import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { athletes } from '../services/athletes';
import { workload } from '../services/workload';
import { Alert, PageHeader, PageLoader } from './ui';

function todayString() {
  return new Date().toISOString().slice(0, 10);
}

function getName(athlete) {
  return `${athlete.user?.name || ''} ${athlete.user?.surname || ''}`.trim() || 'Athlete';
}

const Monotony = ({ user }) => {
  const isStaff = user.role === 'coach' || user.role === 'admin';
  const [athleteList, setAthleteList] = useState([]);
  const [athleteId, setAthleteId] = useState('');
  const [date, setDate] = useState(todayString);
  const [result, setResult] = useState(null);
  const [loadingProfiles, setLoadingProfiles] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    athletes.getAll()
      .then((response) => {
        if (cancelled) return;
        const list = response.data?.athletes || [];
        setAthleteList(list);
        setAthleteId(list[0]?.id || '');
      })
      .catch((requestError) => {
        if (!cancelled) setError(requestError.response?.data?.message || 'Could not load athletes.');
      })
      .finally(() => {
        if (!cancelled) setLoadingProfiles(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!athleteId) return undefined;
    let cancelled = false;
    const load = async () => {
      setLoading(true);
      setError('');
      try {
        const response = await workload.getMonotony(athleteId, date);
        if (cancelled) return;
        if (!response.success) throw new Error(response.message || 'Could not calculate monotony.');
        setResult(response);
      } catch (requestError) {
        if (!cancelled) setError(requestError.message || 'Could not calculate monotony.');
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    load();
    return () => {
      cancelled = true;
    };
  }, [athleteId, date]);

  const chartData = useMemo(() => {
    if (!result?.daily_loads) return [];
    const finalDate = new Date(`${result.date}T00:00:00`);
    return result.daily_loads.map((load, index) => {
      const day = new Date(finalDate);
      day.setDate(finalDate.getDate() - (result.daily_loads.length - index - 1));
      return {
        day: day.toLocaleDateString(undefined, { day: 'numeric', month: 'short' }),
        load,
      };
    });
  }, [result]);

  if (loadingProfiles) return <PageLoader />;

  return (
    <div>
      <PageHeader
        title="Training monotony"
        subtitle="A separate view of daily workload consistency over the selected seven-day period."
        actions={<Link className="btn-secondary" to="/dashboard/workload">Workload dashboard</Link>}
      />
      {error && <Alert type="error">{error}</Alert>}

      <div className={`mb-6 grid gap-4 ${isStaff ? 'sm:grid-cols-2' : 'sm:grid-cols-1'}`}>
        {isStaff && (
          <div>
            <label className="label" htmlFor="monotony-athlete">Athlete</label>
            <select id="monotony-athlete" className="input-field" value={athleteId} onChange={(event) => setAthleteId(event.target.value)}>
              <option value="">Select an athlete</option>
              {athleteList.map((athlete) => <option key={athlete.id} value={athlete.id}>{getName(athlete)}</option>)}
            </select>
          </div>
        )}
        <div>
          <label className="label" htmlFor="monotony-date">End date</label>
          <input id="monotony-date" className="input-field" type="date" value={date} onChange={(event) => setDate(event.target.value)} />
        </div>
      </div>

      {!athleteId ? (
        <div className="card p-6 text-sm text-gray-500 dark:text-gray-400">
          {isStaff ? 'No athletes are available.' : 'No athlete profile is linked to your account.'}
        </div>
      ) : loading ? (
        <PageLoader />
      ) : result ? (
        <>
          <div className="mb-6 grid gap-4 sm:grid-cols-3">
            <div className="card">
              <p className="micro-label">Athlete</p>
              <p className="mt-2 text-xl font-bold text-gray-900 dark:text-white">
                {getName(athleteList.find((athlete) => athlete.id === athleteId) || {})}
              </p>
            </div>
            <div className="card">
              <p className="micro-label">Monotony</p>
              <p className="mt-2 text-xl font-bold text-gray-900 dark:text-white">
                {result.monotony == null
                  ? result.data_status === 'zero_variability' ? 'Undefined' : 'Insufficient data'
                  : result.monotony}
              </p>
            </div>
            <div className="card">
              <p className="micro-label">Mean daily load</p>
              <p className="mt-2 text-xl font-bold text-gray-900 dark:text-white">
                {result.average_daily_load == null ? 'Insufficient data' : `${result.average_daily_load} AU`}
              </p>
            </div>
          </div>

          <section className="card">
            <h2 className="font-semibold text-gray-900 dark:text-white">Daily workload · seven calendar days</h2>
            <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
              Monotony = mean daily sRPE load divided by the population standard deviation of daily load.
              All seven dates must have a check-in or session record; days without a session count as zero load.
            </p>
            <div className="mt-4 h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#9ca3af" opacity={0.25} />
                  <XAxis dataKey="day" />
                  <YAxis />
                  <Tooltip />
                  <Bar dataKey="load" name="Load (AU)" fill="#6366f1" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            {result.data_status === 'insufficient_data' && (
              <p className="mt-3 text-sm text-amber-700 dark:text-amber-300">
                Only {result.available_history_days} of {result.required_history_days} days are tracked for this period.
              </p>
            )}
            {result.data_status === 'zero_variability' && (
              <p className="mt-3 text-sm text-gray-500 dark:text-gray-400">
                Monotony is undefined when daily loads have no variation.
              </p>
            )}
          </section>
        </>
      ) : null}
    </div>
  );
};

export default Monotony;
