import { beforeEach, describe, expect, it } from 'vitest'
import { nextTick } from 'vue'
import { usePeriodStore } from '@/stores/period'
import PeriodSwitcher from '../stats/PeriodSwitcher.vue'
import { mountWithApp } from './helpers'

describe('PeriodSwitcher', () => {
  beforeEach(() => localStorage.clear())

  it('shows all five periods with 4 weeks selected by default', () => {
    const { wrapper } = mountWithApp(PeriodSwitcher)
    const labels = wrapper.findAll('[role=radio]').map((b) => b.text())
    expect(labels).toEqual(['4 weeks', '6 months', 'Year', 'All time', 'Custom'])
    expect(wrapper.find('[aria-checked=true]').text()).toBe('4 weeks')
    expect(wrapper.find('input[type=date]').exists()).toBe(false)
  })

  it('updates the store, persists, and reveals date inputs for custom', async () => {
    const { wrapper } = mountWithApp(PeriodSwitcher)
    const store = usePeriodStore()
    await wrapper.findAll('[role=radio]')[4]!.trigger('click')
    expect(store.key).toBe('custom')
    await nextTick()
    expect(wrapper.findAll('input[type=date]')).toHaveLength(2)
    expect(JSON.parse(localStorage.getItem('rewind.period')!).key).toBe('custom')
    await wrapper.findAll('[role=radio]')[1]!.trigger('click')
    expect(store.key).toBe('6m')
    expect(wrapper.find('.period__desc').text()).toMatch(/–/)
  })
})
