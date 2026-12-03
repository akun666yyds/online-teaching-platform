import request from './request'

export const authApi = {
  register: (payload) => request.post('/auth/register', payload),
  login: (payload) => request.post('/auth/login', payload),
  refresh: (refreshToken) => request.post('/auth/refresh', { refresh_token: refreshToken }),
  me: () => request.get('/auth/me'),
  changePassword: (payload) => request.post('/auth/change-password', payload),
  logout: () => request.post('/auth/logout'),
}
