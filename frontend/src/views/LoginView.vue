<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import BrandMark from '@/components/BrandMark.vue'
import AuthField from '@/components/AuthField.vue'
import { useUserStore } from '@/stores/user'

const route = useRoute()
const router = useRouter()
const store = useUserStore()

const tabs = [
  { key: 'login', label: '账号登录' },
  { key: 'register', label: '注册账号' },
  { key: 'reset', label: '修改密码' },
]

const mode = ref('login')
const submitting = ref(false)
const remember = ref(true)
const globalError = ref('')
const successMsg = ref('')
const notice = ref('')

const form = reactive({
  login: { uid: '', password: '' },
  register: { uid: '', username: '', email: '', job: '', role: 'student', password: '', confirm: '' },
  reset: { uid: '', old_password: '', new_password: '', confirm: '' },
})
const errors = reactive({ login: {}, register: {}, reset: {} })

const tabIndex = computed(() => tabs.findIndex((tab) => tab.key === mode.value))
const submitLabel = computed(
  () => ({ login: '登录课堂', register: '创建账号', reset: '确认修改' })[mode.value],
)
const activePassword = computed(() =>
  mode.value === 'register' ? form.register.password : form.reset.new_password,
)
const strength = computed(() => {
  const value = activePassword.value || ''
  let score = 0
  if (value.length >= 8) score++
  if (/[a-z]/.test(value) && /[A-Z]/.test(value)) score++
  if (/\d/.test(value)) score++
  if (/[^\w]/.test(value)) score++
  return score
})
const strengthLabel = computed(() => ['很弱', '一般', '不错', '很强', '极强'][strength.value])
const strengthColor = computed(() =>
  ['var(--dy-magenta)', '#f5a623', 'var(--dy-cyan)', 'var(--dy-cyan)', '#7dffb2'][strength.value],
)

onMounted(() => {
  const saved = localStorage.getItem('remember_uid')
  if (saved) form.login.uid = saved
})

function switchMode(next) {
  mode.value = next
  globalError.value = ''
  successMsg.value = ''
  notice.value = ''
  errors.login = {}
  errors.register = {}
  errors.reset = {}
}

function validate() {
  const current = mode.value
  const e = {}

  if (current === 'login') {
    if (!form.login.uid.trim()) e.uid = '请输入 UID'
    if (!form.login.password) e.password = '请输入密码'
  } else if (current === 'register') {
    if (!/^[\w.\u4e00-\u9fff-]{3,64}$/.test(form.register.uid.trim())) {
      e.uid = '3-64 位，支持字母、数字、下划线、点、横线或中文；注册后不可修改'
    }
    if (form.register.email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.register.email.trim())) {
      e.email = '邮箱格式不正确'
    }
    if (form.register.password.length < 8) e.password = '密码至少 8 位'
    if (form.register.password !== form.register.confirm) e.confirm = '两次输入的密码不一致'
  } else {
    if (!form.reset.uid.trim()) e.uid = '请输入 UID'
    if (!form.reset.old_password) e.old_password = '请输入原密码'
    if (form.reset.new_password.length < 8) e.new_password = '新密码至少 8 位'
    else if (form.reset.new_password === form.reset.old_password) e.new_password = '新密码不能与原密码相同'
    if (form.reset.new_password !== form.reset.confirm) e.confirm = '两次输入的密码不一致'
  }

  errors[current] = e
  return Object.keys(e).length === 0
}

async function submit() {
  globalError.value = ''
  successMsg.value = ''
  notice.value = ''
  if (!validate() || submitting.value) return

  submitting.value = true
  try {
    if (mode.value === 'login') {
      await store.login({
        uid: form.login.uid.trim(),
        password: form.login.password,
      })
      if (remember.value) localStorage.setItem('remember_uid', form.login.uid.trim())
      else localStorage.removeItem('remember_uid')
      const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : '/home'
      router.replace(redirect)
    } else if (mode.value === 'register') {
      const user = await store.register({
        uid: form.register.uid.trim(),
        username: form.register.username.trim() || form.register.uid.trim(),
        email: form.register.email.trim() || null,
        job: form.register.job.trim() || null,
        role: form.register.role,
        password: form.register.password,
      })
      successMsg.value = `UID ${user.uid} 创建成功，正在跳转登录…`
      setTimeout(() => switchMode('login'), 1100)
    } else {
      const result = await store.changePassword({
        uid: form.reset.uid.trim(),
        old_password: form.reset.old_password,
        new_password: form.reset.new_password,
      })
      successMsg.value = result?.message || '密码修改成功，请使用新密码登录'
      setTimeout(() => switchMode('login'), 1200)
    }
  } catch (error) {
    if (error.code === 'ACCOUNT_RECLAIMED') {
      notice.value = error.message || '账号因长期未使用已被回收'
    } else if (error.code === 'ACCOUNT_LOCKED') {
      notice.value = error.message || '尝试次数过多，请稍后再试'
    } else {
      globalError.value = error.message || '操作失败，请稍后再试'
    }
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <main class="auth-page">
    <div class="bg-grid" aria-hidden="true"></div>
    <div class="orb orb--a" aria-hidden="true"></div>
    <div class="orb orb--b" aria-hidden="true"></div>
    <div class="scanline" aria-hidden="true"></div>

    <div class="auth-shell">
      <!-- 左：品牌展示 -->
      <section class="showcase">
        <BrandMark text="星河课堂" subtitle="LIVE TEACHING PLATFORM" size="lg" />

        <div class="showcase__hero">
          <span class="live-pill"><i></i> LIVE NOW</span>
          <h1>让每一堂课<br /><em>都在现场</em></h1>
          <p>高清直播、实时连麦、互动白板。<br />把知识送达每一位学生。</p>
        </div>

        <div class="showcase__features">
          <span class="chip"><i class="chip__dot"></i>高清低延迟</span>
          <span class="chip"><i class="chip__dot"></i>多人连麦</span>
          <span class="chip"><i class="chip__dot"></i>互动白板</span>
        </div>

        <div class="equalizer" aria-hidden="true">
          <i v-for="n in 28" :key="n" :style="{ animationDelay: `${(n % 7) * -0.13}s` }"></i>
        </div>

        <div class="showcase__foot">© 2026 星河课堂 · 教师与学生共用学习空间</div>
      </section>

      <!-- 右：认证面板 -->
      <section class="panel-wrap">
        <div class="panel">
          <div class="panel__corner panel__corner--tl"></div>
          <div class="panel__corner panel__corner--br"></div>

          <div class="panel__head">
            <div class="panel__eyebrow"><span></span> XINGHE / AUTH CENTER</div>
            <h2>欢迎来到课堂</h2>
            <p>登录账号，开启你的直播学习之旅</p>
          </div>

          <div class="tabs" role="tablist">
            <button
              v-for="tab in tabs"
              :key="tab.key"
              type="button"
              role="tab"
              :aria-selected="mode === tab.key"
              :class="{ 'is-active': mode === tab.key }"
              @click="switchMode(tab.key)"
            >
              {{ tab.label }}
            </button>
            <span class="tabs__ink" :style="{ transform: `translateX(${tabIndex * 100}%)` }"></span>
          </div>

          <Transition name="switch" mode="out-in">
            <form :key="mode" class="form" novalidate @submit.prevent="submit">
              <!-- 登录 -->
              <template v-if="mode === 'login'">
                <AuthField
                  v-model="form.login.uid"
                  label="UID"
                  placeholder="请输入注册时设定的 UID"
                  autocomplete="username"
                  :error="errors.login.uid"
                  @blur="errors.login = {}"
                />
                <AuthField
                  v-model="form.login.password"
                  label="密码"
                  type="password"
                  placeholder="请输入密码"
                  autocomplete="current-password"
                  :error="errors.login.password"
                  @blur="errors.login = {}"
                />
                <div class="form__row">
                  <label class="checkline">
                    <input v-model="remember" type="checkbox" />
                    <span class="checkline__box"></span>
                    记住 UID
                  </label>
                  <button type="button" class="link-btn" @click="switchMode('reset')">
                    忘记密码？立即修改
                  </button>
                </div>
              </template>

              <!-- 注册 -->
              <template v-else-if="mode === 'register'">
                <div class="field">
                  <span class="field__label"><span>注册身份</span></span>
                  <div class="role-pick">
                    <button
                      type="button"
                      :class="{ 'is-active': form.register.role === 'student' }"
                      @click="form.register.role = 'student'"
                    >
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6">
                        <path d="m2.5 9 9.5-4.5L21.5 9 12 13.5 2.5 9Z" />
                        <path d="M6.5 11v5c0 1.4 2.5 2.6 5.5 2.6s5.5-1.2 5.5-2.6v-5" />
                      </svg>
                      <strong>学生</strong>
                      <small>观看直播 · 互动学习</small>
                    </button>
                    <button
                      type="button"
                      :class="{ 'is-active': form.register.role === 'teacher' }"
                      @click="form.register.role = 'teacher'"
                    >
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6">
                        <rect x="3" y="4" width="18" height="13" rx="2" />
                        <path d="M8 21h8M12 17v4M7 9h4" />
                      </svg>
                      <strong>教师</strong>
                      <small>创建课堂 · 开播授课</small>
                    </button>
                  </div>
                </div>
                <AuthField
                  v-model="form.register.uid"
                  label="UID（登录用 · 注册后不可修改）"
                  placeholder="3-64 位字母数字或中文"
                  :error="errors.register.uid"
                />
                <AuthField
                  v-model="form.register.username"
                  label="用户名（展示名 · 选填）"
                  placeholder="留空则与 UID 相同"
                  :error="errors.register.username"
                />
                <AuthField
                  v-model="form.register.email"
                  label="邮箱（选填）"
                  icon="mail"
                  placeholder="name@example.com"
                  :error="errors.register.email"
                  :maxlength="255"
                />
                <AuthField
                  v-model="form.register.job"
                  label="职业 / 岗位（选填）"
                  icon="briefcase"
                  placeholder="例如：高中数学教师 / 前端工程师"
                  :error="errors.register.job"
                  :maxlength="64"
                />
                <AuthField
                  v-model="form.register.password"
                  label="密码"
                  type="password"
                  placeholder="至少 8 位"
                  :error="errors.register.password"
                  @blur="errors.register = {}"
                />
                <AuthField
                  v-model="form.register.confirm"
                  label="确认密码"
                  type="password"
                  placeholder="再次输入密码"
                  :error="errors.register.confirm"
                />
                <div class="strength">
                  <div class="strength__bars">
                    <i
                      v-for="n in 4"
                      :key="n"
                      :style="{
                        background: strength >= n ? strengthColor : 'var(--dy-input)',
                        boxShadow: strength >= n ? `0 0 8px ${strengthColor}` : 'none',
                      }"
                    ></i>
                  </div>
                  <span>密码强度：<b :style="{ color: strengthColor }">{{ strengthLabel }}</b></span>
                </div>
              </template>

              <!-- 修改密码 -->
              <template v-else>
                <AuthField
                  v-model="form.reset.uid"
                  label="UID"
                  placeholder="请输入注册时设定的 UID"
                  :error="errors.reset.uid"
                />
                <AuthField
                  v-model="form.reset.old_password"
                  label="原密码"
                  type="password"
                  placeholder="请输入当前密码"
                  :error="errors.reset.old_password"
                />
                <AuthField
                  v-model="form.reset.new_password"
                  label="新密码"
                  type="password"
                  placeholder="至少 8 位"
                  :error="errors.reset.new_password"
                  @blur="errors.reset = {}"
                />
                <AuthField
                  v-model="form.reset.confirm"
                  label="确认新密码"
                  type="password"
                  placeholder="再次输入新密码"
                  :error="errors.reset.confirm"
                />
                <div class="strength">
                  <div class="strength__bars">
                    <i
                      v-for="n in 4"
                      :key="n"
                      :style="{
                        background: strength >= n ? strengthColor : 'var(--dy-input)',
                        boxShadow: strength >= n ? `0 0 8px ${strengthColor}` : 'none',
                      }"
                    ></i>
                  </div>
                  <span>密码强度：<b :style="{ color: strengthColor }">{{ strengthLabel }}</b></span>
                </div>
              </template>

              <Transition name="switch">
                <div v-if="globalError" class="alert alert--error">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <circle cx="12" cy="12" r="9" />
                    <path d="M12 7v6M12 16.5v.5" />
                  </svg>
                  <span>{{ globalError }}</span>
                </div>
                <div v-else-if="notice" class="alert alert--notice">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <circle cx="12" cy="12" r="9" />
                    <path d="M12 11v6M12 7.5v.5" />
                  </svg>
                  <span>{{ notice }}</span>
                </div>
                <div v-else-if="successMsg" class="alert alert--success">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <circle cx="12" cy="12" r="9" />
                    <path d="m8 12 2.5 2.5L16 9" />
                  </svg>
                  <span>{{ successMsg }}</span>
                </div>
              </Transition>

              <button class="dy-btn dy-btn--block submit" type="submit" :disabled="submitting">
                <span v-if="submitting" class="spinner"></span>
                <span>{{ submitting ? '处理中…' : submitLabel }}</span>
                <svg v-if="!submitting" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M4 12h15M13 6l6 6-6 6" />
                </svg>
              </button>

              <div class="form__foot">
                <template v-if="mode === 'login'">还没有账号？<button type="button" class="link-btn" @click="switchMode('register')">立即注册 →</button></template>
                <template v-else>已经有账号？<button type="button" class="link-btn" @click="switchMode('login')">返回登录 →</button></template>
              </div>
            </form>
          </Transition>
        </div>

        <p class="panel__bottom">
          <span class="panel__bottom-dot"></span>
          账号连续 90 天未使用将被回收 · 数据保留可恢复
        </p>
      </section>
    </div>
  </main>
</template>

<style scoped>
.auth-page {
  position: relative;
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: 40px 24px;
  overflow: hidden;
  background: var(--dy-black);
}
.bg-grid {
  position: absolute;
  inset: 0;
  background-image: linear-gradient(rgba(255, 255, 255, 0.035) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255, 255, 255, 0.035) 1px, transparent 1px);
  background-size: 56px 56px;
  mask-image: radial-gradient(ellipse at 50% 45%, #000 10%, transparent 72%);
  pointer-events: none;
}
.orb {
  position: absolute;
  border-radius: 50%;
  filter: blur(90px);
  opacity: 0.22;
  animation: dy-float 14s ease-in-out infinite;
  pointer-events: none;
}
.orb--a {
  width: 440px;
  height: 440px;
  left: -140px;
  top: -120px;
  background: var(--dy-magenta);
}
.orb--b {
  width: 380px;
  height: 380px;
  right: -120px;
  bottom: -130px;
  background: var(--dy-cyan);
  animation-delay: -6s;
}
.scanline {
  position: absolute;
  left: 0;
  right: 0;
  height: 1px;
  background: linear-gradient(90deg, transparent, rgba(37, 244, 238, 0.28), transparent);
  animation: dy-scan 9s linear infinite;
  pointer-events: none;
}

.auth-shell {
  position: relative;
  z-index: 1;
  width: min(1140px, 100%);
  display: grid;
  grid-template-columns: 1.05fr 0.95fr;
  align-items: center;
  gap: 56px;
}

/* 左栏 */
.showcase {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  animation: dy-rise 700ms var(--ease-out) both;
}
.showcase__hero {
  margin-top: 54px;
}
.live-pill {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 12px;
  background: var(--dy-magenta);
  border-radius: var(--r-pill);
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.14em;
  box-shadow: 0 0 26px rgba(254, 44, 85, 0.38);
}
.live-pill i {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #fff;
  animation: dy-pulse 1.4s ease-in-out infinite;
}
.showcase__hero h1 {
  margin: 22px 0 18px;
  font-family: var(--font-display);
  font-size: clamp(42px, 5vw, 72px);
  font-weight: 800;
  line-height: 1.12;
  letter-spacing: -0.045em;
}
.showcase__hero h1 em {
  font-style: normal;
  background: linear-gradient(96deg, var(--dy-cyan), #fff 48%, var(--dy-magenta));
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}
.showcase__hero p {
  margin: 0;
  color: var(--dy-t-50);
  font-size: 14px;
  line-height: 1.9;
}
.showcase__features {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 32px;
}
.equalizer {
  display: flex;
  align-items: flex-end;
  gap: 5px;
  height: 54px;
  margin-top: 40px;
}
.equalizer i {
  display: block;
  width: 3px;
  height: 100%;
  background: linear-gradient(to top, var(--dy-magenta), var(--dy-cyan));
  transform-origin: bottom;
  animation: dy-bars 1.15s ease-in-out infinite;
  opacity: 0.85;
}
.showcase__foot {
  margin-top: 34px;
  color: var(--dy-t-30);
  font-size: 11px;
}

/* 右栏 */
.panel-wrap {
  animation: dy-rise 700ms 120ms var(--ease-out) both;
}
.panel {
  position: relative;
  padding: 34px 34px 26px;
  background: var(--dy-surface);
  border: 1px solid var(--dy-line);
  border-radius: var(--r-lg);
  box-shadow: 0 30px 80px rgba(0, 0, 0, 0.65), 0 0 0 1px rgba(37, 244, 238, 0.04);
}
.panel__corner {
  position: absolute;
  width: 18px;
  height: 18px;
  pointer-events: none;
}
.panel__corner--tl {
  top: -1px;
  left: -1px;
  border-top: 2px solid var(--dy-cyan);
  border-left: 2px solid var(--dy-cyan);
  border-radius: var(--r-lg) 0 0 0;
}
.panel__corner--br {
  right: -1px;
  bottom: -1px;
  border-right: 2px solid var(--dy-magenta);
  border-bottom: 2px solid var(--dy-magenta);
  border-radius: 0 0 var(--r-lg) 0;
}
.panel__eyebrow {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--dy-cyan);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.16em;
}
.panel__eyebrow span {
  width: 20px;
  height: 2px;
  background: var(--dy-cyan);
  box-shadow: 0 0 8px var(--dy-cyan);
}
.panel__head h2 {
  margin: 14px 0 6px;
  font-family: var(--font-display);
  font-size: 27px;
  letter-spacing: -0.02em;
}
.panel__head p {
  margin: 0;
  color: var(--dy-t-50);
  font-size: 12px;
}

.tabs {
  position: relative;
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  margin: 26px 0 22px;
  border-bottom: 1px solid var(--dy-line);
}
.tabs button {
  height: 40px;
  border: 0;
  background: transparent;
  color: var(--dy-t-50);
  font-size: 13px;
  font-weight: 600;
  transition: color var(--t-fast) linear;
}
.tabs button:hover,
.tabs button.is-active {
  color: var(--dy-white);
}
.tabs__ink {
  position: absolute;
  bottom: -1px;
  left: 0;
  width: 33.333%;
  height: 2px;
  background: var(--dy-magenta);
  box-shadow: 0 0 12px var(--dy-magenta);
  transition: transform var(--t-base) var(--ease-snap);
}

.form {
  min-height: 388px;
}
.form__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin: -4px 0 18px;
}
.role-pick {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}
.role-pick button {
  position: relative;
  display: grid;
  grid-template-columns: 22px 1fr;
  grid-template-rows: auto auto;
  align-items: center;
  column-gap: 9px;
  padding: 11px 12px;
  text-align: left;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-sm);
  background: var(--dy-input);
  color: var(--dy-t-75);
  transition: all var(--t-fast) var(--ease-out);
}
.role-pick button svg {
  grid-row: 1 / 3;
  width: 20px;
  height: 20px;
}
.role-pick button strong {
  font-size: 13px;
}
.role-pick button small {
  color: var(--dy-t-50);
  font-size: 10px;
}
.role-pick button:hover {
  border-color: var(--dy-cyan);
}
.role-pick button.is-active {
  border-color: var(--dy-cyan);
  background: rgba(37, 244, 238, 0.08);
  color: var(--dy-white);
  box-shadow: inset 0 0 0 1px rgba(37, 244, 238, 0.22), 0 0 18px rgba(37, 244, 238, 0.1);
}
.role-pick button.is-active::after {
  content: '';
  position: absolute;
  top: 6px;
  right: 6px;
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--dy-cyan);
  box-shadow: 0 0 8px var(--dy-cyan);
}
.strength {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin: -6px 0 16px;
  color: var(--dy-t-50);
  font-size: 11px;
}
.strength__bars {
  display: flex;
  gap: 5px;
  flex: 1;
}
.strength__bars i {
  height: 3px;
  flex: 1;
  border-radius: 2px;
  transition: all var(--t-base) var(--ease-out);
}
.strength b {
  font-weight: 700;
}
.alert {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  margin-bottom: 14px;
  padding: 10px 12px;
  border: 1px solid var(--dy-line);
  border-left: 2px solid var(--dy-magenta);
  border-radius: var(--r-sm);
  background: rgba(254, 44, 85, 0.08);
  color: var(--dy-text-secondary);
  font-size: 12px;
  line-height: 1.5;
  animation: dy-rise 260ms var(--ease-out) both;
}
.alert svg {
  flex: 0 0 16px;
  width: 16px;
  height: 16px;
  margin-top: 1px;
  color: var(--dy-magenta);
}
.alert--notice {
  border-left-color: var(--dy-cyan);
  background: rgba(37, 244, 238, 0.07);
}
.alert--notice svg {
  color: var(--dy-cyan);
}
.alert--success {
  border-left-color: #7dffb2;
  background: rgba(125, 255, 178, 0.07);
}
.alert--success svg {
  color: #7dffb2;
}
.submit {
  height: 48px;
  margin-top: 2px;
}
.submit svg {
  width: 17px;
  height: 17px;
}
.form__foot {
  margin-top: 18px;
  text-align: center;
  color: var(--dy-t-50);
  font-size: 12px;
}
.form__foot .link-btn {
  margin-left: 4px;
  font-size: 12px;
}
.panel__bottom {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  margin: 18px 0 0;
  color: var(--dy-t-30);
  font-size: 11px;
}
.panel__bottom-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--dy-cyan);
  box-shadow: 0 0 8px var(--dy-cyan);
}

@media (max-width: 960px) {
  .auth-shell {
    grid-template-columns: 1fr;
    max-width: 520px;
    gap: 34px;
  }
  .showcase {
    align-items: center;
    text-align: center;
  }
  .showcase__hero {
    margin-top: 26px;
  }
  .showcase__hero h1 {
    font-size: clamp(36px, 9vw, 54px);
  }
  .showcase__features,
  .equalizer {
    justify-content: center;
  }
  .showcase__foot {
    display: none;
  }
}
@media (max-width: 520px) {
  .auth-page {
    padding: 22px 14px;
  }
  .panel {
    padding: 24px 18px 20px;
  }
  .role-pick {
    grid-template-columns: 1fr;
  }
  .form {
    min-height: 0;
  }
}
</style>
