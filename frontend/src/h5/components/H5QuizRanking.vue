<script setup lang="ts">
import { computed } from 'vue'
import type { QuizRankingData } from '../../api/client'
import UiIcon from '../../components/ui/UiIcon.vue'
import H5Loading from './H5Loading.vue'
import { formatDuration } from '../format'

const props = withDefaults(
  defineProps<{
    ranking: QuizRankingData | null
    loading?: boolean
    error?: string
    limit?: number
  }>(),
  { loading: false, error: '', limit: 0 },
)

const emit = defineEmits<{ (e: 'refresh'): void }>()

const displayedItems = computed(() => {
  const items = props.ranking?.items || []
  return props.limit > 0 ? items.slice(0, props.limit) : items
})

const showMyRankLine = computed(() => {
  const me = props.ranking?.me
  return !!me && me.rank > displayedItems.value.length
})

function rankClass(rank: number): string {
  if (rank === 1) return 'is-gold'
  if (rank === 2) return 'is-silver'
  if (rank === 3) return 'is-bronze'
  return ''
}
</script>

<template>
  <div class="h5-rank-card">
    <div v-if="loading" class="h5-rank-loading"><H5Loading :rows="2" /></div>
    <div v-else-if="error" class="h5-form-error">
      <UiIcon name="alert" :size="15" />
      <span>{{ error }}</span>
      <button type="button" class="h5-rank-retry" @click="emit('refresh')">重试</button>
    </div>
    <template v-else-if="ranking">
      <div v-if="displayedItems.length" class="h5-rank-list">
        <div
          v-for="item in displayedItems"
          :key="item.rank"
          class="h5-rank-row"
          :class="{ 'is-me': item.is_me }"
        >
          <span class="h5-rank-no" :class="rankClass(item.rank)">{{ item.rank }}</span>
          <span class="h5-rank-user">
            <strong>
              {{ item.display_name }}
              <em v-if="item.is_me" class="h5-rank-me-tag">我</em>
            </strong>
            <small>
              正确 {{ item.correct_count }}/{{ item.total_count }} 题
              <template v-if="item.duration_seconds"> · 用时 {{ formatDuration(item.duration_seconds) }}</template>
            </small>
          </span>
          <strong class="h5-rank-score">{{ item.score }} 分</strong>
        </div>
      </div>
      <p v-else class="h5-rank-empty">
        <UiIcon name="award" :size="18" />
        暂无排名，完成答题后即可上榜
      </p>
      <p v-if="showMyRankLine" class="h5-rank-me-line">
        我的排名：第 {{ ranking.me?.rank }} 名 · {{ ranking.me?.score }} 分
      </p>
      <p class="h5-rank-tip">按最佳成绩排序，同分时用时更短者优先 · 共 {{ ranking.total_participants }} 人参与</p>
    </template>
  </div>
</template>

<style scoped>
.h5-rank-card {
  padding: 12px;
  border: 1px solid var(--h5-line);
  border-radius: 16px;
  background: #fff;
  box-shadow: var(--h5-shadow);
}
.h5-rank-loading { padding: 4px 2px; }
.h5-rank-list { display: grid; gap: 8px; }
.h5-rank-row {
  display: grid;
  grid-template-columns: 28px minmax(0, 1fr) auto;
  align-items: center;
  gap: 10px;
  padding: 9px 10px;
  border: 1px solid var(--h5-line);
  border-radius: 12px;
  background: var(--h5-surface-2, #f7f9fc);
}
.h5-rank-row.is-me {
  border-color: #a9c7fb;
  background: var(--h5-primary-soft);
}
.h5-rank-no {
  width: 26px;
  height: 26px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  background: #eef2f8;
  color: var(--h5-ink-2);
  font-size: 12px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}
.h5-rank-no.is-gold { background: #fff1c9; color: #b45309; }
.h5-rank-no.is-silver { background: #eef2f6; color: #475569; }
.h5-rank-no.is-bronze { background: #fbe8db; color: #9a4a1c; }
.h5-rank-user { display: grid; gap: 2px; min-width: 0; }
.h5-rank-user strong {
  display: flex;
  align-items: center;
  gap: 5px;
  color: var(--h5-ink);
  font-size: 13px;
  font-weight: 650;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.h5-rank-user small {
  color: var(--h5-ink-3);
  font-size: 11.5px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.h5-rank-me-tag {
  flex: none;
  padding: 1px 5px;
  border-radius: 999px;
  background: var(--h5-primary);
  color: #fff;
  font-size: 10px;
  font-style: normal;
  font-weight: 600;
}
.h5-rank-score {
  color: var(--h5-primary);
  font-size: 14px;
  font-weight: 700;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}
.h5-rank-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  margin: 0;
  padding: 16px 8px;
  color: var(--h5-ink-3);
  font-size: 12.5px;
  text-align: center;
}
.h5-rank-me-line {
  margin: 10px 0 0;
  padding: 8px 10px;
  border-radius: 10px;
  background: var(--h5-primary-soft);
  color: var(--h5-primary);
  font-size: 12px;
  font-weight: 600;
}
.h5-rank-tip {
  margin: 10px 0 0;
  color: var(--h5-ink-3);
  font-size: 11px;
  line-height: 1.5;
  text-align: center;
}
.h5-rank-retry {
  flex: none;
  padding: 2px 8px;
  border: 1px solid #fecaca;
  border-radius: 999px;
  background: #fff;
  color: #b91c1c;
  font-family: inherit;
  font-size: 11px;
  cursor: pointer;
}
</style>
