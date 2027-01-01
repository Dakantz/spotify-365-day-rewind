<script setup lang="ts">
/** Live progress: upload bytes, then the job's stages with one big progress bar. */
import { computed } from 'vue'
import type { UploadProgress } from '@/api/client'
import type { ImportState, ImportStatus } from '@/api/types'
import Icon from '@/components/ui/Icon.vue'
import { formatNumber, formatPercent, formatPlays } from '@/utils/format'
import { formatBytes, STATE_LABEL } from './format'

const props = defineProps<{ status: ImportStatus | null; upload: UploadProgress | null }>()

/** the upload itself, then every job state except `failed` */
type Stage = 'upload' | Exclude<ImportState, 'failed'>
const STAGES: { key: Stage; label: string }[] = [
  { key: 'upload', label: 'Upload' },
  { key: 'queued', label: 'Queued' },
  { key: 'resolving', label: 'Match tracks' },
  { key: 'importing', label: 'Save plays' },
  { key: 'done', label: 'Done' },
]

const stage = computed<Stage>(() => {
  if (props.upload || !props.status) return 'upload'
  return props.status.state === 'failed' ? 'resolving' : props.status.state
})
const stageIndex = computed(() => STAGES.findIndex((s) => s.key === stage.value))

const fraction = computed(() => {
  if (props.upload) return props.upload.total ? props.upload.loaded / props.upload.total : 0
  return props.status?.progress ?? 0
})

const headline = computed(() => {
  if (props.upload) return 'Uploading your files…'
  if (!props.status) return 'Starting…'
  return `${STATE_LABEL[props.status.state]}…`
})

const detail = computed(() => {
  const u = props.upload
  if (u) return `${formatBytes(u.loaded)} of ${formatBytes(u.total)}`
  const s = props.status
  if (!s) return ''
  if (s.state === 'queued') return `${formatPlays(s.plays)} found in your files. Starting soon.`
  if (s.state === 'resolving')
    return `${formatNumber(s.lookups_done)} of ${formatNumber(s.tracks_total)} tracks matched with Spotify`
  if (s.state === 'importing')
    return `${formatNumber(s.plays_processed)} of ${formatNumber(s.plays)} plays saved`
  return ''
})
</script>

<template>
  <div class="prog" data-testid="import-progress">
    <ol class="prog__stages" aria-label="Import stages">
      <li
        v-for="(s, i) in STAGES"
        :key="s.key"
        :class="{ 'is-done': i < stageIndex, 'is-on': i === stageIndex }"
        :aria-current="i === stageIndex ? 'step' : undefined"
      >
        <span class="prog__dot" aria-hidden="true"
          ><Icon v-if="i < stageIndex" name="check" :size="18" /><template v-else>{{
            i + 1
          }}</template></span
        >
        <span>{{ s.label }}</span>
      </li>
    </ol>
    <p class="prog__headline" aria-live="polite" data-testid="import-stage">{{ headline }}</p>
    <div
      class="prog__bar"
      role="progressbar"
      :aria-valuenow="Math.round(fraction * 100)"
      aria-valuemin="0"
      aria-valuemax="100"
      :aria-valuetext="`${formatPercent(fraction)} – ${headline}`"
      aria-label="Import progress"
    >
      <span class="prog__fill" :style="{ width: `${Math.max(2, fraction * 100)}%` }" />
      <span class="prog__pct">{{ formatPercent(fraction) }}</span>
    </div>
    <p class="prog__detail">{{ detail }}</p>
    <p v-if="!upload" class="prog__note">
      You can leave this page — the import keeps running and your stats update when it is done.
    </p>
  </div>
</template>

<style scoped>
.prog {
  display: grid;
  gap: 16px;
}
.prog__stages {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 18px;
  font-weight: 700;
  color: var(--text-2);
}
.prog__stages li {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}
.prog__dot {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: var(--surface-2);
  font-size: 0.9375rem;
}
.prog__stages .is-on {
  color: var(--text);
}
.prog__stages .is-on .prog__dot {
  background: var(--yellow);
  color: var(--on-yellow);
}
.prog__stages .is-done .prog__dot {
  background: var(--accent);
  color: var(--on-accent);
}
.prog__headline {
  font-size: clamp(1.5rem, 1.2rem + 1.2vw, 2.25rem);
  font-weight: 800;
  line-height: 1.1;
}
.prog__bar {
  position: relative;
  height: 40px;
  border-radius: var(--radius-pill);
  background: var(--surface-2);
  overflow: hidden;
}
.prog__fill {
  position: absolute;
  inset: 0 auto 0 0;
  border-radius: inherit;
  background: linear-gradient(90deg, var(--accent), var(--yellow));
  transition: width 600ms var(--ease-out);
}
.prog__pct {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  font-weight: 800;
  color: var(--text);
  text-shadow: 0 0 6px var(--bg);
}
.prog__detail {
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}
.prog__note {
  color: var(--text-2);
}
@media (prefers-reduced-motion: reduce) {
  .prog__fill {
    transition: none;
  }
}
</style>
