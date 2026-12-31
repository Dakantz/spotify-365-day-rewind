/**
 * Placeholder artwork as SVG data-URIs: bold gradients and geometric motifs derived
 * from a seed. No real cover art is used anywhere in the mock.
 */
import { createRng, hashString, pick } from '@/utils/random'

const PALETTES: readonly [string, string, string][] = [
  ['#1ed760', '#0b3d24', '#ffd23f'],
  ['#ff5a36', '#3a0f08', '#ffd23f'],
  ['#c9a7ff', '#2a1650', '#ff8fc8'],
  ['#ffd23f', '#5a3a00', '#ff5a36'],
  ['#47c7ff', '#062a46', '#c9ff5a'],
  ['#ff8fc8', '#4a0b2c', '#ffd23f'],
  ['#7cf0b6', '#0d3b3b', '#47c7ff'],
  ['#ff9b3d', '#2b1300', '#fff1d6'],
]

function svgUri(svg: string): string {
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
}

export function coverArt(seed: string): string {
  const rng = createRng(hashString(seed))
  const [a, b, c] = pick(rng, PALETTES)
  const motif = Math.floor(rng() * 4)
  const angle = Math.floor(rng() * 360)
  let shapes = ''
  if (motif === 0) {
    const r = 60 + rng() * 60
    shapes = `<circle cx="${80 + rng() * 140}" cy="${80 + rng() * 140}" r="${r}" fill="${c}"/>
      <circle cx="${rng() * 300}" cy="${rng() * 300}" r="${r / 2.5}" fill="${b}" opacity=".55"/>`
  } else if (motif === 1) {
    for (let i = 0; i < 4; i++) {
      const y = 70 + i * 55
      shapes += `<path d="M0 ${y} Q 75 ${y - 40} 150 ${y} T 300 ${y} V300 H0Z" fill="${i % 2 ? c : b}" opacity="${0.35 + i * 0.15}"/>`
    }
  } else if (motif === 2) {
    for (let i = 0; i < 6; i++) {
      shapes += `<rect x="${-60 + i * 70}" y="-40" width="28" height="400" fill="${c}" opacity="${0.25 + (i % 3) * 0.2}" transform="rotate(${angle % 90} 150 150)"/>`
    }
  } else {
    shapes = `<rect x="70" y="70" width="160" height="160" rx="80" fill="none" stroke="${c}" stroke-width="22"/>
      <rect x="120" y="120" width="60" height="60" rx="${rng() * 30}" fill="${b}"/>`
  }
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 300"><defs><linearGradient id="g" gradientTransform="rotate(${angle} .5 .5)"><stop offset="0" stop-color="${a}"/><stop offset="1" stop-color="${b}"/></linearGradient></defs><rect width="300" height="300" fill="url(#g)"/>${shapes}</svg>`
  return svgUri(svg)
}

export function avatarArt(seed: string, name: string): string {
  const rng = createRng(hashString(seed))
  const [a, b] = pick(rng, PALETTES)
  const initials = name
    .split(/\s+/)
    .map((p) => p[0] ?? '')
    .join('')
    .slice(0, 2)
    .toUpperCase()
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${a}"/><stop offset="1" stop-color="${b}"/></linearGradient></defs><rect width="120" height="120" fill="url(#g)"/><text x="60" y="60" dy=".35em" text-anchor="middle" font-family="Figtree, system-ui, sans-serif" font-weight="800" font-size="46" fill="#fff">${initials}</text></svg>`
  return svgUri(svg)
}
