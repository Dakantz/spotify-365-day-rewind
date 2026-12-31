<script setup lang="ts">
import { computed, ref } from 'vue'
import type { OutroSlide } from '@/api/types'
import Artwork from '@/components/ui/Artwork.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import { renderSummaryImage, summaryLines, summaryText } from '@/utils/shareCard'

const props = defineProps<{ slide: OutroSlide; title: string }>()
const rows = computed(() => summaryLines(props.slide))
const copyState = ref<'idle' | 'copied' | 'failed'>('idle')
let resetTimer: ReturnType<typeof setTimeout> | undefined

/** execCommand fallback for insecure contexts (self-hosting over http://<lan-ip>). */
function legacyCopy(text: string): boolean {
  const area = document.createElement('textarea')
  area.value = text
  area.setAttribute('readonly', '')
  area.style.position = 'fixed'
  area.style.opacity = '0'
  document.body.appendChild(area)
  area.select()
  let ok = false
  try {
    ok = document.execCommand('copy')
  } catch {
    ok = false
  }
  area.remove()
  return ok
}

async function copy() {
  const text = summaryText(props.title, props.slide)
  let ok = false
  try {
    if (!navigator.clipboard) throw new Error('no clipboard')
    await navigator.clipboard.writeText(text)
    ok = true
  } catch {
    ok = legacyCopy(text)
  }
  copyState.value = ok ? 'copied' : 'failed'
  clearTimeout(resetTimer)
  resetTimer = setTimeout(() => (copyState.value = 'idle'), ok ? 2500 : 5000)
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
    <p class="s-kicker s-rise outro__kicker">That was</p>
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
        variant="secondary"
        size="lg"
        :icon="copyState === 'copied' ? 'check' : 'copy'"
        class="actions__copy"
        data-testid="copy-summary"
        @click.stop="copy"
      >
        {{ copyState === 'copied' ? 'Copied' : 'Copy summary' }}
      </BaseButton>
    </div>
    <p class="copy-status" role="status" data-testid="copy-status">
      <template v-if="copyState === 'failed'"
        >Your browser blocked copying. Use “Save as image” instead.</template
      >
    </p>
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
/* solid, same colours as the card: readable over every wave */
.actions__copy {
  background: #f1f7f2 !important;
  color: #0b130f !important;
  border-color: #f1f7f2 !important;
}
.copy-status:empty {
  display: none;
}
.copy-status {
  font-weight: 700;
}
@media (max-height: 760px) {
  .card__art,
  .outro__kicker {
    display: none;
  }
  .card {
    padding: 18px 20px;
  }
}
/* landscape phones: two columns of facts */
@media (max-height: 520px) and (min-width: 560px) {
  .card__rows {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px 20px;
  }
  .card__row dd {
    font-size: 1.0625rem;
  }
}
</style>
