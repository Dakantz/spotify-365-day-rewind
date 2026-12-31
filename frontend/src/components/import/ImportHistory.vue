<script setup lang="ts">
/** Recent imports (last 7 days, newest first). */
import type { ImportStatus } from '@/api/types'
import { formatNumber, formatRelative, plural } from '@/utils/format'
import { importRange, parseUtc, STATE_LABEL } from './format'

defineProps<{ items: ImportStatus[] }>()
</script>

<template>
  <ul class="hist" data-testid="import-history">
    <li v-for="s in items" :key="s.id" class="hist__row">
      <span class="hist__state" :class="`hist__state--${s.state}`">{{ STATE_LABEL[s.state] }}</span>
      <div class="hist__text">
        <strong>{{
          s.state === 'done'
            ? `${formatNumber(s.plays_imported)} new plays`
            : s.state === 'failed'
              ? (s.error ?? 'Import failed')
              : `${Math.round(s.progress * 100)}% done`
        }}</strong>
        <span class="muted"
          >{{ plural(s.files.length, 'file')
          }}<template v-if="importRange(s)"> · {{ importRange(s) }}</template></span
        >
      </div>
      <time class="hist__time muted" :datetime="s.created_at">{{
        formatRelative(parseUtc(s.created_at))
      }}</time>
    </li>
  </ul>
</template>

<style scoped>
.hist {
  display: grid;
  gap: 6px;
}
.hist__row {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  gap: 14px;
  align-items: center;
  min-height: 64px;
  padding: 8px 16px 8px 8px;
  border-radius: var(--radius);
  background: var(--surface);
}
.hist__state {
  min-width: 9.5em;
  padding: 8px 12px;
  border-radius: var(--radius-pill);
  background: var(--surface-3);
  font-weight: 700;
  font-size: 0.9375rem;
  text-align: center;
}
.hist__state--done {
  background: var(--accent);
  color: var(--on-accent);
}
.hist__state--failed {
  background: var(--coral);
  color: var(--on-coral);
}
.hist__state--resolving,
.hist__state--importing,
.hist__state--queued {
  background: var(--yellow);
  color: var(--on-yellow);
}
.hist__text {
  display: grid;
  min-width: 0;
}
.hist__text strong,
.hist__text span {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.hist__time {
  white-space: nowrap;
  font-size: 0.9375rem;
}
@media (max-width: 560px) {
  .hist__row {
    grid-template-columns: minmax(0, 1fr) auto;
  }
  .hist__state {
    grid-column: 1 / -1;
    justify-self: start;
    min-width: 0;
  }
}
</style>
