<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import BrandMark from '@/components/BrandMark.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import ProfileLightbox from '@/components/ProfileLightbox.vue'
import { useUserStore } from '@/stores/user'

const router = useRouter()
const store = useUserStore()
const editing = ref(false)
const loading = ref(!store.profile)

const roleLabel = computed(() =>
  store.profile?.role === 'teacher' ? '教师' : store.profile?.role === 'admin' ? '管理员' : '学生',
)
const genderLabel = computed(
  () => ({ male: '男', female: '女', secret: '保密' })[store.profile?.gender] || '保密',
)
const idays = computed(() => store.daysUntilReclaim)
const reclaimText = computed(() =>
  idays.value === null ? '账号已回收' : `距回收还有 ${idays.value} 天`,
)

onMounted(async () => {
  if (!store.profile) {
    try {
      await store.fetchProfile()
    } finally {
      loading.value = false
    }
  }
})

async function logout() {
  await store.logout()
  router.replace('/login')
}
</script>

<template>
  <div class="profile-page">
    <div class="orb" aria-hidden="true"></div>
    <header class="topbar">
      <BrandMark size="sm" subtitle="LIVE TEACHING" />
      <button class="back" @click="router.push('/home')">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
          <path d="M15 5 8 12l7 7" />
        </svg>
        返回工作台
      </button>
    </header>

    <main class="profile-main">
      <div v-if="loading" class="loading"><span class="spinner"></span> 正在加载资料…</div>

      <template v-else-if="store.profile">
        <section class="hero dy-card">
          <div class="hero__glow"></div>
          <div class="hero__bid" @click="editing = true" title="点击头像进入信息管理">
            <UserAvatar
              :src="store.profile.avatar"
              :name="store.profile.username"
              :size="112"
              ring
            />
            <span class="hero__badge">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M4 20h4L19 9l-4-4L4 16v4ZM14 6l4 4" />
              </svg>
            </span>
          </div>
          <div class="hero__text">
            <div class="hero__eyebrow">PERSONAL PROFILE</div>
            <h1>{{ store.profile.username }}</h1>
            <p class="hero__uid">UID · {{ store.profile.uid }}</p>
            <p class="hero__motto">“{{ store.profile.motto || '这个人很神秘，还没有写下座右铭。' }}”</p>
            <div class="hero__tags">
              <span class="chip"><i class="chip__dot"></i>{{ roleLabel }}</span>
              <span v-if="store.profile.job" class="chip">{{ store.profile.job }}</span>
            </div>
          </div>
          <button class="dy-btn hero__edit" @click="editing = true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
              <path d="M4 20h4L19 9l-4-4L4 16v4ZM14 6l4 4" />
            </svg>
            编辑资料
          </button>
        </section>

        <section class="info dy-card">
          <div class="section-head">
            <h2>基本信息</h2>
            <span>点击头像可编辑</span>
          </div>
          <div class="info__grid">
            <div><small>用户名</small><strong>{{ store.profile.username }}</strong></div>
            <div><small>UID（不可修改）</small><strong class="mono">{{ store.profile.uid }}</strong></div>
            <div><small>身份</small><strong>{{ roleLabel }}</strong></div>
            <div><small>职业 / 岗位</small><strong>{{ store.profile.job || '未填写' }}</strong></div>
            <div><small>邮箱</small><strong>{{ store.profile.email || '未绑定' }}</strong></div>
            <div><small>生日</small><strong>{{ store.profile.birthday || '未填写' }}</strong></div>
            <div><small>性别</small><strong>{{ genderLabel }}</strong></div>
            <div><small>账号状态</small><strong :class="{ warn: idays !== null && idays <= 15 }">{{ reclaimText }}</strong></div>
          </div>
        </section>

        <div class="actions">
          <button class="dy-btn dy-btn--ghost" @click="router.push('/home')">返回工作台</button>
          <button class="dy-btn dy-btn--cyan" @click="editing = true">管理我的资料</button>
          <button class="dy-btn dy-btn--ghost logout" @click="logout">退出登录</button>
        </div>
      </template>
    </main>

    <ProfileLightbox :open="editing" :profile="store.profile" @close="editing = false" />
  </div>
</template>

<style scoped>
.profile-page {
  position: relative;
  min-height: 100vh;
  overflow: hidden;
  background: var(--dy-black);
}
.orb {
  position: absolute;
  width: 460px;
  height: 460px;
  top: -180px;
  right: -120px;
  border-radius: 50%;
  background: var(--dy-magenta);
  filter: blur(120px);
  opacity: 0.16;
  animation: dy-float 14s ease-in-out infinite;
  pointer-events: none;
}
.topbar {
  position: relative;
  z-index: 2;
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 70px;
  padding: 0 32px;
  border-bottom: 1px solid var(--dy-line);
}
.back {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 34px;
  padding: 0 12px;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-sm);
  background: transparent;
  color: var(--dy-t-75);
  font-size: 12px;
  transition: all var(--t-fast) linear;
}
.back:hover {
  border-color: var(--dy-cyan);
  color: var(--dy-cyan);
}
.back svg {
  width: 14px;
  height: 14px;
}
.profile-main {
  position: relative;
  z-index: 1;
  width: min(940px, calc(100% - 40px));
  margin: 0 auto;
  padding: 40px 0 70px;
}
.loading {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 60px;
  color: var(--dy-t-50);
}
.hero {
  position: relative;
  display: flex;
  align-items: center;
  gap: 30px;
  padding: 36px;
  overflow: hidden;
}
.hero__glow {
  position: absolute;
  inset: 0;
  background: radial-gradient(600px circle at 10% 0%, rgba(254, 44, 85, 0.12), transparent 55%);
  pointer-events: none;
}
.hero__bid {
  position: relative;
  cursor: pointer;
}
.hero__badge {
  position: absolute;
  right: -2px;
  bottom: -2px;
  width: 30px;
  height: 30px;
  display: grid;
  place-items: center;
  border-radius: 50%;
  background: var(--dy-cyan);
  color: #001b1b;
  box-shadow: 0 0 16px rgba(37, 244, 238, 0.45);
  transition: transform var(--t-fast) var(--ease-snap);
}
.hero__bid:hover .hero__badge {
  transform: scale(1.15) rotate(-8deg);
}
.hero__badge svg {
  width: 15px;
  height: 15px;
}
.hero__text {
  flex: 1;
  min-width: 0;
}
.hero__eyebrow {
  color: var(--dy-cyan);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.18em;
}
.hero h1 {
  margin: 8px 0 4px;
  font-family: var(--font-display);
  font-size: 32px;
  letter-spacing: -0.03em;
}
.hero__uid {
  margin: 0;
  color: var(--dy-cyan);
  font-family: monospace;
  font-size: 13px;
}
.hero__motto {
  margin: 14px 0 16px;
  color: var(--dy-t-75);
  font-size: 13px;
  line-height: 1.7;
}
.hero__tags {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.hero__edit {
  align-self: flex-start;
  height: 38px;
}
.hero__edit svg {
  width: 15px;
  height: 15px;
}
.info {
  margin-top: 20px;
  padding: 24px 28px;
}
.section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--dy-line);
}
.section-head h2 {
  margin: 0;
  font-size: 16px;
}
.section-head span {
  color: var(--dy-t-30);
  font-size: 11px;
}
.info__grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 20px 16px;
  padding-top: 20px;
}
.info__grid div {
  display: grid;
  gap: 6px;
}
.info__grid small {
  color: var(--dy-t-30);
  font-size: 11px;
}
.info__grid strong {
  font-size: 13px;
  font-weight: 600;
}
.info__grid .mono {
  font-family: monospace;
  color: var(--dy-cyan);
}
.info__grid .warn {
  color: var(--dy-magenta);
}
.actions {
  display: flex;
  gap: 10px;
  margin-top: 22px;
}
.actions .logout {
  margin-left: auto;
  color: var(--dy-magenta);
  border-color: rgba(254, 44, 85, 0.4);
}
@media (max-width: 760px) {
  .hero {
    flex-direction: column;
    text-align: center;
    padding: 28px 20px;
  }
  .hero__edit {
    align-self: center;
  }
  .info__grid {
    grid-template-columns: repeat(2, 1fr);
  }
  .actions {
    flex-wrap: wrap;
  }
}
</style>
