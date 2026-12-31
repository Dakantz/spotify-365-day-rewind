<script setup lang="ts" generic="T">
/**
 * Debounced search combobox. `search` returns the results for a term; selecting a
 * result emits `select`. Fully keyboard operable (arrows, Enter, Escape).
 */
import { onBeforeUnmount, ref, shallowRef, watch, type Ref } from 'vue'
import Icon from './Icon.vue'

const props = withDefaults(
  defineProps<{
    label: string
    placeholder?: string
    search: (term: string) => Promise<T[]>
    itemKey: (item: T) => string
    minLength?: number
  }>(),
  { placeholder: 'Search', minLength: 1 },
)
const emit = defineEmits<{ select: [item: T] }>()
defineSlots<{ item(props: { item: T }): unknown }>()

const term = ref('')
const results = shallowRef([]) as Ref<T[]>
const open = ref(false)
const active = ref(-1)
const loading = ref(false)
const id = `sb-${Math.random().toString(36).slice(2, 8)}`
let timer: ReturnType<typeof setTimeout> | undefined
let seq = 0

watch(term, (value) => {
  clearTimeout(timer)
  if (value.trim().length < props.minLength) {
    results.value = []
    open.value = false
    return
  }
  timer = setTimeout(async () => {
    const mine = ++seq
    loading.value = true
    try {
      const found = await props.search(value.trim())
      if (mine !== seq) return
      results.value = found
      open.value = true
      active.value = found.length ? 0 : -1
    } finally {
      if (mine === seq) loading.value = false
    }
  }, 220)
})
onBeforeUnmount(() => clearTimeout(timer))

function choose(item: T) {
  emit('select', item)
  term.value = ''
  open.value = false
}

function onKey(e: KeyboardEvent) {
  if (e.key === 'ArrowDown') {
    e.preventDefault()
    open.value = results.value.length > 0
    active.value = Math.min(results.value.length - 1, active.value + 1)
  } else if (e.key === 'ArrowUp') {
    e.preventDefault()
    active.value = Math.max(0, active.value - 1)
  } else if (e.key === 'Enter' && open.value && active.value >= 0) {
    e.preventDefault()
    const item = results.value[active.value]
    if (item !== undefined) choose(item)
  } else if (e.key === 'Escape') {
    open.value = false
  }
}
</script>

<template>
  <div class="search">
    <label :for="id" class="visually-hidden">{{ label }}</label>
    <div class="search__field">
      <Icon name="search" />
      <input
        :id="id"
        v-model="term"
        type="search"
        role="combobox"
        autocomplete="off"
        :placeholder="placeholder"
        :aria-expanded="open"
        :aria-controls="`${id}-list`"
        :aria-activedescendant="open && active >= 0 ? `${id}-opt-${active}` : undefined"
        aria-autocomplete="list"
        @keydown="onKey"
        @blur="open = false"
        @focus="open = results.length > 0"
      />
      <span v-if="loading" class="search__spinner" aria-hidden="true" />
    </div>
    <ul v-show="open" :id="`${id}-list`" class="search__list" role="listbox" :aria-label="label">
      <li
        v-for="(item, i) in results"
        :id="`${id}-opt-${i}`"
        :key="itemKey(item)"
        role="option"
        class="search__option"
        :aria-selected="i === active"
        @mousedown.prevent="choose(item)"
        @mouseenter="active = i"
      >
        <slot name="item" :item="item" />
      </li>
      <li v-if="results.length === 0" class="search__none" role="presentation">No matches</li>
    </ul>
  </div>
</template>

<style scoped>
.search {
  position: relative;
  width: 100%;
  max-width: 520px;
}
.search__field {
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: 56px;
  padding: 0 20px;
  background: var(--surface);
  border: 2px solid transparent;
  border-radius: var(--radius-pill);
  color: var(--text-2);
}
.search__field:focus-within {
  border-color: var(--accent);
}
.search__field input {
  flex: 1;
  min-width: 0;
  border: 0;
  background: transparent;
  font-size: 1.0625rem;
  color: var(--text);
  outline: none;
  min-height: 52px;
}
.search__spinner {
  width: 18px;
  height: 18px;
  border: 3px solid currentColor;
  border-right-color: transparent;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}
@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
.search__list {
  position: absolute;
  z-index: 20;
  left: 0;
  right: 0;
  top: calc(100% + 8px);
  max-height: 360px;
  overflow: auto;
  padding: 8px;
  background: var(--bg-raised);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
}
.search__option {
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: 52px;
  padding: 6px 12px;
  border-radius: var(--radius-sm);
  cursor: pointer;
}
.search__option[aria-selected='true'] {
  background: var(--surface-2);
}
.search__none {
  padding: 14px;
  color: var(--text-2);
}
</style>
