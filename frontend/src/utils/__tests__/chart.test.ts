import { describe, expect, it } from 'vitest'
import { intensityLevel, linePath, maxOf, niceMax } from '../chart'

describe('chart helpers', () => {
  it('rounds axis maxima up to nice numbers', () => {
    expect(niceMax(0)).toBe(1)
    expect(niceMax(87)).toBe(100)
    expect(niceMax(180)).toBe(200)
    expect(niceMax(420)).toBe(500)
    expect(niceMax(2.2)).toBe(2.5)
  })

  it('buckets intensities and handles zero data', () => {
    expect(intensityLevel(0, 100)).toBe(0)
    expect(intensityLevel(5, 0)).toBe(0)
    expect(intensityLevel(100, 100)).toBe(4)
    expect(intensityLevel(1, 100)).toBe(1)
  })

  it('computes max and paths', () => {
    expect(maxOf([])).toBe(0)
    expect(maxOf([1, Number.NaN, 3])).toBe(3)
    expect(linePath([])).toBe('')
    expect(
      linePath([
        [0, 1],
        [2, 3],
      ]),
    ).toBe('M0.0 1.0 L2.0 3.0')
  })
})
