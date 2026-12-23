<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, type GuideItem } from '../../api/client'
import UiIcon from '../../components/ui/UiIcon.vue'
import H5Empty from '../components/H5Empty.vue'
import H5Loading from '../components/H5Loading.vue'
import { goBack, navigate } from '../router'
import { formatDateTime } from '../../utils/admin'
import { renderRichText } from '../../utils/sanitize'

const props = defineProps<{ id: string }>()

const loading = ref(true)
const error = ref('')
const guide = ref<GuideItem | null>(null)

const bodyHtml = computed(() => renderRichText(guide.value?.content))

function stageLabel(stage?: string): string {
  return { pre: '灾前预防', during: '灾中避险', after: '灾后处置' }[stage || ''] || stage || '通用'
}

function stageTone(stage?: string): string {
  return { pre: 'is-blue', during: 'is-orange', after: 'is-green' }[stage || ''] || 'is-gray'
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    guide.value = await api.publicGuide(Number(props.id))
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
    <button type="button" class="h5-back" @click="goBack('/guides')">
      <UiIcon name="arrow-left" :size="16" />返回避险指南
    </button>

    <div v-if="loading" class="h5-card h5-card--pad"><H5Loading :rows="6" /></div>
    <div v-else-if="error" class="h5-card h5-card--pad">
      <H5Empty title="指南加载失败" :description="error" icon="alert">
        <div class="h5-toolbar" style="justify-content: center">
          <button type="button" class="h5-btn h5-btn--secondary h5-btn--sm" @click="load">重新加载</button>
          <button type="button" class="h5-btn h5-btn--ghost h5-btn--sm" @click="navigate('/guides')">返回列表</button>
        </div>
      </H5Empty>
    </div>

    <article v-else-if="guide" class="h5-article">
      <div class="h5-article__body">
        <div class="h5-toolbar">
          <span class="h5-badge" :class="stageTone(guide.stage)">{{ stageLabel(guide.stage) }}</span>
          <span v-if="guide.disaster_name" class="h5-badge is-orange">{{ guide.disaster_name }}</span>
        </div>
        <h1 class="h5-article__title">{{ guide.title }}</h1>
        <div class="h5-article__meta">
          <span>更新于 {{ formatDateTime(guide.updated_at || guide.created_at) }}</span>
        </div>
        <p v-if="guide.summary" class="h5-page-desc" style="font-size: 13.5px">{{ guide.summary }}</p>
        <div class="h5-rich" v-html="bodyHtml" />
      </div>
    </article>
  </div>
</template>
