import { watchEffect, type MaybeRefOrGetter, toValue } from 'vue'

/** Sets `document.title` to "<title> · Rewind" whenever the title is known. */
export function useDocumentTitle(title: MaybeRefOrGetter<string | null | undefined>) {
  watchEffect(() => {
    const t = toValue(title)
    if (t) document.title = `${t} · Rewind`
  })
}
