/** Small helpers shared by the hand-built charts. */

/** A "nice" axis maximum ≥ value (1, 2, 2.5, 5 × 10^n). */
export function niceMax(value: number): number {
  if (!Number.isFinite(value) || value <= 0) return 1
  const exp = Math.pow(10, Math.floor(Math.log10(value)))
  const f = value / exp
  const nice = f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10
  return nice * exp
}

/** Bucket a value into 0..steps (0 = no data) relative to max, sqrt-scaled for skewed data. */
export function intensityLevel(value: number, max: number, steps = 4): number {
  if (!value || value <= 0 || !max || max <= 0) return 0
  const ratio = Math.sqrt(Math.min(1, value / max))
  return Math.max(1, Math.ceil(ratio * steps))
}

export function maxOf(values: readonly number[]): number {
  let m = 0
  for (const v of values) if (Number.isFinite(v) && v > m) m = v
  return m
}

/** Build an SVG path through points; returns '' for no points. */
export function linePath(points: readonly [number, number][]): string {
  if (points.length === 0) return ''
  return points.map(([x, y], i) => `${i ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`).join(' ')
}
