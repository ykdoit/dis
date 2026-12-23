<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import type { Snapshot } from '../api/client'

const props = defineProps<{ snapshots: Snapshot[]; modelValue: number }>()
const emit = defineEmits<{ (e: 'update:modelValue', v: number): void }>()

const playing = ref(false)
let timer: number | undefined

const max = computed(() => Math.max(props.snapshots.length - 1, 0))
const current = computed<Snapshot | null>(() => props.snapshots[props.modelValue] ?? null)
const disabled = computed(() => props.snapshots.length === 0)

function setIndex(i: number) {
  emit('update:modelValue', Math.min(Math.max(i, 0), max.value))
}

function stop() {
  playing.value = false
  if (timer !== undefined) {
    window.clearInterval(timer)
    timer = undefined
  }
}

function togglePlay() {
  if (playing.value) {
    stop()
    return
  }
  if (disabled.value) return
  playing.value = true
  if (props.modelValue >= max.value) setIndex(0)
  timer = window.setInterval(() => {
    if (props.modelValue >= max.value) {
      stop()
      return
    }
    setIndex(props.modelValue + 1)
  }, 500)
}

watch(
  () => props.snapshots,
  () => {
    stop()
    setIndex(0)
  },
)

onUnmounted(stop)
</script>

<template>
  <footer class="timeline">
    <div class="timeline__controls">
      <button class="btn btn--ghost" :disabled="disabled" title="上一步" @click="setIndex(modelValue - 1)">‹</button>
      <button class="btn btn--primary timeline__play" :disabled="disabled" @click="togglePlay">
        {{ playing ? '暂停' : '播放' }}
      </button>
      <button class="btn btn--ghost" :disabled="disabled" title="下一步" @click="setIndex(modelValue + 1)">›</button>
    </div>

    <div class="timeline__track">
      <input
        class="timeline__slider"
        type="range"
        min="0"
        :max="max"
        :value="modelValue"
        :disabled="disabled"
        @input="setIndex(Number(($event.target as HTMLInputElement).value))"
      />
      <div class="timeline__labels">
        <span class="mono">{{ snapshots[0]?.sim_time ?? '—' }}</span>
        <span class="timeline__current mono">
          {{ current ? `${modelValue + 1} / ${snapshots.length}` : '无推演结果' }}
        </span>
        <span class="mono">{{ snapshots[snapshots.length - 1]?.sim_time ?? '—' }}</span>
      </div>
    </div>

    <div class="timeline__now mono">
      {{ current?.sim_time ?? 'T+0min' }}
    </div>
  </footer>
</template>

<style scoped>
.timeline {
  display: flex;
  align-items: center;
  gap: var(--space-4);
  height: 64px;
  margin: 0 var(--space-3) var(--space-3);
  padding: 0 var(--space-4);
  background: var(--grad-panel), var(--c-panel);
  border: 1px solid var(--c-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-1);
  flex-shrink: 0;
}

.timeline__controls {
  display: flex;
  align-items: center;
  gap: 6px;
}

.timeline__controls .btn {
  height: 30px;
  padding: 0 10px;
  border-radius: var(--radius-sm);
}

.timeline__play {
  min-width: 68px;
}

.timeline__track {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.timeline__slider {
  -webkit-appearance: none;
  appearance: none;
  width: 100%;
  height: 18px;
  margin: 0;
  background: transparent;
  cursor: pointer;
}

.timeline__slider::-webkit-slider-runnable-track {
  height: 4px;
  border-radius: 99px;
  background: rgba(148, 163, 184, 0.2);
}

.timeline__slider::-webkit-slider-thumb {
  -webkit-appearance: none;
  width: 14px;
  height: 14px;
  margin-top: -5px;
  border: 2px solid #fff;
  border-radius: 50%;
  background: var(--c-primary);
  box-shadow: 0 0 0 4px rgba(59, 130, 246, 0.2);
  transition: transform var(--t-fast);
}

.timeline__slider:hover::-webkit-slider-thumb {
  transform: scale(1.12);
}

.timeline__slider::-moz-range-track {
  height: 4px;
  border-radius: 99px;
  background: rgba(148, 163, 184, 0.2);
}

.timeline__slider::-moz-range-thumb {
  width: 12px;
  height: 12px;
  border: 2px solid #fff;
  border-radius: 50%;
  background: var(--c-primary);
}

.timeline__slider:disabled {
  cursor: not-allowed;
  opacity: 0.4;
}

.timeline__labels {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  color: var(--c-text-3);
}

.timeline__current {
  padding: 0 8px;
  border-radius: 99px;
  background: rgba(148, 163, 184, 0.1);
  color: var(--c-text-2);
}

.timeline__now {
  min-width: 96px;
  text-align: right;
  font-size: 12px;
  font-weight: 600;
  color: var(--c-accent);
  letter-spacing: 0.02em;
}
</style>
