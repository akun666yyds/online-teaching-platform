<script setup>
import { reactive, ref, watch } from 'vue'
import UserAvatar from '@/components/UserAvatar.vue'
import { useUserStore } from '@/stores/user'

const props = defineProps({
  open: { type: Boolean, default: false },
  profile: { type: Object, default: null },
})
const emit = defineEmits(['close', 'saved'])
const store = useUserStore()

const form = reactive({ username: '', motto: '', email: '', birthday: '', gender: 'secret' })
const busy = ref(false)
const uploading = ref(false)
const error = ref('')
const message = ref('')
const fileInput = ref(null)

watch(
  () => props.open,
  (open) => {
    if (!open || !props.profile) return
    form.username = props.profile.username || ''
    form.motto = props.profile.motto || ''
    form.email = props.profile.email || ''
    form.birthday = props.profile.birthday || ''
    form.gender = props.profile.gender || 'secret'
    error.value = ''
    message.value = ''
  },
  { immediate: true },
)

function close() {
  if (!busy.value) emit('close')
}

async function pickAvatar(event) {
  const file = event.target.files?.[0]
  if (!file) return
  uploading.value = true
  error.value = ''
  try {
    await store.uploadAvatar(file)
    message.value = '头像已更新，点击保存使资料生效'
  } catch (err) {
    error.value = err.message || '头像上传失败'
  } finally {
    uploading.value = false
    event.target.value = ''
  }
}

async function save() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  message.value = ''
  try {
    const updated = await store.updateProfile({
      username: form.username.trim(),
      motto: form.motto.trim(),
      email: form.email.trim() || null,
      birthday: form.birthday || null,
      gender: form.gender,
    })
    emit('saved', updated)
    message.value = '资料已保存'
    setTimeout(() => emit('close'), 700)
  } catch (err) {
    error.value = err.message || '保存失败，请稍后再试'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <Transition name="lightbox">
    <div v-if="open" class="lightbox" @click.self="close">
      <div class="dialog" role="dialog" aria-modal="true" aria-label="编辑个人资料">
        <div class="dialog__glow"></div>
        <header class="dialog__head">
          <div>
            <div class="dialog__eyebrow">PROFILE SETTINGS</div>
            <h2>信息管理</h2>
          </div>
          <button class="dialog__close" title="关闭" @click="close">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M6 6l12 12M18 6 6 18" />
            </svg>
          </button>
        </header>

        <div class="avatar-row">
          <div class="avatar-row__pic">
            <UserAvatar
              :src="profile?.avatar"
              :name="form.username || profile?.uid"
              :size="76"
              ring
            />
            <span v-if="uploading" class="avatar-row__loading"><i class="spinner"></i></span>
          </div>
          <div class="avatar-row__info">
            <strong>{{ form.username || profile?.uid }}</strong>
            <span class="uid">UID · {{ profile?.uid }}</span>
            <p>UID 为登录凭证，注册后不可修改</p>
          </div>
          <input ref="fileInput" type="file" accept="image/*" hidden @change="pickAvatar" />
          <button class="dy-btn dy-btn--ghost avatar-row__btn" @click="fileInput?.click()">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
              <path d="M4 16V6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H6" />
              <circle cx="9" cy="10" r="2" />
              <path d="m4 17 5-4 4 3 3-2 4 3" />
            </svg>
            更换头像
          </button>
        </div>

        <div class="grid">
          <label class="item">
            <span>用户名（展示名）</span>
            <input v-model="form.username" type="text" maxlength="64" placeholder="你的昵称" />
          </label>
          <label class="item">
            <span>邮箱</span>
            <input v-model="form.email" type="email" maxlength="255" placeholder="name@example.com" />
          </label>
          <label class="item item--wide">
            <span>座右铭</span>
            <input v-model="form.motto" type="text" maxlength="120" placeholder="一句想对自己说的话" />
          </label>
          <label class="item">
            <span>生日</span>
            <input v-model="form.birthday" type="date" />
          </label>
          <label class="item">
            <span>性别</span>
            <select v-model="form.gender">
              <option value="secret">保密</option>
              <option value="male">男</option>
              <option value="female">女</option>
            </select>
          </label>
        </div>

        <div v-if="error" class="notice notice--error">{{ error }}</div>
        <div v-else-if="message" class="notice notice--ok">{{ message }}</div>

        <footer class="dialog__foot">
          <button class="dy-btn dy-btn--ghost" :disabled="busy" @click="close">取消</button>
          <button class="dy-btn" :disabled="busy || uploading" @click="save">
            <span v-if="busy" class="spinner"></span>
            {{ busy ? '保存中…' : '保存修改' }}
          </button>
        </footer>
      </div>
    </div>
  </Transition>
</template>

<style scoped>
.lightbox {
  position: fixed;
  inset: 0;
  z-index: 100;
  display: grid;
  place-items: center;
  padding: 20px;
  background: rgba(0, 0, 0, 0.78);
  backdrop-filter: blur(10px);
}
.dialog {
  position: relative;
  width: min(620px, 100%);
  max-height: calc(100vh - 40px);
  overflow-y: auto;
  padding: 28px;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-lg);
  background: var(--dy-surface);
  box-shadow: 0 30px 90px #000, 0 0 0 1px rgba(37, 244, 238, 0.06);
}
.dialog__glow {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  background: linear-gradient(90deg, var(--dy-cyan), var(--dy-magenta));
}
.dialog__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
}
.dialog__eyebrow {
  color: var(--dy-cyan);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.18em;
}
.dialog__head h2 {
  margin: 6px 0 0;
  font-size: 22px;
}
.dialog__close {
  width: 32px;
  height: 32px;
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
  width: 16px;
  height: 16px;
}
.avatar-row {
  display: flex;
  align-items: center;
  gap: 18px;
  margin: 24px 0;
  padding: 18px;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-md);
  background: #101118;
}
.avatar-row__pic {
  position: relative;
}
.avatar-row__loading {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  border-radius: 50%;
  background: rgba(0, 0, 0, 0.6);
}
.avatar-row__info {
  flex: 1;
  min-width: 0;
}
.avatar-row__info strong {
  display: block;
  font-size: 16px;
}
.avatar-row__info .uid {
  display: inline-block;
  margin-top: 4px;
  color: var(--dy-cyan);
  font-size: 12px;
  font-family: monospace;
}
.avatar-row__info p {
  margin: 6px 0 0;
  color: var(--dy-t-30);
  font-size: 11px;
}
.avatar-row__btn {
  height: 36px;
  padding: 0 12px;
  font-size: 12px;
}
.avatar-row__btn svg {
  width: 15px;
  height: 15px;
}
.grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}
.item {
  display: grid;
  gap: 7px;
}
.item--wide {
  grid-column: 1 / -1;
}
.item span {
  color: var(--dy-t-50);
  font-size: 11px;
}
.item input,
.item select {
  height: 40px;
  padding: 0 12px;
  border: 1px solid transparent;
  border-radius: var(--r-sm);
  background: var(--dy-input);
  color: var(--dy-white);
  outline: none;
  font-size: 13px;
  transition: border-color var(--t-fast) linear, box-shadow var(--t-base) var(--ease-out);
}
.item input:focus,
.item select:focus {
  border-color: var(--dy-cyan);
  box-shadow: 0 0 0 3px rgba(37, 244, 238, 0.12);
}
.item input::placeholder {
  color: var(--dy-t-30);
}
.notice {
  margin-top: 16px;
  padding: 10px 12px;
  border-left: 2px solid var(--dy-cyan);
  border-radius: var(--r-sm);
  background: rgba(37, 244, 238, 0.07);
  font-size: 12px;
}
.notice--error {
  border-left-color: var(--dy-magenta);
  background: rgba(254, 44, 85, 0.08);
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
  min-width: 100px;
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
  transform: translateY(20px) scale(0.97);
  opacity: 0;
}
@media (max-width: 560px) {
  .grid {
    grid-template-columns: 1fr;
  }
  .avatar-row {
    flex-wrap: wrap;
  }
}
</style>
