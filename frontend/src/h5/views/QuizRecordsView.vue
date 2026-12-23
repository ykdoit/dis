<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, type QuizAttemptDetail, type QuizRecordItem } from '../../api/client'
import UiIcon from '../../components/ui/UiIcon.vue'
import H5Empty from '../components/H5Empty.vue'
import H5Loading from '../components/H5Loading.vue'
import H5Sheet from '../components/H5Sheet.vue'
import { isLoggedIn } from '../auth'
import { goBack, navigate } from '../router'
import { formatDateTime } from '../../utils/admin'

const pageSize = 10
const loading = ref(true)
const loadingMore = ref(false)
const error = ref('')
const records = ref<QuizRecordItem[]>([])
const total = ref(0)
const page = ref(1)
const sheetOpen = ref(false)
const detailLoading = ref(false)
const detailError = ref('')
const detail = ref<QuizAttemptDetail | null>(null)

const hasMore = computed(() => records.value.length < total.value)
const loggedIn = computed(() => isLoggedIn())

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
    const res = await api.quizRecords({ page: page.value, page_size: pageSize })
    records.value = reset ? res.items : [...records.value, ...res.items]
    total.value = res.total
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
    loadingMore.value = false
  }
}

async function openDetail(id: string) {
  sheetOpen.value = true
  detailLoading.value = true
  detailError.value = ''
  detail.value = null
  try {
    detail.value = await api.quizAttempt(id)
  } catch (e) {
    detailError.value = e instanceof Error ? e.message : String(e)
  } finally {
    detailLoading.value = false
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
      <UiIcon name="arrow-left" :size="16" />返回我的
    </button>

    <div class="h5-page-head">
      <div>
        <h1 class="h5-page-title">答题记录</h1>
        <p class="h5-page-desc">查看历史答题成绩与逐题作答明细。</p>
      </div>
    </div>

    <div v-if="!loggedIn" class="h5-card">
      <H5Empty title="登录后查看答题记录" description="登录账号后，您的每次答题成绩都会保存在这里。" icon="clipboard">
        <button type="button" class="h5-btn h5-btn--primary h5-btn--sm" @click="navigate('/profile', { redirect: '/quiz/records' })">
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
          <button v-for="record in records" :key="record.id" type="button" class="h5-place-card" @click="openDetail(record.id)">
            <div class="h5-place-card__head">
              <h3 class="h5-place-card__name">{{ record.activity_title || `答题活动 #${record.activity_id}` }}</h3>
              <span class="h5-badge" :class="record.passed ? 'is-green' : 'is-red'">{{ record.passed ? '通过' : '未通过' }}</span>
            </div>
            <div class="h5-place-card__meta">
              <span><strong style="color: var(--h5-primary); font-size: 15px">{{ record.score }}</strong> 分</span>
              <span>正确 {{ record.correct_count ?? 0 }} / {{ record.total_count ?? 0 }} 题</span>
              <span>{{ formatDateTime(record.submitted_at || record.created_at) }}</span>
            </div>
          </button>
        </div>
        <div v-else class="h5-card">
          <H5Empty title="暂无答题记录" description="还没有参加过答题活动，去试试吧。">
            <button type="button" class="h5-btn h5-btn--primary h5-btn--sm" @click="navigate('/quiz')">去答题</button>
          </H5Empty>
        </div>
        <div v-if="records.length" class="h5-loadmore">
          <button v-if="hasMore" type="button" class="h5-btn h5-btn--secondary h5-btn--sm" :disabled="loadingMore" @click="loadMore">
            {{ loadingMore ? '加载中…' : `加载更多（已显示 ${records.length} / ${total}）` }}
          </button>
          <span v-else>已显示全部 {{ total }} 条记录</span>
        </div>
      </template>
    </template>

    <H5Sheet v-model="sheetOpen" title="答卷明细">
      <div v-if="detailLoading"><H5Loading :rows="5" /></div>
      <div v-else-if="detailError" class="h5-form-error">{{ detailError }}</div>
      <div v-else-if="detail" style="display: grid; gap: 14px">
        <div class="h5-info-grid">
          <div class="h5-info-item">
            <span class="h5-info-label">得分</span>
            <span class="h5-info-value">{{ detail.score }} 分</span>
          </div>
          <div class="h5-info-item">
            <span class="h5-info-label">结果</span>
            <span class="h5-badge" :class="detail.passed ? 'is-green' : 'is-red'">{{ detail.passed ? '通过' : '未通过' }}</span>
          </div>
          <div class="h5-info-item">
            <span class="h5-info-label">正确题数</span>
            <span class="h5-info-value">{{ detail.correct_count }} / {{ detail.total_count }}</span>
          </div>
          <div class="h5-info-item">
            <span class="h5-info-label">提交时间</span>
            <span class="h5-info-value">{{ formatDateTime(detail.submitted_at || detail.created_at) }}</span>
          </div>
        </div>
        <div class="h5-list">
          <div
            v-for="(ans, index) in detail.answers"
            :key="ans.question_id"
            class="h5-answer-item"
            :class="{ 'is-wrong': !ans.is_correct }"
          >
            <div class="h5-answer-item__head">
              <span>{{ index + 1 }}. {{ ans.stem || `题目 #${ans.question_id}` }}</span>
              <span class="h5-badge" :class="ans.is_correct ? 'is-green' : 'is-red'">{{ ans.is_correct ? '正确' : '错误' }}</span>
            </div>
            <div class="h5-answer-item__meta">
              作答选项：{{ (ans.option_ids || []).join(', ') || '未作答' }}<br />
              正确选项：{{ (ans.correct_option_ids || []).join(', ') }}<br />
              得分：{{ ans.score ?? 0 }} / {{ ans.max_score ?? 0 }}
            </div>
            <div v-if="ans.analysis" class="h5-answer-item__analysis">解析：{{ ans.analysis }}</div>
          </div>
        </div>
      </div>
    </H5Sheet>
  </div>
</template>
