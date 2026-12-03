<script setup>
import UserAvatar from '@/components/UserAvatar.vue'

const props = defineProps({
  peers: { type: Array, default: () => [] },
  myId: { type: Number, default: 0 },
  myPermission: { type: String, default: 'participant' },
})
const emit = defineEmits(['hand', 'publish', 'unpublish', 'mute-all', 'talk', 'kick'])

const isHost = () => props.myPermission === 'host'
const isManager = () => ['host', 'cohost'].includes(props.myPermission)

function label(peer) {
  if (peer.permission === 'host') return '房主'
  if (peer.permission === 'cohost') return '教师'
  return '学生'
}
</script>

<template>
  <aside class="participants">
    <div class="participants__head">
      <h2>参会成员</h2>
      <span>{{ peers.length }}</span>
    </div>

    <div class="controls">
      <button v-if="isManager()" class="ctrl" @click="emit('mute-all')">全体静音</button>
      <button v-if="!isManager()" class="ctrl" @click="emit('hand')">✋ 举手</button>
      <button v-if="isManager()" class="ctrl ctrl--cyan" @click="emit('publish')">开启摄像头</button>
      <button v-else-if="peers.find((p) => p.user_id === myId)?.talk_approved" class="ctrl ctrl--cyan" @click="emit('publish')">连麦</button>
      <button v-else class="ctrl" disabled>等待主持人批准</button>
    </div>

    <div class="list">
      <div v-for="peer in peers" :key="peer.user_id" class="member">
        <UserAvatar :src="peer.avatar" :name="peer.username" :size="34" />
        <div class="member__info">
          <strong>{{ peer.username }}<span v-if="peer.user_id === myId">（我）</span></strong>
          <small>{{ peer.uid }}</small>
        </div>
        <div class="member__tags">
          <span class="role" :class="`role--${peer.permission}`">{{ label(peer) }}</span>
          <span v-if="peer.hand" class="flag hand" title="举手">✋</span>
          <span v-if="peer.mic" class="flag mic" title="麦克风开启">🎙</span>
          <span v-if="peer.published" class="flag live" title="正在推流">●</span>
        </div>
        <div v-if="isHost() && peer.user_id !== myId" class="member__ops">
          <button
            v-if="peer.hand"
            class="op"
            @click="emit('talk', { user_id: peer.user_id, approved: true })"
          >批准</button>
          <button class="op op--danger" @click="emit('kick', peer.user_id)">移出</button>
        </div>
      </div>
    </div>

    <div class="hint">
      <span class="dot"></span>
      房主可创建 / 删除频道、清屏、全体静音与移出成员；教师可创建频道与清屏；学生可聊天、绘画、举手连麦。
    </div>
  </aside>
</template>

<style scoped>
.participants {
  display: flex;
  flex-direction: column;
  min-height: 0;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-md);
  background: var(--dy-surface);
  overflow: hidden;
}
.participants__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 14px;
  border-bottom: 1px solid var(--dy-line);
}
.participants__head h2 {
  margin: 0;
  font-size: 14px;
}
.participants__head span {
  padding: 2px 7px;
  border-radius: var(--r-sm);
  background: var(--dy-input);
  color: var(--dy-t-50);
  font-size: 10px;
}
.controls {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 10px 12px;
  border-bottom: 1px solid var(--dy-line);
}
.ctrl {
  height: 28px;
  padding: 0 9px;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-sm);
  background: transparent;
  color: var(--dy-t-75);
  font-size: 11px;
  transition: all var(--t-fast) linear;
}
.ctrl:hover:not(:disabled) {
  border-color: var(--dy-cyan);
  color: var(--dy-cyan);
}
.ctrl--cyan {
  border-color: rgba(37, 244, 238, 0.4);
  color: var(--dy-cyan);
}
.ctrl:disabled {
  opacity: 0.4;
}
.list {
  flex: 1;
  min-height: 120px;
  overflow-y: auto;
  padding: 4px 12px;
}
.member {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 0;
  border-bottom: 1px solid rgba(47, 47, 47, 0.6);
  flex-wrap: wrap;
}
.member__info {
  flex: 1;
  min-width: 60px;
  display: grid;
  gap: 2px;
}
.member__info strong {
  font-size: 11px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.member__info small {
  color: var(--dy-t-30);
  font-size: 9px;
  font-family: monospace;
}
.member__tags {
  display: flex;
  align-items: center;
  gap: 3px;
}
.role {
  padding: 1px 5px;
  border-radius: var(--r-sm);
  font-size: 9px;
  background: var(--dy-input);
  color: var(--dy-t-50);
}
.role--host {
  background: rgba(254, 44, 85, 0.16);
  color: var(--dy-magenta);
}
.role--cohost {
  background: rgba(37, 244, 238, 0.14);
  color: var(--dy-cyan);
}
.flag {
  font-size: 10px;
}
.flag.live {
  color: var(--dy-magenta);
  animation: dy-pulse 1.5s infinite;
}
.member__ops {
  display: flex;
  gap: 4px;
  width: 100%;
  justify-content: flex-end;
}
.op {
  height: 22px;
  padding: 0 7px;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-sm);
  background: transparent;
  color: var(--dy-cyan);
  font-size: 10px;
}
.op--danger {
  color: var(--dy-magenta);
}
.hint {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  margin: 10px;
  padding: 9px;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-sm);
  color: var(--dy-t-50);
  font-size: 10px;
  line-height: 1.6;
}
.hint .dot {
  width: 5px;
  height: 5px;
  margin-top: 5px;
  border-radius: 50%;
  background: var(--dy-cyan);
  flex: 0 0 auto;
}
</style>
