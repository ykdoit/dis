<script setup lang="ts">
import { computed } from 'vue'
import type { Scenario, SimRun, Snapshot } from '../api/client'

const props = defineProps<{
  scenario: Scenario | null
  run: SimRun | null
  snapshot: Snapshot | null
}>()

const indicators = computed(() => {
  const src = props.snapshot?.indicators ?? {}
  return Object.entries(src).map(([label, value]) => ({
    label,
    value: typeof value === 'number' ? value.toLocaleString('zh-CN') : String(value),
  }))
})

const statusText = computed(() => {
  const s = props.run?.status
  if (!s) return '尚未推演'
  return (
    { pending: '排队中', running: '推演中', success: '推演完成', failed: '推演失败', cancelled: '已取消' }[s] ?? s
  )
})

const statusTone = computed(() => {
  const s = props.run?.status
  if (s === 'success') return 'ok'
  if (s === 'failed') return 'danger'
  if (s === 'running' || s === 'pending') return 'accent'
  return 'muted'
})
</script>

<template>
  <aside class="detail">
    <section class="detail__block">
      <div class="section-title">推演状态</div>
      <div class="status">
        <span class="status__dot" :class="`status__dot--${statusTone}`" />
        <span class="status__text">{{ statusText }}</span>
        <span v-if="run" class="status__percent mono">{{ run.progress }}%</span>
      </div>
      <div v-if="run" class="bar">
        <div class="bar__fill" :class="{ 'bar__fill--danger': run.status === 'failed' }" :style="{ width: run.progress + '%' }" />
      </div>
      <p v-if="run?.stage" class="status__stage">{{ run.stage }}</p>
      <p v-if="run?.error" class="status__error">{{ run.error }}</p>
    </section>

    <section class="detail__block">
      <div class="section-title">当前时刻指标</div>
      <p v-if="!indicators.length" class="empty">推演完成后在此查看每一步的统计结果</p>
      <ul v-else class="kpis">
        <li v-for="item in indicators" :key="item.label" class="kpi">
          <span class="kpi__label">{{ item.label }}</span>
          <span class="kpi__value mono">{{ item.value }}</span>
        </li>
      </ul>
    </section>

    <section class="detail__block">
      <div class="section-title">模型信息</div>
      <ul class="meta">
        <li><span>模型</span><b>{{ run?.model_code ?? scenario?.model_code ?? '—' }}</b></li>
        <li><span>版本</span><b class="mono">{{ run?.model_version ?? '—' }}</b></li>
        <li><span>配置版本</span><b class="mono">{{ run?.config_version ?? '—' }}</b></li>
        <li><span>推演时刻</span><b class="mono">{{ snapshot?.sim_time ?? '—' }}</b></li>
      </ul>
    </section>
  </aside>
</template>

<style scoped>
.detail {
  display: flex;
  flex-direction: column;
  min-height: 0;
  padding: var(--space-3);
  gap: var(--space-3);
  background: var(--grad-panel), var(--c-panel);
  border: 1px solid var(--c-border);
  border-radius: var(--radius-lg);
  overflow-y: auto;
  box-shadow: var(--shadow-1);
}

.detail__block {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding: var(--space-3);
  border: 1px solid var(--c-border);
  border-radius: var(--radius);
  background: rgba(7, 12, 22, 0.35);
}

.detail__block:last-child {
  border-bottom: 1px solid var(--c-border);
}

.status {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  font-size: 13px;
}

.status__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--c-text-3);
}

.status__dot--ok {
  background: var(--c-ok);
}

.status__dot--danger {
  background: var(--c-danger);
}

.status__dot--accent {
  background: var(--c-primary);
  box-shadow: 0 0 0 4px var(--c-primary-weak);
  animation: pulse 1.6s ease-in-out infinite;
}

.status__text {
  flex: 1;
}

.status__percent {
  font-size: 12px;
  color: var(--c-text-2);
}

.bar {
  height: 4px;
  border-radius: 99px;
  background: var(--c-panel-2);
  overflow: hidden;
}

.bar__fill {
  height: 100%;
  border-radius: 99px;
  background: linear-gradient(90deg, var(--c-primary), var(--c-accent));
  transition: width 300ms ease-out;
}

.bar__fill--danger {
  background: var(--c-danger);
}

.status__stage {
  margin: 0;
  font-size: 12px;
  color: var(--c-text-2);
}

.status__error {
  margin: 0;
  font-size: 12px;
  color: var(--c-danger);
  word-break: break-word;
}

.empty {
  margin: 0;
  font-size: 12px;
  color: var(--c-text-3);
  line-height: 1.6;
}

.kpis {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}

.kpi {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
  padding: var(--space-2) 10px;
  border: 1px solid var(--c-border);
  border-radius: var(--radius-sm);
  background: var(--c-panel-2);
}

.kpi__label {
  font-size: 11px;
  color: var(--c-text-3);
}

.kpi__value {
  font-size: 15px;
  font-weight: 600;
  color: var(--c-text);
  line-height: 1.35;
}

.meta {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.meta li {
  display: flex;
  justify-content: space-between;
  gap: var(--space-2);
  padding: 3px 0;
  font-size: 12px;
  color: var(--c-text-2);
}

.meta b {
  font-weight: 500;
  color: var(--c-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 170px;
}

@keyframes pulse {
  0%, 100% {
    opacity: 1;
  }
  50% {
    opacity: 0.45;
  }
}
</style>
