<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, type DisasterItem, type GuideItem } from '../../api/client'
import UiIcon from '../../components/ui/UiIcon.vue'
import H5Empty from '../components/H5Empty.vue'
import H5Loading from '../components/H5Loading.vue'
import { navigate } from '../router'
import { formatDateTime } from '../../utils/admin'

const pageSize = 10
const loading = ref(true)
const loadingMore = ref(false)
const error = ref('')
const disasters = ref<DisasterItem[]>([])
const guides = ref<GuideItem[]>([])
const total = ref(0)
const page = ref(1)
const filters = ref({ keyword: '', disaster_id: '' as number | '', stage: '' })

const stageOptions = [
  { value: '', label: '全部阶段' },
  { value: 'pre', label: '灾前预防' },
  { value: 'during', label: '灾中避险' },
  { value: 'after', label: '灾后处置' },
]

const hasMore = computed(() => guides.value.length < total.value)

function stageLabel(stage?: string): string {
  return { pre: '灾前预防', during: '灾中避险', after: '灾后处置' }[stage || ''] || stage || '通用'
}

function stageTone(stage?: string): string {
  return { pre: 'is-blue', during: 'is-orange', after: 'is-green' }[stage || ''] || 'is-gray'
}

async function loadTaxonomy() {
  try {
    disasters.value = await api.publicDisasters()
  } catch {
    disasters.value = []
  }
}

async function loadGuides(reset = true) {
  if (reset) {
    page.value = 1
    loading.value = true
  } else {
    loadingMore.value = true
  }
  error.value = ''
  try {
    const res = await api.publicGuides({
      page: page.value,
      page_size: pageSize,
      disaster_id: filters.value.disaster_id,
      stage: filters.value.stage,
      keyword: filters.value.keyword.trim(),
    })
    guides.value = reset ? res.items : [...guides.value, ...res.items]
    total.value = res.total
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
    loadingMore.value = false
  }
}

function applyFilters() {
  loadGuides(true)
}

function toggleDisaster(id: number) {
  filters.value.disaster_id = filters.value.disaster_id === id ? '' : id
  applyFilters()
}

function toggleStage(value: string) {
  filters.value.stage = filters.value.stage === value ? '' : value
  applyFilters()
}

function loadMore() {
  if (loadingMore.value || !hasMore.value) return
  page.value += 1
  loadGuides(false)
}

onMounted(() => {
  loadTaxonomy()
  loadGuides(true)
})
</script>

<template>
  <div class="h5-page">
    <div class="h5-page-head">
      <div>
        <h1 class="h5-page-title">避险指南</h1>
        <p class="h5-page-desc">按灾种和灾害阶段整理的避险自救行动指引。</p>
      </div>
    </div>

    <div class="h5-card h5-card--pad" style="display: grid; gap: 12px">
      <form class="h5-searchbar" @submit.prevent="applyFilters">
        <input v-model="filters.keyword" class="h5-input" placeholder="搜索指南标题或内容" aria-label="搜索避险指南" />
        <button type="submit" class="h5-btn h5-btn--primary h5-btn--sm"><UiIcon name="search" :size="15" />搜索</button>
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
      <div class="h5-chips">
        <button
          v-for="stage in stageOptions"
          :key="stage.value"
          type="button"
          class="h5-chip h5-chip--soft"
          :class="{ active: filters.stage === stage.value }"
          @click="toggleStage(stage.value)"
        >
          {{ stage.label }}
        </button>
      </div>
    </div>

    <div v-if="loading" class="h5-card h5-card--pad"><H5Loading :rows="4" /></div>
    <div v-else-if="error" class="h5-card h5-card--pad">
      <div class="h5-form-error">{{ error }}</div>
      <button type="button" class="h5-btn h5-btn--secondary h5-btn--sm" style="margin-top: 12px" @click="loadGuides(true)">重新加载</button>
    </div>
    <template v-else>
      <div v-if="guides.length" class="h5-guide-grid">
        <button
          v-for="guide in guides"
          :key="guide.id"
          type="button"
          class="h5-place-card"
          @click="navigate(`/guides/${guide.id}`)"
        >
          <div class="h5-place-card__head">
            <h3 class="h5-place-card__name">{{ guide.title }}</h3>
            <span class="h5-badge" :class="stageTone(guide.stage)">{{ stageLabel(guide.stage) }}</span>
          </div>
          <div class="h5-place-card__meta">
            <span v-if="guide.disaster_name"><UiIcon name="layers" :size="12" /> {{ guide.disaster_name }}</span>
            <span>{{ formatDateTime(guide.updated_at || guide.created_at) }}</span>
          </div>
          <p v-if="guide.summary" class="h5-place-card__address">{{ guide.summary }}</p>
        </button>
      </div>
      <div v-else class="h5-card">
        <H5Empty title="暂无避险指南" description="暂无符合条件的指南内容。" icon="compass" />
      </div>
      <div v-if="guides.length" class="h5-loadmore">
        <button v-if="hasMore" type="button" class="h5-btn h5-btn--secondary h5-btn--sm" :disabled="loadingMore" @click="loadMore">
          {{ loadingMore ? '加载中…' : `加载更多（已显示 ${guides.length} / ${total}）` }}
        </button>
        <span v-else>已显示全部 {{ total }} 条指南</span>
      </div>
    </template>
  </div>
</template>

<style scoped>
.h5-guide-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 12px;
}
@media (min-width: 720px) {
  .h5-guide-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
