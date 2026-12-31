<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import Artwork from '@/components/ui/Artwork.vue'
import { useNowPlaying } from '@/composables/useStats'

const { data } = useNowPlaying()
const track = computed(() => (data.value?.is_playing ? data.value.track : null))
const progress = computed(() => {
  const t = track.value
  const p = data.value?.progress_ms
  return t && p ? Math.min(100, (p / t.duration_ms) * 100) : 0
})
</script>

<template>
  <div v-if="track" class="np" data-testid="now-playing">
    <div class="np__eq" aria-hidden="true"><span /><span /><span /></div>
    <Artwork :src="track.image_url" :size="56" radius="12px" />
    <div class="np__text">
      <span class="np__label">Playing now</span>
      <span class="np__name">{{ track.name }}</span>
      <RouterLink :to="`/artist/${track.artist_id}`" class="np__artist">{{
        track.artist_name
      }}</RouterLink>
    </div>
    <div
      class="np__bar"
      role="progressbar"
      aria-label="Track progress"
      :aria-valuenow="Math.round(progress)"
      aria-valuemin="0"
      aria-valuemax="100"
    >
      <span :style="{ width: `${progress}%` }" />
    </div>
  </div>
</template>

<style scoped>
.np {
  position: relative;
  display: grid;
  grid-template-columns: auto 56px minmax(0, 1fr);
  align-items: center;
  gap: 14px;
  padding: 12px 20px 16px 16px;
  border-radius: var(--radius-lg);
  background: var(--surface);
  overflow: hidden;
}
.np__text {
  display: grid;
  min-width: 0;
  line-height: 1.3;
}
.np__label {
  color: var(--accent-text);
  font-weight: 700;
  font-size: 0.875rem;
}
.np__name {
  font-weight: 800;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.np__artist {
  color: var(--text-2);
  text-decoration: none;
  width: fit-content;
}
.np__bar {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 4px;
  background: var(--surface-3);
}
.np__bar span {
  display: block;
  height: 100%;
  background: var(--accent);
}
.np__eq {
  display: flex;
  align-items: flex-end;
  gap: 3px;
  height: 22px;
  width: 22px;
}
.np__eq span {
  flex: 1;
  height: 100%;
  background: var(--accent);
  border-radius: 2px;
  transform-origin: bottom;
  animation: eq 900ms ease-in-out infinite alternate;
}
.np__eq span:nth-child(2) {
  animation-delay: -300ms;
}
.np__eq span:nth-child(3) {
  animation-delay: -600ms;
}
@keyframes eq {
  from {
    transform: scaleY(0.25);
  }
  to {
    transform: scaleY(1);
  }
}
@media (prefers-reduced-motion: reduce) {
  .np__eq span {
    animation: none;
    transform: scaleY(0.6);
  }
}
</style>
