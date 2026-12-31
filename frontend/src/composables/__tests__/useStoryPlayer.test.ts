import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { effectScope, ref } from 'vue'
import { useStoryPlayer } from '../useStoryPlayer'

function setup(count = 3, durations = [2000, 3000, 2000]) {
  const scope = effectScope()
  const onClose = vi.fn()
  const n = ref(count)
  const player = scope.run(() =>
    useStoryPlayer({ count: n, durationFor: (i) => durations[i] ?? 2000, onClose }),
  )!
  return { scope, player, onClose, n }
}

describe('useStoryPlayer', () => {
  beforeEach(() => vi.useFakeTimers())
  afterEach(() => vi.useRealTimers())

  it('auto-advances using per-slide durations', () => {
    const { player, scope } = setup()
    expect(player.index.value).toBe(0)
    vi.advanceTimersByTime(1000)
    expect(player.progress.value).toBeCloseTo(0.5)
    vi.advanceTimersByTime(1000)
    expect(player.index.value).toBe(1)
    vi.advanceTimersByTime(2900)
    expect(player.index.value).toBe(1)
    vi.advanceTimersByTime(100)
    expect(player.index.value).toBe(2)
    scope.stop()
  })

  it('stops on the last slide instead of closing', () => {
    const { player, onClose, scope } = setup()
    vi.advanceTimersByTime(20_000)
    expect(player.index.value).toBe(2)
    expect(player.finished.value).toBe(true)
    expect(player.progress.value).toBe(1)
    expect(onClose).not.toHaveBeenCalled()
    scope.stop()
  })

  it('pauses with toggle and hold', () => {
    const { player, scope } = setup()
    player.togglePause()
    vi.advanceTimersByTime(5000)
    expect(player.index.value).toBe(0)
    expect(player.elapsed.value).toBe(0)
    player.resume()
    player.hold()
    vi.advanceTimersByTime(5000)
    expect(player.paused.value).toBe(true)
    expect(player.index.value).toBe(0)
    player.release()
    vi.advanceTimersByTime(2000)
    expect(player.index.value).toBe(1)
    scope.stop()
  })

  it('navigates manually and resets progress', () => {
    const { player, scope } = setup()
    vi.advanceTimersByTime(1000)
    player.next()
    expect(player.index.value).toBe(1)
    expect(player.elapsed.value).toBe(0)
    player.prev()
    expect(player.index.value).toBe(0)
    vi.advanceTimersByTime(500)
    player.prev()
    expect(player.index.value).toBe(0)
    expect(player.elapsed.value).toBe(0)
    player.goTo(10)
    expect(player.index.value).toBe(2)
    scope.stop()
  })

  it('stays on the last slide on next and closes only once', () => {
    const { player, onClose, scope } = setup()
    player.goTo(2)
    player.next()
    expect(player.index.value).toBe(2)
    expect(onClose).not.toHaveBeenCalled()
    player.close()
    player.close()
    expect(onClose).toHaveBeenCalledTimes(1)
    expect(player.closed.value).toBe(true)
    vi.advanceTimersByTime(10_000)
    scope.stop()
  })

  it('stops the timer when the scope is disposed', () => {
    const { player, scope } = setup()
    scope.stop()
    vi.advanceTimersByTime(10_000)
    expect(player.index.value).toBe(0)
  })

  it('restarts when the slide count changes', () => {
    const { player, n, scope } = setup()
    player.goTo(2)
    n.value = 5
    return Promise.resolve().then(() => {
      expect(player.index.value).toBe(0)
      scope.stop()
    })
  })
})
