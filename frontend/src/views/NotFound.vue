<script setup>
import { useRouter } from 'vue-router'
const router = useRouter()
</script>

<template>
  <main class="nf">
    <div class="nf__code">4<span>0</span>4</div>
    <h1>这间教室不存在</h1>
    <p>页面可能已被移动，或者你输入了错误的地址。</p>
    <button class="dy-btn" @click="router.replace('/home')">返回控制台</button>
  </main>
</template>

<style scoped>
.nf {
  min-height: 100vh;
  display: grid;
  place-content: center;
  justify-items: center;
  text-align: center;
  background: var(--dy-black);
}
.nf__code {
  font-family: var(--font-display);
  font-size: clamp(90px, 18vw, 180px);
  font-weight: 800;
  line-height: 1;
  letter-spacing: -0.06em;
  color: var(--dy-white);
  text-shadow: -4px 0 var(--dy-cyan), 4px 0 var(--dy-magenta);
  animation: dy-glitch 4s var(--ease-out) infinite;
}
.nf h1 {
  margin: 20px 0 8px;
  font-size: 20px;
}
.nf p {
  margin: 0 0 26px;
  color: var(--dy-t-50);
  font-size: 13px;
}
</style>
