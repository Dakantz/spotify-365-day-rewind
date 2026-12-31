import { storeToRefs } from 'pinia'
import { computed } from 'vue'
import { usePeriodStore } from '@/stores/period'
import {
  describeRange,
  localTimeZone,
  periodRange,
  PERIOD_OPTIONS,
  rangeToParams,
  timelineScale,
} from '@/utils/period'
import { useMe } from './useMe'

/** The globally selected period, resolved to a date range and API params. */
export function usePeriod() {
  const store = usePeriodStore()
  const { key, customFrom, customTo } = storeToRefs(store)
  const me = useMe()

  const range = computed(() =>
    periodRange(key.value, {
      firstPlay: me.data.value?.first_play ? new Date(me.data.value.first_play) : null,
      custom: key.value === 'custom' ? store.custom() : null,
    }),
  )
  const tz = localTimeZone()
  const params = computed(() => ({ ...rangeToParams(range.value), tz }))
  const scale = computed(() => timelineScale(range.value))
  const label = computed(
    () => PERIOD_OPTIONS.find((o) => o.key === key.value)?.label ?? 'Custom',
  )
  const description = computed(() => describeRange(range.value))

  return { key, customFrom, customTo, range, params, scale, label, description, tz }
}
