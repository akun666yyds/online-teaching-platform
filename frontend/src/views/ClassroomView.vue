<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import BrandMark from '@/components/BrandMark.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import ChannelTabs from '@/components/ChannelTabs.vue'
import ParticipantBar from '@/components/ParticipantBar.vue'
import VideoTile from '@/components/VideoTile.vue'
import Whiteboard from '@/components/Whiteboard.vue'
import ChatPanel from '@/components/ChatPanel.vue'
import { classroomApi } from '@/api/classroom'
import { createClassroomSocket } from '@/api/socket'
import { useWebRTC } from '@/composables/useWebRTC'
import { useUserStore } from '@/stores/user'

const route = useRoute()
const router = useRouter()
const store = useUserStore()
const roomId = Number(route.params.id)

const room = ref(null)
const channels = ref([])
const activeChannelId = ref(0)
const messagesByChannel = reactive({})
const strokesByChannel = reactive({})
const peers = ref([])
const unread = reactive({})
const connection = ref('connecting')
const loading = ref(true)
const fatal = ref('')
const toast = ref(null)
const myApproved = ref(false)

let socket = null
let rtc = null

const activeChannel = computed(() => channels.value.find((item) => item.id === activeChannelId.value) || null)
const activeMessages = computed(() => messagesByChannel[activeChannelId.value] || [])
const activeStrokes = computed(() => strokesByChannel[activeChannelId.value] || [])
const myPeer = computed(() => peers.value.find((peer) => peer.user_id === store.profile?.id) || null)
const myPermission = computed(() => room.value?.my_permission || myPeer.value?.permission || 'participant')
const canManage = computed(() => ['host', 'cohost'].includes(myPermission.value))
const peerMap = computed(() => Object.fromEntries(peers.value.map((peer) => [peer.user_id, peer])))
// 摄像头与屏幕共享是两路独立流：published_camera / published_screen 可同时为真（画中画共存）
// 兼容旧 roster（仅有 published 布尔）
const videoPeers = computed(() =>
  peers.value.filter((peer) => {
    if (peer.user_id === store.profile?.id) return false
    const cam = peer.published_camera ?? peer.published ?? false
    const screen = peer.published_screen ?? false
    return Boolean(cam || screen)
  }),
)

function notify(message, tone = 'ok') {
  toast.value = { message, tone }
  setTimeout(() => (toast.value = null), 2600)
}

function applySnapshot(snapshot) {
  room.value = snapshot.room
  channels.value = snapshot.channels || []
  const grouped = {}
  for (const message of snapshot.messages || []) {
    const key = message.channel_id ?? 0
    if (!grouped[key]) grouped[key] = []
    grouped[key].push(message)
  }
  Object.keys(messagesByChannel).forEach((key) => delete messagesByChannel[key])
  Object.assign(messagesByChannel, grouped)

  const strokes = {}
  for (const [key, list] of Object.entries(snapshot.strokes || {})) strokes[key] = list
  Object.keys(strokesByChannel).forEach((key) => delete strokesByChannel[key])
  Object.assign(strokesByChannel, strokes)

  peers.value = snapshot.members || []
  if (!activeChannelId.value && channels.value.length) activeChannelId.value = channels.value[0].id
}

function send(type, data) {
  if (!socket?.send(type, data)) notify('连接尚未就绪，请稍后再试', 'error')
}

function selectChannel(id) {
  activeChannelId.value = id
  unread[id] = 0
  send('channel.join', { channel_id: id })
}

function handleMessage(msg) {
  switch (msg.type) {
    case 'snapshot':
      applySnapshot(msg.data)
      break
    case 'client.reconnected':
      // 重连后服务端是全新 Peer：旧 PC 全部作废，重置后重新声明发布状态，
      // 服务端随后的 roster 广播会触发各端重新 offer/answer 重建媒体
      rtc?.reset()
      rtc?.republish()
      classroomApi.snapshot(roomId).then(applySnapshot).catch((err) => notify(err.message, 'error'))
      break
    case 'presence.roster':
      peers.value = msg.peers
      rtc?.onRoster(msg.peers)
      break
    case 'chat.message': {
      const key = msg.message.channel_id ?? 0
      if (!messagesByChannel[key]) messagesByChannel[key] = []
      messagesByChannel[key].push(msg.message)
      if (key !== activeChannelId.value) unread[key] = (unread[key] || 0) + 1
      break
    }
    case 'whiteboard.stroke': {
      const key = msg.stroke.channel_id
      if (!strokesByChannel[key]) strokesByChannel[key] = []
      strokesByChannel[key].push(msg.stroke)
      break
    }
    case 'whiteboard.removed':
      for (const list of Object.values(strokesByChannel)) {
        const index = list.findIndex((stroke) => stroke.id === msg.stroke_id)
        if (index >= 0) list.splice(index, 1)
      }
      break
    case 'whiteboard.cleared':
      strokesByChannel[msg.channel_id] = []
      notify('白板已清空')
      break
    case 'channel.created':
      if (!channels.value.some((item) => item.id === msg.channel.id)) channels.value.push(msg.channel)
      notify(`频道「${msg.channel.name}」已创建`)
      break
    case 'channel.deleted':
      channels.value = channels.value.filter((item) => item.id !== msg.channel_id)
      if (activeChannelId.value === msg.channel_id) {
        activeChannelId.value = channels.value[0]?.id || 0
        selectChannel(activeChannelId.value)
      }
      break
    case 'host.talk':
      myApproved.value = msg.approved
      notify(msg.approved ? '主持人已批准连麦，点击「连麦」开启摄像头' : '主持人取消了你的连麦权限')
      if (!msg.approved) rtc?.stopPublish()
      break
    case 'host.kicked':
      notify(msg.message || '你已被移出教室', 'error')
      setTimeout(() => router.replace('/home'), 1200)
      break
    case 'error':
      notify(msg.message || '操作失败', 'error')
      break
    default:
      rtc?.handleMessage(msg)
  }
}

onMounted(async () => {
  try {
    if (!store.profile) await store.fetchProfile()
    socket = createClassroomSocket(
      roomId,
      store.token,
      handleMessage,
      (state) => (connection.value = state),
    )
    rtc = useWebRTC(socket, roomId, store.profile?.id)
    // 主持人 / 教师入会即尝试开启摄像头；无权限时按钮仍可手动开启
    setTimeout(() => {
      if (canManage.value) rtc.startPublish()
    }, 600)
  } catch (err) {
    fatal.value = err.message || '无法进入教室'
  } finally {
    loading.value = false
  }
})

onBeforeUnmount(() => {
  socket?.close()
  rtc?.cleanup()
})

async function leave() {
  socket?.close()
  rtc?.cleanup()
  router.replace('/home')
}

function createChannel(name) {
  send('channel.create', { name, kind: 'text' })
}

function deleteChannel(id) {
  send('channel.delete', { channel_id: id })
}

function sendChat(payload) {
  send('chat.send', { ...payload, channel_id: activeChannelId.value })
}

function onStroke(payload) {
  send('whiteboard.stroke', { channel_id: activeChannelId.value, payload })
}

function onUndo() {
  const mine = [...activeStrokes.value].reverse().find((stroke) => stroke.user_id === store.profile?.id)
  if (!mine) {
    notify('没有可撤销的笔画', 'error')
    return
  }
  send('whiteboard.undo', { stroke_id: mine.id })
}

function onClear() {
  send('whiteboard.clear', { channel_id: activeChannelId.value })
}

function raiseHand() {
  send('presence.hand', { raised: !myPeer.value?.hand })
}

function publish() {
  if (!canManage.value && !myPeer.value?.talk_approved) {
    notify('请先举手，等待主持人批准后连麦', 'error')
    return
  }
  rtc?.startPublish()
}
</script>

<template>
  <div class="meeting">
    <header class="topbar">
      <BrandMark size="sm" subtitle="LIVE TEACHING" />
      <div class="topbar__mid">
        <div class="roomline">
          <span class="live"><i></i> LIVE</span>
          <strong>{{ room?.name || '教室' }}</strong>
          <span class="net" :class="`net--${connection}`">
            {{ { open: '已连接', connecting: '连接中', closed: '已断开', error: '异常' }[connection] }}
          </span>
        </div>
        <ChannelTabs
          :channels="channels"
          :active-id="activeChannelId"
          :unread="unread"
          :can-manage="canManage"
          @select="selectChannel"
          @create="createChannel"
          @delete="deleteChannel"
        />
      </div>
      <div class="topbar__right">
        <span class="identity" :class="`identity--${myPermission}`">
          {{ { host: '房主', cohost: '教师', participant: '学生' }[myPermission] }}
        </span>
        <button class="round" :class="{ on: rtc?.micOn.value }" title="麦克风" @click="rtc?.publishing.value ? rtc?.toggleMic() : publish()">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
            <rect x="9" y="3" width="6" height="12" rx="3" />
            <path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
          </svg>
        </button>
        <button class="round" :class="{ on: rtc?.cameraOn.value }" title="摄像头" @click="rtc?.publishing.value ? rtc?.toggleCamera() : publish()">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
            <rect x="3" y="6" width="13" height="12" rx="2" />
            <path d="m16 10 5-3v10l-5-3" />
          </svg>
        </button>
        <button class="round" :class="{ on: rtc?.screenSharing.value }" title="共享屏幕" @click="rtc?.shareScreen()">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
            <rect x="3" y="4" width="18" height="13" rx="2" />
            <path d="M8 21h8M12 17v4" />
          </svg>
        </button>
        <UserAvatar :src="store.profile?.avatar" :name="store.profile?.username" :size="30" @click="router.push('/profile')" />
        <button class="leave" @click="leave">离开</button>
      </div>
    </header>

    <div v-if="loading" class="state"><span class="spinner"></span> 正在进入会议…</div>
    <div v-else-if="fatal" class="state state--error">
      <h2>无法进入教室</h2>
      <p>{{ fatal }}</p>
      <button class="dy-btn" @click="router.push('/home')">返回工作台</button>
    </div>

    <main v-else class="meeting__body">
      <section class="stage">
        <div class="videos">
          <VideoTile
            v-if="rtc?.publishing.value"
            :stream="rtc?.localStream.value"
            :label="store.displayName + '（我）'"
            :uid="store.profile?.uid"
            :avatar="store.profile?.avatar"
            :muted="true"
            :speaking="rtc?.micOn.value"
            :camera-on="rtc?.cameraOn.value"
          />
          <VideoTile
            v-if="rtc?.screenSharing.value"
            :stream="rtc?.localScreenStream.value"
            :label="store.displayName + ' 的屏幕'"
            :uid="store.profile?.uid"
            :muted="true"
            :camera-on="true"
            :screen="true"
          />
          <!-- 每个远端参会者最多两个 tile：摄像头画面 + 屏幕共享画面（共存/画中画） -->
          <template v-for="peer in videoPeers" :key="peer.user_id">
            <VideoTile
              v-if="peer.published_camera ?? peer.published ?? false"
              :stream="rtc?.remoteStreams[`${peer.user_id}:camera`]"
              :label="peer.username"
              :uid="peer.uid"
              :avatar="peer.avatar"
              :speaking="peer.speaking"
              :camera-on="peer.camera"
            />
            <VideoTile
              v-if="peer.published_screen"
              :stream="rtc?.remoteStreams[`${peer.user_id}:screen`]"
              :label="peer.username + ' 的屏幕'"
              :uid="peer.uid"
              :avatar="peer.avatar"
              :camera-on="true"
              :screen="true"
            />
          </template>
          <div v-if="!rtc?.publishing.value && !rtc?.screenSharing.value && !videoPeers.length" class="videos__empty">
            <span class="chip__dot"></span>
            摄像头未开启 · 房主入会默认开播，学生需举手申请连麦
          </div>
        </div>

        <Whiteboard
          :strokes="activeStrokes"
          :can-manage="canManage"
          :channel-id="activeChannelId"
          @stroke="onStroke"
          @undo="onUndo"
          @clear="onClear"
        />
      </section>

      <aside class="side">
        <ParticipantBar
          :peers="peers"
          :my-id="store.profile?.id"
          :my-permission="myPermission"
          @hand="raiseHand"
          @publish="publish"
          @unpublish="rtc?.stopPublish()"
          @mute-all="send('host.mute-all')"
          @talk="send('host.talk', $event)"
          @kick="send('host.kick', { user_id: $event })"
        />
        <ChatPanel
          :room-id="roomId"
          :messages="activeMessages"
          :my-id="store.profile?.id"
          :channel-name="activeChannel?.name"
          :peer-map="peerMap"
          @send="sendChat"
        />
      </aside>
    </main>

    <div v-if="rtc?.error.value" class="floating-error">{{ rtc?.error.value }}</div>
    <Transition name="switch">
      <div v-if="toast" class="toast" :class="{ 'toast--error': toast.tone === 'error' }">
        <span class="chip__dot"></span>{{ toast.message }}
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.meeting {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background: var(--dy-black);
}
.topbar {
  display: flex;
  align-items: center;
  gap: 18px;
  min-height: 62px;
  padding: 8px 20px;
  border-bottom: 1px solid var(--dy-line);
  background: rgba(0, 0, 0, 0.92);
}
.topbar__mid {
  flex: 1;
  min-width: 0;
  display: grid;
  gap: 6px;
}
.roomline {
  display: flex;
  align-items: center;
  gap: 9px;
  font-size: 12px;
}
.roomline strong {
  font-size: 13px;
}
.live {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 8px;
  border-radius: var(--r-pill);
  background: var(--dy-magenta);
  font-size: 9px;
  font-weight: 800;
}
.live i {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #fff;
  animation: dy-pulse 1.4s infinite;
}
.net {
  color: var(--dy-t-30);
  font-size: 10px;
}
.net--open { color: var(--dy-cyan); }
.net--closed, .net--error { color: var(--dy-magenta); }
.topbar__right {
  display: flex;
  align-items: center;
  gap: 6px;
}
.identity {
  padding: 3px 7px;
  border-radius: var(--r-sm);
  background: var(--dy-input);
  color: var(--dy-t-75);
  font-size: 10px;
}
.identity--host { background: rgba(254, 44, 85, 0.18); color: var(--dy-magenta); }
.identity--cohost { background: rgba(37, 244, 238, 0.16); color: var(--dy-cyan); }
.round {
  width: 32px;
  height: 32px;
  display: grid;
  place-items: center;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-sm);
  background: transparent;
  color: var(--dy-t-50);
}
.round svg { width: 15px; height: 15px; }
.round:hover { border-color: var(--dy-cyan); color: var(--dy-cyan); }
.round.on { border-color: var(--dy-magenta); color: var(--dy-magenta); background: rgba(254, 44, 85, 0.12); }
.leave {
  height: 32px;
  padding: 0 10px;
  border: 1px solid rgba(254, 44, 85, 0.5);
  border-radius: var(--r-sm);
  background: transparent;
  color: var(--dy-magenta);
  font-size: 11px;
}
.leave:hover { background: var(--dy-magenta); color: #fff; }
.state {
  flex: 1;
  display: grid;
  place-content: center;
  justify-items: center;
  gap: 8px;
  color: var(--dy-t-50);
}
.state--error { color: var(--dy-magenta); }
.meeting__body {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: minmax(0, 1fr) 330px;
  gap: 12px;
  width: min(1520px, calc(100% - 32px));
  margin: 0 auto;
  padding: 12px 0 18px;
}
.stage {
  display: grid;
  grid-template-rows: auto minmax(300px, 1fr);
  gap: 12px;
  min-height: 0;
}
.videos {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
  gap: 8px;
  max-height: 240px;
  overflow: auto;
}
.videos__empty {
  grid-column: 1 / -1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  min-height: 92px;
  border: 1px dashed var(--dy-line);
  border-radius: var(--r-sm);
  color: var(--dy-t-50);
  font-size: 11px;
}
.side {
  display: grid;
  grid-template-rows: auto minmax(240px, 1fr);
  gap: 12px;
  min-height: 0;
}
.toast,
.floating-error {
  position: fixed;
  z-index: 200;
  left: 50%;
  bottom: 28px;
  transform: translateX(-50%);
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 15px;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-sm);
  background: var(--dy-surface);
  box-shadow: 0 12px 40px #000;
  font-size: 12px;
}
.toast--error,
.floating-error {
  border-left: 2px solid var(--dy-magenta);
  color: var(--dy-magenta);
}
.floating-error { bottom: 74px; }
@media (max-width: 1050px) {
  .meeting__body { grid-template-columns: 1fr; }
  .side { grid-template-rows: auto 420px; }
  .topbar { flex-wrap: wrap; }
}
</style>
