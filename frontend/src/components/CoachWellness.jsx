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
import { teams } from '../services/athletes';
import { dashboard } from '../services/dashboard';
import { Alert, PageHeader, PageLoader } from './ui';

function dateString(date) {
  return date.toISOString().slice(0, 10);
}

function initialFilters() {
  const end = new Date();
  const start = new Date(end);
  start.setDate(start.getDate() - 6);
  return { team_id: '', sport: '', position: '', start_date: dateString(start), end_date: dateString(end) };
}

function flagClass(flag) {
  if (flag === 'red') return 'badge-red';
  if (flag === 'yellow') return 'badge-amber';
  return 'badge-green';
}

function formatLastUpdate(value) {
  if (!value) return 'Never';
  return new Date(value).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
}

const CoachWellness = () => {
  const [filters, setFilters] = useState(initialFilters);
  const [teamList, setTeamList] = useState([]);
  const [teamsOverview, setTeamsOverview] = useState([]);
  const [availableSports, setAvailableSports] = useState([]);
  const [availablePositions, setAvailablePositions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    teams
      .getAll()
      .then((response) => {
        if (!cancelled) setTeamList(response.data?.teams || []);
      })
      .catch((requestError) => {
        if (!cancelled) setError(requestError.response?.data?.message || 'Could not load your teams.');
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      setLoading(true);
      setError('');
      try {
        const response = await dashboard.getTeamWellness(filters);
        if (cancelled) return;
        setTeamsOverview(response.data?.teams || []);
        setAvailableSports(response.data?.filters?.available_sports || []);
        setAvailablePositions(response.data?.filters?.available_positions || []);
      } catch (requestError) {
        if (!cancelled) {
          setError(requestError.response?.data?.message || 'Could not load the wellness dashboard.');
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    load();
    return () => {
      cancelled = true;
    };
  }, [filters]);

  const athletes = useMemo(
    () => teamsOverview.flatMap((team) => team.athletes.map((athlete) => ({ ...athlete, team_name: team.team_name }))),
    [teamsOverview]
  );
  const flagDistribution = useMemo(
    () => teamsOverview.map((team) => ({
      team: team.team_name,
      red: team.flag_distribution.red,
      yellow: team.flag_distribution.yellow,
      green: team.flag_distribution.green,
    })),
    [teamsOverview]
  );

  const updateFilter = (event) => {
    const { name, value } = event.target;
    setFilters((current) => ({ ...current, [name]: value }));
  };

  return (
    <div>
      <PageHeader
        title="Coach Wellness Dashboard"
        subtitle="Daily check-in compliance, athlete readiness, and configurable risk flags."
      />
      {error && <Alert type="error">{error}</Alert>}

      <section className="card mb-8">
        <h2 className="mb-4 text-sm font-semibold text-gray-900 dark:text-white">Filters</h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label className="label" htmlFor="wellness-team-filter">Team</label>
            <select id="wellness-team-filter" name="team_id" value={filters.team_id} onChange={updateFilter} className="input-field">
              <option value="">All teams</option>
              {teamList.map((team) => <option key={team.id} value={team.id}>{team.name}</option>)}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="wellness-sport-filter">Sport</label>
            <select id="wellness-sport-filter" name="sport" value={filters.sport} onChange={updateFilter} className="input-field">
              <option value="">All sports</option>
              {availableSports.map((sport) => <option key={sport} value={sport}>{sport}</option>)}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="wellness-position-filter">Position</label>
            <select id="wellness-position-filter" name="position" value={filters.position} onChange={updateFilter} className="input-field">
              <option value="">All positions</option>
              {availablePositions.map((position) => <option key={position} value={position}>{position}</option>)}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="wellness-start-date">From</label>
            <input id="wellness-start-date" type="date" name="start_date" value={filters.start_date} onChange={updateFilter} className="input-field" />
          </div>
          <div>
            <label className="label" htmlFor="wellness-end-date">To</label>
            <input id="wellness-end-date" type="date" name="end_date" value={filters.end_date} onChange={updateFilter} className="input-field" />
          </div>
        </div>
      </section>

      {loading ? <PageLoader /> : (
        <>
          <section className="mb-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {teamsOverview.map((team) => (
              <div key={team.team_id} className="card">
                <p className="micro-label">{team.team_name}{team.sport ? ` · ${team.sport}` : ''}</p>
                <p className="mt-2 text-3xl font-bold text-gray-900 dark:text-white">{team.compliance_rate}%</p>
                <p className="text-sm text-gray-500 dark:text-gray-400">
                  Check-in compliance · average readiness {team.avg_readiness || '-'}
                </p>
              </div>
            ))}
          </section>

          <section className="card mb-8">
            <h2 className="mb-4 text-lg font-semibold text-gray-900 dark:text-white">Flag distribution</h2>
            {flagDistribution.length === 0 ? (
              <p className="text-sm text-gray-500 dark:text-gray-400">No athletes match these filters.</p>
            ) : (
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={flagDistribution}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#9ca3af" opacity={0.25} />
                    <XAxis dataKey="team" tick={{ fill: '#6b7280', fontSize: 12 }} />
                    <YAxis allowDecimals={false} tick={{ fill: '#6b7280', fontSize: 12 }} />
                    <Tooltip />
                    <Bar dataKey="green" name="Green" stackId="flags" fill="#10b981" />
                    <Bar dataKey="yellow" name="Yellow" stackId="flags" fill="#f59e0b" />
                    <Bar dataKey="red" name="Red" stackId="flags" fill="#ef4444" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </section>

          <section>
            <h2 className="mb-3 text-lg font-semibold text-gray-900 dark:text-white">Athlete status</h2>
            {athletes.length === 0 ? (
              <div className="card py-8 text-center text-sm text-gray-500 dark:text-gray-400">
                No athletes match these filters.
              </div>
            ) : (
              <div className="card overflow-x-auto !p-0">
                <table className="table-base">
                  <thead>
                    <tr>
                      <th className="pl-6 pt-5">Athlete</th>
                      <th className="pt-5">Team / Position</th>
                      <th className="pt-5">Check-in</th>
                      <th className="pt-5">Readiness</th>
                      <th className="pt-5">7-day avg</th>
                      <th className="pt-5">ACWR</th>
                      <th className="pt-5">Last update</th>
                      <th className="pr-6 pt-5">Flag / action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {athletes.map((athlete) => (
                      <tr key={athlete.athlete_id}>
                        <td className="pl-6 font-medium text-gray-900 dark:text-white">{athlete.name}</td>
                        <td>{[athlete.team_name, athlete.position].filter(Boolean).join(' · ') || '-'}</td>
                        <td>{athlete.submitted_status === 'submitted' ? 'Submitted' : 'Not submitted'}</td>
                        <td>{athlete.today_readiness == null ? '-' : `${athlete.today_readiness}/10`}</td>
                        <td>{athlete.avg_readiness_7d == null ? '-' : `${athlete.avg_readiness_7d}/10`}</td>
                        <td>{athlete.acwr == null ? 'Insufficient data' : athlete.acwr}</td>
                        <td>{formatLastUpdate(athlete.last_update)}</td>
                        <td className="pr-6">
                          <div className="flex items-center gap-3">
                            <span className={flagClass(athlete.flag)}>{athlete.flag}</span>
                            <Link
                              to={`/dashboard/students/${athlete.athlete_id}`}
                              className="text-xs font-semibold text-accent-600 hover:text-accent-500 dark:text-accent-400"
                            >
                              View / Assess
                            </Link>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
};

export default CoachWellness;
