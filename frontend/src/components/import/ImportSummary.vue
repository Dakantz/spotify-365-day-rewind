<script setup lang="ts">
/** Result of a finished import. */
import { computed } from 'vue'
import type { ImportStatus } from '@/api/types'
import { formatNumber, plural } from '@/utils/format'
import { importRange } from './format'

const props = defineProps<{ status: ImportStatus }>()

const rows = computed(() => {
  const s = props.status
  return [
    { key: 'imported', label: 'Plays imported', value: s.plays_imported, tone: 'green' },
    { key: 'existing', label: 'Already in Rewind', value: s.plays_existing, tone: 'plain' },
    { key: 'short', label: 'Skipped, under 30 s', value: s.skipped_short, tone: 'plain' },
    {
      key: 'nonmusic',
      label: 'Podcasts & audiobooks skipped',
      value: s.skipped_non_music,
      tone: 'plain',
    },
    {
      key: 'unresolved',
      label: 'Could not be matched',
      value: s.plays_unresolved,
      tone: s.plays_unresolved > 0 ? 'coral' : 'plain',
    },
  ]
})
const range = computed(() => importRange(props.status))
const kindLabel = computed(() =>
  props.status.kind === 'extended'
    ? 'Extended streaming history'
    : props.status.kind === 'basic'
      ? 'Account data (about one year, matched by name)'
      : 'Spotify export',
)
</script>

<template>
  <div class="sum" data-testid="import-summary">
    <dl class="sum__grid">
      <div v-for="r in rows" :key="r.key" class="sum__cell" :class="`sum__cell--${r.tone}`">
        <dt>{{ r.label }}</dt>
        <dd :data-testid="`sum-${r.key}`">{{ formatNumber(r.value) }}</dd>
      </div>
      <div v-if="range" class="sum__cell sum__cell--wide">
        <dt>Date range</dt>
        <dd data-testid="sum-range">{{ range }}</dd>
      </div>
    </dl>
    <p class="sum__meta">
      {{ kindLabel }} · {{ plural(status.files.length, 'file') }} read<template
        v-if="status.duplicates"
      >
        · {{ plural(status.duplicates, 'duplicate stream') }} counted once</template
      >
    </p>
    <details v-if="status.ignored_files.length" class="sum__ignored">
      <summary>{{ plural(status.ignored_files.length, 'file') }} ignored</summary>
      <ul>
        <li v-for="f in status.ignored_files" :key="f">{{ f }}</li>
      </ul>
      <p class="muted">Video and podcast files, or account-data files next to the extended ones.</p>
    </details>
  </div>
</template>

<style scoped>
.sum {
  display: grid;
  gap: 16px;
}
.sum__grid {
  display: grid;
  gap: 12px;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 200px), 1fr));
  margin: 0;
}
.sum__cell {
  display: grid;
  gap: 4px;
  padding: 18px 20px;
  border-radius: var(--radius-lg);
  background: var(--surface-2);
}
.sum__cell dt {
  font-weight: 700;
  color: var(--text-2);
}
.sum__cell dd {
  margin: 0;
  font-size: 2rem;
  font-weight: 800;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
}
.sum__cell--green {
  background: var(--field-green);
  color: var(--field-ink);
}
.sum__cell--green dt {
  color: inherit;
  opacity: 0.85;
}
.sum__cell--coral {
  background: var(--coral);
  color: var(--on-coral);
}
.sum__cell--coral dt {
  color: inherit;
}
.sum__cell--wide {
  grid-column: 1 / -1;
}
.sum__cell--wide dd {
  font-size: 1.375rem;
}
.sum__meta {
  color: var(--text-2);
  font-weight: 600;
}
.sum__ignored summary {
  min-height: var(--tap);
  display: flex;
  align-items: center;
  font-weight: 700;
  cursor: pointer;
}
.sum__ignored ul {
  display: grid;
  gap: 4px;
  margin: 4px 0 8px;
  overflow-wrap: anywhere;
}
</style>
