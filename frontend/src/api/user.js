import request from './request'

export const userApi = {
  updateProfile: (payload) => request.patch('/users/me', payload),
  uploadAvatar(file) {
    const form = new FormData()
    form.append('file', file)
    return request.post('/users/me/avatar', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
}
