import axios from 'axios'

const TOKEN_KEY = 'access_token'
const REFRESH_KEY = 'refresh_token'

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  getRefresh: () => localStorage.getItem(REFRESH_KEY),
  set(tokens) {
    if (tokens?.access_token) localStorage.setItem(TOKEN_KEY, tokens.access_token)
    if (tokens?.refresh_token) localStorage.setItem(REFRESH_KEY, tokens.refresh_token)
  },
  clear() {
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(REFRESH_KEY)
  },
}

const request = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api/v1',
  timeout: 15000,
})

request.interceptors.request.use((config) => {
  const token = tokenStore.get()
  if (token && !config.skipAuth) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

let refreshingPromise = null

request.interceptors.response.use(
  (response) => {
    const payload = response.data
    if (payload && typeof payload === 'object' && 'code' in payload) {
      if (payload.code === 0) return payload.data
      return Promise.reject(Object.assign(new Error(payload.message || '请求失败'), { code: payload.code }))
    }
    return payload
  },
  async (error) => {
    const status = error.response?.status
    const code = error.response?.data?.code
    const config = error.config

    if (status === 401 && code === 'UNAUTHORIZED' && config && !config._retry && !config.skipAuth) {
      config._retry = true
      try {
        const refreshToken = tokenStore.getRefresh()
        if (!refreshToken) throw new Error('no refresh token')
        refreshingPromise =
          refreshingPromise ||
          axios
            .create({ baseURL: request.defaults.baseURL, timeout: 15000 })
            .post('/auth/refresh', { refresh_token: refreshToken })
            .then((res) => res.data?.data)
        const tokens = await refreshingPromise
        refreshingPromise = null
        if (!tokens?.access_token) throw new Error('refresh failed')
        tokenStore.set(tokens)
        config.headers.Authorization = `Bearer ${tokens.access_token}`
        return request(config)
      } catch (refreshError) {
        refreshingPromise = null
        tokenStore.clear()
        window.dispatchEvent(new CustomEvent('auth:expired'))
        return Promise.reject(new Error('登录已过期，请重新登录'))
      }
    }

    const message =
      error.response?.data?.message ||
      (status === 422 ? '输入内容格式不正确' : null) ||
      error.message ||
      '网络连接失败，请稍后再试'
    return Promise.reject(Object.assign(new Error(message), { code, status }))
  },
)

export default request
