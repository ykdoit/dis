<script setup lang="ts">
import { computed } from 'vue'
import type { Scenario, Snapshot } from '../api/client'

const props = defineProps<{ scenario: Scenario | null; snapshot: Snapshot | null }>()

const radiusKm = computed(() => Number(props.snapshot?.indicators?.['影响半径_km'] ?? 0))

/** 影响范围圈的像素直径：按半径线性放大并设上限，避免溢出画布 */
const ringSize = computed(() => Math.min(460, Math.max(80, 80 + radiusKm.value * 6)))

const centerText = computed(() => {
  const c = (props.scenario?.meta as { center?: number[] } | undefined)?.center
  if (!Array.isArray(c) || c.length < 2) return '—'
  return `${Number(c[0]).toFixed(3)}, ${Number(c[1]).toFixed(3)}`
})
</script>

<template>
  <div class="map">
    <div class="map__grid" />
    <div class="map__watermark">离线底图占位（接入瓦片后替换）</div>

    <div class="map__hud map__hud--tl">
      <div class="hud__row">
        <span class="hud__label">情景</span>
        <span class="hud__value">{{ scenario?.name ?? '未选择' }}</span>
      </div>
      <div class="hud__row">
        <span class="hud__label">中心</span>
        <span class="hud__value mono">{{ centerText }}</span>
      </div>
      <div class="hud__row">
        <span class="hud__label">时间</span>
        <span class="hud__value mono">{{ snapshot?.sim_time ?? '—' }}</span>
      </div>
    </div>

    <div class="map__stage">
      <div
        v-if="snapshot"
        class="ring"
        :style="{ width: ringSize + 'px', height: ringSize + 'px' }"
      />
      <div v-if="snapshot" class="epicenter" />
      <div v-if="!snapshot" class="map__hint">
        {{ scenario ? '点击「开始推演」生成影响范围' : '从左侧情景库选择一个情景' }}
      </div>
    </div>

    <div class="map__legend">
      <span class="legend__item"><i class="legend__dot legend__dot--center" />震中</span>
      <span class="legend__item"><i class="legend__dot legend__dot--ring" />影响范围</span>
      <span class="legend__item legend__item--muted">半径 {{ radiusKm.toFixed(1) }} km</span>
    </div>
  </div>
</template>

<style scoped>
.map {
  position: relative;
  height: 100%;
  overflow: hidden;
  background:
    radial-gradient(circle at 50% 46%, rgba(34, 211, 238, 0.09) 0%, transparent 42%),
    radial-gradient(circle at 50% 46%, #13223d 0%, #0b1528 58%, #080f1c 100%);
}

.map::after {
  content: '';
  position: absolute;
  inset: 0;
  pointer-events: none;
  background: radial-gradient(circle at 50% 50%, transparent 55%, rgba(4, 8, 15, 0.55) 100%);
}

.map__grid {
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(to right, rgba(148, 163, 184, 0.065) 1px, transparent 1px),
    linear-gradient(to bottom, rgba(148, 163, 184, 0.065) 1px, transparent 1px),
    linear-gradient(to right, rgba(148, 163, 184, 0.1) 1px, transparent 1px),
    linear-gradient(to bottom, rgba(148, 163, 184, 0.1) 1px, transparent 1px);
  background-size: 24px 24px, 24px 24px, 120px 120px, 120px 120px;
  mask-image: radial-gradient(circle at 50% 50%, #000 35%, transparent 95%);
}

.map__watermark {
  position: absolute;
  right: var(--space-4);
  bottom: var(--space-4);
  font-size: 11px;
  color: var(--c-text-3);
  opacity: 0.65;
  letter-spacing: 0.02em;
  z-index: 1;
}

.map__hud {
  z-index: 2;
  position: absolute;
  padding: var(--space-3) var(--space-4);
  border: 1px solid rgba(148, 163, 184, 0.2);
  border-radius: var(--radius-lg);
  background: rgba(12, 20, 34, 0.72);
  backdrop-filter: blur(14px);
  box-shadow: var(--shadow-2);
}

.map__hud--tl {
  top: var(--space-4);
  left: var(--space-4);
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 216px;
}

.hud__row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--space-4);
  font-size: 12px;
}

.hud__label {
  color: var(--c-text-3);
  font-size: 11px;
  letter-spacing: 0.04em;
}

.hud__value {
  color: var(--c-text);
  max-width: 168px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.map__stage {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  pointer-events: none;
  z-index: 1;
}

.ring {
  position: relative;
  border-radius: 50%;
  border: 1px solid rgba(34, 211, 238, 0.55);
  background: radial-gradient(circle, rgba(34, 211, 238, 0.16) 0%, rgba(59, 130, 246, 0.08) 45%, transparent 72%);
  box-shadow:
    0 0 48px rgba(34, 211, 238, 0.14) inset,
    0 0 60px rgba(34, 211, 238, 0.12);
  transition: width var(--t-base), height var(--t-base);
}

.ring::before {
  content: '';
  position: absolute;
  inset: 14%;
  border: 1px dashed rgba(34, 211, 238, 0.32);
  border-radius: 50%;
  animation: breathe 3.2s ease-in-out infinite;
}

.epicenter {
  position: absolute;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: var(--c-danger);
  box-shadow: 0 0 0 4px rgba(248, 113, 113, 0.22), 0 0 20px rgba(248, 113, 113, 0.7);
}

.map__hint {
  padding: var(--space-2) var(--space-4);
  border-radius: 99px;
  background: rgba(12, 20, 34, 0.78);
  border: 1px solid var(--c-border-strong);
  color: var(--c-text-2);
  font-size: 12px;
  backdrop-filter: blur(10px);
}

.map__legend {
  z-index: 2;
  position: absolute;
  left: var(--space-4);
  bottom: var(--space-4);
  display: flex;
  align-items: center;
  gap: var(--space-4);
  padding: 7px var(--space-3);
  border: 1px solid rgba(148, 163, 184, 0.2);
  border-radius: var(--radius);
  background: rgba(12, 20, 34, 0.78);
  backdrop-filter: blur(14px);
  font-size: 11px;
  color: var(--c-text-2);
}

.legend__item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.legend__item--muted {
  color: var(--c-text-3);
}

.legend__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.legend__dot--center {
  background: var(--c-danger);
  box-shadow: 0 0 8px rgba(248, 113, 113, 0.7);
}

.legend__dot--ring {
  background: transparent;
  border: 1px solid var(--c-accent);
}

@keyframes breathe {
  0%,
  100% {
    opacity: 0.45;
    transform: scale(0.98);
  }
  50% {
    opacity: 0.9;
    transform: scale(1.02);
  }
}
</style>
