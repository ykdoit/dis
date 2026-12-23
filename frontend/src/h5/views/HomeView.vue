<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api, type HomeData, type NewsItem, type PromoColumnItem } from '../../api/client'
import UiIcon from '../../components/ui/UiIcon.vue'
import H5ContentCard from '../components/H5ContentCard.vue'
import H5Empty from '../components/H5Empty.vue'
import H5Loading from '../components/H5Loading.vue'
import { navigate } from '../router'
import { formatDateTime } from '../../utils/admin'
import { newsCategoryLabel } from '../format'

const loading = ref(true)
const error = ref('')
const home = ref<HomeData | null>(null)
const news = ref<NewsItem[]>([])
const columns = ref<PromoColumnItem[]>([])
const keyword = ref('')

const quickItems = [
  { label: '科普知识', icon: 'book', path: '/contents', bg: '#eaf2ff', fg: '#1d5fe0' },
  { label: '避险指南', icon: 'compass', path: '/guides', bg: '#e8f7ff', fg: '#0284c7' },
  { label: '避难场所', icon: 'pin', path: '/places', bg: '#eafaf0', fg: '#16a34a' },
  { label: '应急物资', icon: 'shield', path: '/supplies', bg: '#fff4e8', fg: '#ea580c' },
  { label: '历史案例', icon: 'layers', path: '/cases', bg: '#f3efff', fg: '#7c3aed' },
  { label: '在线答题', icon: 'clipboard', path: '/quiz', bg: '#eaf2ff', fg: '#1d5fe0' },
  { label: '线下活动', icon: 'calendar', path: '/activities', bg: '#fff0f3', fg: '#db2777' },
  { label: '意见反馈', icon: 'message', path: '/feedback', bg: '#f0f4f9', fg: '#475569' },
]

const disasterStyles = [
  { '--d-bg': '#eaf2ff', '--d-fg': '#1d5fe0' },
  { '--d-bg': '#e8f7ff', '--d-fg': '#0284c7' },
  { '--d-bg': '#eafaf0', '--d-fg': '#16a34a' },
  { '--d-bg': '#fff4e8', '--d-fg': '#ea580c' },
  { '--d-bg': '#f3efff', '--d-fg': '#7c3aed' },
  { '--d-bg': '#fff0f3', '--d-fg': '#db2777' },
]

function disasterStyle(index: number) {
  return disasterStyles[index % disasterStyles.length]
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [homeData, newsData, columnData] = await Promise.all([
      api.publicHome(),
      api.publicNews({ page: 1, page_size: 3 }).catch(() => null),
      api.publicPromoColumns().catch(() => [] as PromoColumnItem[]),
    ])
    home.value = homeData
    news.value = newsData?.items || []
    columns.value = columnData || []
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
}

function submitSearch() {
  const q = keyword.value.trim()
  if (!q) {
    navigate('/contents')
    return
  }
  navigate('/contents', { keyword: q })
}

function openBanner(linkUrl?: string | null) {
  if (!linkUrl) return
  const value = linkUrl.trim()
  if (value.startsWith('#/')) navigate(value.replace(/^#/, ''))
  else if (value.startsWith('/')) navigate(value)
  else window.open(value, '_blank', 'noopener')
}

function openContent(id: number) {
  navigate(`/contents/${id}`)
}

onMounted(load)
</script>

<template>
  <div class="h5-page h5-home-page">
    <section class="h5-hero">
      <div class="h5-hero__art" aria-hidden="true">
        <span class="h5-hero__ring h5-hero__ring--1" />
        <span class="h5-hero__ring h5-hero__ring--2" />
        <span class="h5-hero__ring h5-hero__ring--3" />
        <span class="h5-hero__shield"><UiIcon name="shield" :size="58" :stroke-width="1.3" /></span>
        <i class="h5-hero__dot h5-hero__dot--1" />
        <i class="h5-hero__dot h5-hero__dot--2" />
        <i class="h5-hero__dot h5-hero__dot--3" />
      </div>
      <div class="h5-hero__content">
        <p class="h5-hero__eyebrow">防灾减灾 · 科普同行</p>
        <h1 class="h5-hero__title">掌握避险知识<br />守护生命安全</h1>
        <p class="h5-hero__desc">权威自然灾害科普、避险自救指南、避难场所查询与在线答题，关键时刻多一份从容。</p>
        <form class="h5-hero__search" @submit.prevent="submitSearch">
          <input v-model="keyword" placeholder="搜索科普知识、避险指南…" aria-label="搜索科普内容" />
          <button type="submit"><UiIcon name="search" :size="16" />搜索</button>
        </form>
        <div class="h5-hero__pills">
          <span class="h5-hero__pill"><UiIcon name="book" :size="13" />权威科普</span>
          <span class="h5-hero__pill"><UiIcon name="pin" :size="13" />附近避难场所</span>
          <span class="h5-hero__pill"><UiIcon name="clipboard" :size="13" />在线答题</span>
        </div>
      </div>
    </section>

    <section class="h5-card h5-card--pad h5-quick-card">
      <div class="h5-quick-grid">
        <button
          v-for="item in quickItems"
          :key="item.path"
          type="button"
          class="h5-quick-item"
          @click="navigate(item.path)"
        >
          <span class="h5-quick-item__icon" :style="{ '--quick-bg': item.bg, '--quick-fg': item.fg }">
            <UiIcon :name="item.icon" :size="21" />
          </span>
          <span>{{ item.label }}</span>
        </button>
      </div>
    </section>

    <div v-if="loading" class="h5-card h5-card--pad">
      <H5Loading :rows="4" cover />
    </div>
    <div v-else-if="error" class="h5-card h5-card--pad">
      <div class="h5-form-error">{{ error }}</div>
      <button type="button" class="h5-btn h5-btn--secondary h5-btn--sm" style="margin-top: 12px" @click="load">重新加载</button>
    </div>

    <template v-else-if="home">
      <section v-if="home.banners.length" class="h5-section h5-home-banners">
        <div class="h5-banners" :class="{ 'h5-banners--single': home.banners.length === 1 }">
          <button
            v-for="banner in home.banners"
            :key="banner.id"
            type="button"
            class="h5-banner"
            :class="{ 'h5-banner--single': home.banners.length === 1 }"
            @click="openBanner(banner.link_url)"
          >
            <img v-if="banner.image_url" :src="banner.image_url" :alt="banner.title" />
            <div v-else class="h5-banner__fallback">{{ banner.title }}</div>
            <div class="h5-banner__shade" />
            <span class="h5-banner__title">{{ banner.title }}</span>
          </button>
        </div>
      </section>

      <div class="h5-home-columns">
        <div class="h5-home-main">
          <section v-if="home.disasters.length" class="h5-section">
            <div class="h5-section-head">
              <h2 class="h5-section-title">按灾种浏览</h2>
              <button type="button" class="h5-section-more" @click="navigate('/contents')">
                全部科普 <UiIcon name="chevron-right" :size="13" />
              </button>
            </div>
            <div class="h5-disaster-grid">
              <button
                v-for="(d, index) in home.disasters"
                :key="d.id"
                type="button"
                class="h5-disaster-card"
                @click="navigate('/contents', { disaster_id: d.id })"
              >
                <span class="h5-disaster-card__icon" :style="disasterStyle(index)">
                  <UiIcon name="layers" :size="19" />
                </span>
                <strong class="h5-disaster-card__name">{{ d.name }}</strong>
                <p class="h5-disaster-card__desc">{{ d.summary || '查看相关科普内容' }}</p>
              </button>
            </div>
          </section>

          <section class="h5-section">
            <div class="h5-section-head">
              <h2 class="h5-section-title">推荐科普</h2>
              <button type="button" class="h5-section-more" @click="navigate('/contents')">
                查看更多 <UiIcon name="chevron-right" :size="13" />
              </button>
            </div>
            <div v-if="home.recommended_contents.length" class="h5-content-grid h5-home-content-grid">
              <H5ContentCard
                v-for="item in home.recommended_contents"
                :key="item.id"
                :item="item"
                @open="openContent(item.id)"
              />
            </div>
            <div v-else class="h5-card">
              <H5Empty title="暂无推荐内容" description="科普内容发布后将在此展示。" icon="book" />
            </div>
          </section>
        </div>

        <aside class="h5-home-side">
          <section v-if="home.recent_activities.length" class="h5-section">
            <div class="h5-section-head">
              <h2 class="h5-section-title">近期活动</h2>
              <button type="button" class="h5-section-more" @click="navigate('/activities')">
                全部活动 <UiIcon name="chevron-right" :size="13" />
              </button>
            </div>
            <div class="h5-list">
              <button
                v-for="activity in home.recent_activities"
                :key="activity.id"
                type="button"
                class="h5-row"
                @click="navigate(`/activities/${activity.id}`)"
              >
                <span class="h5-row__icon" style="background: #fff4e8; color: #ea580c">
                  <UiIcon name="calendar" :size="19" />
                </span>
                <span class="h5-row__body">
                  <span class="h5-row__title">{{ activity.title }}</span>
                  <span class="h5-row__sub">
                    {{ activity.location || '线下活动' }} · {{ formatDateTime(activity.start_at) }}
                  </span>
                </span>
                <UiIcon name="chevron-right" :size="15" class="h5-row__arrow" />
              </button>
            </div>
          </section>

          <section v-if="news.length" class="h5-section">
            <div class="h5-section-head">
              <h2 class="h5-section-title">最新资讯</h2>
              <button type="button" class="h5-section-more" @click="navigate('/news')">
                更多资讯 <UiIcon name="chevron-right" :size="13" />
              </button>
            </div>
            <div class="h5-list">
              <button
                v-for="item in news"
                :key="item.id"
                type="button"
                class="h5-news-card"
                @click="navigate('/news')"
              >
                <div class="h5-news-card__cover">
                  <img v-if="item.cover_url" :src="item.cover_url" :alt="item.title" loading="lazy" />
                  <UiIcon v-else name="file" :size="26" :stroke-width="1.4" />
                </div>
                <div>
                  <h3 class="h5-news-card__title">{{ item.title }}</h3>
                  <p v-if="item.summary" class="h5-news-card__summary">{{ item.summary }}</p>
                  <div class="h5-content-card__meta">
                    <span class="h5-badge is-blue">{{ newsCategoryLabel(item.category) }}</span>
                    <span>{{ formatDateTime(item.published_at || item.created_at) }}</span>
                  </div>
                </div>
              </button>
            </div>
          </section>

          <section v-if="columns.length" class="h5-section">
            <div class="h5-section-head">
              <h2 class="h5-section-title">专题栏目</h2>
            </div>
            <div class="h5-chips">
              <button
                v-for="col in columns"
                :key="col.id"
                type="button"
                class="h5-chip"
                @click="openBanner(col.link_url)"
              >
                <UiIcon name="layers" :size="13" />{{ col.name }}
              </button>
            </div>
          </section>
        </aside>
      </div>
    </template>
  </div>
</template>
