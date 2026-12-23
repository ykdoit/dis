<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { api, type QuizActivityDetail, type QuizAttemptResult, type QuizRankingData, type QuizRecordItem } from '../../api/client'
import UiIcon from '../../components/ui/UiIcon.vue'
import H5Empty from '../components/H5Empty.vue'
import H5Loading from '../components/H5Loading.vue'
import H5QuizRanking from '../components/H5QuizRanking.vue'
import { toast } from '../../composables/useToast'
import { isLoggedIn } from '../auth'
import { goBack, navigate } from '../router'
import { formatDateTime } from '../../utils/admin'
import { formatClock, formatDuration } from '../format'

const props = defineProps<{ id: string }>()

const loading = ref(true)
const error = ref('')
const activity = ref<QuizActivityDetail | null>(null)
const records = ref<QuizRecordItem[]>([])
const recordsTotal = ref(0)
const ranking = ref<QuizRankingData | null>(null)
const rankingLoading = ref(false)
const rankingError = ref('')

const phase = ref<'intro' | 'countdown' | 'playing' | 'result'>('intro')
const currentIdx = ref(0)
const answers = ref<Record<number, number[]>>({})
const submitting = ref(false)
const result = ref<QuizAttemptResult | null>(null)
const startedAt = ref(0)
const idempotencyKey = ref('')
const submitError = ref('')
const countdownLeft = ref(3)
const remainingSeconds = ref(0)
const elapsedSeconds = ref(0)
const timeExpired = ref(false)
let countdownTimer: number | undefined
let answerTimer: number | undefined

const loggedIn = computed(() => isLoggedIn())
const questions = computed(() => activity.value?.questions || [])
const currentQuestion = computed(() => questions.value[currentIdx.value] || null)
const total = computed(() => questions.value.length)
const durationMinutes = computed(() => Math.max(1, Number(activity.value?.duration_minutes || 10)))
const limitSeconds = computed(() => durationMinutes.value * 60)
const progressPercent = computed(() => (total.value ? Math.round(((currentIdx.value + 1) / total.value) * 100) : 0))
const answeredCount = computed(
  () => questions.value.filter((q) => (answers.value[q.id] || []).length > 0).length,
)
const unansweredCount = computed(() => Math.max(total.value - answeredCount.value, 0))
const maxAttempts = computed(() => activity.value?.max_attempts || 1)
const attemptsUsed = computed(() => recordsTotal.value)
const canStart = computed(() => attemptsUsed.value < maxAttempts.value)
const notStarted = computed(() => {
  if (!activity.value?.start_at) return false
  return new Date(activity.value.start_at).getTime() > Date.now()
})

function optionLabel(option: { id: number; key?: string; text: string }): string {
  return `${option.key || option.id}. ${option.text}`
}

function optionText(questionId: number, ids?: number[]): string {
  if (!ids || !ids.length) return '未作答'
  const question = questions.value.find((q) => q.id === questionId)
  if (!question) return ids.join(', ')
  const parts = ids.map((id) => {
    const option = question.options.find((o) => o.id === id)
    return option ? optionLabel(option) : `选项 ${id}`
  })
  return parts.join('；')
}

function clearCountdownTimer() {
  if (countdownTimer !== undefined) {
    window.clearInterval(countdownTimer)
    countdownTimer = undefined
  }
}

function clearAnswerTimer() {
  if (answerTimer !== undefined) {
    window.clearInterval(answerTimer)
    answerTimer = undefined
  }
}

function clearTimers() {
  clearCountdownTimer()
  clearAnswerTimer()
}

async function loadRecords() {
  if (!isLoggedIn() || !activity.value) return
  try {
    const res = await api.quizRecords({ activity_id: activity.value.id, page: 1, page_size: 20 })
    records.value = res.items
    recordsTotal.value = res.total
  } catch {
    records.value = []
    recordsTotal.value = 0
  }
}

async function loadRanking() {
  if (!activity.value) return
  rankingLoading.value = true
  rankingError.value = ''
  try {
    ranking.value = await api.quizRanking(activity.value.id, 10)
  } catch (e) {
    rankingError.value = e instanceof Error ? e.message : String(e)
  } finally {
    rankingLoading.value = false
  }
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    activity.value = await api.quizActivity(Number(props.id))
    await Promise.all([loadRecords(), loadRanking()])
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
}

function startQuiz() {
  if (!activity.value || phase.value === 'countdown') return
  if (!loggedIn.value) {
    toast.info('请先登录后开始答题')
    navigate('/profile', { redirect: `/quiz/${activity.value.id}` })
    return
  }
  if (notStarted.value) {
    toast.warning('答题活动尚未开始')
    return
  }
  if (!canStart.value) {
    toast.warning('已达到该活动的最大答题次数')
    return
  }
  clearTimers()
  answers.value = {}
  currentIdx.value = 0
  result.value = null
  submitError.value = ''
  timeExpired.value = false
  elapsedSeconds.value = 0
  remainingSeconds.value = limitSeconds.value
  countdownLeft.value = 3
  phase.value = 'countdown'
  window.scrollTo({ top: 0, behavior: 'auto' })

  const endsAt = Date.now() + 3000
  countdownTimer = window.setInterval(() => {
    const left = Math.ceil((endsAt - Date.now()) / 1000)
    if (left <= 0) {
      clearCountdownTimer()
      countdownLeft.value = 0
      beginAnswering()
    } else {
      countdownLeft.value = left
    }
  }, 100)
}

function cancelCountdown() {
  clearCountdownTimer()
  countdownLeft.value = 3
  phase.value = 'intro'
}

function beginAnswering() {
  startedAt.value = Date.now()
  elapsedSeconds.value = 0
  remainingSeconds.value = limitSeconds.value
  timeExpired.value = false
  idempotencyKey.value =
    typeof crypto !== 'undefined' && 'randomUUID' in crypto
      ? crypto.randomUUID()
      : `quiz-${Date.now()}-${Math.random().toString(36).slice(2)}`
  phase.value = 'playing'
  window.scrollTo({ top: 0, behavior: 'auto' })
  clearAnswerTimer()
  answerTimer = window.setInterval(() => {
    const elapsed = Math.floor((Date.now() - startedAt.value) / 1000)
    elapsedSeconds.value = elapsed
    remainingSeconds.value = Math.max(0, limitSeconds.value - elapsed)
    if (remainingSeconds.value <= 0) {
      clearAnswerTimer()
      if (!timeExpired.value) {
        timeExpired.value = true
        toast.warning('答题时间已到，系统正在自动提交答卷')
        void submitQuiz(true)
      }
    }
  }, 250)
}

function toggleOption(optionId: number) {
  const question = currentQuestion.value
  if (!question || timeExpired.value) return
  const current = answers.value[question.id] || []
  if (question.question_type === 'multiple') {
    answers.value = {
      ...answers.value,
      [question.id]: current.includes(optionId) ? current.filter((id) => id !== optionId) : [...current, optionId],
    }
  } else {
    answers.value = { ...answers.value, [question.id]: current.includes(optionId) ? [] : [optionId] }
  }
}

function prevQuestion() {
  if (currentIdx.value > 0) {
    currentIdx.value -= 1
    window.scrollTo({ top: 0, behavior: 'auto' })
  }
}

function nextQuestion() {
  if (currentIdx.value < total.value - 1) {
    currentIdx.value += 1
    window.scrollTo({ top: 0, behavior: 'auto' })
  }
}

async function submitQuiz(force = false) {
  if (!activity.value || submitting.value) return
  if (!force && !timeExpired.value && unansweredCount.value > 0) {
    toast.warning(`还有 ${unansweredCount.value} 题未作答，请完成后再提交`)
    return
  }
  submitting.value = true
  submitError.value = ''
  try {
    const elapsed = Math.min(
      Math.max(elapsedSeconds.value, Math.floor((Date.now() - startedAt.value) / 1000)),
      limitSeconds.value,
    )
    const payload = questions.value.map((q) => ({ question_id: q.id, option_ids: answers.value[q.id] || [] }))
    result.value = await api.submitAttempt(activity.value.id, payload, idempotencyKey.value, elapsed)
    clearAnswerTimer()
    phase.value = 'result'
    toast.success('答卷已提交')
    window.scrollTo({ top: 0, behavior: 'auto' })
    await Promise.all([loadRecords(), loadRanking()])
  } catch (e) {
    submitError.value = e instanceof Error ? e.message : String(e)
    toast.error(submitError.value)
  } finally {
    submitting.value = false
  }
}

function backToIntro() {
  clearTimers()
  phase.value = 'intro'
  result.value = null
  answers.value = {}
  currentIdx.value = 0
  timeExpired.value = false
  submitError.value = ''
  countdownLeft.value = 3
}

function handleBack() {
  if (phase.value === 'countdown') {
    cancelCountdown()
    return
  }
  if (phase.value === 'playing') {
    backToIntro()
    return
  }
  goBack('/quiz')
}

onMounted(load)
onBeforeUnmount(clearTimers)
</script>

<template>
  <div class="h5-page h5-page--narrow">
    <button type="button" class="h5-back" @click="handleBack">
      <UiIcon name="arrow-left" :size="16" />{{
        phase === 'countdown' ? '取消准备' : phase === 'playing' ? '退出答题' : '返回答题活动'
      }}
    </button>

    <div v-if="loading" class="h5-card h5-card--pad"><H5Loading :rows="6" cover /></div>
    <div v-else-if="error" class="h5-card h5-card--pad">
      <H5Empty title="答题活动加载失败" :description="error" icon="alert">
        <div class="h5-toolbar" style="justify-content: center">
          <button type="button" class="h5-btn h5-btn--secondary h5-btn--sm" @click="load">重新加载</button>
          <button type="button" class="h5-btn h5-btn--ghost h5-btn--sm" @click="navigate('/quiz')">返回列表</button>
        </div>
      </H5Empty>
    </div>

    <template v-else-if="activity">
      <!-- 活动介绍 -->
      <template v-if="phase === 'intro'">
        <section class="h5-article">
          <img v-if="activity.cover_url" class="h5-article__cover" :src="activity.cover_url" :alt="activity.title" />
          <div class="h5-article__body">
            <div class="h5-toolbar">
              <span class="h5-badge is-green">在线答题</span>
              <span v-if="activity.exam_title" class="h5-badge is-blue">{{ activity.exam_title }}</span>
            </div>
            <h1 class="h5-article__title">{{ activity.title }}</h1>
            <p v-if="activity.description" class="h5-page-desc" style="font-size: 13.5px">{{ activity.description }}</p>
            <div class="h5-stats-grid h5-stats-grid--4">
              <div class="h5-stat"><strong>{{ total }}</strong><span>题目数</span></div>
              <div class="h5-stat"><strong>{{ durationMinutes }}</strong><span>限时（分钟）</span></div>
              <div class="h5-stat"><strong>{{ activity.pass_score ?? 60 }}</strong><span>及格分</span></div>
              <div class="h5-stat"><strong>{{ activity.max_attempts ?? 1 }}</strong><span>答题次数</span></div>
            </div>
            <div class="h5-activity-card__meta">
              <span><UiIcon name="users" :size="12" /> {{ activity.participant_count ?? 0 }} 人参与</span>
              <span v-if="activity.start_at"><UiIcon name="clock" :size="12" /> 开始 {{ formatDateTime(activity.start_at) }}</span>
              <span v-if="activity.end_at"><UiIcon name="clock" :size="12" /> 截止 {{ formatDateTime(activity.end_at) }}</span>
            </div>

            <div v-if="!loggedIn" class="h5-form-error" style="background: var(--h5-primary-soft); border-color: #d6e4fb; color: #1d4ed8">
              登录后即可参加答题，并保存答题记录与成绩。
            </div>
            <div v-else-if="notStarted" class="h5-form-error" style="background: var(--h5-amber-soft); border-color: #fde68a; color: var(--h5-amber)">
              答题活动尚未开始，请稍后再来。
            </div>
            <div v-else-if="!canStart" class="h5-form-error">
              已达到最大答题次数（{{ maxAttempts }} 次），可查看下方历史成绩。
            </div>

            <button
              type="button"
              class="h5-btn h5-btn--primary h5-btn--block"
              :disabled="!canStart && loggedIn"
              @click="startQuiz"
            >
              <UiIcon name="play" :size="16" />
              {{ !loggedIn ? '登录后开始答题' : !canStart ? '已达最大答题次数' : '开始答题' }}
            </button>
            <p class="h5-quiz-ready-tip">点击开始后将进行 3 秒准备倒计时，整卷限时 {{ durationMinutes }} 分钟，时间到自动交卷。</p>

            <div v-if="loggedIn && records.length" class="h5-section">
              <h2 class="h5-section-title" style="font-size: 14px">我的答题记录</h2>
              <div class="h5-list">
                <div v-for="record in records" :key="record.id" class="h5-row" style="cursor: default">
                  <span class="h5-row__icon" :style="{ background: record.passed ? 'var(--h5-green-soft)' : 'var(--h5-red-soft)', color: record.passed ? 'var(--h5-green)' : 'var(--h5-red)' }">
                    <UiIcon :name="record.passed ? 'check' : 'close'" :size="17" />
                  </span>
                  <span class="h5-row__body">
                    <span class="h5-row__title">{{ record.score }} 分 · {{ record.passed ? '通过' : '未通过' }}</span>
                    <span class="h5-row__sub">
                      正确 {{ record.correct_count ?? 0 }} / {{ record.total_count ?? 0 }} 题 · {{ formatDateTime(record.submitted_at || record.created_at) }}
                    </span>
                  </span>
                </div>
              </div>
            </div>

            <div class="h5-section">
              <div class="h5-section-head">
                <h2 class="h5-section-title" style="font-size: 14px">答题排名</h2>
                <button type="button" class="h5-section-more" :disabled="rankingLoading" @click="loadRanking">
                  刷新 <UiIcon name="refresh" :size="12" />
                </button>
              </div>
              <H5QuizRanking
                :ranking="ranking"
                :loading="rankingLoading"
                :error="rankingError"
                @refresh="loadRanking"
              />
            </div>
          </div>
        </section>
      </template>

      <!-- 开始前倒计时 -->
      <template v-else-if="phase === 'countdown'">
        <section class="h5-countdown-card">
          <span class="h5-badge is-blue">{{ activity.title }}</span>
          <div class="h5-countdown-ring" :key="countdownLeft" aria-live="polite" aria-label="答题开始倒计时">
            <strong>{{ countdownLeft }}</strong>
            <span>秒</span>
          </div>
          <h2>请准备好，答题即将开始</h2>
          <p>共 {{ total }} 题 · 限时 {{ durationMinutes }} 分钟 · 及格 {{ activity.pass_score ?? 60 }} 分</p>
          <button type="button" class="h5-btn h5-btn--ghost h5-btn--sm" @click="cancelCountdown">取消</button>
        </section>
      </template>

      <!-- 答题中 -->
      <template v-else-if="phase === 'playing' && currentQuestion">
        <section class="h5-card h5-card--pad" style="display: grid; gap: 16px">
          <div style="display: grid; gap: 8px">
            <div class="h5-question__head">
              <span>第 {{ currentIdx + 1 }} / {{ total }} 题</span>
              <span class="h5-quiz-head-right">
                <span>已答 {{ answeredCount }} 题</span>
                <span class="h5-quiz-timer" :class="{ 'is-danger': remainingSeconds <= 60 }">
                  <UiIcon name="clock" :size="13" />{{ formatClock(remainingSeconds) }}
                </span>
              </span>
            </div>
            <div class="h5-progress"><span :style="{ width: `${progressPercent}%` }" /></div>
          </div>

          <div class="h5-question">
            <div class="h5-question__head">
              <span class="h5-badge is-blue">
                {{ currentQuestion.question_type === 'multiple' ? '多选题' : currentQuestion.question_type === 'judge' ? '判断题' : '单选题' }}
              </span>
              <span>{{ currentQuestion.score }} 分</span>
            </div>
            <h2 class="h5-question__stem">{{ currentQuestion.stem }}</h2>
            <div class="h5-options">
              <button
                v-for="option in currentQuestion.options"
                :key="option.id"
                type="button"
                class="h5-option"
                :class="{ selected: (answers[currentQuestion.id] || []).includes(option.id) }"
                :disabled="timeExpired"
                @click="toggleOption(option.id)"
              >
                <span class="h5-option__mark">
                  <UiIcon v-if="(answers[currentQuestion.id] || []).includes(option.id)" name="check" :size="12" :stroke-width="2.6" />
                </span>
                <span class="h5-option__key">{{ option.key || option.id }}</span>
                <span class="h5-option__text">{{ option.text }}</span>
              </button>
            </div>
          </div>

          <div v-if="submitError || timeExpired" class="h5-form-error" role="alert">
            <UiIcon name="alert" :size="16" />
            <span>{{ submitError || '答题时间已到，正在自动提交已作答内容…' }}</span>
          </div>

          <div class="h5-quiz-nav">
            <template v-if="timeExpired">
              <span />
              <button type="button" class="h5-btn h5-btn--primary" :disabled="submitting" @click="submitQuiz(true)">
                <UiIcon name="check" :size="16" />{{ submitting ? '提交中…' : '立即提交答卷' }}
              </button>
            </template>
            <template v-else>
              <button type="button" class="h5-btn h5-btn--secondary h5-btn--sm" :disabled="currentIdx === 0" @click="prevQuestion">
                <UiIcon name="chevron-left" :size="15" />上一题
              </button>
              <button
                v-if="currentIdx < total - 1"
                type="button"
                class="h5-btn h5-btn--primary h5-btn--sm"
                @click="nextQuestion"
              >
                下一题<UiIcon name="chevron-right" :size="15" />
              </button>
              <button
                v-else
                type="button"
                class="h5-btn h5-btn--primary"
                :disabled="submitting"
                @click="submitQuiz(false)"
              >
                <UiIcon name="check" :size="16" />{{ submitting ? '提交中…' : `提交答卷（${answeredCount}/${total}）` }}
              </button>
            </template>
          </div>
        </section>
      </template>

      <!-- 成绩结果 -->
      <template v-else-if="phase === 'result' && result">
        <section class="h5-result-hero">
          <span>本次得分</span>
          <strong>{{ result.score }}</strong>
          <span>{{ result.passed ? '恭喜通过答题！' : '未达到及格分，继续加油' }}</span>
          <div class="h5-toolbar" style="justify-content: center">
            <span class="h5-badge" :class="result.passed ? 'is-green' : 'is-red'">{{ result.passed ? '通过' : '未通过' }}</span>
            <span class="h5-badge is-blue">正确 {{ result.correct_count }} / {{ result.total_count }} 题</span>
            <span v-if="result.duration_seconds" class="h5-badge is-gray">用时 {{ formatDuration(result.duration_seconds) }}</span>
          </div>
          <div v-if="ranking?.me" class="h5-result-rank">
            <UiIcon name="award" :size="15" />当前排名 第 {{ ranking.me.rank }} 名 · 共 {{ ranking.total_participants }} 人
          </div>
        </section>

        <div class="h5-toolbar" style="justify-content: center">
          <button v-if="canStart" type="button" class="h5-btn h5-btn--secondary h5-btn--sm" @click="startQuiz">
            <UiIcon name="refresh" :size="15" />再考一次
          </button>
          <button type="button" class="h5-btn h5-btn--secondary h5-btn--sm" @click="backToIntro">
            <UiIcon name="award" :size="15" />查看答题排名
          </button>
          <button type="button" class="h5-btn h5-btn--secondary h5-btn--sm" @click="navigate('/quiz/records')">
            <UiIcon name="list" :size="15" />答题记录
          </button>
          <button type="button" class="h5-btn h5-btn--ghost h5-btn--sm" @click="navigate('/quiz')">返回活动列表</button>
        </div>

        <section v-if="ranking && ranking.items.length" class="h5-section">
          <h2 class="h5-section-title" style="font-size: 14px">答题排名</h2>
          <H5QuizRanking :ranking="ranking" :loading="rankingLoading" :error="rankingError" :limit="5" @refresh="loadRanking" />
        </section>

        <section class="h5-section">
          <h2 class="h5-section-title">作答解析</h2>
          <div class="h5-list">
            <div
              v-for="(ans, index) in result.answers"
              :key="ans.question_id"
              class="h5-answer-item"
              :class="{ 'is-wrong': !ans.is_correct }"
            >
              <div class="h5-answer-item__head">
                <span>{{ index + 1 }}. {{ ans.stem || `题目 #${ans.question_id}` }}</span>
                <span class="h5-badge" :class="ans.is_correct ? 'is-green' : 'is-red'">{{ ans.is_correct ? '正确' : '错误' }}</span>
              </div>
              <div class="h5-answer-item__meta">
                你的选择：{{ optionText(ans.question_id, ans.option_ids) }}<br />
                正确答案：{{ optionText(ans.question_id, ans.correct_option_ids) }}<br />
                得分：{{ ans.score ?? 0 }} / {{ ans.max_score ?? 0 }}
              </div>
              <div v-if="ans.analysis" class="h5-answer-item__analysis">解析：{{ ans.analysis }}</div>
            </div>
          </div>
        </section>
      </template>
    </template>
  </div>
</template>

<style scoped>
.h5-stats-grid--4 {
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}
.h5-stats-grid--4 .h5-stat {
  padding: 11px 6px;
}
.h5-stats-grid--4 .h5-stat strong {
  font-size: 17px;
}
.h5-quiz-ready-tip {
  margin: -6px 0 0;
  color: var(--h5-ink-3);
  font-size: 11.5px;
  line-height: 1.55;
  text-align: center;
}
.h5-countdown-card {
  display: grid;
  gap: 14px;
  justify-items: center;
  padding: 32px 18px;
  border: 1px solid var(--h5-line);
  border-radius: 20px;
  background: #fff;
  box-shadow: var(--h5-shadow);
  text-align: center;
}
.h5-countdown-card h2 {
  margin: 0;
  color: var(--h5-ink);
  font-size: 18px;
  font-weight: 700;
}
.h5-countdown-card p {
  margin: 0;
  color: var(--h5-ink-2);
  font-size: 13px;
  line-height: 1.6;
}
.h5-countdown-ring {
  width: 132px;
  height: 132px;
  display: grid;
  place-items: center;
  align-content: center;
  gap: 2px;
  border-radius: 50%;
  background: linear-gradient(145deg, #2f7ff0, #1b58c8);
  color: #fff;
  box-shadow: 0 14px 34px rgba(29, 95, 224, 0.28), inset 0 0 0 8px rgba(255, 255, 255, 0.16);
  animation: h5-countdown-pop 0.45s ease;
}
.h5-countdown-ring strong {
  font-size: 52px;
  font-weight: 750;
  line-height: 1;
  font-variant-numeric: tabular-nums;
}
.h5-countdown-ring span {
  font-size: 12px;
  opacity: 0.86;
}
@keyframes h5-countdown-pop {
  0% { transform: scale(0.84); opacity: 0.6; }
  60% { transform: scale(1.04); opacity: 1; }
  100% { transform: scale(1); opacity: 1; }
}
.h5-quiz-head-right {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  justify-content: flex-end;
}
.h5-quiz-timer {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 8px;
  border-radius: 999px;
  background: var(--h5-primary-soft);
  color: var(--h5-primary);
  font-size: 12px;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
}
.h5-quiz-timer.is-danger {
  background: var(--h5-red-soft);
  color: var(--h5-red);
}
.h5-result-rank {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 5px 11px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.16);
  color: #fff;
  font-size: 12px;
  font-weight: 600;
}
@media (max-width: 420px) {
  .h5-stats-grid--4 {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .h5-quiz-head-right > span:first-child {
    display: none;
  }
}
</style>
