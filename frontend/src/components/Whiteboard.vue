<script setup>
import { nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'

const props = defineProps({
  strokes: { type: Array, default: () => [] },
  canManage: { type: Boolean, default: false },
  canDraw: { type: Boolean, default: true },
  channelId: { type: Number, default: 0 },
})
const emit = defineEmits(['stroke', 'undo', 'clear'])

const wrap = ref(null)
const canvas = ref(null)
const drawing = ref(false)
const tool = ref('pen')
const color = ref('#1d1f2e')
const width = ref(3)
const draft = reactive({ tool: 'pen', color: '#1d1f2e', width: 3, points: [], text: '' })

// 文字工具的内嵌输入框
const textEditing = ref(false)
const textValue = ref('')
const textPos = reactive({ left: 0, top: 0 })

const COLORS = ['#1d1f2e', '#fe2c55', '#25b8b2', '#2f6fed', '#f5a623', '#7d3cff']
const TOOLS = [
  { key: 'pen', label: '画笔', icon: 'M4 20l4-1 11-11-3-3L5 16l-1 4Z' },
  { key: 'eraser', label: '橡皮', icon: 'M7 20h10M8 16l8-8 4 4-8 8H8v-4Z' },
  { key: 'line', label: '直线', icon: 'M5 19 19 5' },
  { key: 'rect', label: '矩形', icon: 'M4 6h16v12H4Z' },
  { key: 'circle', label: '圆形', icon: 'M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16Z' },
  { key: 'fill', label: '油漆桶', icon: 'M12 2 2.5 11.5l7 7a2 2 0 0 0 2.8 0l6.2-6.2a2 2 0 0 0 0-2.8L12 2ZM22 16.5s2 2.4 2 4a2 2 0 1 1-4 0c0-1.6 2-4 2-4Z' },
  { key: 'text', label: '文字', icon: 'M5 5h14M12 5v14M9 19h6' },
]
let ctx = null
let observer = null
// fill 重放缓存：记录最后一个 fill 笔画的 id 与该时刻的画布快照，
// 避免 render 全量重放时反复执行 flood fill（拖动笔画时每帧都会 render）
let fillCache = { strokeId: null, canvas: null }

function normalize(event) {
  const rect = canvas.value.getBoundingClientRect()
  return [
    Math.min(1, Math.max(0, (event.clientX - rect.left) / rect.width)),
    Math.min(1, Math.max(0, (event.clientY - rect.top) / rect.height)),
  ]
}

function resize() {
  if (!canvas.value || !wrap.value) return
  const rect = wrap.value.getBoundingClientRect()
  const dpr = window.devicePixelRatio || 1
  canvas.value.width = Math.max(1, Math.round(rect.width * dpr))
  canvas.value.height = Math.max(1, Math.round(rect.height * dpr))
  canvas.value.style.width = `${rect.width}px`
  canvas.value.style.height = `${rect.height}px`
  ctx = canvas.value.getContext('2d')
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  fillCache = { strokeId: null, canvas: null }
  render()
}

function hexToRgb(hex) {
  const v = hex.replace('#', '')
  return [
    parseInt(v.slice(0, 2), 16),
    parseInt(v.slice(2, 4), 16),
    parseInt(v.slice(4, 6), 16),
  ]
}

/** 扫描线种子填充：在设备像素空间对画布做油漆桶填充。 */
function floodFill(cssX, cssY, hexColor) {
  if (!ctx || !canvas.value) return
  const dpr = window.devicePixelRatio || 1
  const W = canvas.value.width
  const H = canvas.value.height
  const sx = Math.round(cssX * dpr)
  const sy = Math.round(cssY * dpr)
  if (sx < 0 || sy < 0 || sx >= W || sy >= H) return

  const image = ctx.getImageData(0, 0, W, H)
  const data = new Uint32Array(image.data.buffer)
  const start = data[sy * W + sx]
  const [r, g, b] = hexToRgb(hexColor)
  const target = (255 << 24) | (b << 16) | (g << 8) | r // little-endian ABGR
  const diff = (px, qy) => {
    const pa = px & 255
    const pb = (px >>> 8) & 255
    const pc = (px >>> 16) & 255
    const qa = qy & 255
    const qb = (qy >>> 8) & 255
    const qc = (qy >>> 16) & 255
    return Math.abs(pa - qa) + Math.abs(pb - qb) + Math.abs(pc - qc)
  }
  // 种子色与目标色几乎相同则不填
  if (diff(start, target) < 24) return

  const TOLERANCE = 96 // 覆盖抗锯齿边缘的近似色
  const visited = new Uint8Array(W * H)
  const stack = [sy * W + sx]
  visited[sy * W + sx] = 1
  while (stack.length) {
    const idx = stack.pop()
    if (diff(data[idx], start) > TOLERANCE) continue
    data[idx] = target
    const x = idx % W
    // 左右扩展
    if (x > 0 && !visited[idx - 1]) { visited[idx - 1] = 1; stack.push(idx - 1) }
    if (x < W - 1 && !visited[idx + 1]) { visited[idx + 1] = 1; stack.push(idx + 1) }
    if (idx >= W && !visited[idx - W]) { visited[idx - W] = 1; stack.push(idx - W) }
    if (idx < W * (H - 1) && !visited[idx + W]) { visited[idx + W] = 1; stack.push(idx + W) }
  }
  ctx.putImageData(image, 0, 0)
}

function drawStroke(stroke) {
  if (!ctx) return
  const rect = canvas.value.getBoundingClientRect()

  if (stroke.tool === 'fill') {
    const [x, y] = stroke.points?.[0] || [0, 0]
    floodFill(x * rect.width, y * rect.height, stroke.color)
    return
  }
  if (stroke.tool === 'text') {
    const text = (stroke.text || '').trim()
    if (!text || !stroke.points?.length) return
    const [x, y] = stroke.points[0]
    const fontSize = Math.max(13, (stroke.width || 3) * 4)
    ctx.save()
    ctx.fillStyle = stroke.color
    ctx.font = `${fontSize}px "PingFang SC", "Microsoft YaHei", sans-serif`
    ctx.textBaseline = 'top'
    ctx.fillText(text, x * rect.width, y * rect.height)
    ctx.restore()
    return
  }
  if (!stroke?.points?.length) return

  const pts = stroke.points.map(([x, y]) => [x * rect.width, y * rect.height])
  const isEraser = stroke.tool === 'eraser'
  ctx.save()
  ctx.strokeStyle = isEraser ? '#f7f7fa' : stroke.color
  ctx.lineWidth = (stroke.width || 3) * (isEraser ? 4 : 1)
  ctx.lineCap = 'round'
  ctx.lineJoin = 'round'
  ctx.beginPath()

  if (stroke.tool === 'rect' && pts.length >= 2) {
    const [x1, y1] = pts[0]
    const [x2, y2] = pts[pts.length - 1]
    ctx.rect(x1, y1, x2 - x1, y2 - y1)
  } else if (stroke.tool === 'circle' && pts.length >= 2) {
    const [x1, y1] = pts[0]
    const [x2, y2] = pts[pts.length - 1]
    ctx.ellipse((x1 + x2) / 2, (y1 + y2) / 2, Math.abs(x2 - x1) / 2, Math.abs(y2 - y1) / 2, 0, 0, Math.PI * 2)
  } else if (stroke.tool === 'line' && pts.length >= 2) {
    ctx.moveTo(pts[0][0], pts[0][1])
    ctx.lineTo(pts[pts.length - 1][0], pts[pts.length - 1][1])
  } else {
    ctx.moveTo(pts[0][0], pts[0][1])
    for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i][0], pts[i][1])
  }
  ctx.stroke()
  ctx.restore()
}

/** 将当前画布拷贝为快照 canvas。 */
function snapshot() {
  const snap = document.createElement('canvas')
  snap.width = canvas.value.width
  snap.height = canvas.value.height
  snap.getContext('2d').drawImage(canvas.value, 0, 0)
  return snap
}

function render() {
  if (!ctx || !canvas.value) return
  const rect = canvas.value.getBoundingClientRect()
  ctx.clearRect(0, 0, rect.width, rect.height)
  ctx.save()
  ctx.setTransform(1, 0, 0, 1, 0, 0)
  ctx.fillStyle = '#f7f7fa'
  ctx.fillRect(0, 0, canvas.value.width, canvas.value.height)
  ctx.restore()

  // fill 是有状态光栅操作：定位最后一个 fill 笔画，重放到它为止并缓存快照，
  // 之后的笔画在快照之上继续重放
  let lastFillIdx = -1
  for (let i = props.strokes.length - 1; i >= 0; i--) {
    if (props.strokes[i].payload?.tool === 'fill') { lastFillIdx = i; break }
  }

  if (lastFillIdx >= 0) {
    const cacheId = props.strokes[lastFillIdx].id
    if (fillCache.strokeId === cacheId && fillCache.canvas) {
      ctx.save()
      ctx.setTransform(1, 0, 0, 1, 0, 0)
      ctx.drawImage(fillCache.canvas, 0, 0)
      ctx.restore()
    } else {
      for (let i = 0; i <= lastFillIdx; i++) drawStroke(props.strokes[i].payload)
      fillCache = { strokeId: cacheId, canvas: snapshot() }
    }
    for (let i = lastFillIdx + 1; i < props.strokes.length; i++) drawStroke(props.strokes[i].payload)
  } else {
    for (const item of props.strokes) drawStroke(item.payload)
  }

  if (draft.points.length) drawStroke(draft)
}

function openTextInput(event) {
  const rect = wrap.value.getBoundingClientRect()
  textPos.left = event.clientX - rect.left
  textPos.top = event.clientY - rect.top
  textValue.value = ''
  textEditing.value = true
  nextTick(() => document.querySelector('.board__text-input')?.focus())
}

function commitText() {
  if (!textEditing.value) return
  const text = textValue.value.trim()
  textEditing.value = false
  if (!text) return
  const rect = canvas.value.getBoundingClientRect()
  emit('stroke', {
    tool: 'text',
    color: color.value,
    width: width.value,
    points: [[textPos.left / rect.width, textPos.top / rect.height]],
    text: text.slice(0, 200),
  })
}

function onDown(event) {
  if (!props.canDraw) return
  if (tool.value === 'text') {
    // 阻止 pointerdown 的默认行为（含后续 mousedown 聚焦 canvas），
    // 否则刚插入的输入框会在同一次点击内被 blur 销毁
    event.preventDefault()
    if (textEditing.value) {
      commitText() // 点击其他位置：先提交当前文字
    }
    openTextInput(event)
    return
  }
  drawing.value = true
  canvas.value.setPointerCapture(event.pointerId)
  draft.tool = tool.value
  draft.color = color.value
  draft.width = width.value
  draft.points = [normalize(event)]
  render()
}

function onMove(event) {
  if (!drawing.value) return
  draft.points.push(normalize(event))
  render()
}

function onUp() {
  if (!drawing.value) return
  drawing.value = false
  if (draft.points.length) {
    emit('stroke', {
      tool: draft.tool,
      color: draft.color,
      width: draft.width,
      points: draft.points,
    })
  }
  draft.points = []
  render()
}

onMounted(() => {
  resize()
  observer = new ResizeObserver(resize)
  if (wrap.value) observer.observe(wrap.value)
})
onBeforeUnmount(() => observer?.disconnect())

watch(() => props.strokes, render, { deep: true })
watch(() => props.channelId, () => {
  fillCache = { strokeId: null, canvas: null }
  render()
})
</script>

<template>
  <div class="board">
    <div class="toolbar">
      <div class="tools">
        <button
          v-for="item in TOOLS"
          :key="item.key"
          :class="{ active: tool === item.key }"
          :title="item.label"
          :disabled="!canDraw"
          @click="tool = item.key"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7">
            <path :d="item.icon" />
          </svg>
        </button>
      </div>
      <span class="divider"></span>
      <div class="colors">
        <button
          v-for="c in COLORS"
          :key="c"
          :style="{ background: c }"
          :class="{ active: color === c }"
          :disabled="!canDraw"
          @click="color = c"
        ></button>
      </div>
      <span class="divider"></span>
      <label class="width">
        {{ tool === 'text' ? '字号' : '粗细' }}
        <input v-model.number="width" type="range" min="1" max="12" :disabled="!canDraw" />
        <b>{{ width }}</b>
      </label>
      <div class="grow"></div>
      <button class="action" :disabled="!canDraw" @click="emit('undo')">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
          <path d="M9 14 4 9l5-5M4 9h10a6 6 0 0 1 0 12h-3" />
        </svg>
        撤销
      </button>
      <button v-if="canManage" class="action action--danger" @click="emit('clear')">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
          <path d="M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14" />
        </svg>
        清屏
      </button>
    </div>
    <div ref="wrap" class="canvas-wrap">
      <canvas
        ref="canvas"
        @pointerdown="onDown"
        @pointermove="onMove"
        @pointerup="onUp"
        @pointercancel="onUp"
      ></canvas>
      <input
        v-if="textEditing"
        v-model="textValue"
        class="board__text-input"
        :style="{ left: `${textPos.left}px`, top: `${textPos.top}px`, color, fontSize: `${Math.max(13, width * 4)}px` }"
        maxlength="200"
        placeholder="输入文字，Enter 确定"
        @keyup.enter="commitText"
        @blur="commitText"
      />
      <div v-if="!canDraw" class="board__mask">仅参与者可绘制，举手申请连麦后由主持人授权</div>
    </div>
  </div>
</template>

<style scoped>
.board {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-md);
  overflow: hidden;
  background: var(--dy-surface);
}
.toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 12px;
  border-bottom: 1px solid var(--dy-line);
  flex-wrap: wrap;
}
.tools,
.colors {
  display: flex;
  gap: 4px;
}
.tools button,
.colors button,
.action {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border: 1px solid transparent;
  border-radius: var(--r-sm);
  background: var(--dy-input);
  color: var(--dy-t-75);
}
.tools button svg,
.action svg {
  width: 15px;
  height: 15px;
}
.tools button:hover:not(:disabled),
.tools button.active {
  border-color: var(--dy-cyan);
  color: var(--dy-cyan);
  background: rgba(37, 244, 238, 0.1);
}
.colors button {
  width: 22px;
  height: 22px;
  border-radius: 50%;
  border: 2px solid transparent;
}
.colors button.active {
  border-color: var(--dy-white);
  transform: scale(1.15);
}
.colors button:disabled {
  opacity: 0.5;
}
.divider {
  width: 1px;
  height: 20px;
  background: var(--dy-line);
}
.width {
  display: flex;
  align-items: center;
  gap: 6px;
  color: var(--dy-t-50);
  font-size: 11px;
}
.width input {
  width: 76px;
  accent-color: var(--dy-magenta);
}
.width b {
  min-width: 14px;
  color: var(--dy-white);
}
.grow {
  flex: 1;
}
.action {
  display: inline-flex;
  gap: 5px;
  width: auto;
  padding: 0 9px;
  font-size: 11px;
}
.action:hover:not(:disabled) {
  border-color: var(--dy-cyan);
  color: var(--dy-cyan);
}
.action--danger:hover {
  border-color: var(--dy-magenta) !important;
  color: var(--dy-magenta) !important;
}
.canvas-wrap {
  position: relative;
  flex: 1;
  min-height: 260px;
  background: #f7f7fa;
}
canvas {
  display: block;
  width: 100%;
  height: 100%;
  touch-action: none;
  cursor: crosshair;
}
.board__text-input {
  position: absolute;
  min-width: 120px;
  max-width: 60%;
  padding: 2px 6px;
  border: 1px dashed var(--dy-cyan);
  border-radius: 4px;
  background: rgba(255, 255, 255, 0.92);
  outline: none;
  font-family: 'PingFang SC', 'Microsoft YaHei', sans-serif;
  transform: translateY(-2px);
}
.board__mask {
  position: absolute;
  left: 12px;
  bottom: 12px;
  padding: 7px 10px;
  border-radius: var(--r-sm);
  background: rgba(0, 0, 0, 0.72);
  color: var(--dy-t-75);
  font-size: 11px;
}
</style>
