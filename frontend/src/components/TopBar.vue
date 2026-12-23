<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import type { Scenario, SimRun } from '../api/client'

const props = defineProps<{ scenario: Scenario | null; run: SimRun | null }>()

const now = ref(new Date())
let timer: number | undefined

const clock = computed(() =>
  now.value.toLocaleString('zh-CN', { hour12: false }).replace(/\//g, '-'),
)

const disasterLabel = computed(() => {
  const map: Record<string, string> = {
    earthquake: '地震',
    flood: '洪涝',
    typhoon: '台风',
    landslide: '滑坡泥石流',
    fire: '森林火灾',
    drought: '干旱',
  }
  const type = props.scenario?.disaster_type ?? ''
  return map[type] ?? (type || '未选择情景')
})

const statusLabel = computed(() => {
  const s = props.run?.status
  if (!s) return '待推演'
  return { pending: '排队中', running: '推演中', success: '已完成', failed: '失败', cancelled: '已取消' }[s] ?? s
})

const statusTone = computed(() => {
  const s = props.run?.status
  if (s === 'success') return 'ok'
  if (s === 'failed') return 'danger'
  if (s === 'running' || s === 'pending') return 'accent'
  return 'muted'
})

onMounted(() => {
  timer = window.setInterval(() => {
    now.value = new Date()
  }, 1000)
})
onUnmounted(() => {
  if (timer !== undefined) window.clearInterval(timer)
})
</script>

<template>
  <header class="topbar">
    <div class="topbar__brand">
      <span class="topbar__logo">N</span>
      <div class="topbar__title">
        <div class="topbar__heading">
          <strong>自然灾害推演模拟系统</strong>
          <span class="topbar__eyebrow">NATDIS · SIMULATION WORKBENCH</span>
        </div>
        <span v-if="scenario" class="topbar__scenario">{{ scenario.name }}</span>
      </div>
    </div>

    <div class="topbar__meta">
      <span class="tag tag--disaster">{{ disasterLabel }}</span>
      <span class="tag" :class="`tag--${statusTone}`">
        <i class="tag__dot" />
        {{ statusLabel }}
      </span>
    </div>

    <div class="topbar__right">
      <span class="topbar__clock mono">{{ clock }}</span>
      <span class="topbar__user">
        <i class="topbar__avatar">A</i>
        <span>Alpha</span>
      </span>
    </div>
  </header>
</template>

<style scoped>
.topbar {
  position: relative;
  z-index: 10;
  display: flex;
  align-items: center;
  gap: var(--space-5);
  height: 56px;
  padding: 0 var(--space-5);
  background: rgba(10, 17, 30, 0.82);
  backdrop-filter: blur(16px);
  border-bottom: 1px solid var(--c-border);
  flex-shrink: 0;
}

.topbar__brand {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  min-width: 0;
}

.topbar__logo {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 10px;
  background: var(--grad-brand);
  color: #fff;
  font-weight: 800;
  font-size: 14px;
  letter-spacing: -0.02em;
  box-shadow: 0 4px 16px rgba(59, 130, 246, 0.38);
}

.topbar__title {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}

.topbar__heading {
  display: flex;
  align-items: baseline;
  gap: var(--space-2);
  min-width: 0;
}

.topbar__heading strong {
  font-size: 15px;
  font-weight: 650;
  letter-spacing: 0.01em;
  color: var(--c-text);
  white-space: nowrap;
}

.topbar__eyebrow {
  font-size: 9px;
  font-weight: 600;
  letter-spacing: 0.14em;
  color: var(--c-text-3);
  white-space: nowrap;
}

.topbar__scenario {
  color: var(--c-text-2);
  font-size: 11px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.topbar__meta {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  flex: 1;
  min-width: 0;
}

.tag {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border-radius: 99px;
  font-size: 11px;
  font-weight: 500;
  line-height: 1.4;
  border: 1px solid transparent;
  white-space: nowrap;
}

.tag__dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
}

.tag--disaster {
  color: var(--c-accent);
  background: rgba(34, 211, 238, 0.1);
  border-color: rgba(34, 211, 238, 0.28);
}

.tag--ok {
  color: var(--c-ok);
  background: rgba(52, 211, 153, 0.1);
  border-color: rgba(52, 211, 153, 0.22);
}

.tag--danger {
  color: var(--c-danger);
  background: rgba(248, 113, 113, 0.12);
  border-color: rgba(248, 113, 113, 0.24);
}

.tag--accent {
  color: #7dd3fc;
  background: rgba(59, 130, 246, 0.14);
  border-color: rgba(59, 130, 246, 0.28);
}

.tag--accent .tag__dot {
  animation: blink 1.4s ease-in-out infinite;
}

.tag--muted {
  color: var(--c-text-2);
  background: rgba(148, 163, 184, 0.1);
  border-color: rgba(148, 163, 184, 0.16);
}

.topbar__right {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  flex-shrink: 0;
}

.topbar__clock {
  padding: 5px 10px;
  border-radius: var(--radius-sm);
  background: rgba(148, 163, 184, 0.08);
  font-size: 11px;
  color: var(--c-text-2);
}

.topbar__user {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 3px 10px 3px 4px;
  border: 1px solid var(--c-border);
  border-radius: 99px;
  font-size: 12px;
  color: var(--c-text-2);
  background: rgba(255, 255, 255, 0.025);
}

.topbar__avatar {
  display: grid;
  place-items: center;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: linear-gradient(135deg, #6366f1, #22d3ee);
  color: #fff;
  font-size: 11px;
  font-style: normal;
  font-weight: 700;
}

@keyframes blink {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.35;
  }
}

@media (max-width: 900px) {
  .topbar__eyebrow,
  .topbar__clock {
    display: none;
  }
}
</style>
