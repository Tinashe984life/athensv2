import api from './api';

export const wellness = {
  getToday: (date) => api.get(`/wellness/today${date ? `?date=${encodeURIComponent(date)}` : ''}`),
  getReadinessFormula: () => api.get('/wellness/readiness-formula'),
  submitCheckin: (payload) => api.post('/wellness/', payload),
};
