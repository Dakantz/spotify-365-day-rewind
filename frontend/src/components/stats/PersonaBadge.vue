<script setup lang="ts">
import { computed } from 'vue'
import type { Persona } from '@/api/types'
import Icon from '@/components/ui/Icon.vue'
import { personaInfo } from '@/utils/persona'

const props = defineProps<{ persona: Persona | null }>()
const info = computed(() => personaInfo(props.persona))
const icon = computed(() =>
  props.persona === 'early_bird' || props.persona === 'daytime'
    ? 'sun'
    : props.persona === 'night_owl'
      ? 'moon'
      : 'sparkle',
)
</script>

<template>
  <div v-if="info" class="persona" :class="`persona--${persona}`" data-testid="persona">
    <span class="persona__icon"><Icon :name="icon" :size="32" /></span>
    <div class="persona__text">
      <span class="persona__kicker">Your listening persona</span>
      <strong class="persona__title">{{ info.title }}</strong>
      <p>{{ info.blurb }}</p>
    </div>
  </div>
</template>

<style scoped>
.persona {
  display: flex;
  gap: 18px;
  align-items: flex-start;
  padding: 24px;
  border-radius: var(--radius-lg);
  background: var(--lilac);
  color: #1b0f33;
}
.persona--early_bird,
.persona--daytime {
  background: var(--yellow);
  color: var(--on-yellow);
}
.persona__icon {
  display: grid;
  place-items: center;
  width: 64px;
  height: 64px;
  border-radius: 50%;
  background: rgba(0, 0, 0, 0.12);
  flex: none;
}
.persona__text {
  display: grid;
  gap: 4px;
}
.persona__kicker {
  font-weight: 600;
  opacity: 0.85;
}
.persona__title {
  font-size: 1.75rem;
  font-weight: 800;
  line-height: 1.05;
}
</style>
