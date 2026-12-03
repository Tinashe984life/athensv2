import api from './api';

export const injuries = {
  getAll: (filters = {}) => {
    const params = new URLSearchParams(
      Object.fromEntries(Object.entries(filters).filter(([, value]) => value !== '' && value != null))
    ).toString();
    return api.get(`/injuries/${params ? `?${params}` : ''}`);
  },
  create: (data) => api.post('/injuries/', data),
  getById: (injuryId) => api.get(`/injuries/${injuryId}`),
  update: (injuryId, data) => api.put(`/injuries/${injuryId}`, data),
  remove: (injuryId) => api.delete(`/injuries/${injuryId}`),
  getMechanisms: (includeInactive = false) =>
    api.get(`/injuries/mechanisms${includeInactive ? '?include_inactive=true' : ''}`),
  createMechanism: (data) => api.post('/injuries/mechanisms', data),
  updateMechanism: (mechanismId, data) => api.put(`/injuries/mechanisms/${mechanismId}`, data),
  deactivateMechanism: (mechanismId) => api.delete(`/injuries/mechanisms/${mechanismId}`),
};
