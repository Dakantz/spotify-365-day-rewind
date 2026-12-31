<script setup lang="ts">
/** Import the full listening history from Spotify's privacy data export. */
import { computed, ref, watch } from 'vue'
import { ApiError, errorMessage } from '@/api/client'
import FileDropzone from '@/components/import/FileDropzone.vue'
import ImportHistory from '@/components/import/ImportHistory.vue'
import ImportProgress from '@/components/import/ImportProgress.vue'
import ImportSteps from '@/components/import/ImportSteps.vue'
import ImportSummary from '@/components/import/ImportSummary.vue'
import PageHero from '@/components/layout/PageHero.vue'
import ListSkeleton from '@/components/stats/ListSkeleton.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import Icon from '@/components/ui/Icon.vue'
import QueryState from '@/components/ui/QueryState.vue'
import { isRunning, useImports, validateFiles } from '@/composables/useImports'
import { useToastStore } from '@/stores/toast'
import { plural } from '@/utils/format'

const toast = useToastStore()
const { list, current, upload, uploadProgress, finished, reset } = useImports()

const files = ref<File[]>([])
const problem = computed(() => (files.value.length ? validateFiles(files.value) : null))
const busy = computed(() => upload.isPending.value || isRunning(current.value))

/** What the main card shows. */
const phase = computed<'pick' | 'running' | 'done' | 'failed'>(() => {
  if (upload.isPending.value || isRunning(current.value)) return 'running'
  if (current.value?.state === 'done') return 'done'
  if (current.value?.state === 'failed') return 'failed'
  return 'pick'
})

const uploadError = computed(() => {
  const e = upload.error.value
  if (!e) return null
  if (e instanceof ApiError) {
    if (e.status === 409)
      return {
        title: 'An import is already running',
        text: 'Wait until it has finished — its progress is shown below.',
      }
    if (e.status === 413)
      return {
        title: 'That upload is too large',
        text: 'Uploads can be up to 300 MB in total. Upload the JSON files in two batches.',
      }
    if (e.status === 415)
      return {
        title: 'Unsupported file',
        text: `${errorMessage(e)} Spotify's export is a .zip file with .json files inside.`,
      }
  }
  return { title: 'The upload did not go through', text: errorMessage(e) }
})

function start() {
  if (problem.value || !files.value.length) return
  upload.mutate(files.value)
}

function again() {
  files.value = []
  reset()
}

watch(finished, (s) => {
  if (s?.state === 'done') toast.show(`Import finished: ${plural(s.plays_imported, 'new play')}.`)
})

const history = computed(() => list.data.value ?? [])
</script>

<template>
  <div>
    <PageHero
      title="Import your full history"
      lead="Spotify only shares your last 50 plays with apps. Your data export has every year — bring it in and all your stats fill in."
      :seed="41"
    />

    <div class="container imp">
      <section aria-labelledby="how-title">
        <h2 id="how-title" class="imp__h">Get your data from Spotify</h2>
        <ImportSteps />
      </section>

      <section class="section card imp__main" aria-labelledby="upload-title">
        <h2 id="upload-title" class="imp__h">Upload</h2>

        <template v-if="phase === 'pick'">
          <FileDropzone v-model:files="files" :disabled="busy" />
          <div v-if="problem" class="imp__alert" role="alert" data-testid="file-problem">
            <Icon name="alert" :size="24" /><span>{{ problem.message }}</span>
          </div>
          <div v-if="uploadError" class="imp__alert" role="alert" data-testid="upload-error">
            <Icon name="alert" :size="24" />
            <span
              ><strong>{{ uploadError.title }}.</strong> {{ uploadError.text }}</span
            >
          </div>
          <div class="imp__actions">
            <BaseButton
              variant="primary"
              size="lg"
              icon="upload"
              :disabled="!files.length || !!problem"
              data-testid="start-import"
              @click="start"
              >Start import</BaseButton
            >
          </div>
        </template>

        <ImportProgress
          v-else-if="phase === 'running'"
          :status="current"
          :upload="uploadProgress"
        />

        <template v-else-if="phase === 'done' && current">
          <div class="imp__done">
            <span class="imp__done-icon"><Icon name="check" :size="32" /></span>
            <p class="imp__done-title" data-testid="import-done">Your history is in</p>
          </div>
          <ImportSummary :status="current" />
          <div class="imp__actions">
            <BaseButton to="/" variant="primary" size="lg" icon="home">See your stats</BaseButton>
            <BaseButton to="/rewind" variant="secondary" size="lg" icon="story"
              >Play your Rewind</BaseButton
            >
            <BaseButton variant="ghost" size="lg" icon="upload" @click="again"
              >Import more files</BaseButton
            >
          </div>
        </template>

        <template v-else-if="phase === 'failed' && current">
          <div class="imp__alert imp__alert--big" role="alert" data-testid="import-failed">
            <Icon name="alert" :size="28" />
            <span
              ><strong>The import failed.</strong>
              {{ current.error ?? 'Something went wrong while importing.' }} Plays that were already
              saved are skipped next time, so you can safely try again.</span
            >
          </div>
          <div class="imp__actions">
            <BaseButton variant="primary" size="lg" icon="refresh" @click="again"
              >Try another upload</BaseButton
            >
          </div>
        </template>
      </section>

      <section class="section" aria-labelledby="recent-title">
        <h2 id="recent-title" class="imp__h">Recent imports</h2>
        <QueryState
          :loading="list.isPending.value"
          :error="list.error.value"
          :empty="history.length === 0"
          :period-bound="false"
          empty-title="No imports yet"
          empty-text="Imports from the last 7 days show up here."
          empty-icon="upload"
          @retry="list.refetch()"
        >
          <template #loading><ListSkeleton :rows="2" /></template>
          <ImportHistory :items="history" />
        </QueryState>
      </section>
    </div>
  </div>
</template>

<style scoped>
.imp__h {
  margin-bottom: 20px;
}
.imp__main {
  display: grid;
  gap: 20px;
}
.imp__main .imp__h {
  margin-bottom: 0;
}
.imp__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}
.imp__alert {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 16px 18px;
  border-radius: var(--radius);
  background: color-mix(in srgb, var(--coral) 18%, var(--surface));
  border: 2px solid var(--coral);
  font-weight: 600;
}
.imp__alert :deep(svg) {
  flex: none;
  color: var(--coral);
}
.imp__alert--big {
  font-size: 1.0625rem;
}
.imp__done {
  display: flex;
  align-items: center;
  gap: 16px;
}
.imp__done-icon {
  display: grid;
  place-items: center;
  width: 64px;
  height: 64px;
  border-radius: 50%;
  background: var(--accent);
  color: var(--on-accent);
}
.imp__done-title {
  font-size: clamp(1.5rem, 1.2rem + 1.2vw, 2.25rem);
  font-weight: 800;
}
</style>
