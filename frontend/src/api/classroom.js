import request from './request'

export const classroomApi = {
  create: (payload) => request.post('/classrooms', payload),
  owned: () => request.get('/classrooms/owned'),
  joined: () => request.get('/classrooms/joined'),
  detail: (id) => request.get(`/classrooms/${id}`),
  update: (id, payload) => request.patch(`/classrooms/${id}`, payload),
  remove: (id) => request.delete(`/classrooms/${id}`),
  join: (id, code) => request.post(`/classrooms/${id}/join`, code ? { code } : {}),
  leave: (id) => request.post(`/classrooms/${id}/leave`),
  members: (id) => request.get(`/classrooms/${id}/members`),
  messages: (id) => request.get(`/classrooms/${id}/messages`),
  sendMessage: (id, content) => request.post(`/classrooms/${id}/messages`, { content }),
  upload(id, file, category = 'image', filename) {
    const form = new FormData()
    form.append('file', file, filename || 'upload')
    return request.post(`/classrooms/${id}/upload?category=${category}`, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
}
