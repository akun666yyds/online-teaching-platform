<script setup>
import { onMounted, ref, watch } from 'vue'
import UserAvatar from '@/components/UserAvatar.vue'

const props = defineProps({
  stream: { type: Object, default: null },
  label: { type: String, default: '' },
  uid: { type: String, default: '' },
  avatar: { type: String, default: '' },
  muted: { type: Boolean, default: false },
  speaking: { type: Boolean, default: false },
  cameraOn: { type: Boolean, default: true },
  screen: { type: Boolean, default: false },
})

const videoEl = ref(null)
const blocked = ref(false)

function bind() {
  if (!videoEl.value) return
  // stream 为空时也要清掉旧流，避免残留画面
  videoEl.value.srcObject = props.stream || null
  videoEl.value
    .play?.()
    .then(() => (blocked.value = false))
    .catch(() => {
      // 自动播放策略拦截（常见于带声音的远端流）：提示用户点击恢复
      blocked.value = Boolean(props.stream)
    })
}

/** 自动播放被拦截时，点击画面手动恢复。 */
function resume() {
  videoEl.value
    ?.play?.()
    .then(() => (blocked.value = false))
    .catch(() => {})
}

onMounted(bind)
// flush: 'post' —— v-if 从占位切到 <video> 时 DOM 重建，必须等 DOM 更新后再绑 srcObject，
// 否则 videoEl 还未挂载、绑定落空，表现为「有流但画面黑屏」。
// 必须 同时 watch stream 与 cameraOn：开关摄像头/远端 camera 标志翻转都会销毁重建元素，
// 而 stream 对象不变时仅靠 stream watch 不会重绑 → 「摄像头正在使用但黑屏」
watch(() => [props.stream, props.cameraOn], bind, { flush: 'post' })
</script>

<template>
  <div class="tile" :class="{ 'tile--speaking': speaking, 'tile--screen': screen }">
    <video v-if="stream && cameraOn" ref="videoEl" autoplay playsinline :muted="muted" @click="resume"></video>
    <div v-else class="tile__placeholder">
      <UserAvatar :src="avatar" :name="label || uid" :size="screen ? 64 : 48" />
      <span>{{ cameraOn ? '正在连接…' : '摄像头已关闭' }}</span>
    </div>
    <div v-if="blocked && stream && cameraOn" class="tile__resume" @click="resume">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
        <path d="M8 5.5v13l11-6.5-11-6.5Z" />
      </svg>
      点击开启画面
    </div>
    <div class="tile__label">
      <span class="tile__name">{{ label }}</span>
      <span v-if="screen" class="tile__tag screen">屏幕共享</span>
      <span v-else-if="muted" class="tile__tag">已静音</span>
      <span class="tile__uid">{{ uid }}</span>
    </div>
    <div v-if="speaking" class="tile__wave"><i></i><i></i><i></i></div>
  </div>
</template>

<style scoped>
.tile {
  position: relative;
  min-width: 0;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-sm);
  background: #0d0d12;
  overflow: hidden;
  transition: border-color var(--t-fast) linear, box-shadow var(--t-base) var(--ease-out);
}
.tile--speaking {
  border-color: var(--dy-cyan);
  box-shadow: 0 0 0 2px rgba(37, 244, 238, 0.28), 0 0 24px rgba(37, 244, 238, 0.18);
}
.tile video {
  display: block;
  width: 100%;
  height: 100%;
  min-height: 150px;
  object-fit: cover;
  background: #000;
}
.tile--screen video {
  object-fit: contain;
}
.tile__resume {
  position: absolute;
  inset: 0;
  display: grid;
  place-content: center;
  justify-items: center;
  gap: 6px;
  background: rgba(0, 0, 0, 0.55);
  color: var(--dy-white);
  font-size: 12px;
  cursor: pointer;
  z-index: 2;
}
.tile__resume svg {
  width: 26px;
  height: 26px;
  padding: 6px;
  border-radius: 50%;
  background: rgba(254, 44, 85, 0.9);
}
.tile__placeholder {
  display: grid;
  place-content: center;
  justify-items: center;
  gap: 10px;
  min-height: 150px;
  color: var(--dy-t-30);
  font-size: 11px;
}
.tile__label {
  position: absolute;
  left: 8px;
  bottom: 8px;
  right: 8px;
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 5px 7px;
  border-radius: var(--r-sm);
  background: rgba(0, 0, 0, 0.7);
  backdrop-filter: blur(6px);
  font-size: 11px;
}
.tile__name {
  font-weight: 600;
}
.tile__tag {
  padding: 1px 5px;
  border-radius: var(--r-sm);
  background: rgba(255, 255, 255, 0.12);
  font-size: 9px;
}
.tile__tag.screen {
  background: rgba(37, 244, 238, 0.2);
  color: var(--dy-cyan);
}
.tile__uid {
  margin-left: auto;
  color: var(--dy-t-30);
  font-family: monospace;
  font-size: 9px;
}
.tile__wave {
  position: absolute;
  top: 8px;
  right: 8px;
  display: flex;
  gap: 2px;
  align-items: flex-end;
  height: 14px;
}
.tile__wave i {
  width: 3px;
  height: 100%;
  background: var(--dy-cyan);
  animation: dy-bars 800ms ease-in-out infinite;
}
.tile__wave i:nth-child(2) { animation-delay: -0.3s; }
.tile__wave i:nth-child(3) { animation-delay: -0.6s; }
</style>
