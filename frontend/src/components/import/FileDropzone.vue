<script setup lang="ts">
/** Large drag-and-drop target with a file picker fallback (.zip/.json, multiple). */
import { ref } from 'vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import Icon from '@/components/ui/Icon.vue'
import { formatBytes } from './format'

const props = withDefaults(defineProps<{ files: File[]; disabled?: boolean }>(), {
  disabled: false,
})
const emit = defineEmits<{ 'update:files': [files: File[]] }>()

const input = ref<HTMLInputElement | null>(null)
const over = ref(false)
let depth = 0

function add(list: FileList | null | undefined) {
  if (!list?.length || props.disabled) return
  const known = new Set(props.files.map((f) => `${f.name}:${f.size}`))
  const next = [...props.files]
  for (const f of Array.from(list)) if (!known.has(`${f.name}:${f.size}`)) next.push(f)
  emit('update:files', next)
}

function remove(i: number) {
  emit(
    'update:files',
    props.files.filter((_, j) => j !== i),
  )
}

function onDrop(e: DragEvent) {
  depth = 0
  over.value = false
  add(e.dataTransfer?.files)
}
function onEnter() {
  depth++
  if (!props.disabled) over.value = true
}
function onLeave() {
  depth = Math.max(0, depth - 1)
  if (depth === 0) over.value = false
}
function onPick(e: Event) {
  const el = e.target as HTMLInputElement
  add(el.files)
  el.value = ''
}
</script>

<template>
  <div class="dz-wrap">
    <div
      class="dz"
      :class="{ 'is-over': over, 'is-disabled': disabled }"
      data-testid="dropzone"
      @dragenter.prevent="onEnter"
      @dragover.prevent
      @dragleave.prevent="onLeave"
      @drop.prevent="onDrop"
    >
      <span class="dz__icon"><Icon name="upload" :size="40" /></span>
      <p class="dz__title">Drop your Spotify zip here</p>
      <p class="dz__hint">or the JSON files inside it · up to 100 files, 300 MB in total</p>
      <BaseButton
        variant="primary"
        size="lg"
        icon="file"
        :disabled="disabled"
        data-testid="choose-files"
        @click="input?.click()"
        >Choose files</BaseButton
      >
      <input
        ref="input"
        class="visually-hidden"
        type="file"
        accept=".zip,.json,application/zip,application/json"
        multiple
        tabindex="-1"
        aria-hidden="true"
        data-testid="file-input"
        @change="onPick"
      />
    </div>
    <ul v-if="files.length" class="dz__files" aria-label="Selected files" data-testid="file-list">
      <li v-for="(f, i) in files" :key="`${f.name}:${f.size}`" class="dz__file">
        <Icon name="file" :size="22" />
        <span class="dz__name">{{ f.name }}</span>
        <span class="dz__size">{{ formatBytes(f.size) }}</span>
        <BaseButton
          variant="ghost"
          size="sm"
          icon-only
          icon="close"
          :label="`Remove ${f.name}`"
          :disabled="disabled"
          @click="remove(i)"
        />
      </li>
    </ul>
  </div>
</template>

<style scoped>
.dz-wrap {
  display: grid;
  gap: 16px;
}
.dz {
  display: grid;
  justify-items: center;
  gap: 10px;
  padding: clamp(32px, 6vw, 64px) 24px;
  border: 3px dashed var(--line-strong);
  border-radius: var(--radius-lg);
  background: var(--surface);
  text-align: center;
  transition:
    border-color var(--dur),
    background-color var(--dur),
    transform var(--dur) var(--ease-out);
}
.dz.is-over {
  border-color: var(--accent);
  background: color-mix(in srgb, var(--accent) 14%, var(--surface));
  transform: scale(1.01);
}
.dz.is-disabled {
  opacity: 0.6;
}
.dz__icon {
  display: grid;
  place-items: center;
  width: 88px;
  height: 88px;
  border-radius: 50%;
  background: var(--accent);
  color: var(--on-accent);
  margin-bottom: 6px;
}
.dz__title {
  font-size: clamp(1.375rem, 1.1rem + 1vw, 1.75rem);
  font-weight: 800;
}
.dz__hint {
  color: var(--text-2);
  margin-bottom: 10px;
}
.dz__files {
  display: grid;
  gap: 6px;
}
.dz__file {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto auto;
  align-items: center;
  gap: 12px;
  min-height: 56px;
  padding: 4px 6px 4px 16px;
  border-radius: var(--radius);
  background: var(--surface);
}
.dz__name {
  font-weight: 700;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.dz__size {
  color: var(--text-2);
  font-variant-numeric: tabular-nums;
}
</style>
