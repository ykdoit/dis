<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, type ContentItem, type LearningRecordItem } from '../../api/client'
import UiIcon from '../../components/ui/UiIcon.vue'
import H5Empty from '../components/H5Empty.vue'
import H5Loading from '../components/H5Loading.vue'
import { isLoggedIn } from '../auth'
import { toast } from '../../composables/useToast'
import { goBack, navigate } from '../router'
import { contentTypeLabel, formatDateTime } from '../../utils/admin'
import { renderRichText } from '../../utils/sanitize'

const props = defineProps<{ id: string; from?: string }>()

const loading = ref(true)
const error = ref('')
const content = ref<ContentItem | null>(null)
const learning = ref<LearningRecordItem | null>(null)
const submitting = ref(false)
const startedAt = Date.now()

const bodyHtml = computed(() => renderRichText(content.value?.body))

const attachments = computed(() => {
  const raw = content.value?.attachments || []
  return raw
    .map((item) => (typeof item === 'string' ? { url: item, filename: item } : item))
    .filter((item): item is { id?: string; url?: string; filename?: string; name?: string; mime_type?: string } => !!item && !!item.url)
})

const learningProgress = computed(() => learning.value?.progress || 0)
const learningDone = computed(() => learningProgress.value >= 100)

async function loadLearning() {
  if (!isLoggedIn()) return
  try {
    const res = await api.publicLearningRecords({ page: 1, page_size: 100 })
    learning.value = res.items.find((item) => item.content_id === Number(props.id)) || null
  } catch {
    learning.value = null
  }
}

async function load() {
  loading.value = true
  error.value = ''
  const id = Number(props.id)
  if (!id) {
    error.value = '内容编号不正确'
    loading.value = false
    return
  }
  try {
    content.value = await api.publicContent(id)
    api.trackPromotion({ event_type: 'view', target_type: 'content', target_id: id }).catch(() => undefined)
    await loadLearning()
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
}

async function completeLearning() {
  if (!content.value) return
  if (!isLoggedIn()) {
    toast.info('请先登录后记录学习进度')
    navigate('/profile', { redirect: `/contents/${content.value.id}` })
    return
  }
  submitting.value = true
  try {
    const elapsed = Math.floor((Date.now() - startedAt) / 1000)
    const duration = Math.max(elapsed, (content.value.learning_minutes || 1) * 60, 60)
    const record = await api.submitLearningRecord({
      content_id: content.value.id,
      progress: 100,
      duration_seconds: duration,
    })
    learning.value = record
    toast.success('已记录学习进度')
  } catch (e) {
    toast.error(e instanceof Error ? e.message : String(e))
  } finally {
    submitting.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="h5-page h5-page--narrow">
    <button type="button" class="h5-back" @click="goBack(from === 'cases' ? '/cases' : '/contents')">
      <UiIcon name="arrow-left" :size="16" />{{ from === 'cases' ? '返回历史案例' : '返回科普列表' }}
    </button>

    <div v-if="loading" class="h5-card h5-card--pad">
      <H5Loading :rows="6" cover />
    </div>
    <div v-else-if="error" class="h5-card h5-card--pad">
      <H5Empty title="内容加载失败" :description="error" icon="alert">
        <div class="h5-toolbar" style="justify-content: center">
          <button type="button" class="h5-btn h5-btn--secondary h5-btn--sm" @click="load">重新加载</button>
          <button type="button" class="h5-btn h5-btn--ghost h5-btn--sm" @click="navigate('/contents')">返回列表</button>
        </div>
      </H5Empty>
    </div>

    <article v-else-if="content" class="h5-article">
      <img v-if="content.cover_url" class="h5-article__cover" :src="content.cover_url" :alt="content.title" />
      <div class="h5-article__body">
        <div class="h5-toolbar">
          <span class="h5-badge is-blue">{{ contentTypeLabel(content.content_type) }}</span>
          <span v-if="content.disaster_name" class="h5-badge is-orange">{{ content.disaster_name }}</span>
          <span v-if="content.category_name" class="h5-badge is-gray">{{ content.category_name }}</span>
        </div>
        <h1 class="h5-article__title">{{ content.title }}</h1>
        <div class="h5-article__meta">
          <span>{{ formatDateTime(content.published_at || content.created_at) }}</span>
          <i class="h5-meta-dot" />
          <span>{{ content.view_count ?? 0 }} 浏览</span>
          <template v-if="content.learning_minutes">
            <i class="h5-meta-dot" />
            <span>约 {{ content.learning_minutes }} 分钟</span>
          </template>
        </div>
        <p v-if="content.summary" class="h5-page-desc" style="font-size: 13.5px">{{ content.summary }}</p>

        <div class="h5-rich" v-html="bodyHtml" />

        <div v-if="attachments.length" class="h5-attachments">
          <div class="h5-field__label">相关附件</div>
          <a
            v-for="(file, index) in attachments"
            :key="file.id || index"
            class="h5-attachment"
            :href="file.url"
            target="_blank"
            rel="noopener"
          >
            <UiIcon name="file" :size="16" />
            <span style="flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap">
              {{ file.filename || file.name || '附件' }}
            </span>
            <UiIcon name="download" :size="15" />
          </a>
        </div>

        <div class="h5-learn-bar">
          <div>
            <strong>{{ learningDone ? '已完成学习' : '学习进度记录' }}</strong>
            <span v-if="learningDone">已记录到个人学习档案，可前往「我的 - 学习记录」查看。</span>
            <span v-else-if="learningProgress > 0">当前学习进度 {{ learningProgress }}%，完成阅读后点击右侧按钮更新。</span>
            <span v-else>阅读完成后标记学习进度，记录到个人学习档案。</span>
          </div>
          <button
            v-if="!learningDone"
            type="button"
            class="h5-btn h5-btn--primary h5-btn--sm"
            :disabled="submitting"
            @click="completeLearning"
          >
            <UiIcon name="check" :size="15" />{{ submitting ? '记录中…' : isLoggedIn() ? '标记已完成' : '登录后记录' }}
          </button>
          <span v-else class="h5-badge is-green"><UiIcon name="check" :size="12" />已完成</span>
        </div>
      </div>
    </article>
  </div>
</template>
