<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, type ActivityItem } from '../../api/client'
import UiIcon from '../../components/ui/UiIcon.vue'
import H5Empty from '../components/H5Empty.vue'
import H5Loading from '../components/H5Loading.vue'
import { navigate } from '../router'
import { formatDateTime } from '../../utils/admin'

const pageSize = 6
const loading = ref(true)
const loadingMore = ref(false)
const error = ref('')
const activities = ref<ActivityItem[]>([])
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
    const res = await api.publicActivities({ page: page.value, page_size: pageSize })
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
        <h1 class="h5-page-title">线下活动</h1>
        <p class="h5-page-desc">参与线下防灾减灾科普活动，近距离学习应急技能。</p>
      </div>
    </div>

    <div v-if="loading" class="h5-card h5-card--pad"><H5Loading :rows="4" cover /></div>
    <div v-else-if="error" class="h5-card h5-card--pad">
      <div class="h5-form-error">{{ error }}</div>
      <button type="button" class="h5-btn h5-btn--secondary h5-btn--sm" style="margin-top: 12px" @click="loadActivities(true)">重新加载</button>
    </div>
    <template v-else>
      <div v-if="activities.length" class="activity-grid">
        <button
          v-for="activity in activities"
          :key="activity.id"
          type="button"
          class="h5-activity-card"
          @click="navigate(`/activities/${activity.id}`)"
        >
          <div class="h5-activity-card__cover">
            <img v-if="activity.cover_url" :src="activity.cover_url" :alt="activity.title" loading="lazy" />
            <UiIcon v-else name="calendar" :size="34" :stroke-width="1.4" />
          </div>
          <h3 class="h5-activity-card__title">{{ activity.title }}</h3>
          <p v-if="activity.summary" class="h5-quiz-card__desc">{{ activity.summary }}</p>
          <div class="h5-activity-card__meta">
            <span><UiIcon name="pin" :size="12" /> {{ activity.location || '地点待公布' }}</span>
            <span><UiIcon name="calendar" :size="12" /> {{ formatDateTime(activity.start_at) }}</span>
          </div>
        </button>
      </div>
      <div v-else class="h5-card">
        <H5Empty title="暂无线下活动" description="新的科普活动发布后将在此展示。" icon="calendar" />
      </div>
      <div v-if="activities.length" class="h5-loadmore">
        <button v-if="hasMore" type="button" class="h5-btn h5-btn--secondary h5-btn--sm" :disabled="loadingMore" @click="loadMore">
          {{ loadingMore ? '加载中…' : `加载更多（已显示 ${activities.length} / ${total}）` }}
        </button>
        <span v-else>已显示全部 {{ total }} 场活动</span>
      </div>
    </template>
  </div>
</template>

<style scoped>
.activity-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 14px;
}
@media (min-width: 720px) {
  .activity-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (min-width: 1024px) {
  .activity-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
</style>
