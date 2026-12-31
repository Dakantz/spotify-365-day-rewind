import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import { computed, defineComponent, h, provide } from 'vue'
import { ApiError } from '@/api/client'
import CountUp from '../ui/CountUp.vue'
import ErrorState from '../ui/ErrorState.vue'
import QueryState from '../ui/QueryState.vue'
import { mountWithApp } from './helpers'

describe('QueryState empty copy', () => {
  it('says the period is empty (no onboarding line) by default', () => {
    const { wrapper } = mountWithApp(QueryState, { props: { loading: false, empty: true } })
    expect(wrapper.text()).toContain('No plays in this period')
    expect(wrapper.text()).not.toContain('first plays arrive')
  })

  it('shows onboarding and the import link for an account without plays', async () => {
    const { HAS_PLAYS_KEY } = await import('@/composables/useAppContext')
    const Parent = defineComponent({
      setup() {
        provide(
          HAS_PLAYS_KEY,
          computed(() => false),
        )
        return () => h(QueryState, { loading: false, empty: true })
      },
    })
    const { wrapper } = mountWithApp(Parent)
    expect(wrapper.text()).toContain('first plays arrive within 5 minutes')
    expect(wrapper.find('a[href="/import"]').exists()).toBe(true)
  })

  it('uses custom copy when given, even for a new account', () => {
    const { wrapper } = mountWithApp(QueryState, {
      props: { loading: false, empty: true, emptyTitle: 'No match', emptyText: 'Try another' },
    })
    expect(wrapper.text()).toContain('No match')
    expect(wrapper.text()).toContain('Try another')
  })
})

describe('ErrorState', () => {
  it('hides the retry button for 404s', () => {
    const w = mount(ErrorState, { props: { error: new ApiError(404, 'x') } })
    expect(w.find('button').exists()).toBe(false)
  })
  it('shows Spotify outage text and can drop the retry', () => {
    const err = new ApiError(503, 'Spotify could not be reached.', 'spotify_unavailable')
    const w = mount(ErrorState, { props: { error: err, retry: false } })
    expect(w.text()).toContain('Spotify could not be reached.')
    expect(w.find('button').exists()).toBe(false)
  })
})

describe('CountUp', () => {
  it('exposes the final value as text, not via a prohibited aria-label', () => {
    const w = mount(CountUp, { props: { value: 1234 } })
    expect(w.find('.visually-hidden').text()).toBe('1,234')
    expect(w.attributes('aria-label')).toBeUndefined()
    expect(w.find('[aria-hidden=true]').exists()).toBe(true)
  })
})
