<script setup lang="ts">
import { useMutation } from '@tanstack/vue-query'
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { api } from '@/api/client'
import type {
  PlaylistOut,
  PlaylistParams,
  PlaylistSource,
  PublicUser,
  RefreshInterval,
} from '@/api/types'
import Artwork from '@/components/ui/Artwork.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import SearchBox from '@/components/ui/SearchBox.vue'
import SegmentedControl from '@/components/ui/SegmentedControl.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import { formatTrackLength } from '@/utils/format'
import OptionCard from './OptionCard.vue'
import { MODE_OPTIONS, REFRESH_OPTIONS, TIMESPAN_OPTIONS, type WizardMode } from './options'

const emit = defineEmits<{ created: [playlist: PlaylistOut]; cancel: [] }>()

const step = ref<1 | 2 | 3>(1)
const stepHeading = ref<HTMLElement | null>(null)

// Each step replaces the button that was pressed: move focus (and the viewport) to the
// new step's heading so keyboard and screen-reader users land where the content is.
watch(step, async () => {
  await nextTick()
  const h = stepHeading.value
  if (!h) return
  h.focus({ preventScroll: true })
  h.scrollIntoView({ block: 'start', behavior: 'smooth' })
})
const form = reactive({
  mode: 'top' as WizardMode,
  name: '',
  timespan: TIMESPAN_OPTIONS[0].value as number,
  refresh: 'WEEKLY' as RefreshInterval,
  source: 'PERSONAL' as PlaylistSource,
  friends: [] as PublicUser[],
})
const mode = computed(() => MODE_OPTIONS.find((m) => m.value === form.mode)!)
const defaultName = computed(() => {
  const span = TIMESPAN_OPTIONS.find((t) => t.value === form.timespan)?.label.toLowerCase() ?? ''
  if (form.mode === 'blend' && form.friends.length)
    return `Blend with ${form.friends.map((f) => f.name.split(' ')[0]).join(', ')}`
  return `${mode.value.title} · ${span}`
})
watch(
  defaultName,
  (n, old) => {
    if (!form.name || form.name === old) form.name = n
  },
  { immediate: true },
)

const params = computed<PlaylistParams>(() => ({
  name: form.name.trim() || defaultName.value,
  mode: mode.value.mode,
  filtering: mode.value.filtering,
  refreshEvery: form.refresh,
  timespan_ms: form.timespan,
  source: form.mode === 'blend' ? 'PERSONAL' : form.source,
  description: `${mode.value.text} Made with Rewind.`,
  with_user: form.mode === 'blend' ? form.friends.map((f) => f.id) : [],
}))

const preview = useMutation({ mutationFn: (p: PlaylistParams) => api.previewPlaylist(p) })
const create = useMutation({
  mutationFn: (p: PlaylistParams) => api.createPlaylist(p),
  onSuccess: (pl) => emit('created', pl),
})

const canContinue = computed(() => (form.mode === 'blend' ? form.friends.length > 0 : true))
const timespanOptions = TIMESPAN_OPTIONS.map((t) => ({ value: t.value as number, label: t.label }))
const sourceOptions = [
  { value: 'PERSONAL' as PlaylistSource, label: 'Just me' },
  { value: 'GLOBAL' as PlaylistSource, label: 'Everyone' },
]

function toPreview() {
  step.value = 3
  preview.mutate(params.value)
}
function addFriend(u: PublicUser) {
  if (!form.friends.some((f) => f.id === u.id)) form.friends.push(u)
}
function removeFriend(id: string) {
  form.friends = form.friends.filter((f) => f.id !== id)
}
const searchUsers = (q: string) => api.searchUsers(q)
</script>

<template>
  <div class="wiz" data-testid="playlist-wizard">
    <ol class="wiz__steps" aria-label="Steps">
      <li
        v-for="(s, i) in ['Pick a style', 'Fine-tune', 'Preview']"
        :key="s"
        :class="{ 'is-on': step === i + 1, 'is-done': step > i + 1 }"
        :aria-current="step === i + 1 ? 'step' : undefined"
      >
        <span class="wiz__n">{{ i + 1 }}</span>{{ s }}
      </li>
    </ol>

    <section v-if="step === 1" aria-labelledby="w1">
      <h3 id="w1" ref="stepHeading" class="wiz__h" tabindex="-1">What kind of playlist?</h3>
      <div class="wiz__modes" role="radiogroup" aria-labelledby="w1">
        <OptionCard
          v-for="m in MODE_OPTIONS"
          :key="m.value"
          :title="m.title"
          :text="m.text"
          :icon="m.icon"
          :tone="m.tone"
          :selected="form.mode === m.value"
          @select="form.mode = m.value"
        />
      </div>
      <div class="wiz__actions">
        <BaseButton variant="ghost" @click="emit('cancel')">Cancel</BaseButton>
        <BaseButton
          variant="primary"
          size="lg"
          icon-right="arrowRight"
          data-testid="wizard-next"
          @click="step = 2"
          >Continue</BaseButton
        >
      </div>
    </section>

    <section v-else-if="step === 2" aria-labelledby="w2" class="wiz__form">
      <h3 id="w2" ref="stepHeading" class="wiz__h" tabindex="-1">
        Fine-tune your {{ mode.title.toLowerCase() }} playlist
      </h3>

      <div v-if="form.mode === 'blend'" class="wiz__field">
        <span class="wiz__label">Blend with</span>
        <SearchBox
          label="Search friends"
          placeholder="Search people by name"
          :search="searchUsers"
          :item-key="(u: PublicUser) => u.id"
          data-testid="friend-search"
          @select="addFriend"
        >
          <template #item="{ item }"
            ><Artwork :src="item.image_url" :size="40" round /><span>{{
              item.name
            }}</span></template
          >
        </SearchBox>
        <ul v-if="form.friends.length" class="wiz__friends">
          <li v-for="f in form.friends" :key="f.id">
            <button
              type="button"
              class="wiz__friend"
              :aria-label="`Remove ${f.name}`"
              @click="removeFriend(f.id)"
            >
              <Artwork :src="f.image_url" :size="36" round />{{ f.name
              }}<span aria-hidden="true">×</span>
            </button>
          </li>
        </ul>
        <p v-else class="muted">Pick at least one friend with a public profile.</p>
      </div>

      <div class="wiz__field">
        <span id="ts-label" class="wiz__label">Based on</span>
        <SegmentedControl v-model="form.timespan" :options="timespanOptions" label="Time span" />
      </div>

      <div v-if="form.mode !== 'blend'" class="wiz__field">
        <span class="wiz__label">Whose listening</span>
        <SegmentedControl v-model="form.source" :options="sourceOptions" label="Source" />
      </div>

      <div class="wiz__field">
        <span class="wiz__label">Refresh automatically</span>
        <SegmentedControl
          v-model="form.refresh"
          :options="REFRESH_OPTIONS"
          label="Refresh interval"
        />
      </div>

      <label class="wiz__field">
        <span class="wiz__label">Name</span>
        <input
          v-model="form.name"
          class="wiz__input"
          maxlength="100"
          required
          data-testid="playlist-name"
        />
      </label>

      <div class="wiz__actions">
        <BaseButton variant="ghost" icon="chevronLeft" @click="step = 1">Back</BaseButton>
        <BaseButton
          variant="primary"
          size="lg"
          icon-right="arrowRight"
          :disabled="!canContinue"
          data-testid="wizard-preview"
          @click="toPreview"
          >Preview tracks</BaseButton
        >
      </div>
    </section>

    <section v-else aria-labelledby="w3">
      <h3 id="w3" ref="stepHeading" class="wiz__h" tabindex="-1">{{ params.name }}</h3>
      <ErrorState
        v-if="preview.error.value"
        :error="preview.error.value"
        title="Preview failed"
        @retry="preview.mutate(params)"
      />
      <div v-else-if="preview.isPending.value" class="wiz__preview">
        <div v-for="i in 6" :key="i" class="wiz__track">
          <Skeleton width="48px" height="48px" radius="10px" /><Skeleton width="60%" />
        </div>
      </div>
      <template v-else-if="preview.data.value">
        <p class="muted">{{ preview.data.value.length }} tracks</p>
        <ol class="wiz__preview" data-testid="playlist-preview">
          <li v-for="(t, i) in preview.data.value" :key="t.id" class="wiz__track">
            <span class="wiz__tn">{{ i + 1 }}</span>
            <Artwork :src="t.image_url" :size="48" radius="10px" />
            <span class="wiz__tt"
              ><strong>{{ t.name }}</strong
              ><span class="muted">{{ t.artist_name }}</span></span
            >
            <span class="muted">{{ formatTrackLength(t.duration_ms) }}</span>
          </li>
        </ol>
        <p v-if="preview.data.value.length === 0" class="muted">
          No tracks match yet — try a longer time span.
        </p>
      </template>
      <!-- no inline retry: the primary "Create playlist" button below does exactly that -->
      <ErrorState
        v-if="create.error.value"
        :error="create.error.value"
        :retry="false"
        compact
        title="Could not create the playlist"
      >
        <p class="wiz__kept">Your playlist settings are kept — press “Create playlist” to retry.</p>
      </ErrorState>
      <div class="wiz__actions">
        <BaseButton variant="ghost" icon="chevronLeft" @click="step = 2">Back</BaseButton>
        <BaseButton
          variant="primary"
          size="lg"
          icon="plus"
          :loading="create.isPending.value"
          :disabled="!preview.data.value?.length"
          data-testid="wizard-create"
          @click="create.mutate(params)"
        >
          Create playlist
        </BaseButton>
      </div>
    </section>
  </div>
</template>

<style scoped>
.wiz {
  display: grid;
  gap: 24px;
}
.wiz__steps {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 20px;
  color: var(--text-2);
  font-weight: 700;
}
.wiz__steps li {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}
.wiz__n {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: var(--surface-2);
}
.wiz__steps .is-on {
  color: var(--text);
}
.wiz__steps .is-on .wiz__n,
.wiz__steps .is-done .wiz__n {
  background: var(--accent);
  color: var(--on-accent);
}
.wiz__h {
  font-size: var(--fs-h2);
  margin-bottom: 20px;
  scroll-margin-top: 96px;
}
.wiz__h:focus {
  outline: none;
}
.wiz__h:focus-visible {
  outline: 3px solid var(--focus);
  outline-offset: 4px;
  border-radius: 8px;
}
.wiz__kept {
  flex-basis: 100%;
  font-weight: 600;
}
.wiz__modes {
  display: grid;
  gap: var(--gap);
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 240px), 1fr));
}
/* once a style is picked, the others step back */
.wiz__modes:has(.is-selected) :deep(.opt:not(.is-selected)) {
  opacity: 0.62;
  filter: saturate(0.6);
}
.wiz__modes:has(.is-selected) :deep(.opt:not(.is-selected):hover) {
  opacity: 0.9;
}
.wiz__form {
  display: grid;
  gap: 24px;
}
.wiz__field {
  display: grid;
  gap: 10px;
  justify-items: start;
}
.wiz__label {
  font-weight: 700;
}
.wiz__input {
  width: min(100%, 520px);
  min-height: 56px;
  padding: 0 22px;
  border: 2px solid var(--line-strong);
  border-radius: var(--radius-pill);
  background: var(--surface);
  font-size: 1.0625rem;
}
.wiz__input:focus-visible {
  outline: none;
  border-color: var(--accent);
}
.wiz__friends {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.wiz__friend {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  min-height: 48px;
  padding: 4px 16px 4px 6px;
  border: 0;
  border-radius: var(--radius-pill);
  background: var(--coral);
  color: var(--on-coral);
  font-weight: 700;
}
.wiz__actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 12px;
  margin-top: 24px;
}
.wiz__preview {
  position: relative;
  display: grid;
  gap: 4px;
  max-height: 460px;
  overflow: auto;
  margin-top: 12px;
  padding-right: 4px;
}
.wiz__track {
  display: grid;
  grid-template-columns: 28px 48px minmax(0, 1fr) auto;
  gap: 12px;
  align-items: center;
  min-height: 60px;
}
.wiz__tn {
  text-align: right;
  color: var(--text-2);
  font-weight: 700;
}
.wiz__tt {
  display: grid;
  min-width: 0;
}
.wiz__tt strong,
.wiz__tt span {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
</style>
