<script setup lang="ts">
import { computed } from 'vue'

interface TrendPoint {
  label: string
  value: number
}

const props = withDefaults(
  defineProps<{
    points: TrendPoint[]
    color?: 'primary' | 'green' | 'orange' | 'violet'
    height?: number
    unit?: string
  }>(),
  { color: 'primary', height: 176, unit: '' },
)

const width = 640
const pad = { top: 16, right: 14, bottom: 26, left: 42 }
const gradientId = `trend-${Math.random().toString(36).slice(2, 9)}`

const tone = computed(() => {
  const map = {
    primary: { line: '#3b82f6', fill: 'rgba(59, 130, 246, 0.22)', dot: '#2563eb' },
    green: { line: '#10b981', fill: 'rgba(16, 185, 129, 0.2)', dot: '#059669' },
    orange: { line: '#f59e0b', fill: 'rgba(245, 158, 11, 0.2)', dot: '#d97706' },
    violet: { line: '#8b5cf6', fill: 'rgba(139, 92, 246, 0.2)', dot: '#7c3aed' },
  }
  return map[props.color]
})

const maxValue = computed(() => {
  const raw = Math.max(1, ...props.points.map((p) => Number(p.value) || 0))
  const magnitude = 10 ** Math.max(0, Math.floor(Math.log10(raw)))
  const step = magnitude / 2
  return Math.max(4, Math.ceil(raw / step) * step)
})

const innerWidth = width - pad.left - pad.right
const innerHeight = computed(() => props.height - pad.top - pad.bottom)

const coords = computed(() => {
  const list = props.points.length ? props.points : [{ label: '', value: 0 }]
  const step = list.length > 1 ? innerWidth / (list.length - 1) : 0
  return list.map((point, index) => ({
    x: pad.left + step * index,
    y: pad.top + innerHeight.value * (1 - (Number(point.value) || 0) / maxValue.value),
    ...point,
  }))
})

const linePath = computed(() =>
  coords.value.map((p, index) => `${index === 0 ? 'M' : 'L'}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' '),
)

const areaPath = computed(() => {
  if (!coords.value.length) return ''
  const baseline = pad.top + innerHeight.value
  const first = coords.value[0]
  const last = coords.value[coords.value.length - 1]
  return `${linePath.value} L${last.x.toFixed(1)},${baseline} L${first.x.toFixed(1)},${baseline} Z`
})

const yTicks = computed(() => {
  const ticks = 4
  return Array.from({ length: ticks + 1 }, (_, index) => {
    const value = Math.round((maxValue.value / ticks) * index)
    return {
      value,
      y: pad.top + innerHeight.value * (1 - index / ticks),
    }
  })
})

const xTicks = computed(() => {
  const length = coords.value.length
  if (!length) return []
  const maxLabels = 7
  const step = Math.max(1, Math.ceil(length / maxLabels))
  return coords.value.filter((_, index) => index % step === 0 || index === length - 1)
})

const hasData = computed(() => props.points.some((p) => Number(p.value) > 0))
</script>

<template>
  <div class="trend-chart">
    <svg :viewBox="`0 0 ${width} ${height}`" role="img" aria-label="趋势图">
      <defs>
        <linearGradient :id="gradientId" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" :stop-color="tone.line" stop-opacity="0.45" />
          <stop offset="100%" :stop-color="tone.line" stop-opacity="0.02" />
        </linearGradient>
      </defs>
      <g class="trend-grid">
        <template v-for="tick in yTicks" :key="tick.value">
          <line :x1="pad.left" :x2="width - pad.right" :y1="tick.y" :y2="tick.y" />
          <text :x="pad.left - 8" :y="tick.y + 4" text-anchor="end">{{ tick.value }}</text>
        </template>
      </g>
      <path v-if="hasData" :d="areaPath" :fill="`url(#${gradientId})`" />
      <path v-if="hasData" :d="linePath" fill="none" :stroke="tone.line" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round" />
      <g v-if="hasData">
        <template v-for="(point, index) in coords" :key="`${point.label}-${index}`">
          <circle
            v-if="index === coords.length - 1 || Number(point.value) > 0"
            :cx="point.x"
            :cy="point.y"
            :r="index === coords.length - 1 ? 4 : 2.6"
            :fill="index === coords.length - 1 ? tone.dot : '#fff'"
            :stroke="tone.line"
            stroke-width="2"
          >
            <title>{{ point.label }}：{{ point.value }}{{ unit }}</title>
          </circle>
        </template>
      </g>
      <text v-else class="trend-empty" :x="width / 2" :y="pad.top + innerHeight / 2" text-anchor="middle">暂无趋势数据</text>
      <g class="trend-x">
        <text
          v-for="tick in xTicks"
          :key="`${tick.label}-${tick.x}`"
          :x="tick.x"
          :y="height - 8"
          :text-anchor="tick.x < pad.left + 10 ? 'start' : tick.x > width - pad.right - 10 ? 'end' : 'middle'"
        >
          {{ tick.label }}
        </text>
      </g>
    </svg>
  </div>
</template>

<style scoped>
.trend-chart {
  width: 100%;
  min-width: 0;
}
.trend-chart svg {
  display: block;
  width: 100%;
  height: auto;
  overflow: visible;
}
.trend-grid line {
  stroke: var(--c-border);
  stroke-width: 1;
  stroke-dasharray: 3 5;
}
.trend-grid text,
.trend-x text {
  fill: var(--c-text-3);
  font-size: 10.5px;
  font-variant-numeric: tabular-nums;
}
.trend-empty {
  fill: var(--c-text-3);
  font-size: 12.5px;
}
</style>
