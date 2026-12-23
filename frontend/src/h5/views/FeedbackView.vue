<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { api, type FeedbackItem } from '../../api/client'
import UiIcon from '../../components/ui/UiIcon.vue'
import H5Empty from '../components/H5Empty.vue'
import H5Loading from '../components/H5Loading.vue'
import { isLoggedIn } from '../auth'
import { navigate } from '../router'
import { toast } from '../../composables/useToast'
import { feedbackTypeLabel, formatDateTime, statusLabel, statusTone } from '../../utils/admin'
import type { BadgeTone } from '../../utils/admin'

const pageSize = 10
const loggedIn = ref(isLoggedIn())
const submitting = ref(false)
const formError = ref('')
const fieldErrors = reactive<Record<string, string>>({})
const form = ref({ type: 'suggestion', title: '', content: '', contact: '' })

const fieldDomIds: Record<string, string> = { title: 'fb-title', content: 'fb-content', contact: 'fb-contact' }

function clearFieldError(field: string) {
  if (fieldErrors[field]) delete fieldErrors[field]
  if (formError.value) formError.value = ''
}

async function focusFirstError(keys: string[]) {
  await nextTick()
  const id = fieldDomIds[keys[0] || '']
  const el = id ? document.getElementById(id) : null
  if (el) {
    el.focus()
    el.scrollIntoView({ block: 'center', behavior: 'smooth' })
  }
}

function validateForm(): string[] {
  const errors: Record<string, string> = {}
  const title = form.value.title.trim()
  const content = form.value.content.trim()
  const contact = form.value.contact.trim()
  if (!title) errors.title = '请输入反馈标题'
  else if (title.length > 200) errors.title = '反馈标题不能超过 200 个字符'
  if (!content) errors.content = '请输入反馈内容'
  if (contact.length > 64) errors.contact = '联系方式不能超过 64 个字符'
  Object.keys(fieldErrors).forEach((key) => delete fieldErrors[key])
  Object.assign(fieldErrors, errors)
  return Object.keys(errors)
}

const loading = ref(true)
const loadingMore = ref(false)
const error = ref('')
const feedbacks = ref<FeedbackItem[]>([])
const total = ref(0)
const page = ref(1)

const hasMore = computed(() => feedbacks.value.length < total.value)
const typeOptions = [
  { value: 'suggestion', label: '建议' },
  { value: 'bug', label: '问题' },
  { value: 'other', label: '其他' },
]

function badgeClass(status?: string | null): string {
  const map: Record<BadgeTone, string> = {
    green: 'is-green',
    amber: 'is-amber',
    red: 'is-red',
    blue: 'is-blue',
    gray: 'is-gray',
    violet: 'is-blue',
  }
  return map[statusTone(status)] || 'is-gray'
}

async function loadFeedbacks(reset = true) {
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
    const res = await api.publicFeedbackList({ page: page.value, page_size: pageSize })
    feedbacks.value = reset ? res.items : [...feedbacks.value, ...res.items]
    total.value = res.total
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
    loadingMore.value = false
  }
}

async function submit() {
  formError.value = ''
  const invalidKeys = validateForm()
  if (invalidKeys.length) {
    await focusFirstError(invalidKeys)
    return
  }
  submitting.value = true
  try {
    const idempotencyKey =
      typeof crypto !== 'undefined' && 'randomUUID' in crypto
        ? crypto.randomUUID()
        : `feedback-${Date.now()}-${Math.random().toString(36).slice(2)}`
    await api.submitFeedback(
      {
        type: form.value.type,
        title: form.value.title.trim(),
        content: form.value.content.trim(),
        contact: form.value.contact.trim() || undefined,
      },
      idempotencyKey,
    )
    toast.success('反馈已提交，我们会尽快处理')
    form.value = { type: 'suggestion', title: '', content: '', contact: '' }
    Object.keys(fieldErrors).forEach((key) => delete fieldErrors[key])
    await loadFeedbacks(true)
  } catch (e) {
    formError.value = e instanceof Error ? e.message : String(e)
  } finally {
    submitting.value = false
  }
}

function loadMore() {
  if (loadingMore.value || !hasMore.value) return
  page.value += 1
  loadFeedbacks(false)
}

onMounted(() => loadFeedbacks(true))
</script>

<template>
  <div class="h5-page h5-page--narrow">
    <div class="h5-page-head">
      <div>
        <h1 class="h5-page-title">意见反馈</h1>
        <p class="h5-page-desc">提交您的意见与建议，我们将及时处理并回复。</p>
      </div>
    </div>

    <div v-if="!loggedIn" class="h5-card">
      <H5Empty title="登录后提交反馈" description="登录账号后可提交意见反馈，并查看处理状态与回复。" icon="message">
        <button type="button" class="h5-btn h5-btn--primary h5-btn--sm" @click="navigate('/profile', { redirect: '/feedback' })">
          去登录
        </button>
      </H5Empty>
    </div>

    <template v-else>
      <section class="h5-card h5-card--pad">
        <h2 class="h5-section-title" style="margin-bottom: 12px">提交反馈</h2>
        <div v-if="formError" class="h5-form-error" style="margin-bottom: 12px" role="alert">
          <UiIcon name="alert" :size="16" /><span>{{ formError }}</span>
        </div>
        <form class="h5-form" novalidate @submit.prevent="submit">
          <div class="h5-field">
            <label for="fb-type">反馈类型</label>
            <select id="fb-type" v-model="form.type" class="h5-select">
              <option v-for="item in typeOptions" :key="item.value" :value="item.value">{{ item.label }}</option>
            </select>
          </div>
          <div class="h5-field" :class="{ 'is-invalid': !!fieldErrors.title }">
            <label for="fb-title">反馈标题 <span class="h5-field__required">*</span></label>
            <input
              id="fb-title"
              v-model="form.title"
              class="h5-input"
              placeholder="简要描述您的问题或建议"
              maxlength="200"
              aria-required="true"
              :aria-invalid="!!fieldErrors.title"
              @input="clearFieldError('title')"
            />
            <p v-if="fieldErrors.title" class="h5-field__error" role="alert">
              <UiIcon name="alert" :size="13" />{{ fieldErrors.title }}
            </p>
          </div>
          <div class="h5-field" :class="{ 'is-invalid': !!fieldErrors.content }">
            <label for="fb-content">详细内容 <span class="h5-field__required">*</span></label>
            <textarea
              id="fb-content"
              v-model="form.content"
              class="h5-textarea"
              rows="4"
              placeholder="请详细描述您的意见或遇到的问题"
              aria-required="true"
              :aria-invalid="!!fieldErrors.content"
              @input="clearFieldError('content')"
            />
            <p v-if="fieldErrors.content" class="h5-field__error" role="alert">
              <UiIcon name="alert" :size="13" />{{ fieldErrors.content }}
            </p>
          </div>
          <div class="h5-field" :class="{ 'is-invalid': !!fieldErrors.contact }">
            <label for="fb-contact">联系方式（选填）</label>
            <input
              id="fb-contact"
              v-model="form.contact"
              class="h5-input"
              placeholder="手机号或邮箱，便于我们联系您"
              maxlength="64"
              :aria-invalid="!!fieldErrors.contact"
              @input="clearFieldError('contact')"
            />
            <p v-if="fieldErrors.contact" class="h5-field__error" role="alert">
              <UiIcon name="alert" :size="13" />{{ fieldErrors.contact }}
            </p>
          </div>
          <button type="submit" class="h5-btn h5-btn--primary h5-btn--block" :disabled="submitting">
            <UiIcon name="message" :size="16" />{{ submitting ? '提交中…' : '提交反馈' }}
          </button>
        </form>
      </section>

      <section class="h5-section">
        <div class="h5-section-head">
          <h2 class="h5-section-title">我的反馈</h2>
        </div>
        <div v-if="loading" class="h5-card h5-card--pad"><H5Loading :rows="3" /></div>
        <div v-else-if="error" class="h5-card h5-card--pad">
          <div class="h5-form-error">{{ error }}</div>
          <button type="button" class="h5-btn h5-btn--secondary h5-btn--sm" style="margin-top: 12px" @click="loadFeedbacks(true)">重新加载</button>
        </div>
        <template v-else>
          <div v-if="feedbacks.length" class="h5-list">
            <article v-for="item in feedbacks" :key="item.id" class="h5-feedback-card">
              <div class="h5-feedback-card__head">
                <h3 class="h5-feedback-card__title">{{ item.title }}</h3>
                <span class="h5-badge" :class="badgeClass(item.status)">{{ statusLabel(item.status) }}</span>
              </div>
              <div class="h5-content-card__meta">
                <span class="h5-badge is-gray">{{ feedbackTypeLabel(item.type) }}</span>
                <span>{{ formatDateTime(item.created_at) }}</span>
                <span>#{{ item.id }}</span>
              </div>
              <p class="h5-feedback-card__content">{{ item.content }}</p>
              <div v-if="item.reply" class="h5-feedback-reply">
                <strong>官方回复：</strong>{{ item.reply }}
              </div>
            </article>
          </div>
          <div v-else class="h5-card">
            <H5Empty title="暂无反馈记录" description="在上方填写并提交您的第一条反馈。" icon="message" />
          </div>
          <div v-if="feedbacks.length" class="h5-loadmore">
            <button v-if="hasMore" type="button" class="h5-btn h5-btn--secondary h5-btn--sm" :disabled="loadingMore" @click="loadMore">
              {{ loadingMore ? '加载中…' : `加载更多（已显示 ${feedbacks.length} / ${total}）` }}
            </button>
            <span v-else>已显示全部 {{ total }} 条反馈</span>
          </div>
        </template>
      </section>
    </template>
  </div>
</template>
