/** Shareable summary for the Rewind outro: plain text + a canvas-rendered PNG. */
import type { OutroSlide } from '@/api/types'
import { capitalize, formatNumber } from './format'
import { PERSONAS } from './persona'

export function summaryLines(s: OutroSlide): [string, string][] {
  const rows: [string, string][] = [['Minutes listened', formatNumber(s.minutes)]]
  if (s.top_artist) rows.push(['Top artist', s.top_artist.name])
  if (s.top_track) rows.push(['Top song', `${s.top_track.name} — ${s.top_track.artist_name}`])
  if (s.top_genre) rows.push(['Top genre', capitalize(s.top_genre)])
  if (s.persona) rows.push(['Persona', PERSONAS[s.persona].title])
  return rows
}

export function summaryText(title: string, s: OutroSlide): string {
  return [`${title} · 365 days of rewind`, ...summaryLines(s).map(([k, v]) => `${k}: ${v}`)].join(
    '\n',
  )
}

/** Draws a 1080×1350 card and resolves to a PNG data URL. */
export function renderSummaryImage(title: string, s: OutroSlide): string {
  const W = 1080
  const H = 1350
  const canvas = document.createElement('canvas')
  canvas.width = W
  canvas.height = H
  const ctx = canvas.getContext('2d')
  if (!ctx) throw new Error('Canvas is not supported')
  ctx.fillStyle = '#0b130f'
  ctx.fillRect(0, 0, W, H)
  const bands = ['#14251b', '#1fdf67', '#ffd23f', '#ff5a36']
  bands.forEach((color, i) => {
    const base = H - 360 + i * 80
    ctx.beginPath()
    ctx.moveTo(0, base)
    for (let x = 0; x <= W; x += 20)
      ctx.lineTo(x, base + Math.sin((x / W) * Math.PI * 2 * (1 + i * 0.5) + i) * 34)
    ctx.lineTo(W, H)
    ctx.lineTo(0, H)
    ctx.closePath()
    ctx.fillStyle = color
    ctx.fill()
  })
  const font = '"Figtree", system-ui, sans-serif'
  ctx.fillStyle = '#1fdf67'
  ctx.font = `800 44px ${font}`
  ctx.fillText('Rewind', 90, 140)
  ctx.fillStyle = '#f1f7f2'
  ctx.font = `800 92px ${font}`
  wrap(ctx, title, 90, 280, W - 180, 98)
  let y = 520
  for (const [k, v] of summaryLines(s)) {
    ctx.fillStyle = '#a8bcaf'
    ctx.font = `600 34px ${font}`
    ctx.fillText(k, 90, y)
    ctx.fillStyle = '#f1f7f2'
    ctx.font = `800 52px ${font}`
    ctx.fillText(truncate(ctx, v, W - 180), 90, y + 60)
    y += 140
  }
  return canvas.toDataURL('image/png')
}

function truncate(ctx: CanvasRenderingContext2D, text: string, max: number): string {
  if (ctx.measureText(text).width <= max) return text
  let t = text
  while (t.length > 1 && ctx.measureText(`${t}…`).width > max) t = t.slice(0, -1)
  return `${t}…`
}

function wrap(
  ctx: CanvasRenderingContext2D,
  text: string,
  x: number,
  y: number,
  max: number,
  lh: number,
) {
  let line = ''
  for (const word of text.split(' ')) {
    const test = line ? `${line} ${word}` : word
    if (ctx.measureText(test).width > max && line) {
      ctx.fillText(line, x, y)
      line = word
      y += lh
    } else line = test
  }
  ctx.fillText(line, x, y)
}
