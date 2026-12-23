<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, type QuizActivityItem } from '../../api/client'
import UiIcon from '../../components/ui/UiIcon.vue'
import H5Empty from '../components/H5Empty.vue'
import H5Loading from '../components/H5Loading.vue'
import { navigate } from '../router'
import { formatDateTime } from '../../utils/admin'

const pageSize = 6
const loading = ref(true)
const loadingMore = ref(false)
const error = ref('')
const activities = ref<QuizActivityItem[]>([])
const total = ref(0)
const page = ref(1)

const hasMore = computed(() => activities.value.length < total.value)

async function loadActivities(reset = true) {
  if (reset) {
    page.value = 1
    loading.value = true
  } else {
    loadingMore.value = true
  }
  error.value = ''
  try {
    const res = await api.quizActivities({ page: page.value, page_size: pageSize })
    activities.value = reset ? res.items : [...activities.value, ...res.items]
    total.value = res.total
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
    loadingMore.value = false
  }
}

function loadMore() {
  if (loadingMore.value || !hasMore.value) return
  page.value += 1
  loadActivities(false)
}

onMounted(() => loadActivities(true))
</script>

<template>
  <div class="h5-page">
    <div class="h5-page-head">
      <div>
        <h1 class="h5-page-title">在线答题</h1>
        <p class="h5-page-desc">参与科普知识答题，检验防灾减灾知识掌握情况。</p>
      </div>
      <button type="button" class="h5-btn h5-btn--secondary h5-btn--sm" @click="navigate('/quiz/records')">
        <UiIcon name="list" :size="15" />答题记录
      </button>
    </div>

    <div v-if="loading" class="h5-card h5-card--pad"><H5Loading :rows="4" /></div>
    <div v-else-if="error" class="h5-card h5-card--pad">
      <div class="h5-form-error">{{ error }}</div>
      <button type="button" class="h5-btn h5-btn--secondary h5-btn--sm" style="margin-top: 12px" @click="loadActivities(true)">重新加载</button>
    </div>
    <template v-else>
      <div v-if="activities.length" class="quiz-grid">
        <button
          v-for="activity in activities"
          :key="activity.id"
          type="button"
          class="h5-quiz-card quiz-card-button"
          @click="navigate(`/quiz/${activity.id}`)"
        >
          <div class="h5-toolbar">
            <span class="h5-badge is-green">进行中</span>
            <span v-if="activity.max_attempts" class="h5-badge is-gray">最多 {{ activity.max_attempts }} 次</span>
          </div>
          <h3 class="h5-quiz-card__title">{{ activity.title }}</h3>
          <p v-if="activity.description" class="h5-quiz-card__desc">{{ activity.description }}</p>
          <div class="h5-quiz-stats">
            <span class="h5-badge is-blue">{{ activity.question_count ?? 0 }} 题</span>
            <span class="h5-badge is-gray">限时 {{ activity.duration_minutes ?? 10 }} 分钟</span>
            <span class="h5-badge is-amber">及格 {{ activity.pass_score ?? 60 }} 分</span>
            <span class="h5-badge is-gray">{{ activity.participant_count ?? 0 }} 人参与</span>
          </div>
          <div class="h5-activity-card__meta">
            <span v-if="activity.end_at"><UiIcon name="clock" :size="12" /> 截止 {{ formatDateTime(activity.end_at) }}</span>
            <span v-else><UiIcon name="clock" :size="12" /> 长期有效</span>
          </div>
        </button>
      </div>
      <div v-else class="h5-card">
        <H5Empty title="暂无答题活动" description="新的答题活动发布后将在此展示。" icon="clipboard" />
      </div>
      <div v-if="activities.length" class="h5-loadmore">
        <button v-if="hasMore" type="button" class="h5-btn h5-btn--secondary h5-btn--sm" :disabled="loadingMore" @click="loadMore">
          {{ loadingMore ? '加载中…' : `加载更多（已显示 ${activities.length} / ${total}）` }}
        </button>
        <span v-else>已显示全部 {{ total }} 个活动</span>
      </div>
    </template>
  </div>
</template>

<style scoped>
.quiz-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 14px;
}
.quiz-card-button {
  width: 100%;
  color: inherit;
  text-align: left;
  font-family: inherit;
  cursor: pointer;
  transition: border-color 0.15s, transform 0.15s, box-shadow 0.15s;
}
.quiz-card-button:hover {
  border-color: #b6c9ee;
  transform: translateY(-1px);
  box-shadow: 0 12px 30px rgba(16, 32, 64, 0.1);
}
@media (min-width: 720px) {
  .quiz-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
