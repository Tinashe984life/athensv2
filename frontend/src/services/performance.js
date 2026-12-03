import api from './api';

function queryString(params) {
  const query = new URLSearchParams(
    Object.fromEntries(Object.entries(params).filter(([, value]) => value !== '' && value != null))
  ).toString();
  return query ? `?${query}` : '';
}

export const performance = {
  getTests: (params = {}) => api.get(`/performance/${queryString(params)}`),
  getTeamSummary: (teamId, term = '') =>
    api.get(`/performance/team-summary${queryString({ team_id: teamId, term })}`),
  getNorms: (athleteId) => api.get(`/performance/norms${queryString({ athlete_id: athleteId })}`),
  importNorms: (entries) => api.post('/performance/norms/import', { entries }),
  previewMasterSheet: (file) => {
    const formData = new FormData();
    formData.append('file', file);
    return api.post('/performance/master-sheet/preview', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },
  commitMasterSheet: (file) => {
    const formData = new FormData();
    formData.append('file', file);
    return api.post('/performance/master-sheet/commit', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },
};
