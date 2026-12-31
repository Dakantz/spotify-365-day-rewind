<script setup lang="ts">
import BaseButton from '@/components/ui/BaseButton.vue'
import WaveBackground from '@/components/ui/WaveBackground.vue'
</script>

<template>
  <section class="nf">
    <WaveBackground
      :seed="404"
      :coverage="0.3"
      :palette="['#ffe27e', '#ffc533', '#ff8a2a', '#ff5a36']"
    />
    <div class="container nf__inner">
      <p class="nf__code">404</p>
      <h1>This track skipped</h1>
      <p class="muted">The page you were looking for does not exist or moved.</p>
      <BaseButton to="/" variant="primary" size="lg" icon="home">Back home</BaseButton>
    </div>
  </section>
</template>

<style scoped>
.nf {
  position: relative;
  isolation: isolate;
  overflow: hidden;
  min-height: 78vh;
  display: grid;
  align-items: start;
  /* keep the copy clear of the wave band (30% of the section height) */
  padding: clamp(48px, 8vh, 120px) 0 max(240px, 36vh);
}
.nf__inner {
  position: relative;
  z-index: 1;
  display: grid;
  gap: 16px;
  justify-items: start;
}
.nf__code {
  font-size: clamp(6rem, 4rem + 10vw, 12rem);
  font-weight: 800;
  line-height: 0.9;
  letter-spacing: -0.06em;
  color: var(--accent-text);
}
</style>
