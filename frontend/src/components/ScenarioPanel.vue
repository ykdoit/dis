<script setup lang="ts">
import { computed, ref } from 'vue'
import type { Scenario } from '../api/client'

const props = defineProps<{ scenarios: Scenario[]; selectedId: number | null }>()
const emit = defineEmits<{ (e: 'select', id: number): void; (e: 'refresh'): void }>()

const keyword = ref('')

const filtered = computed(() => {
  const k = keyword.value.trim().toLowerCase()
  if (!k) return props.scenarios
  return props.scenarios.filter(
    (s) => s.name.toLowerCase().includes(k) || s.disaster_type.toLowerCase().includes(k),
  )
})

const typeLabel = (t: string) =>
  ({ earthquake: '地震', flood: '洪涝', typhoon: '台风', landslide: '滑坡泥石流', fire: '森林火灾', drought: '干旱' })
    [t] ?? t
</script>

<template>
  <aside class="panel">
    <div class="panel__head">
      <div class="panel__heading">
        <span class="section-title">情景库</span>
        <span class="panel__count mono">{{ filtered.length }}/{{ scenarios.length }}</span>
      </div>
      <button class="btn btn--ghost panel__refresh" title="刷新" @click="emit('refresh')">↻</button>
    </div>

    <div class="panel__search">
      <span class="panel__search-icon" aria-hidden="true">⌕</span>
      <input v-model="keyword" class="input" type="search" placeholder="搜索情景名称或灾种…" />
    </div>

    <ul class="panel__list">
      <li v-if="!filtered.length" class="panel__empty">暂无情景，先在后端创建一个</li>
      <li v-for="item in filtered" :key="item.id">
        <button
          class="item"
          :class="{ 'item--active': item.id === selectedId }"
          @click="emit('select', item.id)"
        >
          <span class="item__name">{{ item.name }}</span>
          <span class="item__sub">
            <span class="item__type">{{ typeLabel(item.disaster_type) }}</span>
            <span class="item__status">{{ item.status === 'draft' ? '草稿' : item.status }}</span>
          </span>
        </button>
      </li>
    </ul>
  </aside>
</template>

<style scoped>
.panel {
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: var(--grad-panel), var(--c-panel);
  border: 1px solid var(--c-border);
  border-radius: var(--radius-lg);
  overflow: hidden;
  box-shadow: var(--shadow-1);
}

.panel__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: var(--space-3) var(--space-3) var(--space-3) var(--space-4);
  border-bottom: 1px solid var(--c-border);
}

.panel__heading {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}

.panel__count {
  padding: 1px 7px;
  border-radius: 99px;
  background: rgba(148, 163, 184, 0.1);
  font-size: 10px;
  color: var(--c-text-3);
}

.panel__refresh {
  height: 26px;
  width: 26px;
  padding: 0;
  font-size: 14px;
  line-height: 1;
  border-radius: var(--radius-xs);
}

.panel__search {
  position: relative;
  padding: var(--space-3) var(--space-3) var(--space-2);
}

.panel__search-icon {
  position: absolute;
  left: 22px;
  top: 50%;
  transform: translateY(-42%);
  font-size: 14px;
  color: var(--c-text-3);
  pointer-events: none;
}

.input {
  width: 100%;
  height: 34px;
  padding: 0 var(--space-3) 0 30px;
  border: 1px solid var(--c-border);
  border-radius: var(--radius-sm);
  background: rgba(7, 12, 22, 0.55);
  color: var(--c-text);
  font-size: 12px;
  outline: none;
  transition: border-color var(--t-fast), box-shadow var(--t-fast), background var(--t-fast);
}

.input:focus {
  border-color: rgba(59, 130, 246, 0.65);
  background: rgba(7, 12, 22, 0.75);
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.12);
}

.input::placeholder {
  color: var(--c-text-3);
}

.panel__list {
  flex: 1;
  margin: 0;
  padding: var(--space-1) var(--space-2) var(--space-3);
  list-style: none;
  overflow-y: auto;
}

.panel__empty {
  padding: var(--space-5) var(--space-4);
  color: var(--c-text-3);
  font-size: 12px;
  text-align: center;
}

.panel__list li + li {
  margin-top: 2px;
}

.item {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 3px;
  width: 100%;
  padding: 10px var(--space-3);
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  background: transparent;
  text-align: left;
  transition: background var(--t-fast), border-color var(--t-fast), transform var(--t-fast);
}

.item:hover {
  background: rgba(148, 163, 184, 0.08);
}

.item--active {
  background: linear-gradient(90deg, rgba(59, 130, 246, 0.18), rgba(59, 130, 246, 0.05));
  border-color: rgba(59, 130, 246, 0.38);
}

.item--active::before {
  content: '';
  position: absolute;
  left: 0;
  top: 50%;
  transform: translateY(-50%);
  width: 3px;
  height: 18px;
  border-radius: 0 3px 3px 0;
  background: var(--c-accent);
  box-shadow: 0 0 10px rgba(34, 211, 238, 0.7);
}

.item__name {
  font-size: 13px;
  font-weight: 500;
  color: var(--c-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.item__sub {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11px;
  color: var(--c-text-3);
}

.item__type {
  color: var(--c-text-2);
}

.item__status {
  padding: 0 5px;
  border-radius: 4px;
  background: rgba(148, 163, 184, 0.1);
  font-size: 10px;
}
</style>
