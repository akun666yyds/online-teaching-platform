<script setup>
import { computed } from 'vue'

const props = defineProps({
  src: { type: String, default: '' },
  name: { type: String, default: '星' },
  size: { type: Number, default: 40 },
  ring: { type: Boolean, default: false },
})
defineEmits(['click'])

const initial = computed(() => (props.name || '星').trim().slice(0, 1).toUpperCase())
const style = computed(() => ({
  width: `${props.size}px`,
  height: `${props.size}px`,
  fontSize: `${Math.max(12, Math.round(props.size * 0.38))}px`,
}))
</script>

<template>
  <button
    type="button"
    class="avatar"
    :class="{ 'avatar--ring': ring }"
    :style="style"
    :title="name"
    @click="$emit('click')"
  >
    <img v-if="src" :src="src" :alt="name" />
    <span v-else>{{ initial }}</span>
  </button>
</template>

<style scoped>
.avatar {
  display: grid;
  place-items: center;
  flex: 0 0 auto;
  padding: 0;
  border: 1px solid rgba(37, 244, 238, 0.35);
  border-radius: 50%;
  background: linear-gradient(140deg, var(--dy-magenta), #7a1cff 70%, var(--dy-cyan));
  color: #fff;
  font-weight: 800;
  overflow: hidden;
  transition: transform var(--t-fast) var(--ease-snap), box-shadow var(--t-base) var(--ease-out);
}
.avatar:hover {
  transform: scale(1.08);
  box-shadow: 0 0 18px rgba(37, 244, 238, 0.5);
}
.avatar--ring {
  box-shadow: 0 0 0 3px rgba(254, 44, 85, 0.18), 0 0 22px rgba(254, 44, 85, 0.35);
}
.avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
</style>
