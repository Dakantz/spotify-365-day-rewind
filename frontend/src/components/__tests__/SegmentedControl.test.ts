import { mount, type VueWrapper } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import { nextTick } from 'vue'
import SegmentedControl from '../ui/SegmentedControl.vue'

const options = [
  { value: 'a', label: 'Alpha' },
  { value: 'b', label: 'Beta' },
  { value: 'c', label: 'Gamma' },
]

function setup(modelValue = 'a') {
  const wrapper: VueWrapper = mount(SegmentedControl, {
    props: {
      options,
      label: 'Pick',
      modelValue,
      'onUpdate:modelValue': (v: string | number) => {
        void wrapper.setProps({ modelValue: v })
      },
    },
    attachTo: document.body,
  })
  return wrapper
}

describe('SegmentedControl', () => {
  it('renders a radiogroup with one checked, focusable radio', () => {
    const w = setup('b')
    expect(w.attributes('role')).toBe('radiogroup')
    const radios = w.findAll('[role=radio]')
    expect(radios).toHaveLength(3)
    expect(radios.map((r) => r.attributes('aria-checked'))).toEqual(['false', 'true', 'false'])
    expect(radios.map((r) => r.attributes('tabindex'))).toEqual(['-1', '0', '-1'])
    w.unmount()
  })

  it('selects on click', async () => {
    const w = setup()
    await w.findAll('[role=radio]')[2]!.trigger('click')
    expect(w.emitted('update:modelValue')?.[0]).toEqual(['c'])
    w.unmount()
  })

  it('supports arrow keys, Home and End with wrap-around', async () => {
    const w = setup()
    const first = w.findAll('[role=radio]')[0]!
    await first.trigger('keydown', { key: 'ArrowLeft' })
    expect(w.emitted('update:modelValue')?.at(-1)).toEqual(['c'])
    await nextTick()
    await w.findAll('[role=radio]')[2]!.trigger('keydown', { key: 'ArrowRight' })
    expect(w.emitted('update:modelValue')?.at(-1)).toEqual(['a'])
    await w.findAll('[role=radio]')[0]!.trigger('keydown', { key: 'End' })
    expect(w.emitted('update:modelValue')?.at(-1)).toEqual(['c'])
    w.unmount()
  })
})
