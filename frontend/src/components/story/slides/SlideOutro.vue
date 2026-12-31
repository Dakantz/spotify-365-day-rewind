<script setup lang="ts">
import { computed, ref } from 'vue'
import type { OutroSlide } from '@/api/types'
import Artwork from '@/components/ui/Artwork.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import { renderSummaryImage, summaryLines, summaryText } from '@/utils/shareCard'

const props = defineProps<{ slide: OutroSlide; title: string }>()
const rows = computed(() => summaryLines(props.slide))
const copied = ref(false)

async function copy() {
  try {
    await navigator.clipboard.writeText(summaryText(props.title, props.slide))
    copied.value = true
    setTimeout(() => (copied.value = false), 2500)
  } catch {
    copied.value = false
  }
}

function save() {
  const a = document.createElement('a')
  a.href = renderSummaryImage(props.title, props.slide)
  a.download = `rewind-${props.title.replace(/\W+/g, '-').toLowerCase()}.png`
  a.click()
}
</script>

<template>
  <div class="s-wrap">
    <p class="s-kicker s-rise">That was</p>
    <h2 class="s-title s-rise" style="--i: 1">{{ title }}</h2>
    <div class="card s-pop" data-testid="summary-card">
      <Artwork
        v-if="slide.top_artist"
        class="card__art"
        :src="slide.top_artist.image_url"
        :size="96"
        radius="18px"
        eager
      />
      <dl class="card__rows">
        <div
          v-for="([k, v], i) in rows"
          :key="k"
          class="card__row s-rise"
          :style="{ '--i': i + 2 }"
        >
          <dt>{{ k }}</dt>
          <dd>{{ v }}</dd>
        </div>
      </dl>
    </div>
    <div class="actions s-rise" style="--i: 8" data-story-control>
      <BaseButton variant="primary" size="lg" icon="image" @click.stop="save"
        >Save as image</BaseButton
      >
      <BaseButton
        variant="ghost"
        size="lg"
        :icon="copied ? 'check' : 'copy'"
        class="actions__ghost"
        @click.stop="copy"
      >
        {{ copied ? 'Copied' : 'Copy summary' }}
      </BaseButton>
    </div>
  </div>
</template>

<style scoped>
.card {
  display: grid;
  gap: 18px;
  padding: 24px;
  border-radius: 28px;
  background: #f1f7f2;
  color: #0b130f;
}
.card__rows {
  display: grid;
  gap: 12px;
  margin: 0;
}
.card__row dt {
  font-weight: 600;
  color: #3f5246;
  font-size: 0.9375rem;
}
.card__row dd {
  margin: 0;
  font-weight: 800;
  font-size: 1.25rem;
  line-height: 1.2;
  text-transform: none;
  overflow-wrap: anywhere;
}
.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}
.actions__ghost {
  color: inherit;
  border-color: rgba(241, 247, 242, 0.4);
}
@media (max-height: 760px) {
  .card__art {
    display: none;
  }
}
</style>
