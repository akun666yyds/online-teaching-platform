import { defineStore } from 'pinia'
import { authApi } from '@/api/auth'
import { userApi } from '@/api/user'
import { tokenStore } from '@/api/request'

export const useUserStore = defineStore('user', {
  state: () => ({
    token: tokenStore.get(),
    refreshToken: tokenStore.getRefresh(),
    profile: null,
    loading: false,
  }),

  getters: {
    isLogged: (state) => !!state.token,
    displayName: (state) => state.profile?.username || '同学',
    daysUntilReclaim: (state) => state.profile?.days_until_reclaim ?? null,
  },

  actions: {
    applyTokens(tokens) {
      tokenStore.set(tokens)
      this.token = tokens.access_token
      this.refreshToken = tokens.refresh_token
    },
    clearSession() {
      tokenStore.clear()
      this.token = null
      this.refreshToken = null
      this.profile = null
    },
    async login(payload) {
      this.loading = true
      try {
        const tokens = await authApi.login(payload)
        this.applyTokens(tokens)
        return tokens
      } finally {
        this.loading = false
      }
    },
    async register(payload) {
      this.loading = true
      try {
        return await authApi.register(payload)
      } finally {
        this.loading = false
      }
    },
    async fetchProfile() {
      if (!this.token) return null
      this.profile = await authApi.me()
      return this.profile
    },
    async updateProfile(payload) {
      this.profile = await userApi.updateProfile(payload)
      return this.profile
    },
    async uploadAvatar(file) {
      const result = await userApi.uploadAvatar(file)
      if (this.profile) this.profile.avatar = result.url
      return result.url
    },
    async changePassword(payload) {
      this.loading = true
      try {
        return await authApi.changePassword(payload)
      } finally {
        this.loading = false
      }
    },
    async logout() {
      try {
        if (this.token) await authApi.logout()
      } catch {
        // 登出失败也要清理本地状态
      } finally {
        this.clearSession()
      }
    },
  },
})
