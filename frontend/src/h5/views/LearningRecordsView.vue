<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, type LearningRecordItem } from '../../api/client'
import UiIcon from '../../components/ui/UiIcon.vue'
import H5Empty from '../components/H5Empty.vue'
import H5Loading from '../components/H5Loading.vue'
import { isLoggedIn } from '../auth'
import { goBack, navigate } from '../router'
import { formatDateTime } from '../../utils/admin'
import { formatDuration } from '../format'

const pageSize = 10
const loggedIn = ref(isLoggedIn())
const loading = ref(true)
const loadingMore = ref(false)
const error = ref('')
const records = ref<LearningRecordItem[]>([])
const total = ref(0)
const page = ref(1)

const hasMore = computed(() => records.value.length < total.value)

async function loadRecords(reset = true) {
  if (!loggedIn.value) {
    loading.value = false
    return
  }
  if (reset) {
    page.value = 1
    loading.value = true
  } else {
    loadingMore.value = true
  }
  error.value = ''
  try {
    const res = await api.publicLearningRecords({ page: page.value, page_size: pageSize })
    records.value = reset ? res.items : [...records.value, ...res.items]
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
  loadRecords(false)
}

onMounted(() => loadRecords(true))
</script>

<template>
  <div class="h5-page h5-page--narrow">
    <button type="button" class="h5-back" @click="goBack('/profile')">
      <UiIcon name="arrow-left" :size="16" />返回个人中心
    </button>

    <div class="h5-page-head">
      <div>
        <h1 class="h5-page-title">学习记录</h1>
        <p class="h5-page-desc">查看已学习内容的进度与累计学习时长。</p>
      </div>
    </div>

    <div v-if="!loggedIn" class="h5-card">
      <H5Empty title="登录后查看学习记录" description="登录账号后，学习进度将自动记录在这里。" icon="book">
        <button type="button" class="h5-btn h5-btn--primary h5-btn--sm" @click="navigate('/profile', { redirect: '/profile/learning' })">
          去登录
        </button>
      </H5Empty>
    </div>
    <template v-else>
      <div v-if="loading" class="h5-card h5-card--pad"><H5Loading :rows="5" /></div>
      <div v-else-if="error" class="h5-card h5-card--pad">
        <div class="h5-form-error">{{ error }}</div>
        <button type="button" class="h5-btn h5-btn--secondary h5-btn--sm" style="margin-top: 12px" @click="loadRecords(true)">重新加载</button>
      </div>
      <template v-else>
        <div v-if="records.length" class="h5-list">
          <button
            v-for="record in records"
            :key="record.id"
            type="button"
            class="h5-place-card"
            @click="navigate(`/contents/${record.content_id}`)"
          >
            <div class="h5-place-card__head">
              <h3 class="h5-place-card__name">{{ record.content_title || `内容 #${record.content_id}` }}</h3>
              <span class="h5-badge" :class="record.progress >= 100 ? 'is-green' : 'is-blue'">
                {{ record.progress >= 100 ? '已完成' : `${record.progress}%` }}
              </span>
            </div>
            <div class="h5-progress"><span :style="{ width: `${Math.min(record.progress, 100)}%` }" /></div>
            <div class="h5-place-card__meta">
              <span>学习时长 {{ formatDuration(record.duration_seconds) }}</span>
              <span>更新于 {{ formatDateTime(record.updated_at || record.created_at) }}</span>
            </div>
          </button>
        </div>
        <div v-else class="h5-card">
          <H5Empty title="暂无学习记录" description="阅读科普内容并标记学习后，记录将出现在这里。" icon="book">
            <button type="button" class="h5-btn h5-btn--primary h5-btn--sm" @click="navigate('/contents')">去学习</button>
          </H5Empty>
        </div>
        <div v-if="records.length" class="h5-loadmore">
          <button v-if="hasMore" type="button" class="h5-btn h5-btn--secondary h5-btn--sm" :disabled="loadingMore" @click="loadMore">
            {{ loadingMore ? '加载中…' : `加载更多（已显示 ${records.length} / ${total}）` }}
          </button>
          <span v-else>已显示全部 {{ total }} 条学习记录</span>
        </div>
      </template>
    </template>
  </div>
</template>
