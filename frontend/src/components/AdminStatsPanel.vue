<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api } from '../api/client'
import { toast } from '../composables/useToast'
import { statusLabel } from '../utils/admin'
import UiAlert from './ui/UiAlert.vue'
import UiButton from './ui/UiButton.vue'
import UiEmpty from './ui/UiEmpty.vue'
import UiIcon from './ui/UiIcon.vue'
import UiPageHeader from './ui/UiPageHeader.vue'
import UiSkeleton from './ui/UiSkeleton.vue'
import UiTrendChart from './ui/UiTrendChart.vue'

type Row = Record<string, any>

interface TrendPoint {
  label: string
  value: number
}

interface BarRow {
  label: string
  value: number
  hint?: string
  tone?: string
}

interface StatusRow extends BarRow {
  key: string
  percent: number
  tone: string
}

const loading = ref(false)
const error = ref('')
const overview = ref<Row>({})
const contents = ref<Row>({})
const quiz = ref<Row>({})
const places = ref<Row>({})
const access = ref<Row>({})
const promotion = ref<Row>({})
const days = ref(14)
const periodPresets = [7, 14, 30, 90]

const toneMap: Record<string, string> = {
  published: 'green',
  open: 'green',
  resolved: 'green',
  active: 'green',
  pending_review: 'blue',
  processing: 'blue',
  draft: 'gray',
  offline: 'gray',
  closed: 'gray',
  rejected: 'red',
  disabled: 'red',
  pending: 'amber',
  full: 'amber',
  ended: 'gray',
}

const eventLabels: Record<string, string> = {
  view: '浏览',
  click: '点击',
  share: '分享',
  exposure: '曝光',
}

const targetLabels: Record<string, string> = {
  banner: '轮播图',
  content: '科普内容',
  place: '避难场所',
  activity: '线下活动',
  column: '宣传栏目',
  quiz: '答题活动',
}

function entries(obj: Row | null | undefined): [string, any][] {
  return Object.entries(obj || {})
}

function num(value: any): number {
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : 0
}

function text(value: any): string {
  if (value === null || value === undefined) return '-'
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

function pad2(value: number): string {
  return String(value).padStart(2, '0')
}

function dayKey(date: Date): string {
  return `${date.getUTCFullYear()}-${pad2(date.getUTCMonth() + 1)}-${pad2(date.getUTCDate())}`
}

function fillTrend(rows: Row[] | undefined, dayCount: number): TrendPoint[] {
  const map = new Map<string, number>()
  for (const row of rows || []) {
    map.set(String(row.date || '').slice(0, 10), num(row.count))
  }
  const points: TrendPoint[] = []
  const today = Date.now()
  for (let offset = dayCount - 1; offset >= 0; offset -= 1) {
    const key = dayKey(new Date(today - offset * 86400000))
    points.push({ label: key.slice(5), value: map.get(key) || 0 })
  }
  return points
}

function percent(value: number, total: number): number {
  if (!total) return 0
  return Math.round((value / total) * 100)
}

function barWidth(value: number, max: number): string {
  if (max <= 0 || value <= 0) return '0%'
  return `${Math.max(5, Math.round((value / max) * 100))}%`
}

function maxValue(rows: BarRow[]): number {
  return Math.max(1, ...rows.map((row) => row.value))
}

function formatDurationMs(value: any): string {
  const ms = num(value)
  if (ms <= 0) return '0 ms'
  if (ms < 1000) return `${Math.round(ms)} ms`
  return `${(ms / 1000).toFixed(1)} s`
}

const passRate = computed(() => percent(num(quiz.value.pass_count), num(quiz.value.attempt_count)))

const overviewCards = computed(() => {
  const o = overview.value || {}
  return [
    {
      label: '内容总数',
      value: num(o.content_total),
      hint: `已发布 ${num(o.content_published)} · 待审核 ${num(o.content_pending)}`,
      icon: 'book',
      tone: 'blue',
    },
    {
      label: '注册用户',
      value: num(o.user_total),
      hint: '公众端累计注册用户',
      icon: 'users',
      tone: 'green',
    },
    {
      label: '答题次数',
      value: num(o.quiz_attempt_total),
      hint: `通过率 ${passRate.value}% · 平均 ${text(quiz.value.average_score ?? 0)} 分`,
      icon: 'clipboard',
      tone: 'violet',
    },
    {
      label: '意见反馈',
      value: num(o.feedback_total),
      hint: `待处理 ${num(o.feedback_pending)} 条`,
      icon: 'message',
      tone: 'orange',
    },
    {
      label: '避难场所',
      value: num(o.place_total),
      hint: `已发布 ${num(o.place_published)} · 开放 ${num(o.place_open)}`,
      icon: 'pin',
      tone: 'teal',
    },
    {
      label: '题库题目',
      value: num(o.question_total),
      hint: `${num(o.exam_total)} 份试卷 · ${num(o.quiz_activity_total)} 个答题活动`,
      icon: 'layers',
      tone: 'indigo',
    },
  ]
})

const todoItems = computed(() => [
  { label: '内容待审核', value: num(overview.value.content_pending), icon: 'book' },
  { label: '场所待审核', value: num(overview.value.place_pending), icon: 'pin' },
  { label: '反馈待处理', value: num(overview.value.feedback_pending), icon: 'message' },
])

const todoTotal = computed(() => todoItems.value.reduce((sum, item) => sum + item.value, 0))

const contentStatusRows = computed<StatusRow[]>(() => {
  const total = num(contents.value.total)
  return entries(contents.value.by_status)
    .map(([key, value]) => ({
      key,
      label: statusLabel(key),
      value: num(value),
      tone: toneMap[key] || 'gray',
      percent: percent(num(value), total),
    }))
    .sort((a, b) => b.value - a.value)
})

const contentDisasterRows = computed<BarRow[]>(() =>
  ((contents.value.by_disaster || []) as Row[])
    .map((item) => ({
      label: item.disaster_name || `灾种 #${item.disaster_id}`,
      value: num(item.count),
      hint: `已发布 ${num(item.published)}`,
      tone: 'blue',
    }))
    .sort((a, b) => b.value - a.value),
)

const contentCategoryRows = computed<BarRow[]>(() =>
  ((contents.value.by_category || []) as Row[])
    .map((item) => ({
      label: item.category_name || `分类 #${item.category_id}`,
      value: num(item.count),
      tone: 'violet',
    }))
    .sort((a, b) => b.value - a.value),
)

const contentDisasterMax = computed(() => maxValue(contentDisasterRows.value))
const contentCategoryMax = computed(() => maxValue(contentCategoryRows.value))
const contentTrend = computed<TrendPoint[]>(() => fillTrend(contents.value.by_date, 14))

const quizQuestionRows = computed(() =>
  ((quiz.value.questions || []) as Row[])
    .map((item, index) => {
      const stem = String(item.stem || '').trim()
      return {
        key: `${item.question_id ?? index}-${index}`,
        label: stem ? (stem.length > 34 ? `${stem.slice(0, 34)}…` : stem) : `题目 #${item.question_id ?? index + 1}`,
        total: num(item.total),
        correct: num(item.correct),
        accuracy: Math.round(num(item.accuracy) * 1000) / 10,
      }
    })
    .sort((a, b) => b.total - a.total),
)

const placeStatusRows = computed<BarRow[]>(() =>
  entries(places.value.by_status).map(([key, value]) => ({
    label: statusLabel(key),
    value: num(value),
    tone: toneMap[key] || 'gray',
  })),
)

const placeOperationRows = computed<BarRow[]>(() =>
  entries(places.value.by_operation_status).map(([key, value]) => ({
    label: statusLabel(key),
    value: num(value),
    tone: toneMap[key] || 'gray',
  })),
)

const placeDisasterRows = computed<BarRow[]>(() =>
  ((places.value.by_disaster || []) as Row[])
    .map((item) => ({
      label: item.disaster_name || `灾种 #${item.disaster_id}`,
      value: num(item.count),
      tone: 'green',
    }))
    .sort((a, b) => b.value - a.value),
)

const placeCategoryRows = computed<BarRow[]>(() =>
  ((places.value.by_category || []) as Row[])
    .map((item) => ({
      label: item.category_name || `分类 #${item.category_id}`,
      value: num(item.count),
      tone: 'teal',
    }))
    .sort((a, b) => b.value - a.value),
)

const placeStatusMax = computed(() => maxValue(placeStatusRows.value))
const placeOperationMax = computed(() => maxValue(placeOperationRows.value))
const placeDisasterMax = computed(() => maxValue(placeDisasterRows.value))
const placeCategoryMax = computed(() => maxValue(placeCategoryRows.value))

const accessTrend = computed<TrendPoint[]>(() => fillTrend(access.value.daily, days.value))
const accessPageRows = computed<BarRow[]>(() =>
  ((access.value.by_page || []) as Row[])
    .map((item) => ({ label: item.page || '未知页面', value: num(item.count), tone: 'green' }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 6),
)
const accessSourceRows = computed<BarRow[]>(() =>
  ((access.value.by_source || []) as Row[])
    .map((item) => ({ label: item.source || '直接访问', value: num(item.count), tone: 'teal' }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 6),
)
const accessPageMax = computed(() => maxValue(accessPageRows.value))
const accessSourceMax = computed(() => maxValue(accessSourceRows.value))

const promotionTrend = computed<TrendPoint[]>(() => fillTrend(promotion.value.daily, days.value))
const promotionEventRows = computed<BarRow[]>(() =>
  ((promotion.value.by_event_type || []) as Row[])
    .map((item) => ({
      label: eventLabels[item.event_type] || item.event_type || '未知事件',
      value: num(item.count),
      tone: 'orange',
    }))
    .sort((a, b) => b.value - a.value),
)
const promotionTargetRows = computed<BarRow[]>(() =>
  ((promotion.value.by_target || []) as Row[])
    .map((item) => ({
      label: `${targetLabels[item.target_type] || item.target_type || '目标'} #${item.target_id ?? '-'}`,
      value: num(item.count),
      tone: 'violet',
    }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 6),
)
const promotionEventMax = computed(() => maxValue(promotionEventRows.value))
const promotionTargetMax = computed(() => maxValue(promotionTargetRows.value))

async function run(task: () => Promise<void>) {
  loading.value = true
  error.value = ''
  try {
    await task()
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
}

async function load() {
  await run(async () => {
    const [o, c, q, p, a, pr] = await Promise.all([
      api.statisticsOverview(),
      api.statisticsContents(),
      api.statisticsQuiz(),
      api.statisticsPlaces(),
      api.statisticsAccess(days.value),
      api.promotionStats(days.value),
    ])
    overview.value = o
    contents.value = c
    quiz.value = q
    places.value = p
    access.value = a
    promotion.value = pr
  })
}

async function selectDays(value: number) {
  if (days.value === value) return
  days.value = value
  await run(async () => {
    const [a, pr] = await Promise.all([api.statisticsAccess(days.value), api.promotionStats(days.value)])
    access.value = a
    promotion.value = pr
  })
}

async function exportReport(format: 'csv' | 'xlsx') {
  await run(async () => {
    await api.exportStatistics(format)
    toast.success(`已导出 ${format.toUpperCase()} 报表`)
  })
}

onMounted(load)
</script>

<template>
  <section class="panel dash-panel">
    <UiPageHeader title="数据看板" description="实时掌握内容运营、答题互动、场所服务与访问宣传情况。">
      <template #actions>
        <div class="period-switch" role="group" aria-label="统计周期">
          <button
            v-for="preset in periodPresets"
            :key="preset"
            type="button"
            :class="{ active: days === preset }"
            @click="selectDays(preset)"
          >
            近 {{ preset }} 天
          </button>
        </div>
        <UiButton icon="refresh" :loading="loading" @click="load">刷新</UiButton>
        <UiButton size="sm" icon="download" :loading="loading" @click="exportReport('csv')">CSV</UiButton>
        <UiButton size="sm" icon="download" :loading="loading" @click="exportReport('xlsx')">XLSX</UiButton>
      </template>
    </UiPageHeader>

    <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
    <UiSkeleton v-if="loading && !overview.content_total && !overview.user_total" :rows="12" />

    <template v-else>
      <div class="dash-kpis">
        <div v-for="card in overviewCards" :key="card.label" class="dash-kpi" :class="`tone-${card.tone}`">
          <div class="dash-kpi__head">
            <span class="dash-kpi__icon"><UiIcon :name="card.icon" :size="19" /></span>
            <span class="dash-kpi__label">{{ card.label }}</span>
          </div>
          <strong class="dash-kpi__value">{{ card.value }}</strong>
          <span class="dash-kpi__hint">{{ card.hint }}</span>
        </div>
      </div>

      <div class="dash-todo" :class="{ 'is-clear': todoTotal === 0 }">
        <span class="dash-todo__label">
          <UiIcon :name="todoTotal === 0 ? 'check' : 'alert'" :size="15" />
          {{ todoTotal === 0 ? '当前没有待审核或待处理事项' : `有 ${todoTotal} 项运营待办` }}
        </span>
        <div v-if="todoTotal > 0" class="dash-todo__items">
          <span v-for="item in todoItems.filter((it) => it.value > 0)" :key="item.label" class="dash-todo__item">
            <UiIcon :name="item.icon" :size="13" />{{ item.label }} <strong>{{ item.value }}</strong>
          </span>
        </div>
      </div>

      <div class="dash-grid">
        <section class="ui-card">
          <header class="ui-card__head">
            <div>
              <h2 class="ui-card__title">访问统计（近 {{ days }} 天）</h2>
              <p class="ui-card__desc">访问趋势、平均停留时长与来源分布</p>
            </div>
            <div class="mini-stats">
              <span>访问次数 <strong>{{ text(access.total) }}</strong></span>
              <span>平均时长 <strong>{{ formatDurationMs(access.avg_duration_ms) }}</strong></span>
            </div>
          </header>
          <div class="ui-card__body ui-stack">
            <div class="dash-chart-block">
              <div class="dash-block-head">
                <h3>访问趋势</h3>
                <span>单位：次</span>
              </div>
              <UiTrendChart :points="accessTrend" color="green" unit=" 次" />
            </div>
            <div class="stat-columns stat-columns--2">
              <div class="stat-block">
                <h3>页面分布</h3>
                <div v-if="accessPageRows.length" class="bar-list">
                  <div v-for="row in accessPageRows" :key="row.label" class="bar-row">
                    <span class="bar-label" :title="row.label">{{ row.label }}</span>
                    <div class="bar-track"><span class="bar-fill is-green" :style="{ width: barWidth(row.value, accessPageMax) }" /></div>
                    <strong class="bar-value">{{ row.value }}</strong>
                  </div>
                </div>
                <p v-else class="stat-empty">暂无访问数据</p>
              </div>
              <div class="stat-block">
                <h3>来源分布</h3>
                <div v-if="accessSourceRows.length" class="bar-list">
                  <div v-for="row in accessSourceRows" :key="row.label" class="bar-row">
                    <span class="bar-label" :title="row.label">{{ row.label }}</span>
                    <div class="bar-track"><span class="bar-fill is-teal" :style="{ width: barWidth(row.value, accessSourceMax) }" /></div>
                    <strong class="bar-value">{{ row.value }}</strong>
                  </div>
                </div>
                <p v-else class="stat-empty">暂无访问数据</p>
              </div>
            </div>
          </div>
        </section>

        <section class="ui-card">
          <header class="ui-card__head">
            <div>
              <h2 class="ui-card__title">宣传效果（近 {{ days }} 天）</h2>
              <p class="ui-card__desc">宣传触达趋势、事件类型与目标分布</p>
            </div>
            <div class="mini-stats"><span>事件总数 <strong>{{ text(promotion.total) }}</strong></span></div>
          </header>
          <div class="ui-card__body ui-stack">
            <div class="dash-chart-block">
              <div class="dash-block-head">
                <h3>宣传事件趋势</h3>
                <span>单位：次</span>
              </div>
              <UiTrendChart :points="promotionTrend" color="orange" unit=" 次" />
            </div>
            <div class="stat-columns stat-columns--2">
              <div class="stat-block">
                <h3>事件类型</h3>
                <div v-if="promotionEventRows.length" class="bar-list">
                  <div v-for="row in promotionEventRows" :key="row.label" class="bar-row">
                    <span class="bar-label">{{ row.label }}</span>
                    <div class="bar-track"><span class="bar-fill is-orange" :style="{ width: barWidth(row.value, promotionEventMax) }" /></div>
                    <strong class="bar-value">{{ row.value }}</strong>
                  </div>
                </div>
                <p v-else class="stat-empty">暂无宣传数据</p>
              </div>
              <div class="stat-block">
                <h3>目标分布</h3>
                <div v-if="promotionTargetRows.length" class="bar-list">
                  <div v-for="row in promotionTargetRows" :key="row.label" class="bar-row">
                    <span class="bar-label" :title="row.label">{{ row.label }}</span>
                    <div class="bar-track"><span class="bar-fill is-violet" :style="{ width: barWidth(row.value, promotionTargetMax) }" /></div>
                    <strong class="bar-value">{{ row.value }}</strong>
                  </div>
                </div>
                <p v-else class="stat-empty">暂无宣传数据</p>
              </div>
            </div>
          </div>
        </section>
      </div>

      <section class="ui-card">
        <header class="ui-card__head">
          <div>
            <h2 class="ui-card__title">内容与学习</h2>
            <p class="ui-card__desc">内容发布、浏览学习与灾种分类分布</p>
          </div>
          <div class="mini-stats">
            <span>内容总数 <strong>{{ text(contents.total) }}</strong></span>
            <span>总浏览 <strong>{{ text(contents.total_views) }}</strong></span>
            <span>总学习 <strong>{{ text(contents.total_learns) }}</strong></span>
          </div>
        </header>
        <div class="dash-content-top">
          <div class="dash-chart-block">
            <div class="dash-block-head">
              <h3>近 14 天内容新增</h3>
              <span>单位：篇</span>
            </div>
            <UiTrendChart :points="contentTrend" color="primary" unit=" 篇" />
          </div>
          <div class="stat-block">
            <div class="dash-block-head">
              <h3>内容状态</h3>
              <span>共 {{ contentStatusRows.length }} 种状态</span>
            </div>
            <div v-if="contentStatusRows.length" class="status-tiles">
              <div
                v-for="row in contentStatusRows"
                :key="row.key"
                class="status-tile"
                :class="`is-${row.tone}`"
              >
                <span class="status-dot" />
                <div class="status-tile__body">
                  <span>{{ row.label }}</span>
                  <strong>{{ row.value }}</strong>
                </div>
                <small>{{ row.percent }}%</small>
              </div>
            </div>
            <p v-else class="stat-empty">暂无内容数据</p>
          </div>
        </div>
        <div class="dash-content-bottom">
          <div class="stat-block">
            <div class="dash-block-head">
              <h3>灾种分布</h3>
              <span>{{ contentDisasterRows.length }} 个灾种</span>
            </div>
            <div v-if="contentDisasterRows.length" class="bar-list">
              <div v-for="row in contentDisasterRows" :key="row.label" class="bar-row">
                <span class="bar-label" :title="row.label">{{ row.label }}</span>
                <div class="bar-track"><span class="bar-fill is-blue" :style="{ width: barWidth(row.value, contentDisasterMax) }" /></div>
                <strong class="bar-value">{{ row.value }}<small> · {{ row.hint }}</small></strong>
              </div>
            </div>
            <p v-else class="stat-empty">暂无数据</p>
          </div>
          <div class="stat-block">
            <div class="dash-block-head">
              <h3>分类分布</h3>
              <span>{{ contentCategoryRows.length }} 个分类</span>
            </div>
            <div v-if="contentCategoryRows.length" class="bar-list">
              <div v-for="row in contentCategoryRows" :key="row.label" class="bar-row">
                <span class="bar-label" :title="row.label">{{ row.label }}</span>
                <div class="bar-track"><span class="bar-fill is-violet" :style="{ width: barWidth(row.value, contentCategoryMax) }" /></div>
                <strong class="bar-value">{{ row.value }}</strong>
              </div>
            </div>
            <p v-else class="stat-empty">暂无数据</p>
          </div>
        </div>
      </section>

      <div class="dash-grid">
        <section class="ui-card">
          <header class="ui-card__head">
            <div>
              <h2 class="ui-card__title">答题互动</h2>
              <p class="ui-card__desc">答题参与、通过情况与逐题正确率</p>
            </div>
            <div class="mini-stats">
              <span>答题次数 <strong>{{ text(quiz.attempt_count) }}</strong></span>
              <span>参与人数 <strong>{{ text(quiz.participant_count) }}</strong></span>
            </div>
          </header>
          <div class="ui-card__body ui-stack">
            <div class="quiz-summary">
              <div
                class="dash-ring"
                :style="{ background: `conic-gradient(#3b82f6 ${passRate * 3.6}deg, var(--c-panel-3) 0deg)` }"
              >
                <div class="dash-ring__inner">
                  <strong>{{ passRate }}%</strong>
                  <span>通过率</span>
                </div>
              </div>
              <div class="quiz-stats">
                <div class="quiz-stat"><span>已提交</span><strong>{{ text(quiz.completed_count) }}</strong></div>
                <div class="quiz-stat"><span>平均分</span><strong>{{ text(quiz.average_score) }}</strong></div>
                <div class="quiz-stat"><span>通过次数</span><strong>{{ text(quiz.pass_count) }}</strong></div>
                <div class="quiz-stat"><span>参与人数</span><strong>{{ text(quiz.participant_count) }}</strong></div>
              </div>
            </div>
            <div class="stat-block">
              <div class="dash-block-head">
                <h3>题目正确率</h3>
                <span>{{ quizQuestionRows.length }} 道题有作答记录</span>
              </div>
              <div v-if="quizQuestionRows.length" class="ui-table-wrap">
                <table class="ui-table dash-question-table">
                  <thead>
                    <tr><th>题目</th><th class="num">作答</th><th class="num">答对</th><th>正确率</th></tr>
                  </thead>
                  <tbody>
                    <tr v-for="item in quizQuestionRows" :key="item.key">
                      <td><span class="question-stem" :title="item.label">{{ item.label }}</span></td>
                      <td class="num">{{ item.total }}</td>
                      <td class="num">{{ item.correct }}</td>
                      <td>
                        <div class="accuracy-cell">
                          <div class="bar-track bar-track--sm">
                            <span
                              class="bar-fill"
                              :class="item.accuracy >= 80 ? 'is-green' : item.accuracy >= 60 ? 'is-amber' : 'is-red'"
                              :style="{ width: `${Math.max(item.accuracy > 0 ? 5 : 0, item.accuracy)}%` }"
                            />
                          </div>
                          <strong class="num">{{ item.accuracy }}%</strong>
                        </div>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <UiEmpty v-else title="暂无答题数据" description="公众提交答题后此处将显示逐题统计。" icon="clipboard" />
            </div>
          </div>
        </section>

        <section class="ui-card">
          <header class="ui-card__head">
            <div>
              <h2 class="ui-card__title">避难场所分布</h2>
              <p class="ui-card__desc">场所审核、开放状态与灾种分类分布</p>
            </div>
            <div class="mini-stats"><span>场所总数 <strong>{{ text(places.total) }}</strong></span></div>
          </header>
          <div class="ui-card__body ui-stack">
            <div class="stat-columns stat-columns--2">
              <div class="stat-block">
                <h3>审核状态</h3>
                <div v-if="placeStatusRows.length" class="bar-list">
                  <div v-for="row in placeStatusRows" :key="row.label" class="bar-row">
                    <span class="bar-label">{{ row.label }}</span>
                    <div class="bar-track"><span class="bar-fill is-blue" :style="{ width: barWidth(row.value, placeStatusMax) }" /></div>
                    <strong class="bar-value">{{ row.value }}</strong>
                  </div>
                </div>
                <p v-else class="stat-empty">暂无数据</p>
              </div>
              <div class="stat-block">
                <h3>开放状态</h3>
                <div v-if="placeOperationRows.length" class="bar-list">
                  <div v-for="row in placeOperationRows" :key="row.label" class="bar-row">
                    <span class="bar-label">{{ row.label }}</span>
                    <div class="bar-track"><span class="bar-fill is-green" :style="{ width: barWidth(row.value, placeOperationMax) }" /></div>
                    <strong class="bar-value">{{ row.value }}</strong>
                  </div>
                </div>
                <p v-else class="stat-empty">暂无数据</p>
              </div>
            </div>
            <div class="stat-columns stat-columns--2">
              <div class="stat-block">
                <h3>灾种分布</h3>
                <div v-if="placeDisasterRows.length" class="bar-list">
                  <div v-for="row in placeDisasterRows" :key="row.label" class="bar-row">
                    <span class="bar-label">{{ row.label }}</span>
                    <div class="bar-track"><span class="bar-fill is-teal" :style="{ width: barWidth(row.value, placeDisasterMax) }" /></div>
                    <strong class="bar-value">{{ row.value }}</strong>
                  </div>
                </div>
                <p v-else class="stat-empty">暂无数据</p>
              </div>
              <div class="stat-block">
                <h3>场所分类</h3>
                <div v-if="placeCategoryRows.length" class="bar-list">
                  <div v-for="row in placeCategoryRows" :key="row.label" class="bar-row">
                    <span class="bar-label">{{ row.label }}</span>
                    <div class="bar-track"><span class="bar-fill is-violet" :style="{ width: barWidth(row.value, placeCategoryMax) }" /></div>
                    <strong class="bar-value">{{ row.value }}</strong>
                  </div>
                </div>
                <p v-else class="stat-empty">暂无数据</p>
              </div>
            </div>
          </div>
        </section>
      </div>
    </template>
  </section>
</template>

<style scoped>
.dash-panel { min-width: 0; }
.period-switch {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 3px;
  border: 1px solid var(--c-border);
  border-radius: 9px;
  background: var(--c-panel-2);
}
.period-switch button {
  padding: 6px 10px;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: var(--c-text-2);
  font-family: inherit;
  font-size: 12px;
  line-height: 1.2;
  white-space: nowrap;
  cursor: pointer;
  transition: background var(--t-fast), color var(--t-fast);
}
.period-switch button:hover { color: var(--c-text); }
.period-switch button.active {
  background: var(--c-panel);
  color: var(--c-primary);
  font-weight: 600;
  box-shadow: var(--shadow-1);
}

.dash-kpis {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(178px, 1fr));
  gap: 14px;
}
.dash-kpi {
  --kpi-color: var(--c-primary);
  --kpi-soft: var(--c-primary-weak);
  display: grid;
  gap: 6px;
  padding: 16px 18px;
  border: 1px solid var(--c-border);
  border-radius: 12px;
  background: var(--c-panel);
  box-shadow: var(--shadow-1);
  min-width: 0;
}
.dash-kpi.tone-green { --kpi-color: #16a34a; --kpi-soft: rgba(22, 163, 74, 0.12); }
.dash-kpi.tone-violet { --kpi-color: #7c3aed; --kpi-soft: rgba(124, 58, 237, 0.12); }
.dash-kpi.tone-orange { --kpi-color: #d97706; --kpi-soft: rgba(217, 119, 6, 0.13); }
.dash-kpi.tone-teal { --kpi-color: #0d9488; --kpi-soft: rgba(13, 148, 136, 0.12); }
.dash-kpi.tone-indigo { --kpi-color: #4f46e5; --kpi-soft: rgba(79, 70, 229, 0.12); }
.dash-kpi__head {
  display: flex;
  align-items: center;
  gap: 9px;
}
.dash-kpi__icon {
  width: 34px;
  height: 34px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 9px;
  background: var(--kpi-soft);
  color: var(--kpi-color);
}
.dash-kpi__label { color: var(--c-text-2); font-size: 12.5px; font-weight: 550; }
.dash-kpi__value {
  color: var(--c-text);
  font-size: 26px;
  font-weight: 680;
  line-height: 1.15;
  font-variant-numeric: tabular-nums;
}
.dash-kpi__hint {
  color: var(--c-text-3);
  font-size: 11.5px;
  line-height: 1.45;
}

.dash-todo {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 10px 14px;
  border: 1px solid rgba(217, 119, 6, 0.24);
  border-radius: 10px;
  background: rgba(245, 158, 11, 0.08);
  color: #b45309;
  font-size: 12.5px;
}
.dash-todo.is-clear {
  border-color: rgba(22, 163, 74, 0.22);
  background: rgba(22, 163, 74, 0.07);
  color: #15803d;
}
.dash-todo__label { display: inline-flex; align-items: center; gap: 6px; font-weight: 600; }
.dash-todo__items { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.dash-todo__item {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 9px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.55);
  color: var(--c-text-2);
  font-size: 12px;
}
.dash-todo__item strong { color: var(--c-text); font-variant-numeric: tabular-nums; }

.mini-stats { display: flex; align-items: center; gap: 16px; flex-wrap: wrap; color: var(--c-text-2); font-size: 12px; }
.mini-stats span { display: inline-flex; align-items: baseline; gap: 5px; white-space: nowrap; }
.mini-stats strong { color: var(--c-text); font-size: 15px; font-weight: 650; font-variant-numeric: tabular-nums; }

.dash-content-top {
  display: grid;
  grid-template-columns: minmax(0, 1.55fr) minmax(260px, 1fr);
  gap: 20px;
  padding: 18px;
}
.dash-content-bottom {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 20px;
  padding: 18px;
  border-top: 1px solid var(--c-border);
}
.dash-chart-block { min-width: 0; }
.dash-block-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
}
.dash-block-head h3 {
  margin: 0;
  color: var(--c-text-2);
  font-size: 12.5px;
  font-weight: 600;
}
.dash-block-head span { color: var(--c-text-3); font-size: 11.5px; }

.status-tiles { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
.status-tile {
  --tone: #64748b;
  --tone-soft: rgba(100, 116, 139, 0.12);
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 8px;
  padding: 9px 10px;
  border: 1px solid var(--c-border);
  border-radius: 9px;
  background: var(--c-panel-2);
}
.status-tile.is-green { --tone: #16a34a; --tone-soft: rgba(22, 163, 74, 0.13); }
.status-tile.is-blue { --tone: #2563eb; --tone-soft: rgba(37, 99, 235, 0.12); }
.status-tile.is-amber { --tone: #d97706; --tone-soft: rgba(217, 119, 6, 0.13); }
.status-tile.is-red { --tone: #dc2626; --tone-soft: rgba(220, 38, 38, 0.12); }
.status-tile.is-gray { --tone: #64748b; --tone-soft: rgba(100, 116, 139, 0.12); }
.status-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: var(--tone);
  box-shadow: 0 0 0 3px var(--tone-soft);
}
.status-tile__body { display: grid; gap: 1px; min-width: 0; }
.status-tile__body span { color: var(--c-text-3); font-size: 11px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.status-tile__body strong { color: var(--c-text); font-size: 17px; line-height: 1.2; font-variant-numeric: tabular-nums; }
.status-tile small { color: var(--c-text-3); font-size: 11px; font-variant-numeric: tabular-nums; }

.bar-list { display: grid; gap: 8px; }
.bar-row {
  display: grid;
  grid-template-columns: minmax(64px, 96px) minmax(0, 1fr) auto;
  align-items: center;
  gap: 9px;
  font-size: 12px;
}
.bar-label {
  color: var(--c-text-2);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.bar-track {
  height: 8px;
  overflow: hidden;
  border-radius: 999px;
  background: var(--c-panel-3);
}
.bar-track--sm { height: 6px; flex: 1; }
.bar-fill {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--c-primary);
  transition: width 0.25s ease;
}
.bar-fill.is-blue { background: linear-gradient(90deg, #3b82f6, #60a5fa); }
.bar-fill.is-green { background: linear-gradient(90deg, #16a34a, #4ade80); }
.bar-fill.is-teal { background: linear-gradient(90deg, #0d9488, #2dd4bf); }
.bar-fill.is-violet { background: linear-gradient(90deg, #7c3aed, #a78bfa); }
.bar-fill.is-orange { background: linear-gradient(90deg, #d97706, #fbbf24); }
.bar-fill.is-amber { background: linear-gradient(90deg, #d97706, #fbbf24); }
.bar-fill.is-red { background: linear-gradient(90deg, #dc2626, #f87171); }
.bar-value {
  color: var(--c-text);
  font-weight: 600;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}
.bar-value small { color: var(--c-text-3); font-weight: 400; font-size: 11px; }

.stat-block { display: grid; gap: 9px; align-content: start; min-width: 0; }
.stat-block h3 { margin: 0; font-size: 12.5px; font-weight: 600; color: var(--c-text-2); }
.stat-empty { margin: 0; color: var(--c-text-3); font-size: 12.5px; }
.stat-columns { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px; }

.dash-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
  align-items: start;
}
.quiz-summary {
  display: flex;
  align-items: center;
  gap: 20px;
  flex-wrap: wrap;
}
.dash-ring {
  flex: none;
  width: 112px;
  height: 112px;
  display: grid;
  place-items: center;
  border-radius: 50%;
}
.dash-ring__inner {
  width: 82px;
  height: 82px;
  display: grid;
  place-items: center;
  align-content: center;
  gap: 2px;
  border-radius: 50%;
  background: var(--c-panel);
}
.dash-ring__inner strong { color: var(--c-text); font-size: 21px; font-weight: 680; line-height: 1.1; font-variant-numeric: tabular-nums; }
.dash-ring__inner span { color: var(--c-text-3); font-size: 11px; }
.quiz-stats {
  flex: 1;
  min-width: 180px;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}
.quiz-stat {
  display: grid;
  gap: 2px;
  padding: 10px 12px;
  border: 1px solid var(--c-border);
  border-radius: 9px;
  background: var(--c-panel-2);
}
.quiz-stat span { color: var(--c-text-3); font-size: 11.5px; }
.quiz-stat strong { color: var(--c-text); font-size: 17px; line-height: 1.2; font-variant-numeric: tabular-nums; }

.question-stem { display: inline-block; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.dash-question-table td { vertical-align: middle; }
.accuracy-cell { display: flex; align-items: center; gap: 8px; min-width: 110px; }
.accuracy-cell strong { min-width: 42px; text-align: right; color: var(--c-text); font-weight: 600; font-size: 12px; }
.num { font-variant-numeric: tabular-nums; }

@media (max-width: 1180px) {
  .dash-content-top { grid-template-columns: 1fr; }
}
@media (max-width: 960px) {
  .dash-grid,
  .dash-content-bottom,
  .stat-columns { grid-template-columns: 1fr; }
  .dash-content-top,
  .dash-content-bottom { padding: 14px; }
  .status-tiles { grid-template-columns: 1fr; }
}
</style>
