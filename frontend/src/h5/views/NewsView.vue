<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, type NewsItem } from '../../api/client'
import UiIcon from '../../components/ui/UiIcon.vue'
import H5Empty from '../components/H5Empty.vue'
import H5Loading from '../components/H5Loading.vue'
import H5Sheet from '../components/H5Sheet.vue'
import { formatDateTime } from '../../utils/admin'
import { newsCategoryLabel } from '../format'
import { renderRichText } from '../../utils/sanitize'

const pageSize = 8
const loading = ref(true)
const loadingMore = ref(false)
const error = ref('')
const items = ref<NewsItem[]>([])
const total = ref(0)
const page = ref(1)
const sheetOpen = ref(false)
const selected = ref<NewsItem | null>(null)

const hasMore = computed(() => items.value.length < total.value)

async function loadNews(reset = true) {
  if (reset) {
    page.value = 1
    loading.value = true
  } else {
    loadingMore.value = true
  }
  error.value = ''
  try {
    const res = await api.publicNews({ page: page.value, page_size: pageSize })
    items.value = reset ? res.items : [...items.value, ...res.items]
    total.value = res.total
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
    loadingMore.value = false
  }
}

function openNews(item: NewsItem) {
  selected.value = item
  sheetOpen.value = true
  api.trackPromotion({ event_type: 'view', target_type: 'news', target_id: item.id }).catch(() => undefined)
}

function loadMore() {
  if (loadingMore.value || !hasMore.value) return
  page.value += 1
  loadNews(false)
}

onMounted(() => loadNews(true))
</script>

<template>
  <div class="h5-page">
    <div class="h5-page-head">
      <div>
        <h1 class="h5-page-title">资讯公告</h1>
        <p class="h5-page-desc">防灾减灾通知公告与最新科普动态。</p>
      </div>
    </div>

    <div v-if="loading" class="h5-card h5-card--pad"><H5Loading :rows="5" /></div>
    <div v-else-if="error" class="h5-card h5-card--pad">
      <div class="h5-form-error">{{ error }}</div>
      <button type="button" class="h5-btn h5-btn--secondary h5-btn--sm" style="margin-top: 12px" @click="loadNews(true)">重新加载</button>
    </div>
    <template v-else>
      <div v-if="items.length" class="news-grid">
        <button v-for="item in items" :key="item.id" type="button" class="h5-news-card" @click="openNews(item)">
          <div class="h5-news-card__cover">
            <img v-if="item.cover_url" :src="item.cover_url" :alt="item.title" loading="lazy" />
            <UiIcon v-else name="file" :size="26" :stroke-width="1.4" />
          </div>
          <div>
            <h3 class="h5-news-card__title">
              <span v-if="item.is_top" class="h5-badge is-orange" style="margin-right: 4px">置顶</span>{{ item.title }}
            </h3>
            <p v-if="item.summary" class="h5-news-card__summary">{{ item.summary }}</p>
            <div class="h5-content-card__meta">
              <span class="h5-badge is-blue">{{ newsCategoryLabel(item.category) }}</span>
              <span>{{ formatDateTime(item.published_at || item.created_at) }}</span>
            </div>
          </div>
        </button>
      </div>
      <div v-else class="h5-card">
        <H5Empty title="暂无资讯公告" description="新的通知公告发布后将在此展示。" icon="file" />
      </div>
      <div v-if="items.length" class="h5-loadmore">
        <button v-if="hasMore" type="button" class="h5-btn h5-btn--secondary h5-btn--sm" :disabled="loadingMore" @click="loadMore">
          {{ loadingMore ? '加载中…' : `加载更多（已显示 ${items.length} / ${total}）` }}
        </button>
        <span v-else>已显示全部 {{ total }} 条资讯</span>
      </div>
    </template>

    <H5Sheet v-model="sheetOpen" :title="selected?.title || '资讯详情'">
      <div v-if="selected" class="h5-stack" style="display: grid; gap: 12px">
        <div class="h5-article__meta">
          <span class="h5-badge is-blue">{{ newsCategoryLabel(selected.category) }}</span>
          <span>{{ formatDateTime(selected.published_at || selected.created_at) }}</span>
        </div>
        <p v-if="selected.summary" class="h5-page-desc" style="font-size: 13px">{{ selected.summary }}</p>
        <div class="h5-rich" v-html="renderRichText(selected.content)" />
      </div>
    </H5Sheet>
  </div>
</template>

<style scoped>
.news-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 12px;
}
@media (min-width: 960px) {
  .news-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
