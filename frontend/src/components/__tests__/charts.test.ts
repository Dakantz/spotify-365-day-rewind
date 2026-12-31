import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import BarChart from '../charts/BarChart.vue'
import BarList from '../charts/BarList.vue'
import CalendarHeatmap from '../charts/CalendarHeatmap.vue'
import HourHeatmap from '../charts/HourHeatmap.vue'
import MatchDial from '../charts/MatchDial.vue'
import RadialClock from '../charts/RadialClock.vue'
import TimelineChart from '../charts/TimelineChart.vue'

describe('charts with empty or zero data', () => {
  it('TimelineChart renders axes without paths for no points', () => {
    const w = mount(TimelineChart, { props: { points: [] } })
    expect(w.find('svg').exists()).toBe(true)
    expect(w.find('.timeline__line').exists()).toBe(false)
    expect(w.findAll('tbody tr')).toHaveLength(0)
  })

  it('TimelineChart renders a line and a data table for zero-valued points', () => {
    const points = [0, 1, 2].map((i) => ({
      start: `2026-01-0${i + 1}T00:00:00`,
      plays: 0,
      minutes: 0,
    }))
    const w = mount(TimelineChart, { props: { points } })
    expect(w.find('.timeline__line').attributes('d')).not.toContain('NaN')
    expect(w.findAll('tbody tr')).toHaveLength(3)
  })

  it('TimelineChart shows a tooltip on keyboard navigation', async () => {
    const points = [10, 20, 30].map((m, i) => ({
      start: `2026-01-0${i + 1}T00:00:00`,
      plays: 1,
      minutes: m,
    }))
    const w = mount(TimelineChart, { props: { points } })
    await w.find('svg').trigger('keydown', { key: 'ArrowRight' })
    expect(w.find('.tip').text()).toContain('10 min')
  })

  it('BarChart handles all-zero values', () => {
    const w = mount(BarChart, {
      props: { values: [0, 0, 0], labels: ['a', 'b', 'c'], label: 'Zero' },
    })
    const bars = w.findAll('.bars__bar')
    expect(bars).toHaveLength(3)
    bars.forEach((b) => expect(b.attributes('style')).toContain('height: 0%'))
  })

  it('HourHeatmap renders 7×24 cells at level 0 for zeros and for missing rows', () => {
    const w = mount(HourHeatmap, { props: { data: [] } })
    const cells = w.findAll('tbody td.heat__cell')
    expect(cells).toHaveLength(168)
    // a real table: every column has a (possibly visually hidden) header, no role=grid
    expect(w.findAll('thead th')).toHaveLength(24)
    expect(w.findAll('thead th').every((th) => th.text().length > 0)).toBe(true)
    expect(w.find('[role=grid]').exists()).toBe(false)
    expect(cells.every((c) => c.classes().includes('lvl-0'))).toBe(true)
  })

  it('HourHeatmap scales levels to the max', () => {
    const data = Array.from({ length: 7 }, (_, d) =>
      Array.from({ length: 24 }, (_, h) => (d === 0 && h === 0 ? 100 : 0)),
    )
    const w = mount(HourHeatmap, { props: { data } })
    expect(w.findAll('td.lvl-4')).toHaveLength(1)
  })

  it('CalendarHeatmap renders a full year with no days', () => {
    const w = mount(CalendarHeatmap, { props: { year: 2025, days: [], maxMinutes: 0 } })
    expect(w.findAll('[role=listitem]')).toHaveLength(365)
    expect(w.findAll('.lvl-1, .lvl-2, .lvl-3, .lvl-4')).toHaveLength(0)
    expect(w.text()).toContain('Jan')
    expect(w.text()).toContain('Dec')
  })

  it('CalendarHeatmap puts Mon/Wed/Fri/Sun labels on rows 1/3/5/7', () => {
    const w = mount(CalendarHeatmap, { props: { year: 2025, days: [], maxMinutes: 0 } })
    const labels = w.findAll('[data-testid=cal-days] [data-row]')
    expect(labels).toHaveLength(7)
    expect(labels.map((l) => l.text())).toEqual(['Mon', '', 'Wed', '', 'Fri', '', 'Sun'])
    // first grid item is the month-row spacer, so no label relies on grid-row-start
    expect(w.find('[data-testid=cal-days] > :first-child').classes()).toContain('cal__spacer')
  })

  it('RadialClock draws 24 bars for zero data', () => {
    const w = mount(RadialClock, { props: { values: Array(24).fill(0) } })
    expect(w.findAll('line')).toHaveLength(24)
    expect(w.html()).not.toContain('NaN')
  })

  it('BarList and MatchDial cope with zero', () => {
    const list = mount(BarList, {
      props: { items: [{ key: 'x', label: 'x', value: 0, display: '0' }] },
    })
    expect(list.find('.barlist__fill').attributes('style')).toContain('width: 2%')
    const dial = mount(MatchDial, { props: { value: 0 } })
    expect(dial.attributes('aria-valuenow')).toBe('0')
  })
})
