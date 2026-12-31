import { afterEach, describe, expect, it } from 'vitest'
import { pendingOpener, rememberOpener, restoreOpener } from '../focusReturn'

describe('focus return', () => {
  afterEach(() => (document.body.innerHTML = ''))

  it('refocuses an equivalent opener after the shell re-rendered', async () => {
    document.body.innerHTML = '<a href="/rewind">a</a><a href="/rewind" id="x2">b</a>'
    const second = document.querySelectorAll('a')[1] as HTMLElement
    second.removeAttribute('id')
    second.focus()
    rememberOpener('/')
    expect(pendingOpener()).toMatchObject({ path: '/', selector: 'a[href="\\/rewind"]', index: 1 })
    // the shell unmounts and comes back with fresh elements
    document.body.innerHTML = '<a href="/rewind">a</a><a href="/rewind">b</a>'
    for (const a of document.querySelectorAll('a')) a.getClientRects = () => [{}] as never
    expect(await restoreOpener('/')).toBe(true)
    expect(document.activeElement).toBe(document.querySelectorAll('a')[1])
  })

  it('ignores returns to another page', async () => {
    document.body.innerHTML = '<button data-testid="go">go</button>'
    ;(document.querySelector('button') as HTMLElement).focus()
    rememberOpener('/explore')
    expect(await restoreOpener('/')).toBe(false)
  })
})
