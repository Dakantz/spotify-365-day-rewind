/**
 * Focus restoration for full-screen routes (the story player). The opener lives in the
 * app shell, which unmounts while the story is open, so we remember *how to find* it
 * (selector + index among matches) instead of holding the element itself.
 */

interface Opener {
  path: string
  selector: string
  index: number
}

let opener: Opener | null = null

function selectorFor(el: Element): string {
  if (el.id) return `#${CSS.escape(el.id)}`
  const testid = el.getAttribute('data-testid')
  if (testid) return `[data-testid="${CSS.escape(testid)}"]`
  const href = el.getAttribute('href')
  if (el.tagName === 'A' && href) return `a[href="${CSS.escape(href)}"]`
  return ''
}

/** Call before leaving `path` for a full-screen route. */
export function rememberOpener(path: string, active: Element | null = document.activeElement) {
  const selector = active && active !== document.body ? selectorFor(active) : ''
  const index = selector ? [...document.querySelectorAll(selector)].indexOf(active as Element) : 0
  opener = { path, selector, index: Math.max(0, index) }
}

function isVisible(el: HTMLElement): boolean {
  return el.offsetParent !== null || el.getClientRects().length > 0
}

/** Call after returning to `path`; focuses the opener once it is rendered (or #main). */
export function restoreOpener(path: string, timeoutMs = 2000): Promise<boolean> {
  const target = opener
  if (!target || target.path !== path) return Promise.resolve(false)
  opener = null
  const started = Date.now()
  return new Promise((resolve) => {
    const attempt = () => {
      const all = target.selector
        ? [...document.querySelectorAll<HTMLElement>(target.selector)]
        : []
      const el =
        all[target.index] && isVisible(all[target.index]!) ? all[target.index] : all.find(isVisible)
      if (el) {
        el.focus({ preventScroll: true })
        resolve(true)
        return
      }
      if (Date.now() - started > timeoutMs) {
        document.getElementById('main')?.focus({ preventScroll: true })
        resolve(false)
        return
      }
      requestAnimationFrame(attempt)
    }
    requestAnimationFrame(attempt)
  })
}

/** Test helper */
export function pendingOpener(): Opener | null {
  return opener
}
