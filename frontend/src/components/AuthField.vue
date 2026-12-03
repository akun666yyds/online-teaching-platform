<script setup>
import { computed, ref } from 'vue'

const props = defineProps({
  modelValue: { type: String, default: '' },
  label: { type: String, required: true },
  placeholder: { type: String, default: '' },
  icon: { type: String, default: 'user' }, // user | lock | mail | shield
  type: { type: String, default: 'text' },
  error: { type: String, default: '' },
  hint: { type: String, default: '' },
  autocomplete: { type: String, default: 'off' },
  maxlength: { type: Number, default: 72 },
})
const emit = defineEmits(['update:modelValue', 'blur'])

const visible = ref(false)
const inputType = computed(() => (props.type === 'password' && visible.value ? 'text' : props.type))
const toggleable = computed(() => props.type === 'password')
</script>

<template>
  <label class="field">
    <span class="field__label">
      <span>{{ label }}</span>
      <slot name="extra" />
    </span>
    <span class="field__box" :class="{ 'is-error': error }">
      <span class="field__icon">
        <svg v-if="icon === 'user'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7">
          <circle cx="12" cy="8" r="4" />
          <path d="M4 21c0-4 3.6-6.5 8-6.5s8 2.5 8 6.5" />
        </svg>
        <svg v-else-if="icon === 'mail'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7">
          <rect x="3" y="5" width="18" height="14" rx="2" />
          <path d="m3.5 6 8.5 7 8.5-7" />
        </svg>
        <svg v-else-if="icon === 'shield'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7">
          <path d="M12 3 4.5 6v5.5c0 4.6 3 8.1 7.5 9.5 4.5-1.4 7.5-4.9 7.5-9.5V6L12 3Z" />
          <path d="m9 12 2 2 4-4" />
        </svg>
        <svg v-else-if="icon === 'briefcase'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7">
          <rect x="3" y="7" width="18" height="13" rx="2" />
          <path d="M8 7V5h8v2M3 12h18" />
        </svg>
        <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7">
          <rect x="5" y="10" width="14" height="11" rx="2" />
          <path d="M8 10V7a4 4 0 0 1 8 0v3" />
          <circle cx="12" cy="15.5" r="1.2" fill="currentColor" stroke="none" />
        </svg>
      </span>
      <input
        class="field__input"
        :type="inputType"
        :value="modelValue"
        :placeholder="placeholder"
        :autocomplete="autocomplete"
        :maxlength="maxlength"
        @input="emit('update:modelValue', $event.target.value)"
        @blur="emit('blur')"
      />
      <button
        v-if="toggleable"
        type="button"
        class="field__toggle"
        tabindex="-1"
        @click.prevent="visible = !visible"
      >
        {{ visible ? '隐藏' : '显示' }}
      </button>
    </span>
    <span class="field__hint" :class="{ 'is-error': error }">{{ error || hint || '' }}</span>
  </label>
</template>

<style scoped>
.field__icon svg {
  width: 18px;
  height: 18px;
}
</style>
