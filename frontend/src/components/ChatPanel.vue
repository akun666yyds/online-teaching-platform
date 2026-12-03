<script setup>
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import UserAvatar from '@/components/UserAvatar.vue'
import { classroomApi } from '@/api/classroom'

const props = defineProps({
  roomId: { type: Number, required: true },
  messages: { type: Array, default: () => [] },
  myId: { type: Number, default: 0 },
  channelName: { type: String, default: '' },
  peerMap: { type: Object, default: () => ({}) },
})
const emit = defineEmits(['send'])

const EMOJIS = ['👏', '👍', '🎉', '🔥', '😂', '❤️', '🤔', '🙌', '💯', '😮', '🎊', '✨', '💪', '😅', '🥳', '🤯', '👀', '🙏', '💬', '⭐']

const draft = ref('')
const listEl = ref(null)
const fileEl = ref(null)
const showEmoji = ref(false)
const recording = ref(false)
const seconds = ref(0)
const busy = ref(false)
const error = ref('')
const playingId = ref(null)
const audioEl = ref(null)

let recorder = null
let chunks = []
let stream = null
let timer = null
let startedAt = 0

function scrollBottom() {
  nextTick(() => {
    if (listEl.value) listEl.value.scrollTop = listEl.value.scrollHeight
  })
}

watch(() => props.messages.length, scrollBottom)

function sendText() {
  const content = draft.value.trim()
  if (!content) return
  emit('send', { kind: 'text', content })
  draft.value = ''
  showEmoji.value = false
}

function pickEmoji(emoji) {
  draft.value += emoji
  nextTick(() => listEl.value?.focus?.())
}

async function sendImageFile(file) {
  if (!file) return
  if (!file.type.startsWith('image/') && !/\.(png|jpe?g|gif|webp|bmp|avif|svg)$/i.test(file.name || '')) {
    error.value = `不支持的图片类型：${file.type || file.name || '未知'}`
    return
  }
  busy.value = true
  error.value = ''
  try {
    const result = await classroomApi.upload(props.roomId, file, 'image', file.name || 'paste.png')
    emit('send', { kind: 'image', content: result.url, meta: { name: file.name || '图片' } })
  } catch (err) {
    error.value = err.message || '图片发送失败'
  } finally {
    busy.value = false
  }
}

async function pickImage(event) {
  const file = event.target.files?.[0]
  await sendImageFile(file)
  event.target.value = ''
}

/** 粘贴截图直接发送（粘贴的文件常无扩展名，后端按魔数识别）。 */
async function onPaste(event) {
  const files = [...(event.clipboardData?.files || [])].filter((f) => f.type.startsWith('image/'))
  if (files.length) {
    event.preventDefault()
    await sendImageFile(files[0])
  }
}

function onDrop(event) {
  const file = [...(event.dataTransfer?.files || [])].find((f) => f.type.startsWith('image/'))
  if (file) {
    event.preventDefault()
    sendImageFile(file)
  }
}

async function toggleVoice() {
  if (recording.value) {
    recorder?.stop()
    return
  }
  if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
    error.value = '当前浏览器不支持语音录制'
    return
  }
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    const mime = MediaRecorder.isTypeSupported('audio/webm') ? 'audio/webm' : ''
    recorder = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined)
    chunks = []
    recorder.ondataavailable = (event) => {
      if (event.data.size) chunks.push(event.data)
    }
    recorder.onstop = async () => {
      clearInterval(timer)
      stream?.getTracks().forEach((track) => track.stop())
      const duration = Math.max(1, Math.round((Date.now() - startedAt) / 1000))
      const blob = new Blob(chunks, { type: recorder?.mimeType || 'audio/webm' })
      recording.value = false
      seconds.value = 0
      if (!blob.size) return
      busy.value = true
      try {
        const result = await classroomApi.upload(props.roomId, blob, 'voice', 'voice.webm')
        emit('send', { kind: 'voice', content: result.url, meta: { duration } })
      } catch (err) {
        error.value = err.message || '语音发送失败'
      } finally {
        busy.value = false
      }
    }
    recorder.start()
    startedAt = Date.now()
    recording.value = true
    timer = setInterval(() => (seconds.value = Math.round((Date.now() - startedAt) / 1000)), 250)
  } catch (err) {
    error.value = `无法录音：${err.message || '麦克风权限被拒绝'}`
  }
}

function playVoice(message) {
  if (!audioEl.value) return
  if (playingId.value === message.id) {
    audioEl.value.pause()
    playingId.value = null
    return
  }
  audioEl.value.src = message.content
  audioEl.value.play()
  playingId.value = message.id
}

function permissionLabel(userId) {
  const permission = props.peerMap[userId]?.permission
  if (permission === 'host') return '房主'
  if (permission === 'cohost') return '教师'
  return ''
}

onBeforeUnmount(() => {
  clearInterval(timer)
  if (recorder?.state === 'recording') recorder.stop()
  stream?.getTracks().forEach((track) => track.stop())
})
</script>

<template>
  <aside class="chat">
    <div class="chat__head">
      <div>
        <h2>{{ channelName || '频道聊天' }}</h2>
        <span>图文 · Emoji · 语音留言</span>
      </div>
      <span class="chat__count">{{ messages.length }}</span>
    </div>

    <div ref="listEl" class="chat__list" @dragover.prevent @drop="onDrop">
      <div v-if="!messages.length" class="chat__empty">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.3">
          <path d="M20 15a3 3 0 0 1-3 3H8l-4 3V6a3 3 0 0 1 3-3h10a3 3 0 0 1 3 3v9Z" />
        </svg>
        <p>还没有消息，说点什么吧</p>
      </div>

      <div
        v-for="msg in messages"
        :key="msg.id"
        class="bubble"
        :class="{ 'bubble--mine': msg.user_id === myId }"
      >
        <UserAvatar :src="msg.avatar" :name="msg.username" :size="32" />
        <div class="bubble__main">
          <div class="bubble__meta">
            <strong>{{ msg.username }}</strong>
            <span v-if="permissionLabel(msg.user_id)" class="badge">{{ permissionLabel(msg.user_id) }}</span>
            <time>{{ new Date(msg.created_at).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }) }}</time>
          </div>
          <div class="bubble__content">
            <template v-if="msg.kind === 'image'">
              <a :href="msg.content" target="_blank" rel="noopener">
                <img :src="msg.content" :alt="msg.meta?.name || '图片消息'" />
              </a>
            </template>
            <button v-else-if="msg.kind === 'voice'" class="voice" @click="playVoice(msg)">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
                <path d="M4 9v6h4l5 4V5L8 9H4ZM17 9a4 4 0 0 1 0 6M19 6a8 8 0 0 1 0 12" />
              </svg>
              <span class="voice__bars"><i></i><i></i><i></i><i></i><i></i></span>
              <b>{{ msg.meta?.duration || 1 }}″</b>
              <span class="voice__state">{{ playingId === msg.id ? '播放中' : '语音留言' }}</span>
            </button>
            <p v-else>{{ msg.content }}</p>
          </div>
        </div>
      </div>
    </div>

    <div v-if="error" class="chat__error">{{ error }}</div>

    <div class="composer">
      <div v-if="showEmoji" class="emoji-grid">
        <button v-for="emoji in EMOJIS" :key="emoji" @click="pickEmoji(emoji)">{{ emoji }}</button>
      </div>
      <div class="composer__row">
        <button class="icon" :class="{ active: showEmoji }" title="表情" @click="showEmoji = !showEmoji">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
            <circle cx="12" cy="12" r="9" />
            <path d="M8.5 14.5a4.5 4.5 0 0 0 7 0M9 9.5v.5M15 9.5v.5" />
          </svg>
        </button>
        <input
          v-model="draft"
          type="text"
          maxlength="1000"
          placeholder="输入消息，Enter 发送…（可粘贴截图）"
          @keyup.enter="sendText"
          @paste="onPaste"
        />
        <input ref="fileEl" type="file" accept="image/*,.avif,.bmp,.svg" hidden @change="pickImage" />
        <button class="icon" :disabled="busy" title="发送图片" @click="fileEl?.click()">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
            <rect x="3" y="4" width="18" height="16" rx="2" />
            <circle cx="9" cy="10" r="2" />
            <path d="m4 18 5-4 4 3 3-2 4 3" />
          </svg>
        </button>
        <button class="icon" :class="{ recording }" :disabled="busy" :title="recording ? '停止并发送' : '录制语音'" @click="toggleVoice">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
            <rect x="9" y="3" width="6" height="12" rx="3" />
            <path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
          </svg>
        </button>
        <button class="send" :disabled="!draft.trim() || busy" @click="sendText">发送</button>
      </div>
      <div v-if="recording" class="recording">
        <span class="recording__dot"></span> 正在录音 {{ seconds }}s · 再次点击发送
      </div>
    </div>

    <audio ref="audioEl" hidden @ended="playingId = null"></audio>
  </aside>
</template>

<style scoped>
.chat {
  display: flex;
  flex-direction: column;
  min-height: 0;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-md);
  background: var(--dy-surface);
  overflow: hidden;
}
.chat__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 13px 15px;
  border-bottom: 1px solid var(--dy-line);
}
.chat__head h2 {
  margin: 0 0 3px;
  font-size: 14px;
}
.chat__head span {
  color: var(--dy-t-30);
  font-size: 10px;
}
.chat__count {
  padding: 2px 7px;
  border-radius: var(--r-sm);
  background: var(--dy-input);
  color: var(--dy-t-50);
  font-size: 10px;
}
.chat__list {
  flex: 1;
  min-height: 180px;
  overflow-y: auto;
  padding: 14px;
}
.chat__empty {
  display: grid;
  place-items: center;
  gap: 10px;
  height: 100%;
  color: var(--dy-t-30);
  font-size: 11px;
}
.chat__empty svg {
  width: 38px;
  height: 38px;
}
.bubble {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 16px;
  animation: dy-rise 260ms var(--ease-out) both;
}
.bubble--mine {
  flex-direction: row-reverse;
}
.bubble__main {
  max-width: calc(100% - 42px);
}
.bubble__meta {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 5px;
  font-size: 10px;
}
.bubble--mine .bubble__meta {
  flex-direction: row-reverse;
}
.bubble__meta strong {
  color: var(--dy-t-75);
  font-size: 11px;
}
.bubble__meta time {
  color: var(--dy-t-30);
}
.badge {
  padding: 1px 5px;
  border-radius: var(--r-sm);
  background: rgba(37, 244, 238, 0.12);
  color: var(--dy-cyan);
  font-size: 9px;
}
.bubble__content p {
  margin: 0;
  padding: 8px 11px;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-md);
  background: #101118;
  color: var(--dy-text-secondary);
  font-size: 12px;
  line-height: 1.6;
  word-break: break-word;
}
.bubble--mine .bubble__content p {
  border-color: rgba(254, 44, 85, 0.3);
  background: rgba(254, 44, 85, 0.13);
  color: #fff;
}
.bubble__content img {
  display: block;
  max-width: 190px;
  max-height: 160px;
  border-radius: var(--r-sm);
  border: 1px solid var(--dy-line);
}
.voice {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 8px 11px;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-md);
  background: #101118;
  color: var(--dy-t-75);
  font-size: 11px;
}
.voice svg {
  width: 16px;
  height: 16px;
  color: var(--dy-cyan);
}
.voice b {
  color: var(--dy-white);
}
.voice__state {
  color: var(--dy-t-30);
  font-size: 10px;
}
.voice__bars {
  display: flex;
  align-items: center;
  gap: 2px;
  height: 14px;
}
.voice__bars i {
  width: 2px;
  height: 100%;
  background: var(--dy-cyan);
  animation: dy-bars 900ms ease-in-out infinite;
}
.chat__error {
  padding: 7px 12px;
  background: rgba(254, 44, 85, 0.1);
  color: var(--dy-magenta);
  font-size: 11px;
}
.composer {
  position: relative;
  padding: 10px;
  border-top: 1px solid var(--dy-line);
}
.composer__row {
  display: flex;
  align-items: center;
  gap: 5px;
}
.composer__row input[type='text'] {
  flex: 1;
  min-width: 0;
  height: 34px;
  padding: 0 9px;
  border: 1px solid transparent;
  border-radius: var(--r-sm);
  background: var(--dy-input);
  color: #fff;
  outline: none;
  font-size: 12px;
}
.composer__row input[type='text']:focus {
  border-color: var(--dy-cyan);
}
.icon,
.send {
  height: 32px;
  min-width: 32px;
  display: grid;
  place-items: center;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-sm);
  background: transparent;
  color: var(--dy-t-50);
}
.icon svg {
  width: 15px;
  height: 15px;
}
.icon:hover,
.icon.active {
  color: var(--dy-cyan);
  border-color: var(--dy-cyan);
}
.icon.recording {
  color: var(--dy-magenta);
  border-color: var(--dy-magenta);
  animation: dy-pulse 1s infinite;
}
.send {
  min-width: 46px;
  border-color: var(--dy-magenta);
  background: var(--dy-magenta);
  color: #fff;
  font-size: 11px;
  font-weight: 700;
}
.send:disabled {
  opacity: 0.4;
}
.emoji-grid {
  display: grid;
  grid-template-columns: repeat(10, 1fr);
  gap: 2px;
  margin-bottom: 8px;
  padding: 7px;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-sm);
  background: #101118;
}
.emoji-grid button {
  height: 26px;
  border: 0;
  border-radius: var(--r-sm);
  background: transparent;
  font-size: 16px;
}
.emoji-grid button:hover {
  background: var(--dy-input);
}
.recording {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 7px;
  color: var(--dy-magenta);
  font-size: 11px;
}
.recording__dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--dy-magenta);
  animation: dy-pulse 900ms infinite;
}
</style>
