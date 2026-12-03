<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import BrandMark from '@/components/BrandMark.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import { classroomApi } from '@/api/classroom'
import { useUserStore } from '@/stores/user'

const IDLE_DAYS = 90
const router = useRouter()
const store = useUserStore()

const view = ref('owned')
const loading = ref(true)
const ownedRooms = ref([])
const joinedRooms = ref([])
const modal = ref(null) // { type: 'create' | 'rename' | 'join' | 'delete' | 'leave', room? }
const modalBusy = ref(false)
const modalError = ref('')
const toast = ref(null)

const isTeacher = computed(() => ['teacher', 'admin'].includes(store.profile?.role))
const roleLabel = computed(() =>
  store.profile?.role === 'teacher' ? '教师' : store.profile?.role === 'admin' ? '管理员' : '学生',
)
const currentRooms = computed(() => (view.value === 'owned' ? ownedRooms.value : joinedRooms.value))
const reclaimDays = computed(() => store.daysUntilReclaim)
const reclaimPercent = computed(() => {
  if (reclaimDays.value === null) return 100
  return Math.min(100, Math.max(0, Math.round(((IDLE_DAYS - reclaimDays.value) / IDLE_DAYS) * 100)))
})
const reclaimTone = computed(() =>
  reclaimDays.value !== null && reclaimDays.value <= 15 ? 'var(--dy-magenta)' : 'var(--dy-cyan)',
)

const form = reactive({ name: '', useCode: false, code: '', roomId: '', joinCode: '' })

function notify(message, tone = 'ok') {
  toast.value = { message, tone }
  setTimeout(() => (toast.value = null), 2600)
}

async function loadRooms() {
  loading.value = true
  try {
    if (!store.profile) await store.fetchProfile()
    const [owned, joined] = await Promise.all([classroomApi.owned(), classroomApi.joined()])
    ownedRooms.value = owned
    joinedRooms.value = joined
    if (!isTeacher.value) view.value = 'joined'
  } catch (error) {
    notify(error.message || '教室列表加载失败', 'error')
  } finally {
    loading.value = false
  }
}

onMounted(loadRooms)

function openModal(type, room = null) {
  modal.value = { type, room }
  modalError.value = ''
  form.name = type === 'rename' ? room?.name || '' : ''
  form.useCode = type === 'rename' ? !!room?.code : false
  form.code = type === 'rename' ? room?.code || '' : ''
  form.roomId = ''
  form.joinCode = ''
}

function closeModal() {
  if (!modalBusy.value) modal.value = null
}

function randomCode() {
  form.code = String(Math.floor(Math.random() * 1000000)).padStart(6, '0')
  form.useCode = true
}

async function submitModal() {
  if (modalBusy.value || !modal.value) return
  const { type, room } = modal.value
  modalError.value = ''

  if (type === 'create' || type === 'rename') {
    if (!form.name.trim()) {
      modalError.value = '请输入教室名称'
      return
    }
    if (form.useCode && !/^\d{6}$/.test(form.code)) {
      modalError.value = '口令必须是 6 位数字'
      return
    }
  }
  if (type === 'join' && !/^\d+$/.test(form.roomId.trim())) {
    modalError.value = '请输入教室 ID（数字）'
    return
  }
  if (type === 'join' && form.joinCode && !/^\d{6}$/.test(form.joinCode)) {
    modalError.value = '口令必须是 6 位数字'
    return
  }

  modalBusy.value = true
  try {
    if (type === 'create') {
      await classroomApi.create({ name: form.name.trim(), code: form.useCode ? form.code : null })
      notify('教室已创建')
    } else if (type === 'rename') {
      await classroomApi.update(room.id, {
        name: form.name.trim(),
        code: form.useCode ? form.code : '',
      })
      notify('教室已更新')
    } else if (type === 'join') {
      const joined = await classroomApi.join(Number(form.roomId.trim()), form.joinCode || null)
      notify('已进入教室')
      modal.value = null
      router.push(`/classroom/${joined.id}`)
      return
    } else if (type === 'delete') {
      await classroomApi.remove(room.id)
      notify('教室已删除')
    } else if (type === 'leave') {
      await classroomApi.leave(room.id)
      notify('已退出教室')
    }
    modal.value = null
    await loadRooms()
  } catch (error) {
    modalError.value = error.message || '操作失败，请稍后再试'
  } finally {
    modalBusy.value = false
  }
}

function enterRoom(room) {
  router.push(`/classroom/${room.id}`)
}

async function logout() {
  await store.logout()
  router.replace('/login')
}
</script>

<template>
  <div class="dash">
    <header class="topbar">
      <BrandMark size="sm" subtitle="LIVE TEACHING" />
      <div class="topbar__center">
        <span class="topbar__search">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
            <circle cx="11" cy="11" r="7" />
            <path d="m16.5 16.5 4 4" />
          </svg>
          搜索教室 / 学号
        </span>
      </div>
      <div class="topbar__right">
        <span class="live-pill"><i></i> LIVE</span>
        <div class="identity" title="进入个人主页" @click="router.push('/profile')">
          <UserAvatar :src="store.profile?.avatar" :name="store.profile?.username" :size="34" />
          <span class="identity__text">
            <strong>{{ store.displayName }}</strong>
            <small>{{ store.profile?.uid }} · {{ roleLabel }}</small>
          </span>
        </div>
        <button class="topbar__logout" title="退出登录" @click="logout">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
            <path d="M10 4H5v16h5M14 8l4 4-4 4M9 12h9" />
          </svg>
        </button>
      </div>
    </header>

    <main class="content">
      <div class="greeting">
        <div>
          <div class="greeting__eyebrow">YOUR CLASSROOMS</div>
          <h1>你好，{{ store.displayName }} 👋</h1>
          <p>
            {{ isTeacher ? '管理你的教室，或进入其他老师的课堂。' : '进入你加入过的教室，开始学习。' }}
          </p>
        </div>
        <div v-if="store.profile" class="reclaim">
          <div class="reclaim__head">
            <span>账号活跃度</span>
            <b :style="{ color: reclaimTone }">
              {{ reclaimDays === null ? '已回收' : `${reclaimDays} 天后回收` }}
            </b>
          </div>
          <div class="reclaim__track"><i :style="{ width: `${reclaimPercent}%`, background: reclaimTone }"></i></div>
        </div>
      </div>

      <div v-if="isTeacher" class="tabs">
        <button :class="{ active: view === 'owned' }" @click="view = 'owned'">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7">
            <rect x="3" y="4" width="18" height="16" rx="2" />
            <path d="M3 9h18M9 9v11" />
          </svg>
          我的教室 <span>{{ ownedRooms.length }}</span>
        </button>
        <button :class="{ active: view === 'joined' }" @click="view = 'joined'">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7">
            <circle cx="9" cy="8" r="3" />
            <path d="M3 20c0-3.3 2.7-5.5 6-5.5s6 2.2 6 5.5M17 8h5M19.5 5.5v5" />
          </svg>
          教室列表 <span>{{ joinedRooms.length }}</span>
        </button>
      </div>

      <section class="board">
        <div class="board__head">
          <div>
            <h2>{{ view === 'owned' ? '我创建的教室' : '已加入的教室' }}</h2>
            <p>{{ view === 'owned' ? '你是房主，可以重命名、设置口令或删除' : '其他老师的教室，退出会清空本地缓存' }}</p>
          </div>
          <button v-if="view === 'owned'" class="dy-btn" @click="openModal('create')">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M12 5v14M5 12h14" />
            </svg>
            新建教室
          </button>
          <button v-else class="dy-btn dy-btn--cyan" @click="openModal('join')">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M12 5v14M5 12h14" />
            </svg>
            加入教室
          </button>
        </div>

        <div v-if="loading" class="empty"><span class="spinner"></span> 正在加载教室…</div>

        <div v-else-if="currentRooms.length" class="rooms">
          <article
            v-for="(room, index) in currentRooms"
            :key="room.id"
            class="room dy-card"
            :style="{ animationDelay: `${index * 60}ms` }"
          >
            <div class="room__top">
              <span class="room__icon">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6">
                  <rect x="3" y="4" width="18" height="14" rx="2" />
                  <path d="M8 21h8M12 18v3M3 9h18" />
                </svg>
              </span>
              <span class="room__id">ID {{ room.id }}</span>
              <span v-if="room.has_code" class="room__lock" title="已设置 6 位口令">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9">
                  <rect x="5" y="10" width="14" height="11" rx="2" />
                  <path d="M8 10V7a4 4 0 0 1 8 0v3" />
                </svg>
                口令
              </span>
              <span v-else class="room__lock room__lock--open">公开</span>
            </div>
            <h3>{{ room.name }}</h3>
            <p class="room__owner">房主 {{ room.owner_name }} <span>· {{ room.owner_uid }}</span></p>
            <div class="room__meta">
              <span><i class="chip__dot"></i>{{ room.member_count }} 人在教室</span>
              <span v-if="room.code">口令 {{ room.code }}</span>
            </div>
            <div class="room__actions">
              <button class="dy-btn room__enter" @click="enterRoom(room)">
                进入教室
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M4 12h15M13 6l6 6-6 6" />
                </svg>
              </button>
              <template v-if="view === 'owned'">
                <button class="icon-btn" title="重命名 / 改口令" @click="openModal('rename', room)">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
                    <path d="M4 20h4L19 9l-4-4L4 16v4ZM14 6l4 4" />
                  </svg>
                </button>
                <button class="icon-btn icon-btn--danger" title="删除教室" @click="openModal('delete', room)">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
                    <path d="M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14M10 11v6M14 11v6" />
                  </svg>
                </button>
              </template>
              <button v-else class="icon-btn icon-btn--danger" title="退出教室" @click="openModal('leave', room)">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
                  <path d="M14 4h5v16h-5M10 8 6 12l4 4M6 12h9" />
                </svg>
              </button>
            </div>
          </article>
        </div>

        <div v-else class="empty">
          <div class="empty__icon">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4">
              <rect x="3" y="5" width="18" height="14" rx="2" />
              <path d="M8 5v14M16 5v14M3 10h18" />
            </svg>
          </div>
          <h3>{{ view === 'owned' ? '还没有创建教室' : '还没有加入任何教室' }}</h3>
          <p>{{ view === 'owned' ? '点击右上角「新建教室」，开启你的第一堂课。' : '向老师索取教室 ID，点击「加入教室」即可进入。' }}</p>
        </div>
      </section>
    </main>

    <Transition name="lightbox">
      <div v-if="modal" class="lightbox" @click.self="closeModal">
        <div class="dialog">
          <header class="dialog__head">
            <div>
              <div class="dialog__eyebrow">CLASSROOM</div>
              <h2>
                {{
                  { create: '新建教室', rename: '重命名教室', join: '加入教室', delete: '删除教室', leave: '退出教室' }[modal.type]
                }}
              </h2>
            </div>
            <button class="dialog__close" @click="closeModal">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M6 6l12 12M18 6 6 18" />
              </svg>
            </button>
          </header>

          <template v-if="modal.type === 'create' || modal.type === 'rename'">
            <label class="item">
              <span>教室名称</span>
              <input v-model="form.name" type="text" maxlength="64" placeholder="例如：高一数学同步课堂" @keyup.enter="submitModal" />
            </label>
            <div class="code-row">
              <label class="checkline">
                <input v-model="form.useCode" type="checkbox" />
                <span class="checkline__box"></span>
                设置 6 位数字口令
              </label>
              <button type="button" class="link-btn" @click="randomCode">随机生成</button>
            </div>
            <label v-if="form.useCode" class="item">
              <span>口令（仅房主可见）</span>
              <input v-model="form.code" type="text" inputmode="numeric" maxlength="6" placeholder="000000" @keyup.enter="submitModal" />
            </label>
          </template>

          <template v-else-if="modal.type === 'join'">
            <label class="item">
              <span>教室 ID</span>
              <input v-model="form.roomId" type="text" inputmode="numeric" placeholder="向老师索取教室 ID" @keyup.enter="submitModal" />
            </label>
            <label class="item">
              <span>教室口令（如有）</span>
              <input v-model="form.joinCode" type="text" inputmode="numeric" maxlength="6" placeholder="6 位数字，无口令可留空" @keyup.enter="submitModal" />
            </label>
          </template>

          <p v-else class="confirm">
            {{ modal.type === 'delete' ? `确定删除「${modal.room?.name}」吗？教室内的消息和成员记录会一并清除，无法恢复。` : `确定退出「${modal.room?.name}」吗？该教室的本地缓存和你的聊天记录会被清空。` }}
          </p>

          <div v-if="modalError" class="modal-error">{{ modalError }}</div>

          <footer class="dialog__foot">
            <button class="dy-btn dy-btn--ghost" :disabled="modalBusy" @click="closeModal">取消</button>
            <button
              class="dy-btn"
              :class="{ 'dy-btn--danger': modal.type === 'delete' || modal.type === 'leave' }"
              :disabled="modalBusy"
              @click="submitModal"
            >
              <span v-if="modalBusy" class="spinner"></span>
              {{ modalBusy ? '处理中…' : modal.type === 'delete' ? '确认删除' : modal.type === 'leave' ? '确认退出' : '确定' }}
            </button>
          </footer>
        </div>
      </div>
    </Transition>

    <Transition name="switch">
      <div v-if="toast" class="toast" :class="{ 'toast--error': toast.tone === 'error' }">
        <span class="chip__dot"></span>{{ toast.message }}
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.dash {
  min-height: 100vh;
  background: var(--dy-black);
}
.topbar {
  position: sticky;
  top: 0;
  z-index: 10;
  display: flex;
  align-items: center;
  gap: 20px;
  height: 70px;
  padding: 0 28px;
  border-bottom: 1px solid var(--dy-line);
  background: rgba(0, 0, 0, 0.88);
  backdrop-filter: blur(14px);
}
.topbar__center {
  flex: 1;
  display: flex;
  justify-content: center;
}
.topbar__search {
  display: flex;
  align-items: center;
  gap: 9px;
  width: min(320px, 100%);
  height: 34px;
  padding: 0 12px;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-sm);
  background: var(--dy-surface);
  color: var(--dy-t-30);
  font-size: 12px;
}
.topbar__search svg {
  width: 15px;
  height: 15px;
}
.topbar__right {
  display: flex;
  align-items: center;
  gap: 14px;
}
.live-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 10px;
  border-radius: var(--r-pill);
  background: var(--dy-magenta);
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.1em;
}
.live-pill i {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #fff;
  animation: dy-pulse 1.4s ease-in-out infinite;
}
.identity {
  display: flex;
  align-items: center;
  gap: 10px;
  cursor: pointer;
  padding: 4px 8px 4px 4px;
  border-radius: var(--r-sm);
  transition: background var(--t-fast) linear;
}
.identity:hover {
  background: var(--dy-surface);
}
.identity__text {
  display: grid;
  gap: 2px;
}
.identity__text strong {
  font-size: 13px;
}
.identity__text small {
  color: var(--dy-t-50);
  font-size: 10px;
  font-family: monospace;
}
.topbar__logout {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-sm);
  background: transparent;
  color: var(--dy-t-50);
}
.topbar__logout:hover {
  color: var(--dy-magenta);
  border-color: var(--dy-magenta);
}
.topbar__logout svg {
  width: 16px;
  height: 16px;
}

.content {
  width: min(1180px, calc(100% - 48px));
  margin: 0 auto;
  padding: 34px 0 70px;
}
.greeting {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 26px;
  margin-bottom: 26px;
}
.greeting__eyebrow {
  color: var(--dy-cyan);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.2em;
}
.greeting h1 {
  margin: 8px 0 6px;
  font-family: var(--font-display);
  font-size: 30px;
  letter-spacing: -0.03em;
}
.greeting p {
  margin: 0;
  color: var(--dy-t-50);
  font-size: 13px;
}
.reclaim {
  width: 240px;
  flex: 0 0 auto;
}
.reclaim__head {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  color: var(--dy-t-50);
}
.reclaim__head b {
  font-weight: 700;
}
.reclaim__track {
  height: 4px;
  margin-top: 8px;
  border-radius: var(--r-pill);
  background: var(--dy-input);
  overflow: hidden;
}
.reclaim__track i {
  display: block;
  height: 100%;
  border-radius: var(--r-pill);
  transition: width var(--t-slow) var(--ease-out);
}

.tabs {
  display: flex;
  gap: 8px;
  margin-bottom: 20px;
}
.tabs button {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 40px;
  padding: 0 16px;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-sm);
  background: var(--dy-surface);
  color: var(--dy-t-50);
  font-size: 13px;
  font-weight: 600;
  transition: all var(--t-fast) var(--ease-out);
}
.tabs button svg {
  width: 16px;
  height: 16px;
}
.tabs button span {
  padding: 1px 6px;
  border-radius: var(--r-sm);
  background: var(--dy-input);
  font-size: 10px;
}
.tabs button:hover {
  color: var(--dy-white);
  border-color: #444;
}
.tabs button.active {
  border-color: var(--dy-magenta);
  color: var(--dy-white);
  background: rgba(254, 44, 85, 0.12);
  box-shadow: 0 0 18px rgba(254, 44, 85, 0.12);
}
.tabs button.active span {
  background: var(--dy-magenta);
}

.board {
  padding: 24px;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-md);
  background: linear-gradient(180deg, #101118, var(--dy-surface) 180px);
}
.board__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding-bottom: 18px;
  border-bottom: 1px solid var(--dy-line);
}
.board__head h2 {
  margin: 0 0 5px;
  font-size: 17px;
}
.board__head p {
  margin: 0;
  color: var(--dy-t-50);
  font-size: 12px;
}
.board__head .dy-btn {
  height: 38px;
  flex: 0 0 auto;
}
.board__head .dy-btn svg {
  width: 15px;
  height: 15px;
}

.rooms {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(268px, 1fr));
  gap: 14px;
  padding-top: 18px;
}
.room {
  padding: 18px;
  animation: dy-rise 460ms var(--ease-out) both;
  transition: transform var(--t-base) var(--ease-out), border-color var(--t-fast) linear,
    box-shadow var(--t-base) var(--ease-out);
}
.room:hover {
  transform: translateY(-4px);
  border-color: rgba(37, 244, 238, 0.45);
  box-shadow: 0 14px 36px rgba(0, 0, 0, 0.55), inset 0 0 0 1px rgba(37, 244, 238, 0.06);
}
.room__top {
  display: flex;
  align-items: center;
  gap: 8px;
}
.room__icon {
  width: 34px;
  height: 34px;
  display: grid;
  place-items: center;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-sm);
  color: var(--dy-cyan);
}
.room__icon svg {
  width: 18px;
  height: 18px;
}
.room__id {
  color: var(--dy-t-30);
  font-family: monospace;
  font-size: 11px;
}
.room__lock {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-left: auto;
  padding: 3px 7px;
  border-radius: var(--r-sm);
  background: rgba(254, 44, 85, 0.12);
  color: var(--dy-magenta);
  font-size: 10px;
}
.room__lock svg {
  width: 11px;
  height: 11px;
}
.room__lock--open {
  background: rgba(37, 244, 238, 0.1);
  color: var(--dy-cyan);
}
.room h3 {
  margin: 16px 0 6px;
  font-size: 16px;
  line-height: 1.35;
}
.room__owner {
  margin: 0;
  color: var(--dy-t-50);
  font-size: 11px;
}
.room__owner span {
  font-family: monospace;
  color: var(--dy-t-30);
}
.room__meta {
  display: flex;
  gap: 12px;
  margin: 14px 0 16px;
  color: var(--dy-t-50);
  font-size: 11px;
}
.room__meta span {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.room__actions {
  display: flex;
  gap: 7px;
}
.room__enter {
  flex: 1;
  height: 36px;
  padding: 0 12px;
  font-size: 12px;
}
.room__enter svg {
  width: 14px;
  height: 14px;
}
.icon-btn {
  width: 36px;
  height: 36px;
  display: grid;
  place-items: center;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-sm);
  background: transparent;
  color: var(--dy-t-50);
  transition: all var(--t-fast) linear;
}
.icon-btn:hover {
  color: var(--dy-cyan);
  border-color: var(--dy-cyan);
}
.icon-btn--danger:hover {
  color: var(--dy-magenta);
  border-color: var(--dy-magenta);
}
.icon-btn svg {
  width: 15px;
  height: 15px;
}

.empty {
  display: grid;
  place-items: center;
  gap: 8px;
  padding: 54px 20px;
  text-align: center;
  color: var(--dy-t-50);
}
.empty__icon {
  width: 62px;
  height: 62px;
  display: grid;
  place-items: center;
  border: 1px dashed var(--dy-line);
  border-radius: var(--r-md);
  color: var(--dy-t-30);
  animation: dy-glow 3.5s ease-in-out infinite;
}
.empty__icon svg {
  width: 30px;
  height: 30px;
}
.empty h3 {
  margin: 10px 0 0;
  color: var(--dy-white);
  font-size: 15px;
}
.empty p {
  margin: 0;
  font-size: 12px;
}

/* 弹窗 */
.lightbox {
  position: fixed;
  inset: 0;
  z-index: 100;
  display: grid;
  place-items: center;
  padding: 20px;
  background: rgba(0, 0, 0, 0.78);
  backdrop-filter: blur(9px);
}
.dialog {
  width: min(460px, 100%);
  padding: 26px;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-lg);
  background: var(--dy-surface);
  box-shadow: 0 30px 90px #000;
}
.dialog__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 22px;
}
.dialog__eyebrow {
  color: var(--dy-cyan);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.18em;
}
.dialog__head h2 {
  margin: 6px 0 0;
  font-size: 20px;
}
.dialog__close {
  width: 30px;
  height: 30px;
  display: grid;
  place-items: center;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-sm);
  background: transparent;
  color: var(--dy-t-50);
}
.dialog__close:hover {
  color: var(--dy-magenta);
  border-color: var(--dy-magenta);
}
.dialog__close svg {
  width: 15px;
  height: 15px;
}
.item {
  display: grid;
  gap: 7px;
  margin-bottom: 16px;
}
.item span {
  color: var(--dy-t-50);
  font-size: 11px;
}
.item input {
  height: 42px;
  padding: 0 12px;
  border: 1px solid transparent;
  border-radius: var(--r-sm);
  background: var(--dy-input);
  color: var(--dy-white);
  outline: none;
  font-size: 13px;
}
.item input:focus {
  border-color: var(--dy-cyan);
  box-shadow: 0 0 0 3px rgba(37, 244, 238, 0.12);
}
.item input::placeholder {
  color: var(--dy-t-30);
}
.code-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
}
.confirm {
  margin: 0;
  color: var(--dy-t-75);
  font-size: 13px;
  line-height: 1.8;
}
.modal-error {
  margin-top: 10px;
  padding: 9px 11px;
  border-left: 2px solid var(--dy-magenta);
  background: rgba(254, 44, 85, 0.08);
  color: var(--dy-magenta);
  font-size: 12px;
}
.dialog__foot {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 22px;
  padding-top: 18px;
  border-top: 1px solid var(--dy-line);
}
.dialog__foot .dy-btn {
  height: 38px;
  min-width: 90px;
}
.dy-btn--danger {
  background: var(--dy-magenta);
}
.lightbox-enter-active,
.lightbox-leave-active {
  transition: opacity var(--t-base) var(--ease-out);
}
.lightbox-enter-active .dialog,
.lightbox-leave-active .dialog {
  transition: transform var(--t-base) var(--ease-snap), opacity var(--t-base) var(--ease-out);
}
.lightbox-enter-from,
.lightbox-leave-to {
  opacity: 0;
}
.lightbox-enter-from .dialog,
.lightbox-leave-to .dialog {
  transform: translateY(18px) scale(0.97);
  opacity: 0;
}
.toast {
  position: fixed;
  z-index: 200;
  left: 50%;
  bottom: 34px;
  transform: translateX(-50%);
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 11px 16px;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-sm);
  background: var(--dy-surface);
  box-shadow: 0 12px 36px #000;
  font-size: 12px;
}
.toast--error {
  border-left: 2px solid var(--dy-magenta);
}

@media (max-width: 760px) {
  .topbar__center {
    display: none;
  }
  .content {
    width: calc(100% - 28px);
    padding-top: 24px;
  }
  .greeting {
    align-items: flex-start;
    flex-direction: column;
  }
  .reclaim {
    width: 100%;
  }
  .board {
    padding: 16px;
  }
  .board__head {
    align-items: flex-start;
    flex-direction: column;
  }
}
</style>
