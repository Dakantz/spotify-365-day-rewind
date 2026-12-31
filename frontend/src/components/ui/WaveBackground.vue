<script setup lang="ts">
/**
 * Layered, slowly drifting SVG wave bands. Far layers come first in `palette` and should
 * be the palest. Each band is periodic over one viewBox width and drawn twice as wide, so
 * a translateX(-50%) loop is seamless. Only `transform` is animated; motion stops under
 * prefers-reduced-motion.
 */
import { computed } from 'vue'
import { createRng } from '@/utils/random'

const props = withDefaults(
  defineProps<{
    /** colours from far (top/pale) to near (bottom/strong); 3–5 entries */
    palette?: readonly string[]
    seed?: number
    /** fraction of the height covered by the waves, measured from the bottom */
    coverage?: number
    /** amplitude multiplier */
    amplitude?: number
    animated?: boolean
  }>(),
  {
    palette: () => ['var(--wave-1)', 'var(--wave-2)', 'var(--wave-3)', 'var(--wave-4)'],
    seed: 1,
    coverage: 0.7,
    amplitude: 1,
    animated: true,
  },
)

const W = 1440
const H = 400

function wavePath(rng: () => number, base: number, amp: number): string {
  const k1 = 1 + Math.floor(rng() * 2)
  const k2 = 2 + Math.floor(rng() * 3)
  const p1 = rng() * Math.PI * 2
  const p2 = rng() * Math.PI * 2
  const a1 = amp * (0.6 + rng() * 0.4)
  const a2 = amp * 0.35 * rng()
  const pts: string[] = []
  for (let x = 0; x <= W * 2; x += 24) {
    const t = (x / W) * Math.PI * 2
    const y = base + a1 * Math.sin(k1 * t + p1) + a2 * Math.sin(k2 * t + p2)
    pts.push(`${x} ${y.toFixed(1)}`)
  }
  return `M${pts.join(' L')} L${W * 2} ${H} L0 ${H} Z`
}

const layers = computed(() => {
  const rng = createRng(props.seed * 7919 + 17)
  const n = props.palette.length
  const top = H * (1 - props.coverage)
  return props.palette.map((color, i) => {
    const base = top + ((H - top) * i) / n + 24
    return {
      color,
      d: wavePath(rng, base, (22 + i * 4) * props.amplitude),
      duration: `${70 - i * 9 + Math.floor(rng() * 8)}s`,
      delay: `${-Math.floor(rng() * 40)}s`,
      reverse: i % 2 === 1,
    }
  })
})
</script>

<template>
  <div class="waves" :class="{ 'waves--static': !animated }" aria-hidden="true">
    <svg
      v-for="(layer, i) in layers"
      :key="i"
      class="waves__layer"
      :class="{ 'waves__layer--rev': layer.reverse }"
      :style="{ animationDuration: layer.duration, animationDelay: layer.delay }"
      :viewBox="`0 0 ${W * 2} ${H}`"
      preserveAspectRatio="none"
      focusable="false"
    >
      <path :d="layer.d" :style="{ fill: layer.color }" />
    </svg>
  </div>
</template>

<style scoped>
.waves {
  position: absolute;
  inset: 0;
  overflow: hidden;
  pointer-events: none;
  z-index: 0;
}
.waves__layer {
  position: absolute;
  left: 0;
  top: 0;
  width: 200%;
  max-width: none;
  height: 100%;
  animation: wave-drift 60s linear infinite;
  will-change: transform;
}
.waves__layer--rev {
  animation-direction: reverse;
}
.waves--static .waves__layer {
  animation: none;
}
@keyframes wave-drift {
  from {
    transform: translate3d(0, 0, 0);
  }
  to {
    transform: translate3d(-50%, 0, 0);
  }
}
@media (prefers-reduced-motion: reduce) {
  .waves__layer {
    animation: none;
  }
}
</style>
