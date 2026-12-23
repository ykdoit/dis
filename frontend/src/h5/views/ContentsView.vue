<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { api, type CategoryItem, type ContentItem, type DisasterItem } from '../../api/client'
import UiIcon from '../../components/ui/UiIcon.vue'
import H5ContentCard from '../components/H5ContentCard.vue'
import H5Empty from '../components/H5Empty.vue'
import H5Loading from '../components/H5Loading.vue'
import { h5Route, navigate } from '../router'

const props = withDefaults(defineProps<{ mode?: 'all' | 'case' }>(), { mode: 'all' })

const pageSize = 9
const loading = ref(true)
const loadingMore = ref(false)
const error = ref('')
const disasters = ref<DisasterItem[]>([])
const categories = ref<CategoryItem[]>([])
const items = ref<ContentItem[]>([])
const total = ref(0)
const page = ref(1)

const filters = ref({
  keyword: '',
  disaster_id: '' as number | '',
  category_id: '' as number | '',
  content_type: '',
})

const typeOptions = [
  { value: '', label: '全部' },
  { value: 'article', label: '图文' },
  { value: 'video', label: '视频' },
  { value: 'guide', label: '指南' },
  { value: 'case', label: '历史案例' },
]

const title = computed(() => (props.mode === 'case' ? '历史案例' : '科普知识'))
const description = computed(() =>
  props.mode === 'case'
    ? '回顾典型自然灾害案例，汲取经验教训，提升风险防范意识。'
    : '浏览防灾减灾科普内容，按灾种、分类和关键词筛选学习。',
)

const visibleCategories = computed(() =>
  categories.value.filter(
    (item) => !filters.value.disaster_id || !item.disaster_id || item.disaster_id === Number(filters.value.disaster_id),
  ),
)

const hasMore = computed(() => items.value.length < total.value)
const hasActiveFilter = computed(
  () => !!(filters.value.keyword || filters.value.disaster_id || filters.value.category_id || filters.value.content_type),
)

function syncFromQuery() {
  const q = h5Route.query
  filters.value.keyword = q.keyword || ''
  filters.value.disaster_id = q.disaster_id ? Number(q.disaster_id) : ''
  filters.value.category_id = q.category_id ? Number(q.category_id) : ''
  filters.value.content_type = props.mode === 'case' ? 'case' : q.content_type || ''
}

async function loadTaxonomy() {
  try {
    const [d, c] = await Promise.all([api.publicDisasters(), api.publicCategories()])
    disasters.value = d
    categories.value = c
  } catch {
    // 分类加载失败不影响内容列表
  }
}

async function loadList(reset = true) {
  if (reset) {
    page.value = 1
    loading.value = true
  } else {
    loadingMore.value = true
  }
  error.value = ''
  try {
    const params: Record<string, unknown> = {
      page: page.value,
      page_size: pageSize,
      keyword: filters.value.keyword.trim(),
      disaster_id: filters.value.disaster_id,
      category_id: filters.value.category_id,
    }
    let result
    if (props.mode === 'case') {
      result = await api.publicCases({ page: page.value, page_size: pageSize, keyword: filters.value.keyword.trim(), disaster_id: filters.value.disaster_id })
    } else {
      params.content_type = filters.value.content_type
      result = await api.publicContents(params)
    }
    items.value = reset ? result.items : [...items.value, ...result.items]
    total.value = result.total
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
    loadingMore.value = false
  }
}

function applyFilters() {
  const query: Record<string, string | number | undefined> = {}
  if (filters.value.keyword.trim()) query.keyword = filters.value.keyword.trim()
  if (filters.value.disaster_id !== '') query.disaster_id = filters.value.disaster_id
  if (filters.value.category_id !== '' && props.mode !== 'case') query.category_id = filters.value.category_id
  if (filters.value.content_type && props.mode !== 'case') query.content_type = filters.value.content_type
  const path = props.mode === 'case' ? '/cases' : '/contents'
  navigate(path, query, { replace: true })
}

function resetFilters() {
  filters.value = { keyword: '', disaster_id: '', category_id: '', content_type: props.mode === 'case' ? 'case' : '' }
  applyFilters()
}

function toggleDisaster(id: number) {
  filters.value.disaster_id = filters.value.disaster_id === id ? '' : id
  filters.value.category_id = ''
  applyFilters()
}

function toggleCategory(id: number) {
  filters.value.category_id = filters.value.category_id === id ? '' : id
  applyFilters()
}

function toggleType(value: string) {
  filters.value.content_type = filters.value.content_type === value ? '' : value
  applyFilters()
}

function loadMore() {
  if (loadingMore.value || !hasMore.value) return
  page.value += 1
  loadList(false)
}

function openContent(id: number) {
  navigate(`/contents/${id}`, props.mode === 'case' ? { from: 'cases' } : undefined)
}

watch(
  () => h5Route.fullPath,
  () => {
    if (h5Route.name === 'contents' || h5Route.name === 'cases') {
      syncFromQuery()
      loadList(true)
    }
  },
)

onMounted(() => {
  syncFromQuery()
  loadTaxonomy()
  loadList(true)
})
</script>

<template>
  <div class="h5-page">
    <div class="h5-page-head">
      <div>
        <h1 class="h5-page-title">{{ title }}</h1>
        <p class="h5-page-desc">{{ description }}</p>
      </div>
    </div>

    <div class="h5-card h5-card--pad" style="display: grid; gap: 12px">
      <form class="h5-searchbar" @submit.prevent="applyFilters">
        <input
          v-model="filters.keyword"
          class="h5-input"
          placeholder="搜索标题、摘要关键词"
          aria-label="搜索科普内容"
        />
        <button type="submit" class="h5-btn h5-btn--primary h5-btn--sm">
          <UiIcon name="search" :size="15" />搜索
        </button>
      </form>

      <div class="h5-chips">
        <button type="button" class="h5-chip" :class="{ active: filters.disaster_id === '' }" @click="filters.disaster_id = ''; applyFilters()">
          全部灾种
        </button>
        <button
          v-for="d in disasters"
          :key="d.id"
          type="button"
          class="h5-chip"
          :class="{ active: filters.disaster_id === d.id }"
          @click="toggleDisaster(d.id)"
        >
          {{ d.name }}
        </button>
      </div>

      <div v-if="mode !== 'case' && visibleCategories.length" class="h5-chips">
        <button type="button" class="h5-chip h5-chip--soft" :class="{ active: filters.category_id === '' }" @click="filters.category_id = ''; applyFilters()">
          全部分类
        </button>
        <button
          v-for="c in visibleCategories"
          :key="c.id"
          type="button"
          class="h5-chip h5-chip--soft"
          :class="{ active: filters.category_id === c.id }"
          @click="toggleCategory(c.id)"
        >
          {{ c.name }}
        </button>
      </div>

      <div v-if="mode !== 'case'" class="h5-chips">
        <button
          v-for="type in typeOptions"
          :key="type.value"
          type="button"
          class="h5-chip h5-chip--soft"
          :class="{ active: filters.content_type === type.value }"
          @click="toggleType(type.value)"
        >
          {{ type.label }}
        </button>
      </div>
    </div>

    <div v-if="loading" class="h5-card h5-card--pad">
      <H5Loading :rows="4" cover />
    </div>
    <div v-else-if="error" class="h5-card h5-card--pad">
      <div class="h5-form-error">{{ error }}</div>
      <button type="button" class="h5-btn h5-btn--secondary h5-btn--sm" style="margin-top: 12px" @click="loadList(true)">
        重新加载
      </button>
    </div>
    <template v-else>
      <div v-if="items.length" class="h5-content-grid">
        <H5ContentCard v-for="item in items" :key="item.id" :item="item" @open="openContent(item.id)" />
      </div>
      <div v-else class="h5-card">
        <H5Empty
          :title="hasActiveFilter ? '没有找到相关内容' : '暂无科普内容'"
          :description="hasActiveFilter ? '试试更换关键词或筛选条件。' : '内容发布后将在此展示。'"
          icon="book"
        >
          <button v-if="hasActiveFilter" type="button" class="h5-btn h5-btn--secondary h5-btn--sm" @click="resetFilters">
            重置筛选
          </button>
        </H5Empty>
      </div>

      <div v-if="items.length" class="h5-loadmore">
        <button v-if="hasMore" type="button" class="h5-btn h5-btn--secondary h5-btn--sm" :disabled="loadingMore" @click="loadMore">
          {{ loadingMore ? '加载中…' : `加载更多（已显示 ${items.length} / ${total}）` }}
        </button>
        <span v-else>已显示全部 {{ total }} 条内容</span>
      </div>
    </template>
  </div>
</template>
