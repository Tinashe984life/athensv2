import api from './api';

export const dashboard = {
  getTeamWellness: (filters = {}) => api.get('/dashboard/team-overview', { params: filters }),
  getNotifications: () => api.get('/dashboard/notifications'),
  markNotificationRead: (notificationId) => api.post(`/dashboard/notifications/${notificationId}/read`),
};
