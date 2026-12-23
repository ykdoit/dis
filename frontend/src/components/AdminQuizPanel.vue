<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, type QuestionItem } from '../api/client'
import { useAdminNav } from '../composables/useAdminNav'
import { confirmDialog } from '../composables/useConfirm'
import { toast } from '../composables/useToast'
import {
  difficultyLabel,
  difficultyTone,
  formatDateTime,
  questionTypeLabel,
  questionTypeTone,
  statusLabel,
  statusTone,
} from '../utils/admin'
import UiAlert from './ui/UiAlert.vue'
import UiBadge from './ui/UiBadge.vue'
import UiButton from './ui/UiButton.vue'
import UiDrawer from './ui/UiDrawer.vue'
import UiEmpty from './ui/UiEmpty.vue'
import UiField from './ui/UiField.vue'
import UiIcon from './ui/UiIcon.vue'
import UiImageUpload from './ui/UiImageUpload.vue'
import UiPageHeader from './ui/UiPageHeader.vue'
import UiPagination from './ui/UiPagination.vue'
import UiSkeleton from './ui/UiSkeleton.vue'

type Row = Record<string, any>
type Sub = 'questions' | 'exams' | 'activities' | 'attempts' | 'rules'

interface QuestionOption {
  id: number
  key: string
  text: string
}

function defaultOptions(): QuestionOption[] {
  return [
    { id: 1, key: 'A', text: '' },
    { id: 2, key: 'B', text: '' },
    { id: 3, key: 'C', text: '' },
    { id: 4, key: 'D', text: '' },
  ]
}

const loading = ref(false)
const error = ref('')
const nav = useAdminNav()
const sub = computed<Sub>({
  get: () => (nav.activeSub.value || 'questions') as Sub,
  set: (value) => { nav.activeSub.value = value },
})

const questions = ref<QuestionItem[]>([])
const qTotal = ref(0)
const qPage = ref(1)
const qFilters = ref({ keyword: '', question_type: '', difficulty: '', enabled: '' as boolean | '' })

const showQuestionForm = ref(false)
const questionForm = ref({
  id: 0,
  disaster_id: '' as number | '',
  question_type: 'single',
  stem: '',
  options: defaultOptions(),
  answerIds: [] as number[],
  analysis: '',
  difficulty: 'medium',
  score: 10,
  enabled: true,
})

const exams = ref<Row[]>([])
const showExamForm = ref(false)
const examForm = ref({
  id: 0,
  title: '',
  description: '',
  question_ids: [] as number[],
  pass_score: 60,
  duration_minutes: 10,
})

const QUESTION_PAGE_SIZE = 8
const questionMap = ref<Record<number, QuestionItem>>({})
const detailsLoading = ref(false)
let detailsPending = 0
const pickerQuestions = ref<QuestionItem[]>([])
const pickerTotal = ref(0)
const pickerPage = ref(1)
const pickerLoading = ref(false)
const pickerFilters = ref({ keyword: '', question_type: '', enabled: true as boolean | '' })

const showExamPreview = ref(false)
const previewLoading = ref(false)
const previewData = ref<{
  title: string
  description: string
  question_ids: number[]
  pass_score: number
  duration_minutes: number
} | null>(null)

const activities = ref<Row[]>([])
const showActivityForm = ref(false)
const activityForm = ref({
  id: 0,
  exam_id: '' as number | '',
  title: '',
  description: '',
  cover_url: '',
  start_at: '',
  end_at: '',
  max_attempts: 1,
  pass_score: 60,
  status: 'draft',
})

const attempts = ref<Row[]>([])
const attemptDetail = ref<Row | null>(null)
const showAttemptDetail = ref(false)
const aTotal = ref(0)
const aPage = ref(1)
const aFilters = ref({ activity_id: '', passed: '' })

const scoringText = ref('{}')
const competitionText = ref('{}')
const leaderboardText = ref('{}')
const leaderboardPreview = ref<Row | null>(null)
const showLeaderboardPreview = ref(false)
const ranking = ref<Row | null>(null)
const showRanking = ref(false)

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

async function loadQuestions() {
  const params: Record<string, unknown> = { page: qPage.value, page_size: 10 }
  Object.entries(qFilters.value).forEach(([k, v]) => {
    if (v !== '' && v !== null) params[k] = v
  })
  const res = await api.adminQuestions('?' + new URLSearchParams(Object.entries(params).map(([k, v]) => [k, String(v)])).toString())
  questions.value = res.items
  qTotal.value = res.total
}

async function loadExams() {
  exams.value = await api.adminExams()
}

async function loadActivities() {
  activities.value = await api.adminQuizActivities()
}

async function loadAttempts() {
  const params: Record<string, unknown> = { page: aPage.value, page_size: 10 }
  Object.entries(aFilters.value).forEach(([k, v]) => {
    if (v !== '' && v !== null) params[k] = v
  })
  const res = await api.adminQuizAttempts(params)
  attempts.value = res.items
  aTotal.value = res.total
}

async function loadRules() {
  const [a, b, c] = await Promise.all([
    api.quizScoringRules(),
    api.competitionConfig(),
    api.leaderboardConfig(),
  ])
  scoringText.value = JSON.stringify(a, null, 2)
  competitionText.value = JSON.stringify(b, null, 2)
  leaderboardText.value = JSON.stringify(c, null, 2)
}

async function refresh() {
  await run(async () => {
    await loadQuestions()
    await loadExams()
    await loadActivities()
    await loadAttempts()
    await loadRules()
  })
}

function renumberOptions() {
  questionForm.value.options.forEach((option, index) => {
    option.key = String.fromCharCode(65 + index)
  })
}

function addOption() {
  const nextId = questionForm.value.options.reduce((max, option) => Math.max(max, option.id), 0) + 1
  questionForm.value.options.push({ id: nextId, key: '', text: '' })
  renumberOptions()
}

function removeOption(index: number) {
  const removed = questionForm.value.options[index]
  questionForm.value.options.splice(index, 1)
  if (removed) questionForm.value.answerIds = questionForm.value.answerIds.filter((id) => id !== removed.id)
  renumberOptions()
}

function toggleAnswer(id: number) {
  const type = questionForm.value.question_type
  if (type === 'multiple') {
    const exists = questionForm.value.answerIds.includes(id)
    questionForm.value.answerIds = exists
      ? questionForm.value.answerIds.filter((v) => v !== id)
      : [...questionForm.value.answerIds, id]
    return
  }
  questionForm.value.answerIds = questionForm.value.answerIds.includes(id) ? [] : [id]
}

function onQuestionTypeChange() {
  if (questionForm.value.question_type === 'judge') {
    questionForm.value.options = [
      { id: 1, key: 'A', text: '正确' },
      { id: 2, key: 'B', text: '错误' },
    ]
    questionForm.value.answerIds = []
    return
  }
  const current = questionForm.value.options
  if (current.length === 2 && current[0]?.text === '正确' && current[1]?.text === '错误') {
    questionForm.value.options = defaultOptions()
    questionForm.value.answerIds = []
  }
}

function editQuestion(row?: QuestionItem) {
  error.value = ''
  if (!row) {
    questionForm.value = {
      id: 0,
      disaster_id: '',
      question_type: 'single',
      stem: '',
      options: defaultOptions(),
      answerIds: [],
      analysis: '',
      difficulty: 'medium',
      score: 10,
      enabled: true,
    }
    showQuestionForm.value = true
    return
  }
  const r = row as Row
  const rawOptions: QuestionOption[] = Array.isArray(r.options) && r.options.length
    ? r.options.map((option: Row, index: number) => ({
        id: Number(option.id ?? index + 1),
        key: option.key || String.fromCharCode(65 + index),
        text: option.text || '',
      }))
    : defaultOptions()
  questionForm.value = {
    id: r.id,
    disaster_id: r.disaster_id ?? '',
    question_type: r.question_type || 'single',
    stem: r.stem || '',
    options: rawOptions,
    answerIds: Array.isArray(r.answer) ? r.answer.map((v: unknown) => Number(v)) : [],
    analysis: r.analysis || '',
    difficulty: r.difficulty || 'medium',
    score: r.score || 10,
    enabled: r.enabled !== false,
  }
  showQuestionForm.value = true
}

async function saveQuestion() {
  const f = questionForm.value
  if (!f.stem.trim()) { error.value = '请填写题干'; return }
  if (f.options.length < 2) { error.value = '至少需要两个选项'; return }
  if (f.options.some((option) => !option.text.trim())) { error.value = '请填写所有选项内容'; return }
  if (!f.answerIds.length) { error.value = '请选择正确答案'; return }
  if (f.question_type !== 'multiple' && f.answerIds.length > 1) { error.value = '单选题只能选择一个正确答案'; return }
  const validIds = new Set(f.options.map((option) => option.id))
  if (f.answerIds.some((id) => !validIds.has(id))) { error.value = '正确答案选项不存在'; return }
  await run(async () => {
    const body = {
      disaster_id: f.disaster_id === '' ? null : f.disaster_id,
      question_type: f.question_type,
      stem: f.stem.trim(),
      options: f.options.map((option) => ({ id: option.id, key: option.key, text: option.text.trim() })),
      answer: [...f.answerIds].sort((a, b) => a - b),
      analysis: f.analysis,
      difficulty: f.difficulty,
      score: f.score,
      enabled: f.enabled,
    }
    if (f.id) await api.updateQuestion(f.id, body)
    else await api.createQuestion(body)
    toast.success(f.id ? '题目已更新' : '题目已创建')
    showQuestionForm.value = false
    await loadQuestions()
  })
}

async function showAttempt(id: string) {
  attemptDetail.value = null
  showAttemptDetail.value = true
  await run(async () => {
    attemptDetail.value = await api.adminQuizAttemptDetail(id)
  })
}

function activityTitle(id?: number | null): string {
  if (!id) return '-'
  return activities.value.find((a) => a.id === id)?.title || `活动 #${id}`
}

function examTitle(id?: number | null): string {
  if (!id) return '-'
  return exams.value.find((e) => e.id === id)?.title || `试卷 #${id}`
}

async function act(task: () => Promise<unknown>, text: string, confirmMessage?: string) {
  if (confirmMessage) {
    const confirmed = await confirmDialog({ title: '请确认', message: confirmMessage, confirmText: '确认' })
    if (!confirmed) return
  }
  await run(async () => {
    await task()
    toast.success(text)
    await Promise.all([loadQuestions(), loadExams(), loadActivities(), loadAttempts()])
  })
}

function cacheQuestions(items: QuestionItem[]) {
  if (!items.length) return
  const next = { ...questionMap.value }
  items.forEach((item) => { next[item.id] = item })
  questionMap.value = next
}

async function ensureQuestionDetails(ids: number[]) {
  const missing = [...new Set(ids)].filter((id) => !questionMap.value[id])
  if (!missing.length) return
  detailsPending += 1
  detailsLoading.value = true
  try {
    const fetched = await Promise.all(
      missing.map(async (id) => {
        try {
          return await api.adminQuestion(id)
        } catch {
          return null
        }
      }),
    )
    cacheQuestions(fetched.filter((item): item is QuestionItem => item !== null))
  } finally {
    detailsPending -= 1
    detailsLoading.value = detailsPending > 0
  }
}

async function loadPickerQuestions() {
  pickerLoading.value = true
  try {
    const params: Record<string, unknown> = { page: pickerPage.value, page_size: QUESTION_PAGE_SIZE }
    Object.entries(pickerFilters.value).forEach(([k, v]) => {
      if (v !== '' && v !== null) params[k] = v
    })
    const query = new URLSearchParams(
      Object.entries(params).map(([k, v]) => [k, String(v)]),
    ).toString()
    const res = await api.adminQuestions('?' + query)
    pickerQuestions.value = res.items
    pickerTotal.value = res.total
    cacheQuestions(res.items)
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
    pickerQuestions.value = []
    pickerTotal.value = 0
  } finally {
    pickerLoading.value = false
  }
}

function changePickerPage(next: number) {
  pickerPage.value = next
  void loadPickerQuestions()
}

function searchPicker() {
  pickerPage.value = 1
  void loadPickerQuestions()
}

function isQuestionSelected(id: number): boolean {
  return examForm.value.question_ids.includes(id)
}

function toggleQuestion(id: number) {
  const ids = examForm.value.question_ids
  examForm.value.question_ids = ids.includes(id) ? ids.filter((v) => v !== id) : [...ids, id]
}

function removeQuestion(id: number) {
  examForm.value.question_ids = examForm.value.question_ids.filter((v) => v !== id)
}

function moveQuestion(index: number, delta: number) {
  const ids = [...examForm.value.question_ids]
  const target = index + delta
  if (target < 0 || target >= ids.length) return
  const [item] = ids.splice(index, 1)
  ids.splice(target, 0, item)
  examForm.value.question_ids = ids
}

const selectedQuestions = computed(() =>
  examForm.value.question_ids.map((id) => ({ id, question: questionMap.value[id] })),
)
const selectedTotalScore = computed(() =>
  selectedQuestions.value.reduce((sum, item) => sum + (item.question?.score || 0), 0),
)

const previewItems = computed(() =>
  (previewData.value?.question_ids || []).map((id) => ({ id, question: questionMap.value[id] })),
)
const previewTotalScore = computed(() =>
  previewItems.value.reduce((sum, item) => sum + (item.question?.score || 0), 0),
)
const previewHasDisabled = computed(() =>
  previewItems.value.some((item) => item.question && !item.question.enabled),
)
const previewHasMissing = computed(() => previewItems.value.some((item) => !item.question))

function isCorrectOption(question: QuestionItem, optionId: number): boolean {
  return (question.answer || []).map(Number).includes(optionId)
}

function optionKey(option: { key?: string }, index: number): string {
  return option.key || String.fromCharCode(65 + index)
}

function optionIdAt(option: { id?: number }, index: number): number {
  return Number(option.id ?? index + 1)
}

async function openExamPreview(exam: Row | {
  title: string
  description: string
  question_ids: number[]
  pass_score: number
  duration_minutes: number
}) {
  error.value = ''
  previewData.value = {
    title: exam.title || '',
    description: exam.description || '',
    question_ids: Array.isArray(exam.question_ids) ? exam.question_ids.map((v: unknown) => Number(v)) : [],
    pass_score: exam.pass_score ?? 60,
    duration_minutes: exam.duration_minutes ?? 10,
  }
  showExamPreview.value = true
  previewLoading.value = true
  try {
    await ensureQuestionDetails(previewData.value.question_ids)
  } finally {
    previewLoading.value = false
  }
}

function previewDraftExam() {
  void openExamPreview({
    title: examForm.value.title.trim() || '未命名试卷',
    description: examForm.value.description,
    question_ids: [...examForm.value.question_ids],
    pass_score: examForm.value.pass_score,
    duration_minutes: examForm.value.duration_minutes,
  })
}

function editExam(row?: Row) {
  error.value = ''
  examForm.value = row
    ? {
        id: row.id,
        title: row.title || '',
        description: row.description || '',
        question_ids: Array.isArray(row.question_ids) ? row.question_ids.map((v: unknown) => Number(v)) : [],
        pass_score: row.pass_score ?? 60,
        duration_minutes: row.duration_minutes ?? 10,
      }
    : { id: 0, title: '', description: '', question_ids: [], pass_score: 60, duration_minutes: 10 }
  showExamForm.value = true
  pickerPage.value = 1
  pickerFilters.value = { keyword: '', question_type: '', enabled: true }
  void loadPickerQuestions()
  if (examForm.value.question_ids.length) void ensureQuestionDetails(examForm.value.question_ids)
}

async function saveExam() {
  if (!examForm.value.title.trim()) { error.value = '请填写试卷标题'; return }
  if (!examForm.value.question_ids.length) { error.value = '请至少选择一道题目'; return }
  await run(async () => {
    const { id, ...rest } = examForm.value
    const body = {
      ...rest,
      title: rest.title.trim(),
      question_ids: [...rest.question_ids],
    }
    if (id) await api.updateExam(id, body)
    else await api.createExam(body)
    toast.success(id ? '试卷已更新' : '试卷已创建')
    showExamForm.value = false
    await loadExams()
  })
}

function editActivity(row?: Row) {
  error.value = ''
  activityForm.value = row
    ? {
        id: row.id,
        exam_id: row.exam_id ?? '',
        title: row.title || '',
        description: row.description || '',
        cover_url: row.cover_url || '',
        start_at: row.start_at || '',
        end_at: row.end_at || '',
        max_attempts: row.max_attempts ?? 1,
        pass_score: row.pass_score ?? 60,
        status: row.status || 'draft',
      }
    : {
        id: 0,
        exam_id: exams.value[0]?.id ?? '',
        title: '',
        description: '',
        cover_url: '',
        start_at: '',
        end_at: '',
        max_attempts: 1,
        pass_score: 60,
        status: 'draft',
      }
  showActivityForm.value = true
}

async function saveActivity() {
  if (!activityForm.value.title.trim()) { error.value = '请填写活动标题'; return }
  if (activityForm.value.exam_id === '') { error.value = '请选择关联试卷'; return }
  await run(async () => {
    const { id, ...rest } = activityForm.value
    const body: Record<string, unknown> = {
      ...rest,
      exam_id: Number(rest.exam_id),
      start_at: rest.start_at || null,
      end_at: rest.end_at || null,
    }
    if (id) await api.updateQuizActivity(id, body)
    else await api.createQuizActivity(body)
    toast.success(id ? '活动已更新' : '活动已创建')
    showActivityForm.value = false
    await loadActivities()
  })
}

async function saveRule(kind: 'scoring' | 'competition' | 'leaderboard') {
  await run(async () => {
    if (kind === 'scoring') await api.updateQuizScoringRules(JSON.parse(scoringText.value))
    if (kind === 'competition') await api.updateCompetitionConfig(JSON.parse(competitionText.value))
    if (kind === 'leaderboard') await api.updateLeaderboardConfig(JSON.parse(leaderboardText.value))
    toast.success('规则已保存')
  })
}

async function previewLeaderboard() {
  await run(async () => {
    leaderboardPreview.value = await api.leaderboardPreview({ dimension: 'points', limit: 10 })
    showLeaderboardPreview.value = true
  })
}

async function loadRanking() {
  await run(async () => {
    ranking.value = await api.competitionRanking({ limit: 10 })
    showRanking.value = true
  })
}

async function exportAttempts() {
  await run(async () => {
    await api.exportQuizAttempts(aFilters.value)
    toast.success('答题记录已导出')
  })
}

function changeQPage(next: number) {
  qPage.value = next
  run(loadQuestions)
}

function changeAPage(next: number) {
  aPage.value = next
  run(loadAttempts)
}

onMounted(refresh)
</script>

<template>
  <section class="panel">
    <!-- 题库 -->
    <template v-if="sub === 'questions'">
      <UiPageHeader title="题库" description="维护答题活动使用的题目，支持单选、多选、判断及难度、分值配置。">
        <template #actions>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
          <UiButton variant="primary" icon="plus" @click="editQuestion()">新增题目</UiButton>
        </template>
      </UiPageHeader>

      <div class="ui-filter-bar">
        <div class="ui-filter-search">
          <UiIcon name="search" :size="15" />
          <input v-model="qFilters.keyword" class="ui-input" placeholder="题干关键字" @keyup.enter="qPage = 1; loadQuestions()" />
        </div>
        <select v-model="qFilters.question_type" class="ui-select" aria-label="题型">
          <option value="">全部题型</option>
          <option value="single">单选</option>
          <option value="multiple">多选</option>
          <option value="judge">判断</option>
        </select>
        <select v-model="qFilters.difficulty" class="ui-select" aria-label="难度">
          <option value="">全部难度</option>
          <option value="easy">简单</option>
          <option value="medium">中等</option>
          <option value="hard">困难</option>
        </select>
        <select v-model="qFilters.enabled" class="ui-select" aria-label="状态">
          <option value="">全部状态</option>
          <option :value="true">启用</option>
          <option :value="false">停用</option>
        </select>
        <UiButton variant="primary" icon="search" @click="qPage = 1; loadQuestions()">查询</UiButton>
      </div>

      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <UiSkeleton v-if="loading && !questions.length" :rows="5" />
      <template v-else>
        <div v-if="questions.length" class="ui-table-wrap">
          <table class="ui-table">
            <thead><tr><th class="num">ID</th><th>题干</th><th>题型</th><th>难度</th><th class="num">分值</th><th>状态</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="q in questions" :key="q.id">
                <td class="num">{{ q.id }}</td>
                <td>
                  <span class="ui-cell-main stem-cell">{{ q.stem }}</span>
                  <span class="ui-cell-sub">共 {{ q.options?.length ?? 0 }} 个选项</span>
                </td>
                <td><UiBadge :tone="questionTypeTone(q.question_type)">{{ questionTypeLabel(q.question_type) }}</UiBadge></td>
                <td><UiBadge :tone="difficultyTone(q.difficulty)">{{ difficultyLabel(q.difficulty) }}</UiBadge></td>
                <td class="num">{{ q.score }}</td>
                <td><UiBadge :tone="q.enabled ? 'green' : 'gray'">{{ q.enabled ? '启用' : '停用' }}</UiBadge></td>
                <td>
                  <div class="ui-actions">
                    <button type="button" class="ui-link-btn" @click="editQuestion(q)">编辑</button>
                    <button
                      type="button"
                      class="ui-link-btn ui-link-btn--danger"
                      @click="act(() => api.deleteQuestion(q.id), '题目已停用', '确认停用该题目？停用后将不再出现在可选题库中。')"
                    >停用</button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="ui-card"><UiEmpty title="暂无题目" description="点击「新增题目」创建题库内容。" icon="clipboard" /></div>
        <UiPagination :page="qPage" :page-size="10" :total="qTotal" @update:page="changeQPage" />
      </template>
    </template>

    <!-- 试卷 -->
    <template v-if="sub === 'exams'">
      <UiPageHeader title="试卷" description="将题目组织为试卷，配置及格分与答题时长。">
        <template #actions>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
          <UiButton variant="primary" icon="plus" @click="editExam()">新增试卷</UiButton>
        </template>
      </UiPageHeader>
      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <UiSkeleton v-if="loading && !exams.length" :rows="4" />
      <template v-else>
        <div v-if="exams.length" class="ui-table-wrap">
          <table class="ui-table">
            <thead><tr><th class="num">ID</th><th>试卷标题</th><th class="num">题目数</th><th class="num">及格分</th><th class="num">时长</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="e in exams" :key="e.id">
                <td class="num">{{ e.id }}</td>
                <td><span class="ui-cell-main">{{ e.title }}</span><span v-if="e.description" class="ui-cell-sub">{{ e.description }}</span></td>
                <td class="num">{{ (e.question_ids || []).length }}</td>
                <td class="num">{{ e.pass_score }}</td>
                <td class="num">{{ e.duration_minutes }} 分钟</td>
                <td>
                  <div class="ui-actions">
                    <button type="button" class="ui-link-btn" @click="openExamPreview(e)">预览</button>
                    <button type="button" class="ui-link-btn" @click="editExam(e)">编辑</button>
                    <button
                      type="button"
                      class="ui-link-btn ui-link-btn--danger"
                      @click="act(() => api.deleteExam(e.id), '试卷已删除', `确认删除试卷「${e.title}」？`)"
                    >删除</button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="ui-card"><UiEmpty title="暂无试卷" description="点击「新增试卷」从题库中组织题目。" icon="file" /></div>
      </template>
    </template>

    <!-- 答题活动 -->
    <template v-if="sub === 'activities'">
      <UiPageHeader title="答题活动" description="基于试卷创建答题活动，控制发布状态、时间范围与最大答题次数。">
        <template #actions>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
          <UiButton variant="primary" icon="plus" @click="editActivity()">新增活动</UiButton>
        </template>
      </UiPageHeader>
      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <UiSkeleton v-if="loading && !activities.length" :rows="4" />
      <template v-else>
        <div v-if="activities.length" class="ui-table-wrap">
          <table class="ui-table">
            <thead><tr><th class="num">ID</th><th>活动标题</th><th>关联试卷</th><th>状态</th><th class="num">答题次数</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="a in activities" :key="a.id">
                <td class="num">{{ a.id }}</td>
                <td>
                  <span class="ui-cell-main">{{ a.title }}</span>
                  <span v-if="a.description" class="ui-cell-sub">{{ a.description }}</span>
                </td>
                <td>{{ examTitle(a.exam_id) }}</td>
                <td><UiBadge :tone="statusTone(a.status)">{{ statusLabel(a.status) }}</UiBadge></td>
                <td class="num">{{ a.max_attempts }}</td>
                <td>
                  <div class="ui-actions">
                    <button type="button" class="ui-link-btn" @click="editActivity(a)">编辑</button>
                    <button
                      v-if="a.status !== 'published'"
                      type="button"
                      class="ui-link-btn"
                      @click="act(() => api.setQuizActivityStatus(a.id, 'published'), '活动已发布')"
                    >发布</button>
                    <button
                      v-if="a.status === 'published'"
                      type="button"
                      class="ui-link-btn ui-link-btn--muted"
                      @click="act(() => api.setQuizActivityStatus(a.id, 'offline'), '活动已下线', `确认下线答题活动「${a.title}」？`)"
                    >下线</button>
                    <button
                      type="button"
                      class="ui-link-btn ui-link-btn--danger"
                      @click="act(() => api.deleteQuizActivity(a.id), '活动已删除', `确认删除答题活动「${a.title}」？`)"
                    >删除</button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="ui-card"><UiEmpty title="暂无答题活动" description="点击「新增活动」创建答题活动并关联试卷。" icon="clipboard" /></div>
      </template>
    </template>

    <!-- 答题记录 -->
    <template v-if="sub === 'attempts'">
      <UiPageHeader title="答题记录" description="查看公众答题结果与作答明细，支持按活动、结果筛选与导出。">
        <template #actions>
          <UiButton icon="download" :loading="loading" @click="exportAttempts">导出 CSV</UiButton>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
        </template>
      </UiPageHeader>
      <div class="ui-filter-bar">
        <select v-model="aFilters.activity_id" class="ui-select" aria-label="答题活动">
          <option value="">全部活动</option>
          <option v-for="a in activities" :key="a.id" :value="String(a.id)">{{ a.title }}</option>
        </select>
        <select v-model="aFilters.passed" class="ui-select" aria-label="结果">
          <option value="">全部结果</option>
          <option value="true">通过</option>
          <option value="false">未通过</option>
        </select>
        <UiButton variant="primary" icon="search" @click="aPage = 1; loadAttempts()">查询</UiButton>
      </div>
      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <UiSkeleton v-if="loading && !attempts.length" :rows="5" />
      <template v-else>
        <div v-if="attempts.length" class="ui-table-wrap">
          <table class="ui-table">
            <thead><tr><th>记录 ID</th><th>活动</th><th>用户</th><th class="num">得分</th><th>结果</th><th>提交时间</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="r in attempts" :key="r.id">
                <td class="mono" :title="r.id">{{ String(r.id).slice(0, 8) }}…</td>
                <td>{{ activityTitle(r.activity_id) }}</td>
                <td>{{ r.username || `用户 #${r.user_id}` }}</td>
                <td class="num">{{ r.score }}</td>
                <td><UiBadge :tone="r.passed ? 'green' : 'red'">{{ r.passed ? '通过' : '未通过' }}</UiBadge></td>
                <td class="num">{{ formatDateTime(r.submitted_at || r.created_at) }}</td>
                <td>
                  <div class="ui-actions">
                    <button type="button" class="ui-link-btn" @click="showAttempt(String(r.id))">查看明细</button>
                    <button
                      type="button"
                      class="ui-link-btn ui-link-btn--danger"
                      @click="act(() => api.deleteQuizAttempt(String(r.id)), '记录已删除', '确认删除该答题记录？')"
                    >删除</button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="ui-card"><UiEmpty title="暂无答题记录" description="暂无符合条件的答题提交记录。" icon="clipboard" /></div>
        <UiPagination :page="aPage" :page-size="10" :total="aTotal" @update:page="changeAPage" />
      </template>
    </template>

    <!-- 规则配置 -->
    <template v-if="sub === 'rules'">
      <UiPageHeader title="规则配置" description="配置答题积分、知识竞赛与排行榜规则（JSON 格式），可实时查看预览结果。">
        <template #actions>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
        </template>
      </UiPageHeader>
      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <div class="rules-grid">
        <section class="ui-card">
          <header class="ui-card__head">
            <div>
              <h2 class="ui-card__title">答题积分规则</h2>
              <p class="ui-card__desc">按答题事件配置积分奖惩规则</p>
            </div>
          </header>
          <div class="ui-card__body ui-stack">
            <textarea v-model="scoringText" class="ui-textarea ui-textarea--mono" rows="12" aria-label="答题积分规则" />
            <div class="rule-actions">
              <UiButton variant="primary" icon="save" :loading="loading" @click="saveRule('scoring')">保存积分规则</UiButton>
            </div>
          </div>
        </section>

        <section class="ui-card">
          <header class="ui-card__head">
            <div>
              <h2 class="ui-card__title">竞赛配置</h2>
              <p class="ui-card__desc">知识竞赛时间、轮次与参与范围等配置</p>
            </div>
          </header>
          <div class="ui-card__body ui-stack">
            <textarea v-model="competitionText" class="ui-textarea ui-textarea--mono" rows="12" aria-label="竞赛配置" />
            <div class="rule-actions">
              <UiButton icon="chart" :loading="loading" @click="loadRanking">查看排行</UiButton>
              <UiButton variant="primary" icon="save" :loading="loading" @click="saveRule('competition')">保存竞赛配置</UiButton>
            </div>
          </div>
        </section>

        <section class="ui-card">
          <header class="ui-card__head">
            <div>
              <h2 class="ui-card__title">排行榜配置</h2>
              <p class="ui-card__desc">排行榜维度、展示条数与更新策略</p>
            </div>
          </header>
          <div class="ui-card__body ui-stack">
            <textarea v-model="leaderboardText" class="ui-textarea ui-textarea--mono" rows="12" aria-label="排行榜配置" />
            <div class="rule-actions">
              <UiButton icon="eye" :loading="loading" @click="previewLeaderboard">预览排行榜</UiButton>
              <UiButton variant="primary" icon="save" :loading="loading" @click="saveRule('leaderboard')">保存排行榜配置</UiButton>
            </div>
          </div>
        </section>
      </div>
    </template>

    <!-- 题目抽屉 -->
    <UiDrawer
      v-model="showQuestionForm"
      :title="questionForm.id ? '编辑题目' : '新增题目'"
      description="配置题干、题型、选项与正确答案。"
      size="lg"
    >
      <form class="ui-stack" @submit.prevent="saveQuestion">
        <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
        <div class="ui-form-grid">
          <UiField label="题干" required span>
            <textarea v-model="questionForm.stem" class="ui-textarea" rows="2" placeholder="请输入题干" />
          </UiField>
          <UiField label="题型">
            <select v-model="questionForm.question_type" class="ui-select" @change="onQuestionTypeChange">
              <option value="single">单选</option>
              <option value="multiple">多选</option>
              <option value="judge">判断</option>
            </select>
          </UiField>
          <UiField label="难度">
            <select v-model="questionForm.difficulty" class="ui-select">
              <option value="easy">简单</option>
              <option value="medium">中等</option>
              <option value="hard">困难</option>
            </select>
          </UiField>
          <UiField label="分值">
            <input v-model.number="questionForm.score" class="ui-input" type="number" min="0" />
          </UiField>
          <UiField label="灾害 ID" hint="选填，关联灾害类型">
            <input v-model="questionForm.disaster_id" class="ui-input" type="number" placeholder="不关联可留空" />
          </UiField>
        </div>

        <div class="options-box">
          <div class="options-head">
            <div>
              <strong>选项与答案</strong>
              <span>点击选项前的单选 / 多选标记设为正确答案</span>
            </div>
            <UiButton size="sm" icon="plus" @click="addOption">添加选项</UiButton>
          </div>
          <div class="option-list">
            <div v-for="(option, index) in questionForm.options" :key="option.id" class="option-row">
              <button
                type="button"
                class="option-mark"
                :class="{ 'is-answer': questionForm.answerIds.includes(option.id) }"
                :aria-label="`设为正确答案 ${option.key}`"
                @click="toggleAnswer(option.id)"
              >
                <UiIcon v-if="questionForm.answerIds.includes(option.id)" name="check" :size="13" :stroke-width="2.4" />
              </button>
              <span class="option-key">{{ option.key }}</span>
              <input v-model="option.text" class="ui-input" :placeholder="`选项 ${option.key} 内容`" />
              <button
                type="button"
                class="ui-icon-btn option-remove"
                aria-label="删除选项"
                :disabled="questionForm.options.length <= 2"
                @click="removeOption(index)"
              >
                <UiIcon name="trash" :size="15" />
              </button>
            </div>
          </div>
        </div>

        <UiField label="答案解析" span>
          <textarea v-model="questionForm.analysis" class="ui-textarea" rows="3" placeholder="答题后展示给用户的解析说明" />
        </UiField>
        <label class="ui-check"><input v-model="questionForm.enabled" type="checkbox" /> 启用该题目</label>
      </form>
      <template #footer>
        <UiButton @click="showQuestionForm = false">取消</UiButton>
        <UiButton variant="primary" :loading="loading" @click="saveQuestion">{{ questionForm.id ? '保存题目' : '创建题目' }}</UiButton>
      </template>
    </UiDrawer>

    <!-- 试卷抽屉 -->
    <UiDrawer v-model="showExamForm" :title="examForm.id ? '编辑试卷' : '新增试卷'" description="配置试卷标题、题目列表与及格规则。" size="lg">
      <form class="ui-stack" @submit.prevent="saveExam">
        <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
        <div class="ui-form-grid">
          <UiField label="试卷标题" required span>
            <input v-model="examForm.title" class="ui-input" placeholder="试卷标题" />
          </UiField>
          <UiField label="说明" span>
            <textarea v-model="examForm.description" class="ui-textarea" rows="2" placeholder="试卷说明" />
          </UiField>
          <UiField label="及格分">
            <input v-model.number="examForm.pass_score" class="ui-input" type="number" />
          </UiField>
          <UiField label="答题时长（分钟）">
            <input v-model.number="examForm.duration_minutes" class="ui-input" type="number" />
          </UiField>
        </div>

        <UiField label="题目列表" required span as="div" hint="从题库中勾选题目，可调整顺序。正式答题仅包含启用的题目。">
          <div class="question-picker">
            <div class="selected-box">
              <div class="selected-head">
                <div>
                  <strong>已选 {{ examForm.question_ids.length }} 题</strong>
                  <span>共 {{ selectedTotalScore }} 分</span>
                </div>
                <button
                  v-if="examForm.question_ids.length"
                  type="button"
                  class="ui-link-btn ui-link-btn--danger"
                  @click="examForm.question_ids = []"
                >清空</button>
              </div>
              <div v-if="selectedQuestions.length" class="selected-list">
                <div v-for="(item, index) in selectedQuestions" :key="item.id" class="selected-row">
                  <span class="selected-order">{{ index + 1 }}</span>
                  <div class="selected-main">
                    <span class="selected-stem">{{ item.question?.stem || `题目 #${item.id}` }}</span>
                    <span class="selected-meta">
                      <template v-if="item.question">
                        <UiBadge :tone="questionTypeTone(item.question.question_type)">{{ questionTypeLabel(item.question.question_type) }}</UiBadge>
                        <UiBadge v-if="!item.question.enabled" tone="red">停用</UiBadge>
                        <span>{{ item.question.score }} 分</span>
                      </template>
                      <span v-else class="selected-missing">{{ detailsLoading ? '加载中…' : '题目不存在或已删除' }}</span>
                    </span>
                  </div>
                  <div class="selected-actions">
                    <button
                      type="button"
                      class="ui-icon-btn"
                      aria-label="上移"
                      :disabled="index === 0"
                      @click="moveQuestion(index, -1)"
                    ><UiIcon name="arrow-up" :size="14" /></button>
                    <button
                      type="button"
                      class="ui-icon-btn"
                      aria-label="下移"
                      :disabled="index === selectedQuestions.length - 1"
                      @click="moveQuestion(index, 1)"
                    ><UiIcon name="arrow-down" :size="14" /></button>
                    <button
                      type="button"
                      class="ui-icon-btn"
                      aria-label="移除题目"
                      @click="removeQuestion(item.id)"
                    ><UiIcon name="close" :size="14" /></button>
                  </div>
                </div>
              </div>
              <p v-else class="picker-empty">尚未选择题目，请在下方题库中勾选。</p>
            </div>

            <div class="picker-panel">
              <div class="picker-toolbar">
                <div class="ui-filter-search">
                  <UiIcon name="search" :size="15" />
                  <input
                    v-model="pickerFilters.keyword"
                    class="ui-input"
                    placeholder="题干关键字"
                    @keyup.enter="searchPicker"
                  />
                </div>
                <select v-model="pickerFilters.question_type" class="ui-select" aria-label="题型">
                  <option value="">全部题型</option>
                  <option value="single">单选</option>
                  <option value="multiple">多选</option>
                  <option value="judge">判断</option>
                </select>
                <select v-model="pickerFilters.enabled" class="ui-select" aria-label="状态">
                  <option :value="true">仅启用</option>
                  <option :value="''">全部状态</option>
                  <option :value="false">已停用</option>
                </select>
                <UiButton size="sm" variant="primary" icon="search" @click="searchPicker">搜索</UiButton>
              </div>
              <UiSkeleton v-if="pickerLoading && !pickerQuestions.length" :rows="3" />
              <div v-else-if="pickerQuestions.length" class="picker-list">
                <label
                  v-for="q in pickerQuestions"
                  :key="q.id"
                  class="picker-row"
                  :class="{ 'is-selected': isQuestionSelected(q.id) }"
                >
                  <input
                    type="checkbox"
                    :checked="isQuestionSelected(q.id)"
                    @change="toggleQuestion(q.id)"
                  />
                  <div class="picker-main">
                    <span class="picker-stem">{{ q.stem }}</span>
                    <span class="picker-meta">
                      <span>#{{ q.id }}</span>
                      <UiBadge :tone="questionTypeTone(q.question_type)">{{ questionTypeLabel(q.question_type) }}</UiBadge>
                      <UiBadge :tone="difficultyTone(q.difficulty)">{{ difficultyLabel(q.difficulty) }}</UiBadge>
                      <UiBadge v-if="!q.enabled" tone="red">停用</UiBadge>
                      <span>{{ q.score }} 分</span>
                    </span>
                  </div>
                </label>
              </div>
              <UiEmpty v-else title="没有匹配的题目" description="试试调整关键字或筛选条件。" icon="clipboard" />
              <UiPagination
                :page="pickerPage"
                :page-size="QUESTION_PAGE_SIZE"
                :total="pickerTotal"
                @update:page="changePickerPage"
              />
            </div>
          </div>
        </UiField>
      </form>
      <template #footer>
        <UiButton icon="eye" @click="previewDraftExam">预览试卷</UiButton>
        <span class="foot-spacer" />
        <UiButton @click="showExamForm = false">取消</UiButton>
        <UiButton variant="primary" :loading="loading" @click="saveExam">{{ examForm.id ? '保存试卷' : '创建试卷' }}</UiButton>
      </template>
    </UiDrawer>

    <!-- 试卷预览抽屉 -->
    <UiDrawer v-model="showExamPreview" title="试卷预览" description="预览试卷结构、题目与答案，模拟考生作答视角。" size="lg">
      <UiSkeleton v-if="previewLoading" :rows="6" />
      <div v-else-if="previewData" class="exam-preview">
        <header class="exam-preview__head">
          <h3>{{ previewData.title }}</h3>
          <p v-if="previewData.description" class="exam-preview__desc">{{ previewData.description }}</p>
          <div class="exam-preview__meta">
            <span class="exam-meta-chip">共 {{ previewItems.length }} 题</span>
            <span class="exam-meta-chip">总分 {{ previewTotalScore }} 分</span>
            <span class="exam-meta-chip">及格分 {{ previewData.pass_score }} 分</span>
            <span class="exam-meta-chip">时长 {{ previewData.duration_minutes }} 分钟</span>
          </div>
          <UiAlert v-if="previewHasMissing" tone="warning">部分题目不存在或已删除，正式答题时不会出现。</UiAlert>
          <UiAlert v-if="previewHasDisabled" tone="warning">部分题目已停用，正式答题时不会出现。</UiAlert>
        </header>
        <ol v-if="previewItems.length" class="exam-preview__list">
          <li v-for="(item, index) in previewItems" :key="item.id" class="exam-preview__q">
            <template v-if="item.question">
              <div class="exam-preview__qhead">
                <span class="exam-preview__no">{{ index + 1 }}</span>
                <UiBadge :tone="questionTypeTone(item.question.question_type)">{{ questionTypeLabel(item.question.question_type) }}</UiBadge>
                <UiBadge :tone="difficultyTone(item.question.difficulty)">{{ difficultyLabel(item.question.difficulty) }}</UiBadge>
                <UiBadge v-if="!item.question.enabled" tone="red">停用</UiBadge>
                <span class="exam-preview__score">{{ item.question.score }} 分</span>
              </div>
              <p class="exam-preview__stem">{{ item.question.stem }}</p>
              <ul class="exam-preview__options">
                <li
                  v-for="(option, optIndex) in item.question.options"
                  :key="optionIdAt(option, optIndex)"
                  :class="{ 'is-correct': isCorrectOption(item.question, optionIdAt(option, optIndex)) }"
                >
                  <span class="exam-preview__optkey">{{ optionKey(option, optIndex) }}</span>
                  <span class="exam-preview__opttext">{{ option.text }}</span>
                  <span
                    v-if="isCorrectOption(item.question, optionIdAt(option, optIndex))"
                    class="exam-preview__correct"
                  >正确答案</span>
                </li>
              </ul>
              <div v-if="item.question.analysis" class="exam-preview__analysis">
                <strong>解析：</strong>{{ item.question.analysis }}
              </div>
            </template>
            <div v-else class="exam-preview__missing">
              <span class="exam-preview__no">{{ index + 1 }}</span>
              <span>题目 #{{ item.id }} 不存在或已删除</span>
            </div>
          </li>
        </ol>
        <UiEmpty v-else title="试卷暂无题目" description="请先选择题目后再预览。" icon="file" />
      </div>
      <template #footer>
        <UiButton @click="showExamPreview = false">关闭</UiButton>
      </template>
    </UiDrawer>

    <!-- 活动抽屉 -->
    <UiDrawer v-model="showActivityForm" :title="activityForm.id ? '编辑答题活动' : '新增答题活动'" description="选择关联试卷并配置活动时间与答题规则。" size="lg">
      <form class="ui-stack" @submit.prevent="saveActivity">
        <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
        <div class="ui-form-grid">
          <UiField label="活动标题" required span>
            <input v-model="activityForm.title" class="ui-input" placeholder="答题活动标题" />
          </UiField>
          <UiField label="关联试卷" required>
            <select v-model="activityForm.exam_id" class="ui-select">
              <option value="">选择试卷</option>
              <option v-for="e in exams" :key="e.id" :value="e.id">{{ e.title }}</option>
            </select>
          </UiField>
          <UiField label="状态">
            <select v-model="activityForm.status" class="ui-select">
              <option value="draft">草稿</option>
              <option value="published">已发布</option>
              <option value="ended">已结束</option>
              <option value="offline">已下线</option>
            </select>
          </UiField>
          <UiField label="说明" span>
            <textarea v-model="activityForm.description" class="ui-textarea" rows="2" placeholder="活动说明" />
          </UiField>
          <UiField label="封面图" span as="div">
            <UiImageUpload v-model="activityForm.cover_url" scene="cover" />
          </UiField>
          <UiField label="开始时间">
            <input v-model="activityForm.start_at" class="ui-input" type="datetime-local" />
          </UiField>
          <UiField label="结束时间">
            <input v-model="activityForm.end_at" class="ui-input" type="datetime-local" />
          </UiField>
          <UiField label="最大答题次数">
            <input v-model.number="activityForm.max_attempts" class="ui-input" type="number" min="1" />
          </UiField>
          <UiField label="及格分">
            <input v-model.number="activityForm.pass_score" class="ui-input" type="number" />
          </UiField>
        </div>
      </form>
      <template #footer>
        <UiButton @click="showActivityForm = false">取消</UiButton>
        <UiButton variant="primary" :loading="loading" @click="saveActivity">{{ activityForm.id ? '保存活动' : '创建活动' }}</UiButton>
      </template>
    </UiDrawer>

    <!-- 答题明细抽屉 -->
    <UiDrawer v-model="showAttemptDetail" title="答题明细" description="查看该次答题的得分与逐题作答结果。" size="lg">
      <UiSkeleton v-if="loading && !attemptDetail" :rows="5" />
      <div v-else-if="attemptDetail" class="ui-stack">
        <div class="ui-detail-grid">
          <div class="ui-detail-item">
            <span class="ui-detail-label">记录 ID</span>
            <span class="ui-detail-value mono">{{ attemptDetail.id }}</span>
          </div>
          <div class="ui-detail-item">
            <span class="ui-detail-label">用户</span>
            <span class="ui-detail-value">{{ attemptDetail.username || `用户 #${attemptDetail.user_id}` }}</span>
          </div>
          <div class="ui-detail-item">
            <span class="ui-detail-label">得分</span>
            <span class="ui-detail-value">{{ attemptDetail.score }} 分</span>
          </div>
          <div class="ui-detail-item">
            <span class="ui-detail-label">结果</span>
            <UiBadge :tone="attemptDetail.passed ? 'green' : 'red'">{{ attemptDetail.passed ? '通过' : '未通过' }}</UiBadge>
          </div>
          <div class="ui-detail-item">
            <span class="ui-detail-label">正确题数</span>
            <span class="ui-detail-value">{{ attemptDetail.correct_count ?? '-' }} / {{ attemptDetail.total_count ?? '-' }}</span>
          </div>
          <div class="ui-detail-item">
            <span class="ui-detail-label">提交时间</span>
            <span class="ui-detail-value">{{ formatDateTime(attemptDetail.submitted_at || attemptDetail.created_at) }}</span>
          </div>
        </div>
        <template v-if="Array.isArray(attemptDetail.answers) && attemptDetail.answers.length">
          <div class="ui-table-wrap">
            <table class="ui-table">
              <thead><tr><th class="num">#</th><th>题目</th><th>作答</th><th>正确答案</th><th>结果</th><th class="num">得分</th></tr></thead>
              <tbody>
                <tr v-for="(ans, index) in attemptDetail.answers" :key="ans.question_id || index">
                  <td class="num">{{ index + 1 }}</td>
                  <td class="wrap">{{ ans.stem || `题目 #${ans.question_id ?? '-'}` }}</td>
                  <td>{{ (ans.option_ids || []).join(', ') || '-' }}</td>
                  <td>{{ (ans.correct_option_ids || []).join(', ') || '-' }}</td>
                  <td><UiBadge :tone="ans.is_correct ? 'green' : 'red'">{{ ans.is_correct ? '正确' : '错误' }}</UiBadge></td>
                  <td class="num">{{ ans.score ?? '-' }} / {{ ans.max_score ?? '-' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </template>
        <UiAlert v-else tone="info">该记录暂无逐题作答明细。</UiAlert>
      </div>
      <template #footer>
        <UiButton @click="showAttemptDetail = false">关闭</UiButton>
      </template>
    </UiDrawer>

    <!-- 竞赛排行 -->
    <UiDrawer v-model="showRanking" title="知识竞赛排行" size="lg">
      <pre v-if="ranking" class="ui-pre">{{ JSON.stringify(ranking, null, 2) }}</pre>
      <UiEmpty v-else title="暂无排行数据" icon="award" />
      <template #footer><UiButton @click="showRanking = false">关闭</UiButton></template>
    </UiDrawer>

    <!-- 排行榜预览 -->
    <UiDrawer v-model="showLeaderboardPreview" title="排行榜预览" size="lg">
      <pre v-if="leaderboardPreview" class="ui-pre">{{ JSON.stringify(leaderboardPreview, null, 2) }}</pre>
      <UiEmpty v-else title="暂无预览数据" icon="chart" />
      <template #footer><UiButton @click="showLeaderboardPreview = false">关闭</UiButton></template>
    </UiDrawer>
  </section>
</template>

<style scoped>
.mono { font-family: var(--font-mono); font-size: 12px; color: var(--c-text-2); }
.stem-cell { display: block; max-width: 440px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.rules-grid { display: grid; gap: 18px; }
.rule-actions { display: flex; justify-content: flex-end; gap: 8px; flex-wrap: wrap; }
.options-box {
  display: grid;
  gap: 10px;
  padding: 14px;
  border: 1px solid var(--c-border);
  border-radius: 10px;
  background: var(--c-panel-2);
}
.options-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.options-head strong { display: block; font-size: 12.5px; color: var(--c-text); }
.options-head span { color: var(--c-text-3); font-size: 12px; }
.option-list { display: grid; gap: 8px; }
.option-row { display: flex; align-items: center; gap: 8px; }
.option-mark {
  flex: none;
  width: 24px;
  height: 24px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--c-border-strong);
  border-radius: 50%;
  background: var(--c-panel);
  color: #fff;
  cursor: pointer;
  transition: background var(--t-fast), border-color var(--t-fast);
}
.option-mark.is-answer { border-color: var(--c-primary); background: var(--c-primary); }
.option-key { flex: none; width: 18px; color: var(--c-text-2); font-size: 12.5px; font-weight: 600; }
.option-remove { flex: none; }
.option-remove:disabled { opacity: 0.35; cursor: not-allowed; }
.foot-spacer { flex: 1; }

.question-picker { display: grid; gap: 12px; }
.selected-box,
.picker-panel {
  display: grid;
  gap: 10px;
  padding: 12px;
  border: 1px solid var(--c-border);
  border-radius: 10px;
  background: var(--c-panel-2);
}
.selected-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.selected-head strong { font-size: 12.5px; color: var(--c-text); }
.selected-head span { margin-left: 8px; color: var(--c-text-3); font-size: 12px; }
.selected-list { display: grid; gap: 6px; }
.selected-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border: 1px solid var(--c-border);
  border-radius: 8px;
  background: var(--c-panel);
}
.selected-order {
  flex: none;
  width: 22px;
  height: 22px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  background: var(--c-primary-weak);
  color: var(--c-primary);
  font-size: 11.5px;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
}
.selected-main { flex: 1; min-width: 0; display: grid; gap: 3px; }
.selected-stem {
  color: var(--c-text);
  font-size: 12.5px;
  line-height: 1.45;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.selected-meta { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; color: var(--c-text-3); font-size: 11.5px; }
.selected-missing { color: #dc2626; }
.selected-actions { flex: none; display: flex; align-items: center; gap: 2px; }
.selected-actions .ui-icon-btn:disabled { opacity: 0.3; cursor: not-allowed; }
.picker-empty { margin: 0; padding: 12px 0; color: var(--c-text-3); font-size: 12.5px; text-align: center; }
.picker-toolbar { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.picker-toolbar .ui-filter-search { flex: 1; min-width: 160px; }
.picker-toolbar .ui-filter-search .ui-input { width: 100%; min-width: 0; }
.picker-toolbar .ui-select { height: 34px; }
.picker-list { display: grid; gap: 6px; max-height: 280px; overflow-y: auto; padding-right: 2px; }
.picker-row {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 9px 10px;
  border: 1px solid var(--c-border);
  border-radius: 8px;
  background: var(--c-panel);
  cursor: pointer;
  transition: border-color var(--t-fast), background var(--t-fast);
}
.picker-row:hover { border-color: var(--c-border-strong); }
.picker-row.is-selected { border-color: var(--c-primary); background: var(--c-primary-weak); }
.picker-row input { flex: none; width: 15px; height: 15px; margin-top: 2px; accent-color: var(--c-primary); }
.picker-main { flex: 1; min-width: 0; display: grid; gap: 3px; }
.picker-stem { color: var(--c-text); font-size: 12.5px; line-height: 1.45; }
.picker-meta { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; color: var(--c-text-3); font-size: 11.5px; }

.exam-preview { display: grid; gap: 14px; }
.exam-preview__head {
  display: grid;
  gap: 8px;
  padding: 16px;
  border: 1px solid var(--c-border);
  border-radius: 12px;
  background: var(--c-panel-2);
}
.exam-preview__head h3 { margin: 0; font-size: 16px; font-weight: 650; color: var(--c-text); }
.exam-preview__desc { margin: 0; color: var(--c-text-2); font-size: 13px; line-height: 1.6; }
.exam-preview__meta { display: flex; flex-wrap: wrap; gap: 8px; }
.exam-meta-chip {
  padding: 3px 10px;
  border-radius: 999px;
  background: var(--c-panel);
  border: 1px solid var(--c-border);
  color: var(--c-text-2);
  font-size: 12px;
}
.exam-preview__list { display: grid; gap: 10px; margin: 0; padding: 0; list-style: none; }
.exam-preview__q {
  display: grid;
  gap: 8px;
  padding: 14px;
  border: 1px solid var(--c-border);
  border-radius: 10px;
  background: var(--c-panel);
}
.exam-preview__qhead { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; }
.exam-preview__no {
  flex: none;
  width: 22px;
  height: 22px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  background: var(--c-primary-weak);
  color: var(--c-primary);
  font-size: 11.5px;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
}
.exam-preview__score { margin-left: auto; color: var(--c-text-2); font-size: 12px; font-variant-numeric: tabular-nums; }
.exam-preview__stem { margin: 0; color: var(--c-text); font-size: 13.5px; line-height: 1.6; }
.exam-preview__options { display: grid; gap: 6px; margin: 0; padding: 0; list-style: none; }
.exam-preview__options li {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 10px;
  border: 1px solid var(--c-border);
  border-radius: 8px;
  background: var(--c-panel-2);
  color: var(--c-text-2);
  font-size: 12.5px;
  line-height: 1.5;
}
.exam-preview__options li.is-correct { border-color: #86efac; background: #f0fdf4; color: var(--c-text); }
.exam-preview__optkey { flex: none; width: 18px; color: var(--c-text-3); font-weight: 650; }
.exam-preview__opttext { flex: 1; min-width: 0; }
.exam-preview__correct {
  flex: none;
  padding: 1px 7px;
  border-radius: 999px;
  background: #dcfce7;
  color: #15803d;
  font-size: 11px;
  font-weight: 600;
}
.exam-preview__analysis {
  padding: 9px 10px;
  border-radius: 8px;
  background: var(--c-panel-2);
  color: var(--c-text-2);
  font-size: 12.5px;
  line-height: 1.6;
}
.exam-preview__missing {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #dc2626;
  font-size: 12.5px;
}
</style>
