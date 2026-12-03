<script setup>
defineProps({
  text: { type: String, default: '星河课堂' },
  subtitle: { type: String, default: '' },
  size: { type: String, default: 'lg' }, // sm | md | lg
})
</script>

<template>
  <div class="brand" :class="`brand--${size}`">
    <div class="brand__logo" aria-hidden="true">
      <svg viewBox="0 0 64 64" fill="none">
        <path d="M18 15v34M46 15v34M18 32h28" stroke="var(--dy-cyan)" stroke-width="7" stroke-linecap="square" />
        <circle cx="32" cy="32" r="6.5" fill="var(--dy-magenta)" />
      </svg>
    </div>
    <div class="brand__text">
      <div class="brand__word" :data-text="text">{{ text }}</div>
      <div v-if="subtitle" class="brand__sub">{{ subtitle }}</div>
    </div>
  </div>
</template>

<style scoped>
.brand {
  display: inline-flex;
  align-items: center;
  gap: 14px;
}
.brand__logo {
  width: 44px;
  height: 44px;
  display: grid;
  place-items: center;
  filter: drop-shadow(0 0 12px rgba(37, 244, 238, 0.35));
}
.brand__logo svg {
  width: 100%;
  height: 100%;
}
.brand__word {
  position: relative;
  font-family: var(--font-display);
  font-weight: 800;
  letter-spacing: -0.04em;
  line-height: 1.05;
  color: var(--dy-white);
  white-space: nowrap;
}
.brand__word::before,
.brand__word::after {
  content: attr(data-text);
  position: absolute;
  inset: 0;
  pointer-events: none;
  mix-blend-mode: screen;
}
.brand__word::before {
  color: var(--dy-cyan);
  transform: translateX(-3px);
  opacity: 0.7;
}
.brand__word::after {
  color: var(--dy-magenta);
  transform: translateX(3px);
  opacity: 0.7;
}
.brand:hover .brand__word {
  animation: dy-glitch 1.1s var(--ease-out);
}
.brand__sub {
  margin-top: 6px;
  color: var(--dy-t-50);
  font-size: 11px;
  letter-spacing: 0.2em;
  text-transform: uppercase;
}
.brand--sm .brand__logo { width: 30px; height: 30px; }
.brand--sm .brand__word { font-size: 18px; }
.brand--sm .brand__sub { font-size: 9px; }
.brand--md .brand__logo { width: 38px; height: 38px; }
.brand--md .brand__word { font-size: 26px; }
.brand--lg .brand__logo { width: 56px; height: 56px; }
.brand--lg .brand__word { font-size: clamp(40px, 5.2vw, 74px); }
.brand--lg .brand__sub { font-size: 12px; }
@media (max-width: 900px) {
  .brand--lg .brand__logo { width: 42px; height: 42px; }
}
</style>
