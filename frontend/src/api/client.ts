export interface ParamSchemaItem {
  label: string
  type: string
  min?: number
  max?: number
  step?: number
}

export interface ModelItem {
  id: number
  code: string
  name: string
  disaster_type: string
  version: string
  service: string
  enabled: boolean
  params_schema: Record<string, ParamSchemaItem>
  params: Record<string, unknown>
  config_version: number
}

export interface Scenario {
  id: number
  name: string
  disaster_type: string
  model_code: string
  meta: Record<string, unknown>
  params: Record<string, unknown>
  status: string
  created_at: string
  updated_at: string
}

export type RunStatus = 'pending' | 'running' | 'success' | 'failed' | 'cancelled'

export interface SimRun {
  id: string
  scenario_id: number
  model_code: string
  model_version: string
  config_version: number
  params_snapshot: Record<string, unknown>
  status: RunStatus
  progress: number
  stage: string
  error?: string | null
  result_dir: string
  created_at: string
  started_at?: string | null
  finished_at?: string | null
}

export interface Snapshot {
  step_index: number
  sim_time: string
  files: Record<string, string>
  indicators: Record<string, number>
}

const BASE = '/api/v1'
const TOKEN_KEY =
  typeof document !== 'undefined' && document.documentElement.dataset.app === 'h5'
    ? 'natdis_h5_access_token'
    : 'natdis_access_token'

export function getToken(): string {
  return localStorage.getItem(TOKEN_KEY) || ''
}

export function setToken(token: string): void {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

export interface ApiEnvelope<T> {
  code: string
  message: string
  data: T
  request_id?: string
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const isForm = typeof FormData !== 'undefined' && init?.body instanceof FormData
  const headers: Record<string, string> = {
    ...(isForm ? {} : { 'Content-Type': 'application/json' }),
    ...((init?.headers as Record<string, string>) || {}),
  }
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  const res = await fetch(BASE + path, { ...init, headers })
  if (!res.ok) {
    const text = await res.text().catch(() => '')
    try {
      const parsed = JSON.parse(text)
      throw new Error(parsed.message || text || `请求失败 (${res.status})`)
    } catch (err) {
      if (err instanceof Error && err.message && !err.message.startsWith('Unexpected')) throw err
      throw new Error(text || `请求失败 (${res.status})`)
    }
  }
  if (res.status === 204) return undefined as T
  const text = await res.text()
  if (!text) return undefined as T
  const body = JSON.parse(text)
  if (body && typeof body === 'object' && typeof body.code === 'string' && 'data' in body) {
    return (body as ApiEnvelope<T>).data
  }
  return body as T
}

async function download(path: string, filename: string): Promise<void> {
  const response = await fetch(BASE + path, {
    headers: getToken() ? { Authorization: `Bearer ${getToken()}` } : {},
  })
  if (!response.ok) throw new Error(`导出失败：${response.status}`)
  const blob = await response.blob()
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  anchor.click()
  URL.revokeObjectURL(url)
}

function qs(params: Record<string, unknown>): string {
  const query = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') query.set(key, String(value))
  })
  const text = query.toString()
  return text ? `?${text}` : ''
}

export const api = {
  listModels: () => request<ModelItem[]>('/models'),
  updateModel: (code: string, body: Record<string, unknown>) =>
    request<ModelItem>(`/models/${code}`, { method: 'PATCH', body: JSON.stringify(body) }),
  listScenarios: () => request<Scenario[]>('/scenarios'),
  createScenario: (body: Partial<Scenario>) =>
    request<Scenario>('/scenarios', { method: 'POST', body: JSON.stringify(body) }),
  listRuns: (scenarioId?: number) =>
    request<SimRun[]>(`/sim/runs${scenarioId ? `?scenario_id=${scenarioId}` : ''}`),
  createRun: (scenarioId: number) =>
    request<SimRun>('/sim/runs', {
      method: 'POST',
      body: JSON.stringify({ scenario_id: scenarioId }),
    }),
  getRun: (id: string) => request<SimRun>(`/sim/runs/${id}`),
  getSnapshots: (id: string) => request<Snapshot[]>(`/sim/runs/${id}/snapshots`),
  cancelRun: (id: string) => request<SimRun>(`/sim/runs/${id}/cancel`, { method: 'POST' }),

  // 认证（/api/v1/auth）
  login: (account: string, password: string, client: 'public' | 'admin' = 'public') =>
    request<{ access_token: string; refresh_token: string; user: UserProfile }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ account, password, client }),
    }),
  sendSmsCode: (phone: string) =>
    request<{ expires_in: number; resend_after: number; debug_code?: string }>('/auth/sms-codes', {
      method: 'POST',
      body: JSON.stringify({ phone, scene: 'login', client: 'admin' }),
    }),
  smsLogin: (phone: string, code: string) =>
    request<{ access_token: string; refresh_token: string; user: UserProfile }>('/auth/login/sms', {
      method: 'POST',
      body: JSON.stringify({ phone, code, client: 'admin' }),
    }),
  register: (body: { username: string; password: string; phone: string; nickname?: string }) =>
    request<UserProfile>('/auth/register', { method: 'POST', body: JSON.stringify(body) }),
  logout: () => request<void>('/auth/logout', { method: 'POST' }),
  me: () => request<UserProfile>('/auth/me'),

  // 公众端（/api/v1/public）
  publicHome: () => request<HomeData>('/public/home'),
  publicContents: (params: Record<string, unknown> | string = '') =>
    request<PageResult<ContentItem>>('/public/contents' + (typeof params === 'string' ? params : qs(params))),
  publicContent: (id: number) => request<ContentItem>(`/public/contents/${id}`),
  searchPublic: (q: string, params: Record<string, unknown> = {}) =>
    request<PageResult<ContentItem>>('/public/search' + qs({ q, ...params })),
  publicDisasters: () => request<DisasterItem[]>('/public/disasters'),
  publicCategories: (params: Record<string, unknown> = {}) =>
    request<CategoryItem[]>('/public/categories' + qs(params)),
  publicBanners: (position?: string) =>
    request<BannerItem[]>('/public/banners' + qs(position ? { position } : {})),
  publicCases: (params: Record<string, unknown> | string = '') =>
    request<PageResult<ContentItem>>('/public/cases' + (typeof params === 'string' ? params : qs(params))),
  publicCase: (id: number) => request<ContentItem>(`/public/cases/${id}`),
  publicGuides: (params: Record<string, unknown> = {}) =>
    request<PageResult<GuideItem>>('/public/guides' + qs(params)),
  publicGuide: (id: number) => request<GuideItem>(`/public/guides/${id}`),
  publicSupplies: (params: Record<string, unknown> = {}) =>
    request<SupplyItem[]>('/public/supplies' + qs(params)),
  publicActivities: (params: Record<string, unknown> = {}) =>
    request<PageResult<ActivityItem>>('/public/activities' + qs(params)),
  publicActivity: (id: number) => request<ActivityItem>(`/public/activities/${id}`),
  publicPlaces: (params: Record<string, unknown> = {}) =>
    request<PageResult<PlaceItem>>('/public/places' + qs(params)),
  nearbyPlaces: (lat: number, lng: number, params: Record<string, unknown> = {}) =>
    request<PageResult<PlaceItem>>('/public/places/nearby' + qs({ lat, lng, ...params })),
  publicPlace: (id: number) => request<PlaceItem>(`/public/places/${id}`),
  publicPlaceRoute: (id: number, fromLat: number, fromLng: number, mode: 'walking' | 'driving' = 'walking') =>
    request<PlaceRoute>(`/public/places/${id}/route` + qs({ from_lat: fromLat, from_lng: fromLng, mode })),
  publicNews: (params: Record<string, unknown> = {}) =>
    request<PageResult<NewsItem>>('/public/news' + qs(params)),
  publicPromoColumns: () => request<PromoColumnItem[]>('/public/promo-columns'),
  quizActivities: (params: Record<string, unknown> = {}) =>
    request<PageResult<QuizActivityItem>>('/public/quiz/activities' + qs(params)),
  quizActivity: (id: number) => request<QuizActivityDetail>(`/public/quiz/activities/${id}`),
  quizRanking: (id: number, limit = 20) =>
    request<QuizRankingData>(`/public/quiz/activities/${id}/ranking` + qs({ limit })),
  submitAttempt: (
    activityId: number,
    answers: { question_id: number; option_ids: number[] }[],
    idempotencyKey?: string,
    durationSeconds = 0,
  ) =>
    request<QuizAttemptResult>('/public/quiz/attempts', {
      method: 'POST',
      headers: idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : undefined,
      body: JSON.stringify({ activity_id: activityId, answers, duration_seconds: durationSeconds }),
    }),
  quizAttempt: (id: string) => request<QuizAttemptDetail>(`/public/quiz/attempts/${id}`),
  quizRecords: (params: Record<string, unknown> = {}) =>
    request<PageResult<QuizRecordItem>>('/public/quiz/records' + qs(params)),
  publicLearningRecords: (params: Record<string, unknown> = {}) =>
    request<PageResult<LearningRecordItem>>('/public/learning-records' + qs(params)),
  submitLearningRecord: (body: { content_id: number; progress: number; duration_seconds: number }) =>
    request<LearningRecordItem>('/public/learning-records', { method: 'POST', body: JSON.stringify(body) }),
  profile: () => request<PublicProfile>('/public/profile'),
  updateProfile: (body: Record<string, unknown>) =>
    request<PublicProfile>('/public/profile', { method: 'PATCH', body: JSON.stringify(body) }),
  publicFeedbackList: (params: Record<string, unknown> = {}) =>
    request<PageResult<FeedbackItem>>('/public/feedback' + qs(params)),
  publicFeedbackDetail: (id: number) => request<FeedbackItem>(`/public/feedback/${id}`),
  submitFeedback: (body: { type: string; title: string; content: string; contact?: string }, idempotencyKey?: string) =>
    request<FeedbackItem>('/public/feedback', {
      method: 'POST',
      headers: idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : undefined,
      body: JSON.stringify(body),
    }),
  trackAccess: (body: { path: string; page: string; source?: string; duration_ms?: number }) =>
    request<{ id: number }>('/public/events/access', { method: 'POST', body: JSON.stringify(body) }),
  trackPromotion: (body: { event_type: string; target_type?: string; target_id?: number | string | null }) =>
    request<{ id: number }>('/public/events/promotion', { method: 'POST', body: JSON.stringify(body) }),

  // 后台管理（/api/v1/admin）
  adminContents: (params: Record<string, unknown> | string = '') =>
    request<PageResult<ContentItem>>('/admin/contents' + (typeof params === 'string' ? params : qs(params))),
  adminContent: (id: number) => request<ContentItem>(`/admin/contents/${id}`),
  createContent: (body: Record<string, unknown>) =>
    request<ContentItem>('/admin/contents', { method: 'POST', body: JSON.stringify(body) }),
  updateContent: (id: number, body: Record<string, unknown>) =>
    request<ContentItem>(`/admin/contents/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteContent: (id: number) => request<void>(`/admin/contents/${id}`, { method: 'DELETE' }),
  submitContentReview: (id: number, comment = '') =>
    request<ContentItem>(`/admin/contents/${id}/submit-review`, {
      method: 'POST',
      body: JSON.stringify({ comment }),
    }),
  reviewContent: (id: number, action: 'approve' | 'reject', comment = '') =>
    request<ContentItem>(`/admin/contents/${id}/review`, {
      method: 'PATCH',
      body: JSON.stringify({ action, comment }),
    }),
  setContentStatus: (id: number, status: string) =>
    request<ContentItem>(`/admin/contents/${id}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    }),
  adminDisasters: (params: Record<string, unknown> = {}) =>
    request<DisasterItem[]>('/admin/disasters' + qs(params)),
  createDisaster: (body: Record<string, unknown>) =>
    request<DisasterItem>('/admin/disasters', { method: 'POST', body: JSON.stringify(body) }),
  updateDisaster: (id: number, body: Record<string, unknown>) =>
    request<DisasterItem>(`/admin/disasters/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteDisaster: (id: number) => request<void>(`/admin/disasters/${id}`, { method: 'DELETE' }),
  adminCategories: (params: Record<string, unknown> = {}) =>
    request<CategoryItem[]>('/admin/categories' + qs(params)),
  createCategory: (body: Record<string, unknown>) =>
    request<CategoryItem>('/admin/categories', { method: 'POST', body: JSON.stringify(body) }),
  updateCategory: (id: number, body: Record<string, unknown>) =>
    request<CategoryItem>(`/admin/categories/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteCategory: (id: number) => request<void>(`/admin/categories/${id}`, { method: 'DELETE' }),
  adminBanners: (params: Record<string, unknown> = {}) =>
    request<BannerAdminItem[]>('/admin/banners' + qs(params)),
  createBanner: (body: Record<string, unknown>) =>
    request<BannerAdminItem>('/admin/banners', { method: 'POST', body: JSON.stringify(body) }),
  updateBanner: (id: number, body: Record<string, unknown>) =>
    request<BannerAdminItem>(`/admin/banners/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteBanner: (id: number) => request<void>(`/admin/banners/${id}`, { method: 'DELETE' }),
  adminActivities: (params: Record<string, unknown> = {}) =>
    request<ActivityItem[]>('/admin/activities' + qs(params)),
  createActivity: (body: Record<string, unknown>) =>
    request<ActivityItem>('/admin/activities', { method: 'POST', body: JSON.stringify(body) }),
  updateActivity: (id: number, body: Record<string, unknown>) =>
    request<ActivityItem>(`/admin/activities/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteActivity: (id: number) => request<void>(`/admin/activities/${id}`, { method: 'DELETE' }),
  submitActivityReview: (id: number, comment = '') =>
    request<ActivityItem>(`/admin/activities/${id}/submit-review`, {
      method: 'POST',
      body: JSON.stringify({ comment }),
    }),
  reviewActivity: (id: number, decision: 'approve' | 'reject', comment = '') =>
    request<ActivityItem>(`/admin/activities/${id}/review`, {
      method: 'POST',
      body: JSON.stringify({ decision, comment }),
    }),
  publishActivity: (id: number) => request<ActivityItem>(`/admin/activities/${id}/publish`, { method: 'POST' }),
  offlineActivity: (id: number) => request<ActivityItem>(`/admin/activities/${id}/offline`, { method: 'POST' }),
  adminNews: (params: Record<string, unknown> = {}) =>
    request<PageResult<NewsItem>>('/admin/news' + qs(params)),
  createNews: (body: Record<string, unknown>) =>
    request<NewsItem>('/admin/news', { method: 'POST', body: JSON.stringify(body) }),
  updateNews: (id: number, body: Record<string, unknown>) =>
    request<NewsItem>(`/admin/news/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  setNewsStatus: (id: number, status: string) =>
    request<NewsItem>(`/admin/news/${id}/status`, { method: 'PATCH', body: JSON.stringify({ status }) }),
  deleteNews: (id: number) => request<void>(`/admin/news/${id}`, { method: 'DELETE' }),
  adminPromoColumns: (params: Record<string, unknown> = {}) =>
    request<PromoColumnItem[]>('/admin/promo-columns' + qs(params)),
  createPromoColumn: (body: Record<string, unknown>) =>
    request<PromoColumnItem>('/admin/promo-columns', { method: 'POST', body: JSON.stringify(body) }),
  updatePromoColumn: (id: number, body: Record<string, unknown>) =>
    request<PromoColumnItem>(`/admin/promo-columns/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deletePromoColumn: (id: number) => request<void>(`/admin/promo-columns/${id}`, { method: 'DELETE' }),
  adminFiles: (params: Record<string, unknown> = {}) =>
    request<PageResult<FileItem>>('/files' + qs({ status: 'ready', ...params })),
  uploadFile: (file: File, scene = 'content') => {
    const form = new FormData()
    form.append('file', file)
    form.append('scene', scene)
    return request<FileItem>('/files', { method: 'POST', body: form })
  },
  deleteFile: (id: string) => request<void>(`/files/${id}`, { method: 'DELETE' }),
  fileAssociations: (id: string) =>
    request<{ items: { module: string; title: string; id: number | string }[] }>(`/files/${id}/associations`),
  promotionStats: (days = 30) =>
    request<PromotionStats>(`/admin/statistics/promotion?days=${days}`),
  adminPlaces: (params = '') => request<PageResult<PlaceItem>>('/admin/places' + params),
  createPlace: (body: Record<string, unknown>) =>
    request<PlaceItem>('/admin/places', { method: 'POST', body: JSON.stringify(body) }),
  setPlaceStatus: (id: number, status: string) =>
    request<PlaceItem>(`/admin/places/${id}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    }),
  adminQuestions: (params = '') => request<PageResult<QuestionItem>>('/admin/questions' + params),
  createQuestion: (body: Record<string, unknown>) =>
    request<QuestionItem>('/admin/questions', { method: 'POST', body: JSON.stringify(body) }),
  adminFeedbacks: (params = '') => request<PageResult<FeedbackItem>>('/admin/feedbacks' + params),
  adminFeedbackDetail: (id: number) => request<FeedbackItem>(`/admin/feedbacks/${id}`),
  handleFeedback: (id: number, status: string, reply: string) =>
    request<FeedbackItem>(`/admin/feedbacks/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ status, reply }),
    }),
  statisticsOverview: () => request<Record<string, number>>('/admin/statistics/overview'),
  statisticsContents: () => request<Record<string, unknown>>('/admin/statistics/contents'),
  statisticsQuiz: () => request<Record<string, unknown>>('/admin/statistics/quiz'),
  statisticsPlaces: () => request<Record<string, unknown>>('/admin/statistics/places'),
  statisticsAccess: (days = 7) => request<Record<string, unknown>>(`/admin/statistics/access?days=${days}`),
  exportStatistics: (format: 'csv' | 'xlsx' = 'csv') =>
    download(`/admin/statistics/export?format=${format}`, `statistics.${format}`),

  // 场所分类与场所扩展
  adminPlaceCategories: () => request<Record<string, unknown>[]>('/admin/place-categories'),
  createPlaceCategory: (body: Record<string, unknown>) =>
    request<Record<string, unknown>>('/admin/place-categories', { method: 'POST', body: JSON.stringify(body) }),
  updatePlaceCategory: (id: number, body: Record<string, unknown>) =>
    request<Record<string, unknown>>(`/admin/place-categories/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deletePlaceCategory: (id: number) => request<void>(`/admin/place-categories/${id}`, { method: 'DELETE' }),
  reorderPlaceCategories: (ids: number[]) =>
    request<Record<string, unknown>>('/admin/place-categories/reorder', { method: 'POST', body: JSON.stringify({ ids }) }),
  updatePlace: (id: number, body: Record<string, unknown>) =>
    request<PlaceItem>(`/admin/places/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deletePlace: (id: number) => request<void>(`/admin/places/${id}`, { method: 'DELETE' }),
  submitPlaceReview: (id: number, comment = '') =>
    request<PlaceItem>(`/admin/places/${id}/submit-review`, { method: 'POST', body: JSON.stringify({ comment }) }),
  reviewPlace: (id: number, decision: 'approve' | 'reject', comment = '') =>
    request<PlaceItem>(`/admin/places/${id}/review`, { method: 'POST', body: JSON.stringify({ decision, comment }) }),
  placeReviews: (id: number) => request<Record<string, unknown>[]>(`/admin/places/${id}/reviews`),
  setPlaceOperationStatus: (id: number, status: string) =>
    request<PlaceItem>(`/admin/places/${id}/operation-status`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    }),
  importPlaces: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<Record<string, unknown>>('/admin/places/import', { method: 'POST', body: form })
  },
  exportPlaces: () => download('/admin/places/export', 'places.csv'),

  // 题库、试卷、答题活动
  adminQuestion: (id: number) => request<QuestionItem>(`/admin/questions/${id}`),
  updateQuestion: (id: number, body: Record<string, unknown>) =>
    request<QuestionItem>(`/admin/questions/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteQuestion: (id: number) => request<void>(`/admin/questions/${id}`, { method: 'DELETE' }),
  adminExams: () => request<Record<string, unknown>[]>('/admin/exams'),
  createExam: (body: Record<string, unknown>) =>
    request<Record<string, unknown>>('/admin/exams', { method: 'POST', body: JSON.stringify(body) }),
  updateExam: (id: number, body: Record<string, unknown>) =>
    request<Record<string, unknown>>(`/admin/exams/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteExam: (id: number) => request<void>(`/admin/exams/${id}`, { method: 'DELETE' }),
  adminQuizActivities: (params: Record<string, unknown> = {}) =>
    request<Record<string, unknown>[]>('/admin/quiz-activities' + qs(params)),
  createQuizActivity: (body: Record<string, unknown>) =>
    request<Record<string, unknown>>('/admin/quiz-activities', { method: 'POST', body: JSON.stringify(body) }),
  updateQuizActivity: (id: number, body: Record<string, unknown>) =>
    request<Record<string, unknown>>(`/admin/quiz-activities/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  setQuizActivityStatus: (id: number, status: string) =>
    request<Record<string, unknown>>(`/admin/quiz-activities/${id}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    }),
  deleteQuizActivity: (id: number) => request<void>(`/admin/quiz-activities/${id}`, { method: 'DELETE' }),
  adminQuizAttempts: (params: Record<string, unknown> = {}) =>
    request<PageResult<Record<string, unknown>>>('/admin/quiz-attempts' + qs(params)),
  adminQuizAttemptDetail: (id: string) =>
    request<Record<string, unknown>>(`/admin/quiz-attempts/${id}`),
  deleteQuizAttempt: (id: string) => request<void>(`/admin/quiz-attempts/${id}`, { method: 'DELETE' }),
  exportQuizAttempts: (params: Record<string, unknown> = {}) =>
    download('/admin/quiz-attempts/export' + qs(params), 'quiz-attempts.csv'),

  // 积分、徽章、学习记录
  adminPointRules: () => request<Record<string, unknown>[]>('/admin/point-rules'),
  createPointRule: (body: Record<string, unknown>) =>
    request<Record<string, unknown>>('/admin/point-rules', { method: 'POST', body: JSON.stringify(body) }),
  updatePointRule: (id: number, body: Record<string, unknown>) =>
    request<Record<string, unknown>>(`/admin/point-rules/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deletePointRule: (id: number) => request<void>(`/admin/point-rules/${id}`, { method: 'DELETE' }),
  adminPointLedgers: (params: Record<string, unknown> = {}) =>
    request<PageResult<Record<string, unknown>>>('/admin/point-ledgers' + qs(params)),
  adjustPoints: (body: Record<string, unknown>) =>
    request<Record<string, unknown>>('/admin/point-ledgers/adjust', { method: 'POST', body: JSON.stringify(body) }),
  adminBadges: (params: Record<string, unknown> = {}) =>
    request<Record<string, unknown>[]>('/admin/badges' + qs(params)),
  createBadge: (body: Record<string, unknown>) =>
    request<Record<string, unknown>>('/admin/badges', { method: 'POST', body: JSON.stringify(body) }),
  updateBadge: (id: number, body: Record<string, unknown>) =>
    request<Record<string, unknown>>(`/admin/badges/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteBadge: (id: number) => request<void>(`/admin/badges/${id}`, { method: 'DELETE' }),
  badgeGrants: (id: number) => request<Record<string, unknown>[]>(`/admin/badges/${id}/grants`),
  grantBadge: (id: number, user_id: number) =>
    request<Record<string, unknown>>(`/admin/badges/${id}/grant`, { method: 'POST', body: JSON.stringify({ user_id }) }),
  revokeBadge: (id: number, user_id: number) =>
    request<void>(`/admin/badges/${id}/grant/${user_id}`, { method: 'DELETE' }),
  adminLearningRecords: (params: Record<string, unknown> = {}) =>
    request<PageResult<Record<string, unknown>>>('/admin/learning-records' + qs(params)),
  adminLearningRecord: (id: number) => request<Record<string, unknown>>(`/admin/learning-records/${id}`),

  // 规则与配置
  quizScoringRules: () => request<Record<string, unknown>>('/admin/quiz-scoring-rules'),
  updateQuizScoringRules: (body: Record<string, unknown>) =>
    request<Record<string, unknown>>('/admin/quiz-scoring-rules', { method: 'PUT', body: JSON.stringify(body) }),
  competitionConfig: () => request<Record<string, unknown>>('/admin/competition-config'),
  updateCompetitionConfig: (body: Record<string, unknown>) =>
    request<Record<string, unknown>>('/admin/competition-config', { method: 'PUT', body: JSON.stringify(body) }),
  competitionRanking: (params: Record<string, unknown> = {}) =>
    request<Record<string, unknown>>('/admin/competition/ranking' + qs(params)),
  leaderboardConfig: () => request<Record<string, unknown>>('/admin/leaderboard/config'),
  updateLeaderboardConfig: (body: Record<string, unknown>) =>
    request<Record<string, unknown>>('/admin/leaderboard/config', { method: 'PUT', body: JSON.stringify(body) }),
  leaderboardPreview: (params: Record<string, unknown> = {}) =>
    request<Record<string, unknown>>('/admin/leaderboard/preview' + qs(params)),
  shareConfig: () => request<Record<string, unknown>>('/admin/share-config'),
  updateShareConfig: (body: Record<string, unknown>) =>
    request<Record<string, unknown>>('/admin/share-config', { method: 'PUT', body: JSON.stringify(body) }),

  // 用户、角色、菜单、配置、字典、日志
  adminUsers: (params: Record<string, unknown> = {}) =>
    request<PageResult<Record<string, unknown>>>('/admin/users' + qs(params)),
  adminUserDetail: (id: number) => request<Record<string, unknown>>(`/admin/users/${id}`),
  createUser: (body: Record<string, unknown>) =>
    request<Record<string, unknown>>('/admin/users', { method: 'POST', body: JSON.stringify(body) }),
  updateUser: (id: number, body: Record<string, unknown>) =>
    request<Record<string, unknown>>(`/admin/users/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteUser: (id: number) => request<void>(`/admin/users/${id}`, { method: 'DELETE' }),
  setUserStatus: (id: number, status: string) =>
    request<Record<string, unknown>>(`/admin/users/${id}/status`, { method: 'PATCH', body: JSON.stringify({ status }) }),
  adminRoles: () => request<{ items: Record<string, unknown>[]; total: number }>('/admin/roles'),
  createRole: (body: Record<string, unknown>) =>
    request<Record<string, unknown>>('/admin/roles', { method: 'POST', body: JSON.stringify(body) }),
  updateRole: (id: number, body: Record<string, unknown>) =>
    request<Record<string, unknown>>(`/admin/roles/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteRole: (id: number) => request<void>(`/admin/roles/${id}`, { method: 'DELETE' }),
  adminMenus: () => request<{ items: Record<string, unknown>[]; tree: Record<string, unknown>[] }>('/admin/menus'),
  updateMenus: (tree: Record<string, unknown>[]) =>
    request<Record<string, unknown>>('/admin/menus', { method: 'PUT', body: JSON.stringify({ tree }) }),
  adminConfigs: () => request<{ items: Record<string, unknown>[]; values: Record<string, unknown> }>('/admin/configs'),
  updateConfigs: (items: { key: string; value: unknown; description?: string }[]) =>
    request<Record<string, unknown>>('/admin/configs', { method: 'PUT', body: JSON.stringify({ items }) }),
  adminDicts: (params: Record<string, unknown> = {}) =>
    request<PageResult<Record<string, unknown>>>('/admin/dicts' + qs(params)),
  createDict: (body: Record<string, unknown>) =>
    request<Record<string, unknown>>('/admin/dicts', { method: 'POST', body: JSON.stringify(body) }),
  adminDictItems: (id: number) => request<Record<string, unknown>>(`/admin/dicts/${id}/items`),
  updateDictItems: (id: number, items: Record<string, unknown>[]) =>
    request<Record<string, unknown>>(`/admin/dicts/${id}/items`, { method: 'PUT', body: JSON.stringify({ items }) }),
  deleteDictItem: (id: number, itemId: number) =>
    request<Record<string, unknown>>(`/admin/dicts/${id}/items?item_id=${itemId}`, { method: 'DELETE' }),
  operationLogs: (params: Record<string, unknown> = {}) =>
    request<PageResult<Record<string, unknown>>>('/admin/logs/operation' + qs(params)),
  loginLogs: (params: Record<string, unknown> = {}) =>
    request<PageResult<Record<string, unknown>>>('/admin/logs/login' + qs(params)),
}

export interface UserProfile {
  id: number
  username: string
  nickname?: string
  phone?: string
  roles?: string[]
  permissions?: string[]
}

export interface BannerItem {
  id: number
  title: string
  image_url?: string
  link_url?: string | null
  position?: string
  sort_order?: number
  status?: string
  start_at?: string | null
  end_at?: string | null
  created_at?: string
  updated_at?: string
}

export interface HomeData {
  banners: BannerItem[]
  disasters: DisasterItem[]
  recommended_contents: ContentItem[]
  recent_activities: ActivityItem[]
  latest_alerts: unknown[]
}

export interface GuideItem {
  id: number
  disaster_id?: number | null
  disaster_name?: string | null
  title: string
  stage: string
  summary: string
  content: string
  status?: string
  sort_order?: number
  created_at?: string
  updated_at?: string
}

export interface SupplyItem {
  id: number
  disaster_id?: number | null
  disaster_name?: string | null
  name: string
  quantity: string
  unit: string
  note: string
  required: boolean
  sort_order?: number
  created_at?: string
  updated_at?: string
}

export interface PlaceRoute {
  place_id: number
  mode: string
  distance_km: number
  estimated_minutes: number
  polyline: number[][]
  degraded?: boolean
  provider?: string
  message?: string
}

export interface LearningRecordItem {
  id: number
  user_id?: number
  content_id: number
  content_title?: string | null
  duration_seconds: number
  progress: number
  created_at?: string
  updated_at?: string
}

export interface AttemptAnswerItem {
  question_id: number
  stem?: string
  option_ids?: number[]
  correct_option_ids?: number[]
  is_correct?: boolean
  score?: number
  max_score?: number
  analysis?: string
}

export interface QuizAttemptResult {
  id: string
  activity_id?: number
  score: number
  passed: boolean
  correct_count: number
  total_count: number
  answers: AttemptAnswerItem[]
  submitted_at?: string | null
  duration_seconds?: number
}

export interface QuizAttemptDetail extends QuizAttemptResult {
  user_id?: number
  username?: string
  activity_id: number
  exam_id?: number | null
  status?: string
  created_at?: string
  idempotency_key?: string
}

export interface QuizRecordItem {
  id: string
  activity_id: number
  activity_title?: string
  score: number
  passed: boolean
  correct_count?: number
  total_count?: number
  submitted_at?: string | null
  created_at?: string
  duration_seconds?: number
}

export interface PublicProfile {
  id: number
  username: string
  nickname?: string
  phone?: string | null
  avatar_url?: string | null
  user_type?: string
  status?: string
  roles?: string[]
  permissions?: string[]
  learning?: { records: number; duration_seconds: number }
  quiz?: { attempts: number; average_score: number; passed: number }
  feedback_count?: number
}

export interface ContentItem {
  id: number
  title: string
  summary?: string
  body?: string
  cover_url?: string
  disaster_id?: number | null
  category_id?: number | null
  disaster_name?: string
  category_name?: string
  content_type?: string
  tags?: string[]
  attachments?: { id?: string; name?: string; url?: string; filename?: string; mime_type?: string }[] | string[]
  learning_minutes?: number
  review_comment?: string | null
  view_count?: number
  status: string
  published_at?: string | null
  offline_at?: string | null
  created_at?: string
  updated_at?: string
}

export interface PlaceItem {
  id: number
  name: string
  address?: string
  longitude: number
  latitude: number
  capacity?: number
  status: string
  distance_km?: number | null
  category_id?: number | null
  category_name?: string | null
  disaster_id?: number | null
  disaster_name?: string | null
  level?: string
  contact_phone?: string
  open_hours?: string
  description?: string
  facilities?: string[]
  images?: string[]
  operation_status?: string
  created_at?: string
  updated_at?: string
}

export interface QuestionItem {
  id: number
  stem: string
  question_type: string
  options: { id: number; key?: string; text: string }[]
  score: number
  enabled: boolean
  difficulty?: string
  disaster_id?: number | null
  answer?: number[]
  analysis?: string
}

export interface QuizActivityItem {
  id: number
  exam_id?: number
  title: string
  description?: string
  cover_url?: string | null
  status: string
  question_count?: number
  participant_count?: number
  pass_score?: number
  max_attempts?: number
  duration_minutes?: number
  start_at?: string | null
  end_at?: string | null
  created_at?: string
  updated_at?: string
}

export interface QuizActivityDetail extends QuizActivityItem {
  exam_title?: string
  questions: QuestionItem[]
}

export interface QuizRankingItem {
  rank: number
  display_name: string
  score: number
  passed: boolean
  correct_count: number
  total_count: number
  duration_seconds: number
  submitted_at?: string | null
  is_me: boolean
}

export interface QuizRankingData {
  activity_id: number
  total_participants: number
  items: QuizRankingItem[]
  me: QuizRankingItem | null
}

export interface FeedbackItem {
  id: number
  title: string
  content: string
  type: string
  status: string
  reply?: string | null
  contact?: string | null
  user_id?: number
  attachment_ids?: string[]
  created_at?: string
  updated_at?: string
}

export interface PageResult<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

export interface DisasterItem {
  id: number
  code: string
  name: string
  icon?: string
  icon_url?: string | null
  summary?: string
  description?: string
  sort_order?: number
  enabled?: boolean
}

export interface CategoryItem {
  id: number
  code: string
  name: string
  disaster_id?: number | null
  sort_order: number
  enabled: boolean
}

export interface BannerAdminItem {
  id: number
  title: string
  image_url: string
  link_url?: string | null
  position: string
  sort_order: number
  status: string
  start_at?: string | null
  end_at?: string | null
}

export interface ActivityItem {
  id: number
  title: string
  summary?: string
  content?: string
  cover_url?: string | null
  location?: string
  start_at?: string | null
  end_at?: string | null
  status: string
  review_comment?: string | null
}

export interface NewsItem {
  id: number
  title: string
  summary?: string
  content?: string
  cover_url?: string | null
  category: string
  status: string
  is_top: boolean
  sort_order: number
  published_at?: string | null
  updated_at?: string
  created_at?: string
}

export interface PromoColumnItem {
  id: number
  code: string
  name: string
  description?: string
  cover_url?: string | null
  link_url?: string | null
  sort_order: number
  status: string
}

export interface FileItem {
  id: string
  url: string
  filename: string
  mime_type: string
  size: number
  sha256: string
  scene: string
  uploader_id?: number | null
  uploader_name?: string
  status: string
  created_at: string
}

export interface PromotionStats {
  days: number
  total: number
  by_event_type: { event_type: string; count: number }[]
  by_target: { target_type: string; target_id?: number | null; count: number }[]
  daily: { date: string; count: number }[]
}
