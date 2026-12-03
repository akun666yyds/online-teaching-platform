<script setup>
import { ref } from 'vue'

const props = defineProps({
  channels: { type: Array, default: () => [] },
  activeId: { type: Number, default: 0 },
  unread: { type: Object, default: () => ({}) },
  canManage: { type: Boolean, default: false },
})
const emit = defineEmits(['select', 'create', 'delete'])

const creating = ref(false)
const name = ref('')

function submit() {
  const value = name.value.trim()
  if (!value) return
  emit('create', value)
  name.value = ''
  creating.value = false
}
</script>

<template>
  <div class="channels">
    <div class="channels__list">
      <button
        v-for="channel in channels"
        :key="channel.id"
        :class="{ active: channel.id === activeId }"
        @click="emit('select', channel.id)"
      >
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
          <path d="M5 9h14M5 15h14M9 5 7 19M17 5l-2 14" />
        </svg>
        {{ channel.name }}
        <span v-if="unread[channel.id]" class="dot">{{ unread[channel.id] }}</span>
        <span
          v-if="canManage && channel.kind !== 'main'"
          class="del"
          title="删除频道"
          @click.stop="emit('delete', channel.id)"
        >×</span>
      </button>
    </div>

    <div v-if="canManage" class="channels__add">
      <button v-if="!creating" title="新建频道" @click="creating = true">＋</button>
      <div v-else class="inline">
        <input
          v-model="name"
          type="text"
          maxlength="64"
          placeholder="频道名称"
          autofocus
          @keyup.enter="submit"
        />
        <button @click="submit">确定</button>
        <button @click="creating = false">取消</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.channels {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}
.channels__list {
  display: flex;
  gap: 5px;
  overflow-x: auto;
  scrollbar-width: none;
}
.channels__list::-webkit-scrollbar {
  display: none;
}
.channels__list button {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex: 0 0 auto;
  height: 30px;
  padding: 0 10px;
  border: 1px solid var(--dy-line);
  border-radius: var(--r-sm);
  background: var(--dy-surface);
  color: var(--dy-t-50);
  font-size: 11px;
  transition: all var(--t-fast) var(--ease-out);
}
.channels__list button svg {
  width: 13px;
  height: 13px;
}
.channels__list button:hover {
  color: var(--dy-white);
  border-color: #444;
}
.channels__list button.active {
  border-color: var(--dy-magenta);
  background: rgba(254, 44, 85, 0.12);
  color: #fff;
  box-shadow: 0 0 14px rgba(254, 44, 85, 0.12);
}
.dot {
  min-width: 16px;
  padding: 0 4px;
  border-radius: var(--r-pill);
  background: var(--dy-magenta);
  color: #fff;
  font-size: 9px;
  line-height: 15px;
  text-align: center;
}
.del {
  margin-left: 2px;
  color: var(--dy-t-30);
  font-size: 14px;
  line-height: 1;
}
.del:hover {
  color: var(--dy-magenta);
}
.channels__add button {
  height: 30px;
  min-width: 30px;
  border: 1px dashed var(--dy-line);
  border-radius: var(--r-sm);
  background: transparent;
  color: var(--dy-cyan);
  font-size: 16px;
}
.channels__add button:hover {
  border-color: var(--dy-cyan);
}
.inline {
  display: flex;
  gap: 4px;
}
.inline input {
  width: 100px;
  height: 30px;
  padding: 0 8px;
  border: 1px solid var(--dy-cyan);
  border-radius: var(--r-sm);
  background: var(--dy-input);
  color: #fff;
  outline: none;
  font-size: 11px;
}
.inline button {
  min-width: auto;
  padding: 0 7px;
  font-size: 11px;
}
</style>
