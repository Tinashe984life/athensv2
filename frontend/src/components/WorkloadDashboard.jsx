import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { athletes, teams } from '../services/athletes';
import { workload } from '../services/workload';
import { Alert, PageHeader, PageLoader } from './ui';

const DAY_RANGE = 30;

function formatNumber(value, digits = 1) {
  return value == null ? 'Insufficient data' : Number(value).toFixed(digits);
}

function formatDate(value) {
  if (!value) return '-';
  return new Date(`${value}T00:00:00`).toLocaleDateString(undefined, { day: 'numeric', month: 'short' });
}

function fullName(athlete) {
  return `${athlete.user?.name || ''} ${athlete.user?.surname || ''}`.trim() || 'Athlete';
}

const WorkloadDashboard = ({ user }) => {
  const isStaff = user.role === 'coach' || user.role === 'admin';
  const [loadingProfiles, setLoadingProfiles] = useState(true);
  const [loadingData, setLoadingData] = useState(false);
  const [athleteList, setAthleteList] = useState([]);
  const [teamList, setTeamList] = useState([]);
  const [selectedAthleteId, setSelectedAthleteId] = useState('');
  const [selectedTeamId, setSelectedTeamId] = useState('');
  const [individual, setIndividual] = useState(null);
  const [trends, setTrends] = useState(null);
  const [teamSummary, setTeamSummary] = useState(null);
  const [teamTrend, setTeamTrend] = useState([]);
  const [thresholds, setThresholds] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    const loadProfiles = async () => {
      try {
        const requests = [athletes.getAll()];
        if (isStaff) requests.push(teams.getAll());
        const [athleteResponse, teamResponse] = await Promise.all(requests);
        if (cancelled) return;
        const list = athleteResponse.data?.athletes || [];
        const teamOptions = teamResponse?.data?.teams || [];
        setAthleteList(list);
        setTeamList(teamOptions);
        if (isStaff) {
          setSelectedTeamId(teamOptions[0]?.id || '');
          setSelectedAthleteId(list.find((athlete) => athlete.team_id === teamOptions[0]?.id)?.id || list[0]?.id || '');
        } else {
          setSelectedAthleteId(list[0]?.id || '');
        }
      } catch (requestError) {
        if (!cancelled) setError(requestError.response?.data?.message || 'Could not load workload profiles.');
      } finally {
        if (!cancelled) setLoadingProfiles(false);
      }
    };
    loadProfiles();
    return () => {
      cancelled = true;
    };
  }, [isStaff]);

  const filteredAthletes = useMemo(
    () => athleteList.filter((athlete) => !selectedTeamId || athlete.team_id === selectedTeamId),
    [athleteList, selectedTeamId]
  );
  const selectedAthlete = athleteList.find((athlete) => athlete.id === selectedAthleteId);

  useEffect(() => {
    if (selectedAthleteId && !filteredAthletes.some((athlete) => athlete.id === selectedAthleteId)) {
      setSelectedAthleteId(filteredAthletes[0]?.id || '');
    }
  }, [filteredAthletes, selectedAthleteId]);

  useEffect(() => {
    if (!selectedAthleteId) return undefined;
    let cancelled = false;
    const loadWorkload = async () => {
      setLoadingData(true);
      setError('');
      try {
        const requests = [
          workload.calculateACWR(selectedAthleteId),
          workload.getWorkloadTrends(selectedAthleteId, { days: DAY_RANGE }),
        ];
        if (isStaff && selectedTeamId) {
          requests.push(
            workload.calculateTeamACWR(selectedTeamId),
            workload.getTeamACWRTrends(selectedTeamId, { days: DAY_RANGE })
          );
        }
        const [acwrResponse, trendResponse, teamResponse, teamTrendResponse] = await Promise.all(requests);
        if (cancelled) return;
        if (!acwrResponse.success) throw new Error(acwrResponse.message || 'Could not calculate athlete ACWR.');
        if (!trendResponse.success) throw new Error(trendResponse.message || 'Could not load athlete workload trends.');
        setIndividual(acwrResponse);
        setTrends(trendResponse);
        setThresholds(acwrResponse.thresholds || teamResponse?.thresholds || null);
        setTeamSummary(teamResponse || null);
        setTeamTrend(teamTrendResponse?.series || []);
        if (teamResponse && !teamResponse.success) {
          throw new Error(teamResponse.message || 'Could not calculate team ACWR.');
        }
        if (teamTrendResponse && !teamTrendResponse.success) {
          throw new Error(teamTrendResponse.message || 'Could not load team ACWR trends.');
        }
      } catch (requestError) {
        if (!cancelled) setError(requestError.message || 'Could not load workload information.');
      } finally {
        if (!cancelled) setLoadingData(false);
      }
    };
    loadWorkload();
    return () => {
      cancelled = true;
    };
  }, [isStaff, selectedAthleteId, selectedTeamId]);

  const trendRows = useMemo(() => {
    const dates = trends?.trends?.dates || [];
    return dates.map((date, index) => ({
      date,
      day: formatDate(date),
      acute: trends.trends.acute_workload[index],
      chronic: trends.trends.chronic_workload[index],
      acwr: trends.trends.acwr_values[index],
    }));
  }, [trends]);

  const recentSessions = useMemo(
    () => (trends?.daily_workloads || [])
      .flatMap((day) => day.sessions.map((session) => ({ ...session, date: day.date })))
      .sort((left, right) => right.date.localeCompare(left.date))
      .slice(0, 10),
    [trends]
  );

  const changeTeam = (teamId) => {
    setSelectedTeamId(teamId);
    const firstAthlete = athleteList.find((athlete) => athlete.team_id === teamId);
    setSelectedAthleteId(firstAthlete?.id || '');
  };

  if (loadingProfiles) return <PageLoader />;

  return (
    <div>
      <PageHeader
        title="Workload & ACWR"
        subtitle="Daily session load, acute-to-chronic workload ratio and sport breakdown."
        actions={<Link className="btn-secondary" to="/dashboard/monotony">Training monotony</Link>}
      />
      {error && <Alert type="error">{error}</Alert>}

      {isStaff && (
        <div className="card mb-6 grid gap-4 sm:grid-cols-2">
          <div>
            <label className="label" htmlFor="workload-team">Team</label>
            <select id="workload-team" className="input-field" value={selectedTeamId} onChange={(event) => changeTeam(event.target.value)}>
              <option value="">Select a team</option>
              {teamList.map((team) => <option key={team.id} value={team.id}>{team.name}</option>)}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="workload-athlete">Athlete</label>
            <select
              id="workload-athlete"
              className="input-field"
              value={selectedAthleteId}
              onChange={(event) => setSelectedAthleteId(event.target.value)}
            >
              <option value="">Select an athlete</option>
              {filteredAthletes.map((athlete) => <option key={athlete.id} value={athlete.id}>{fullName(athlete)}</option>)}
            </select>
          </div>
        </div>
      )}

      {!selectedAthleteId ? (
        <div className="card p-6 text-sm text-gray-500 dark:text-gray-400">
          {isStaff ? 'Select a team with athletes to view workload.' : 'No athlete profile is linked to your account.'}
        </div>
      ) : loadingData ? (
        <PageLoader />
      ) : (
        <>
          <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              ['Athlete', selectedAthlete ? fullName(selectedAthlete) : '-'],
              ['ACWR', formatNumber(individual?.acwr, 2)],
              ['Acute · last 7 days', `${formatNumber(individual?.acute_workload)} AU`],
              ['Chronic · prior 4 weeks', `${formatNumber(individual?.chronic_workload)} AU / week`],
            ].map(([label, value]) => (
              <div key={label} className="card">
                <p className="micro-label">{label}</p>
                <p className="mt-2 text-xl font-bold text-gray-900 dark:text-white">{value}</p>
              </div>
            ))}
          </div>

          <div className="card mb-6">
            <div className="mb-4">
              <h2 className="font-semibold text-gray-900 dark:text-white">Athlete ACWR trend</h2>
              <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
                Acute load is the sum of the last 7 days; chronic load is the mean of the prior four weekly totals.
                Data is shown only when all 35 days are tracked and chronic load is non-zero.
              </p>
            </div>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trendRows} margin={{ top: 8, right: 16, bottom: 0, left: -12 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#9ca3af" opacity={0.25} />
                  <XAxis dataKey="day" minTickGap={20} />
                  <YAxis domain={[0, 'auto']} />
                  <Tooltip />
                  {thresholds && (
                    <>
                      <ReferenceLine y={thresholds.undertraining_upper_bound} stroke="#f59e0b" strokeDasharray="4 4" />
                      <ReferenceLine y={thresholds.sweet_spot_upper_bound} stroke="#f59e0b" strokeDasharray="4 4" />
                      <ReferenceLine y={thresholds.overtraining_lower_bound} stroke="#ef4444" strokeDasharray="4 4" />
                    </>
                  )}
                  <Line type="monotone" dataKey="acwr" name="ACWR" stroke="#6366f1" strokeWidth={2} dot={false} connectNulls={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
            <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-gray-500 dark:text-gray-400">
              <span>Undertraining: &lt; {thresholds?.undertraining_upper_bound ?? 0.8}</span>
              <span>Sweet spot: {thresholds?.undertraining_upper_bound ?? 0.8}–{thresholds?.sweet_spot_upper_bound ?? 1.3}</span>
              <span>Caution: &gt; {thresholds?.sweet_spot_upper_bound ?? 1.3}–{thresholds?.overtraining_lower_bound ?? 1.5}</span>
              <span>Overtraining: &gt; {thresholds?.overtraining_lower_bound ?? 1.5}</span>
            </div>
          </div>

          <div className="mb-6 grid gap-6 lg:grid-cols-2">
            <section className="card">
              <h2 className="mb-4 font-semibold text-gray-900 dark:text-white">Acute and chronic workload</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={trendRows}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#9ca3af" opacity={0.25} />
                    <XAxis dataKey="day" minTickGap={20} />
                    <YAxis />
                    <Tooltip />
                    <Line type="monotone" dataKey="acute" name="Acute (AU)" stroke="#f97316" dot={false} />
                    <Line type="monotone" dataKey="chronic" name="Chronic (AU/week)" stroke="#0ea5e9" dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </section>
            <section className="card">
              <h2 className="mb-4 font-semibold text-gray-900 dark:text-white">Sport breakdown · last 30 days</h2>
              {(trends?.sport_breakdown || []).length === 0 ? (
                <p className="text-sm text-gray-500 dark:text-gray-400">No workload sessions in this period.</p>
              ) : (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={trends.sport_breakdown} layout="vertical" margin={{ left: 12, right: 12 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#9ca3af" opacity={0.25} />
                      <XAxis type="number" />
                      <YAxis type="category" dataKey="sport" width={120} />
                      <Tooltip />
                      <Bar dataKey="workload" name="Workload (AU)" fill="#6366f1" radius={[0, 4, 4, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </section>
          </div>

          {isStaff && selectedTeamId && (
            <section className="card mb-6">
              <div className="mb-4">
                <h2 className="font-semibold text-gray-900 dark:text-white">Team-average ACWR</h2>
                <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
                  Mean of athletes with sufficient 35-day tracked history and non-zero chronic load.
                  {teamSummary?.included_athlete_count != null && ` ${teamSummary.included_athlete_count} of ${teamSummary.athlete_count} athletes included.`}
                </p>
              </div>
              <p className="mb-3 text-2xl font-bold text-gray-900 dark:text-white">
                {formatNumber(teamSummary?.acwr, 2)}
                {teamSummary?.zone && <span className="ml-2 text-sm font-medium text-gray-500 dark:text-gray-400">{teamSummary.zone.replaceAll('_', ' ')}</span>}
              </p>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={teamTrend.map((point) => ({ ...point, day: formatDate(point.date) }))}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#9ca3af" opacity={0.25} />
                    <XAxis dataKey="day" minTickGap={20} />
                    <YAxis domain={[0, 'auto']} />
                    <Tooltip />
                    {thresholds && (
                      <>
                        <ReferenceLine y={thresholds.undertraining_upper_bound} stroke="#f59e0b" strokeDasharray="4 4" />
                        <ReferenceLine y={thresholds.sweet_spot_upper_bound} stroke="#f59e0b" strokeDasharray="4 4" />
                        <ReferenceLine y={thresholds.overtraining_lower_bound} stroke="#ef4444" strokeDasharray="4 4" />
                      </>
                    )}
                    <Line type="monotone" dataKey="acwr" name="Team average ACWR" stroke="#14b8a6" strokeWidth={2} dot={false} connectNulls={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </section>
          )}

          <section className="card overflow-x-auto !p-0">
            <div className="px-6 pt-5">
              <h2 className="font-semibold text-gray-900 dark:text-white">Recent sessions</h2>
            </div>
            {recentSessions.length === 0 ? (
              <p className="px-6 py-5 text-sm text-gray-500 dark:text-gray-400">No sessions recorded in the last 30 days.</p>
            ) : (
              <table className="table-base">
                <thead>
                  <tr>
                    <th className="pl-6 pt-4">Date</th>
                    <th className="pt-4">Session</th>
                    <th className="pt-4">Sport</th>
                    <th className="pt-4">Duration</th>
                    <th className="pt-4">RPE</th>
                    <th className="pr-6 pt-4">AU</th>
                  </tr>
                </thead>
                <tbody>
                  {recentSessions.map((session) => (
                    <tr key={session.id}>
                      <td className="whitespace-nowrap pl-6">{formatDate(session.date)}</td>
                      <td>{session.session_name || session.session_type}</td>
                      <td>{session.sport_name || '-'}</td>
                      <td>{session.duration_minutes} min</td>
                      <td>{session.perceived_exertion}/10</td>
                      <td className="pr-6">{session.workload_score}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>
        </>
      )}
    </div>
  );
};

export default WorkloadDashboard;
