<script setup lang="ts">
import BaseButton from '@/components/ui/BaseButton.vue'
import WaveBackground from '@/components/ui/WaveBackground.vue'

withDefaults(defineProps<{ year?: number }>(), { year: () => new Date().getFullYear() })
</script>

<template>
  <section class="cta" aria-labelledby="cta-title">
    <WaveBackground
      :palette="['#ffb3a1', '#ff8a6b', '#ff6a45', '#e8461f']"
      :seed="11"
      :coverage="0.6"
    />
    <div class="cta__inner">
      <h2 id="cta-title" class="cta__title">Watch your Rewind</h2>
      <p class="cta__text">
        Your year in sound, told in a flick-through story: top artists, the song you could not stop
        playing, your listening persona and more.
      </p>
      <div class="cta__actions">
        <BaseButton
          :to="`/rewind/${year}`"
          variant="inverse"
          size="lg"
          icon="play"
          data-testid="rewind-cta"
          >Play {{ year }}</BaseButton
        >
        <BaseButton to="/rewind/recent" variant="ghost" size="lg" class="cta__ghost"
          >Last 30 days</BaseButton
        >
      </div>
    </div>
  </section>
</template>

<style scoped>
.cta {
  position: relative;
  isolation: isolate;
  overflow: hidden;
  border-radius: var(--radius-lg);
  background: var(--coral);
  color: var(--on-coral);
  padding: clamp(28px, 5vw, 56px);
  min-height: 340px;
}
.cta__inner {
  position: relative;
  z-index: 1;
  display: grid;
  gap: 14px;
  max-width: 560px;
}
.cta__title {
  font-size: var(--fs-display);
}
.cta__text {
  font-size: 1.125rem;
  font-weight: 600;
}
.cta__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: 10px;
}
.cta__ghost {
  color: var(--on-coral);
  border-color: rgba(26, 6, 2, 0.4);
}
.cta__ghost:hover {
  border-color: var(--on-coral) !important;
}
</style>
