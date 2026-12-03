import api from './api';

export const recovery = {
  getAthleteSessions: (athleteId) => api.get(`/recovery/sessions/athlete/${athleteId}`),
  createSession: (data) => api.post('/recovery/sessions', data),
  getPrehabRecommendations: (athleteId, params = {}) =>
    api.get(`/recovery/prehab/recommendations/athlete/${athleteId}`, { params }),
};
