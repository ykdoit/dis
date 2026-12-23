<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, type ActivityItem } from '../../api/client'
import UiIcon from '../../components/ui/UiIcon.vue'
import H5Empty from '../components/H5Empty.vue'
import H5Loading from '../components/H5Loading.vue'
import { goBack, navigate } from '../router'
import { formatDateTime } from '../../utils/admin'
import { renderRichText } from '../../utils/sanitize'

const props = defineProps<{ id: string }>()

const loading = ref(true)
const error = ref('')
const activity = ref<ActivityItem | null>(null)

const bodyHtml = computed(() => renderRichText(activity.value?.content))

async function load() {
  loading.value = true
  error.value = ''
  try {
    activity.value = await api.publicActivity(Number(props.id))
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="h5-page h5-page--narrow">
    <button type="button" class="h5-back" @click="goBack('/activities')">
      <UiIcon name="arrow-left" :size="16" />返回线下活动
    </button>

    <div v-if="loading" class="h5-card h5-card--pad"><H5Loading :rows="6" /></div>
    <div v-else-if="error" class="h5-card h5-card--pad">
      <H5Empty title="活动加载失败" :description="error" icon="alert">
        <div class="h5-toolbar" style="justify-content: center">
          <button type="button" class="h5-btn h5-btn--secondary h5-btn--sm" @click="load">重新加载</button>
          <button type="button" class="h5-btn h5-btn--ghost h5-btn--sm" @click="navigate('/activities')">返回列表</button>
        </div>
      </H5Empty>
    </div>

    <article v-else-if="activity" class="h5-article">
      <img v-if="activity.cover_url" class="h5-article__cover" :src="activity.cover_url" :alt="activity.title" />
      <div class="h5-article__body">
        <div class="h5-toolbar">
          <span class="h5-badge is-orange">线下活动</span>
        </div>
        <h1 class="h5-article__title">{{ activity.title }}</h1>
        <div class="h5-info-grid">
          <div class="h5-info-item">
            <span class="h5-info-label">活动地点</span>
            <span class="h5-info-value">{{ activity.location || '待公布' }}</span>
          </div>
          <div class="h5-info-item">
            <span class="h5-info-label">开始时间</span>
            <span class="h5-info-value">{{ formatDateTime(activity.start_at) }}</span>
          </div>
          <div class="h5-info-item">
            <span class="h5-info-label">结束时间</span>
            <span class="h5-info-value">{{ formatDateTime(activity.end_at) }}</span>
          </div>
          <div class="h5-info-item">
            <span class="h5-info-label">状态</span>
            <span class="h5-info-value">{{ activity.status === 'published' ? '进行中 / 可参与' : activity.status }}</span>
          </div>
        </div>
        <p v-if="activity.summary" class="h5-page-desc" style="font-size: 13.5px">{{ activity.summary }}</p>
        <div class="h5-rich" v-html="bodyHtml" />
      </div>
    </article>
  </div>
</template>
