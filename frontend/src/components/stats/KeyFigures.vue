<script setup lang="ts">
import { computed } from 'vue'
import type { Summary } from '@/api/types'
import { formatNumber, plural, relativeChange } from '@/utils/format'
import DeltaPill from './DeltaPill.vue'
import StatFigure from './StatFigure.vue'

const props = defineProps<{ summary: Summary }>()
const minutesChange = computed(() =>
  relativeChange(props.summary.minutes, props.summary.previous?.minutes),
)
const playsChange = computed(() =>
  relativeChange(props.summary.plays, props.summary.previous?.plays),
)
const hours = computed(() => Math.round(props.summary.minutes / 60))
</script>

<template>
  <dl class="figures" data-testid="key-figures">
    <StatFigure
      class="figures__main"
      label="Minutes listened"
      :value="summary.minutes"
      tone="green"
      large
    >
      <template #note>
        <span class="figures__note">
          <DeltaPill :change="minutesChange" />
          <span>That is about {{ formatNumber(hours) }} hours</span>
        </span>
      </template>
    </StatFigure>
    <StatFigure label="Plays" :value="summary.plays">
      <template #note><DeltaPill :change="playsChange" class="figures__delta" /></template>
    </StatFigure>
    <StatFigure
      label="Artists"
      :value="summary.unique_artists"
      :note="
        summary.new_artists > 0
          ? `${formatNumber(summary.new_artists)} new to you`
          : 'All familiar faces'
      "
    />
    <StatFigure
      label="Active days"
      :value="summary.active_days"
      :note="`${formatNumber(summary.avg_minutes_per_active_day)} min per active day`"
    />
    <StatFigure
      label="Tracks"
      :value="summary.unique_tracks"
      :note="plural(summary.unique_albums, 'album')"
    />
  </dl>
</template>

<style scoped>
.figures {
  display: grid;
  gap: var(--gap);
  grid-template-columns: repeat(4, minmax(0, 1fr));
  margin: 0;
}
.figures__main {
  grid-column: span 2;
  grid-row: span 2;
  align-content: space-between;
}
.figures__note {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
}
.figures__delta {
  background: var(--surface-2);
}
@media (max-width: 900px) {
  .figures {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
