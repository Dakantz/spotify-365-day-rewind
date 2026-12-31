<script setup lang="ts">
/** Full-bleed page header with a wave band behind the title. */
import WaveBackground from '@/components/ui/WaveBackground.vue'

withDefaults(
  defineProps<{ title: string; lead?: string; seed?: number; palette?: readonly string[] }>(),
  {
    lead: undefined,
    seed: 3,
    palette: () => [
      'var(--wave-1)',
      'var(--wave-2)',
      'var(--wave-3)',
      'var(--wave-4)',
      'var(--bg)',
    ],
  },
)
</script>

<template>
  <section class="hero">
    <WaveBackground :seed="seed" :coverage="0.6" :palette="palette" />
    <div class="container hero__inner">
      <slot name="before" />
      <h1 class="hero__title">{{ title }}</h1>
      <p v-if="lead" class="hero__lead">{{ lead }}</p>
      <div v-if="$slots.default" class="hero__extra"><slot /></div>
    </div>
  </section>
</template>

<style scoped>
.hero {
  position: relative;
  isolation: isolate;
  overflow: hidden;
  padding: clamp(36px, 6vw, 72px) 0 clamp(72px, 9vw, 120px);
}
.hero__inner {
  position: relative;
  z-index: 1;
  display: grid;
  gap: 14px;
}
.hero__title {
  font-size: var(--fs-display);
  max-width: 18ch;
}
.hero__lead {
  font-size: 1.1875rem;
  color: var(--text-2);
  max-width: 56ch;
}
.hero__extra {
  margin-top: 12px;
}
</style>
