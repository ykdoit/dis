<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api } from '../api/client'
import { useAdminNav } from '../composables/useAdminNav'
import { confirmDialog } from '../composables/useConfirm'
import { toast } from '../composables/useToast'
import {
  feedbackTypeLabel,
  feedbackTypeTone,
  formatDateTime,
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
type Sub = 'feedback' | 'rules' | 'ledgers' | 'badges' | 'records'

const loading = ref(false)
const error = ref('')
const nav = useAdminNav()
const sub = computed<Sub>({
  get: () => (nav.activeSub.value || 'feedback') as Sub,
  set: (value) => { nav.activeSub.value = value },
})

const feedbacks = ref<Row[]>([])
const fbTotal = ref(0)
const fbPage = ref(1)
const fbFilters = ref({ keyword: '', status: '', type: '' })
const fbForm = ref({ id: 0, status: 'processing', reply: '' })
const feedbackDetail = ref<Row | null>(null)
const showFeedbackDrawer = ref(false)

const rules = ref<Row[]>([])
const ruleForm = ref({ id: 0, code: '', name: '', event: 'manual', points: 10, description: '', enabled: true })
const showRuleForm = ref(false)

const ledgers = ref<Row[]>([])
const ledgerTotal = ref(0)
const ledgerPage = ref(1)
const ledgerUserId = ref('')
const adjustForm = ref({ user_id: '', points: 10, reason: '', rule_id: '' as number | '' })
const showAdjustForm = ref(false)

const badges = ref<Row[]>([])
const badgeForm = ref({ id: 0, code: '', name: '', description: '', icon_url: '', condition_text: '', enabled: true })
const showBadgeForm = ref(false)
const grantBadgeId = ref(0)
const grantBadgeName = ref('')
const grants = ref<Row[]>([])
const grantUserId = ref('')
const showGrantsDrawer = ref(false)

const records = ref<Row[]>([])
const recordTotal = ref(0)
const recordPage = ref(1)
const recordFilters = ref({ keyword: '', user_id: '', content_id: '', completed: '' })
const recordDetail = ref<Row | null>(null)
const showRecordDetail = ref(false)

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

async function loadFeedbacks() {
  const params: Record<string, unknown> = { page: fbPage.value, page_size: 10 }
  Object.entries(fbFilters.value).forEach(([k, v]) => { if (v !== '') params[k] = v })
  const search = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => search.set(k, String(v)))
  const res = await api.adminFeedbacks('?' + search.toString())
  feedbacks.value = res.items as unknown as Row[]
  fbTotal.value = res.total
}

async function openFeedback(row: Row) {
  error.value = ''
  fbForm.value = { id: row.id, status: row.status === 'pending' ? 'processing' : row.status, reply: row.reply || '' }
  feedbackDetail.value = row
  showFeedbackDrawer.value = true
  await run(async () => {
    feedbackDetail.value = (await api.adminFeedbackDetail(row.id)) as unknown as Row
    const detail = feedbackDetail.value
    fbForm.value = { id: row.id, status: detail.status === 'pending' ? 'processing' : detail.status, reply: detail.reply || '' }
  })
}

async function handleFeedback(status = fbForm.value.status) {
  if (status === 'closed') {
    const confirmed = await confirmDialog({ title: '关闭反馈', message: '确认关闭该反馈？关闭后公众端将无法继续补充回复。', confirmText: '关闭反馈' })
    if (!confirmed) return
  }
  await run(async () => {
    await api.handleFeedback(fbForm.value.id, status, fbForm.value.reply)
    toast.success('反馈已处理')
    feedbackDetail.value = (await api.adminFeedbackDetail(fbForm.value.id)) as unknown as Row
    fbForm.value.status = status
    await loadFeedbacks()
  })
}

async function transitionFeedback(row: Row, status: string, label: string) {
  if (status === 'closed' || status === 'resolved') {
    const confirmed = await confirmDialog({ title: label, message: `确认${label}？`, confirmText: '确认', tone: status === 'closed' ? 'danger' : 'primary' })
    if (!confirmed) return
  }
  await run(async () => {
    await api.handleFeedback(row.id, status, row.reply || '')
    toast.success(`反馈已${label}`)
    await loadFeedbacks()
  })
}

async function loadRules() {
  rules.value = await api.adminPointRules()
}

async function loadLedgers() {
  const res = await api.adminPointLedgers({ page: ledgerPage.value, page_size: 10, ...(ledgerUserId.value ? { user_id: ledgerUserId.value } : {}) })
  ledgers.value = res.items
  ledgerTotal.value = res.total
}

async function loadBadges() {
  badges.value = await api.adminBadges()
}

async function loadGrants(badgeId = grantBadgeId.value) {
  if (!badgeId) { grants.value = []; return }
  grantBadgeId.value = badgeId
  grants.value = await api.badgeGrants(badgeId)
}

async function openGrants(badge: Row) {
  error.value = ''
  grantBadgeName.value = badge.name || badge.code || `#${badge.id}`
  grantBadgeId.value = badge.id
  showGrantsDrawer.value = true
  await run(async () => { await loadGrants(badge.id) })
}

async function loadRecords() {
  const params: Record<string, unknown> = { page: recordPage.value, page_size: 10 }
  Object.entries(recordFilters.value).forEach(([k, v]) => { if (v !== '') params[k] = v })
  const res = await api.adminLearningRecords(params)
  records.value = res.items
  recordTotal.value = res.total
}

async function refresh() {
  await run(async () => {
    await Promise.all([loadFeedbacks(), loadRules(), loadLedgers(), loadBadges(), loadRecords()])
  })
}

function editRule(row?: Row) {
  error.value = ''
  ruleForm.value = row
    ? { id: row.id, code: row.code, name: row.name, event: row.event || 'manual', points: row.points ?? 0, description: row.description || '', enabled: row.enabled !== false }
    : { id: 0, code: '', name: '', event: 'manual', points: 10, description: '', enabled: true }
  showRuleForm.value = true
}

async function saveRule() {
  if (!ruleForm.value.name.trim()) { error.value = '请填写规则名称'; return }
  if (!ruleForm.value.id && ruleForm.value.code.trim().length < 2) { error.value = '请填写至少 2 位规则编码'; return }
  await run(async () => {
    const { id, ...body } = ruleForm.value
    if (id) {
      const { code: _code, ...rest } = body
      await api.updatePointRule(id, rest)
    } else {
      await api.createPointRule(body)
    }
    toast.success(id ? '积分规则已更新' : '积分规则已创建')
    showRuleForm.value = false
    await loadRules()
  })
}

async function removeRule(row: Row) {
  const confirmed = await confirmDialog({ title: '删除积分规则', message: `确认删除积分规则「${row.name}」？`, confirmText: '删除' })
  if (!confirmed) return
  await run(async () => { await api.deletePointRule(row.id); toast.success('规则已删除'); await loadRules() })
}

function openAdjust() {
  error.value = ''
  adjustForm.value = { user_id: '', points: 10, reason: '', rule_id: '' }
  showAdjustForm.value = true
}

async function adjustPoints() {
  if (!adjustForm.value.user_id) { error.value = '请填写用户 ID'; return }
  if (!adjustForm.value.points) { error.value = '调整积分不能为 0'; return }
  if (!adjustForm.value.reason.trim()) { error.value = '请填写调整原因'; return }
  await run(async () => {
    const body: Record<string, unknown> = {
      user_id: Number(adjustForm.value.user_id),
      points: adjustForm.value.points,
      reason: adjustForm.value.reason,
    }
    if (adjustForm.value.rule_id !== '') body.rule_id = Number(adjustForm.value.rule_id)
    await api.adjustPoints(body)
    toast.success('积分已调整')
    showAdjustForm.value = false
    await loadLedgers()
  })
}

function editBadge(row?: Row) {
  error.value = ''
  badgeForm.value = row
    ? { id: row.id, code: row.code, name: row.name, description: row.description || '', icon_url: row.icon_url || '', condition_text: row.condition_text || '', enabled: row.enabled !== false }
    : { id: 0, code: '', name: '', description: '', icon_url: '', condition_text: '', enabled: true }
  showBadgeForm.value = true
}

async function saveBadge() {
  if (!badgeForm.value.name.trim()) { error.value = '请填写徽章名称'; return }
  if (!badgeForm.value.id && badgeForm.value.code.trim().length < 2) { error.value = '请填写至少 2 位徽章编码'; return }
  await run(async () => {
    const { id, ...body } = badgeForm.value
    if (id) {
      const { code: _code, ...rest } = body
      await api.updateBadge(id, rest)
    } else {
      await api.createBadge(body)
    }
    toast.success(id ? '徽章已更新' : '徽章已创建')
    showBadgeForm.value = false
    await loadBadges()
  })
}

async function removeBadge(row: Row) {
  const confirmed = await confirmDialog({ title: '删除勋章', message: `确认删除勋章「${row.name}」？`, confirmText: '删除' })
  if (!confirmed) return
  await run(async () => { await api.deleteBadge(row.id); toast.success('徽章已删除'); await loadBadges() })
}

async function grant() {
  if (!grantUserId.value) { error.value = '请填写用户 ID'; return }
  await run(async () => {
    await api.grantBadge(grantBadgeId.value, Number(grantUserId.value))
    toast.success('徽章已发放')
    grantUserId.value = ''
    await loadGrants()
  })
}

async function revoke(userId: number) {
  const confirmed = await confirmDialog({ title: '回收徽章', message: `确认回收用户 #${userId} 的该徽章？`, confirmText: '回收' })
  if (!confirmed) return
  await run(async () => {
    await api.revokeBadge(grantBadgeId.value, userId)
    toast.success('徽章已回收')
    await loadGrants()
  })
}

async function showRecord(id: number) {
  error.value = ''
  recordDetail.value = null
  showRecordDetail.value = true
  await run(async () => { recordDetail.value = await api.adminLearningRecord(id) })
}

function changeFbPage(next: number) { fbPage.value = next; run(loadFeedbacks) }
function changeLedgerPage(next: number) { ledgerPage.value = next; run(loadLedgers) }
function changeRecordPage(next: number) { recordPage.value = next; run(loadRecords) }

onMounted(refresh)
</script>

<template>
  <section class="panel">
    <!-- 意见反馈 -->
    <template v-if="sub === 'feedback'">
      <UiPageHeader title="意见反馈" description="查看公众提交的意见与问题，记录处理状态并回复用户。">
        <template #actions>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
        </template>
      </UiPageHeader>
      <div class="ui-filter-bar">
        <div class="ui-filter-search">
          <UiIcon name="search" :size="15" />
          <input v-model="fbFilters.keyword" class="ui-input" placeholder="标题 / 内容关键字" @keyup.enter="fbPage = 1; loadFeedbacks()" />
        </div>
        <select v-model="fbFilters.status" class="ui-select" aria-label="状态">
          <option value="">全部状态</option>
          <option value="pending">待处理</option>
          <option value="processing">处理中</option>
          <option value="resolved">已解决</option>
          <option value="closed">已关闭</option>
        </select>
        <input v-model="fbFilters.type" class="ui-input" placeholder="类型" />
        <UiButton variant="primary" icon="search" @click="fbPage = 1; loadFeedbacks()">查询</UiButton>
      </div>
      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <UiSkeleton v-if="loading && !feedbacks.length" :rows="5" />
      <template v-else>
        <div v-if="feedbacks.length" class="ui-table-wrap">
          <table class="ui-table">
            <thead><tr><th class="num">ID</th><th>标题</th><th>类型</th><th>状态</th><th>内容</th><th>回复</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="f in feedbacks" :key="f.id">
                <td class="num">{{ f.id }}</td>
                <td class="ui-cell-main">{{ f.title }}</td>
                <td><UiBadge :tone="feedbackTypeTone(f.type)">{{ feedbackTypeLabel(f.type) }}</UiBadge></td>
                <td><UiBadge :tone="statusTone(f.status)">{{ statusLabel(f.status) }}</UiBadge></td>
                <td class="wrap">{{ f.content }}</td>
                <td class="wrap">{{ f.reply || '-' }}</td>
                <td>
                  <div class="ui-actions">
                    <button type="button" class="ui-link-btn" @click="openFeedback(f)">详情 / 处理</button>
                    <button
                      v-if="f.status === 'pending' || f.status === 'processing'"
                      type="button"
                      class="ui-link-btn"
                      @click="transitionFeedback(f, 'resolved', '标记已解决')"
                    >已解决</button>
                    <button
                      v-if="f.status !== 'closed'"
                      type="button"
                      class="ui-link-btn ui-link-btn--muted"
                      @click="transitionFeedback(f, 'closed', '关闭')"
                    >关闭</button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="ui-card"><UiEmpty title="暂无反馈" description="暂无符合筛选条件的用户反馈。" icon="message" /></div>
        <UiPagination :page="fbPage" :page-size="10" :total="fbTotal" @update:page="changeFbPage" />
      </template>
    </template>

    <!-- 积分规则 -->
    <template v-if="sub === 'rules'">
      <UiPageHeader title="积分规则" description="配置公众学习、答题等行为获得积分的规则。">
        <template #actions>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
          <UiButton variant="primary" icon="plus" @click="editRule()">新增积分规则</UiButton>
        </template>
      </UiPageHeader>
      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <UiSkeleton v-if="loading && !rules.length" :rows="4" />
      <template v-else>
        <div v-if="rules.length" class="ui-table-wrap">
          <table class="ui-table">
            <thead><tr><th class="num">ID</th><th>编码</th><th>名称</th><th>触发事件</th><th class="num">积分</th><th>状态</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="r in rules" :key="r.id">
                <td class="num">{{ r.id }}</td>
                <td class="mono">{{ r.code }}</td>
                <td><span class="ui-cell-main">{{ r.name }}</span><span v-if="r.description" class="ui-cell-sub">{{ r.description }}</span></td>
                <td>{{ r.event }}</td>
                <td class="num">{{ r.points }}</td>
                <td><UiBadge :tone="r.enabled ? 'green' : 'gray'">{{ r.enabled ? '启用' : '停用' }}</UiBadge></td>
                <td>
                  <div class="ui-actions">
                    <button type="button" class="ui-link-btn" @click="editRule(r)">编辑</button>
                    <button type="button" class="ui-link-btn ui-link-btn--danger" @click="removeRule(r)">删除</button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="ui-card"><UiEmpty title="暂无积分规则" description="点击「新增积分规则」开始配置。" icon="award" /></div>
      </template>
    </template>

    <!-- 积分流水 -->
    <template v-if="sub === 'ledgers'">
      <UiPageHeader title="积分流水与调整" description="查询用户积分变动流水，并支持按用户手动调整积分。">
        <template #actions>
          <UiButton icon="sliders" @click="openAdjust">调整积分</UiButton>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
        </template>
      </UiPageHeader>
      <div class="ui-filter-bar">
        <input v-model="ledgerUserId" class="ui-input" type="number" placeholder="按用户 ID 筛选" @keyup.enter="ledgerPage = 1; loadLedgers()" />
        <UiButton variant="primary" icon="search" @click="ledgerPage = 1; loadLedgers()">查询流水</UiButton>
      </div>
      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <UiSkeleton v-if="loading && !ledgers.length" :rows="5" />
      <template v-else>
        <div v-if="ledgers.length" class="ui-table-wrap">
          <table class="ui-table">
            <thead><tr><th class="num">ID</th><th>用户</th><th>规则</th><th class="num">变动</th><th class="num">余额</th><th>原因</th><th>时间</th></tr></thead>
            <tbody>
              <tr v-for="l in ledgers" :key="l.id">
                <td class="num">{{ l.id }}</td>
                <td>用户 #{{ l.user_id }}</td>
                <td>{{ l.rule_id ? `规则 #${l.rule_id}` : '-' }}</td>
                <td class="num" :class="Number(l.points) >= 0 ? 'delta-plus' : 'delta-minus'">
                  {{ Number(l.points) > 0 ? '+' : '' }}{{ l.points }}
                </td>
                <td class="num">{{ l.balance }}</td>
                <td class="wrap">{{ l.reason || '-' }}</td>
                <td class="num">{{ formatDateTime(l.created_at) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="ui-card"><UiEmpty title="暂无积分流水" description="调整积分或用户触发积分规则后将在此展示。" icon="sliders" /></div>
        <UiPagination :page="ledgerPage" :page-size="10" :total="ledgerTotal" @update:page="changeLedgerPage" />
      </template>
    </template>

    <!-- 勋章管理 -->
    <template v-if="sub === 'badges'">
      <UiPageHeader title="勋章管理" description="配置学习成就勋章，管理徽章发放与回收记录。">
        <template #actions>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
          <UiButton variant="primary" icon="plus" @click="editBadge()">新增徽章</UiButton>
        </template>
      </UiPageHeader>
      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <UiSkeleton v-if="loading && !badges.length" :rows="4" />
      <template v-else>
        <div v-if="badges.length" class="ui-table-wrap">
          <table class="ui-table">
            <thead><tr><th class="num">ID</th><th>编码</th><th>名称</th><th>获得条件</th><th>状态</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="b in badges" :key="b.id">
                <td class="num">{{ b.id }}</td>
                <td class="mono">{{ b.code }}</td>
                <td>
                  <span class="ui-cell-main">{{ b.name }}</span>
                  <span v-if="b.description" class="ui-cell-sub">{{ b.description }}</span>
                </td>
                <td class="wrap">{{ b.condition_text || '-' }}</td>
                <td><UiBadge :tone="b.enabled ? 'green' : 'gray'">{{ b.enabled ? '启用' : '停用' }}</UiBadge></td>
                <td>
                  <div class="ui-actions">
                    <button type="button" class="ui-link-btn" @click="editBadge(b)">编辑</button>
                    <button type="button" class="ui-link-btn" @click="openGrants(b)">发放记录</button>
                    <button type="button" class="ui-link-btn ui-link-btn--danger" @click="removeBadge(b)">删除</button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="ui-card"><UiEmpty title="暂无勋章" description="点击「新增徽章」创建学习成就勋章。" icon="award" /></div>
      </template>
    </template>

    <!-- 学习记录 -->
    <template v-if="sub === 'records'">
      <UiPageHeader title="学习记录" description="查看公众学习进度、学习时长与完成情况。">
        <template #actions>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
        </template>
      </UiPageHeader>
      <div class="ui-filter-bar">
        <div class="ui-filter-search">
          <UiIcon name="search" :size="15" />
          <input v-model="recordFilters.keyword" class="ui-input" placeholder="用户名 / 内容标题" @keyup.enter="recordPage = 1; loadRecords()" />
        </div>
        <input v-model="recordFilters.user_id" class="ui-input narrow" type="number" placeholder="用户 ID" />
        <input v-model="recordFilters.content_id" class="ui-input narrow" type="number" placeholder="内容 ID" />
        <select v-model="recordFilters.completed" class="ui-select" aria-label="完成状态">
          <option value="">全部</option>
          <option value="true">已完成</option>
          <option value="false">未完成</option>
        </select>
        <UiButton variant="primary" icon="search" @click="recordPage = 1; loadRecords()">查询</UiButton>
      </div>
      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <UiSkeleton v-if="loading && !records.length" :rows="5" />
      <template v-else>
        <div v-if="records.length" class="ui-table-wrap">
          <table class="ui-table">
            <thead><tr><th class="num">ID</th><th>用户</th><th>内容</th><th>进度</th><th class="num">时长</th><th>完成</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="r in records" :key="r.id">
                <td class="num">{{ r.id }}</td>
                <td>{{ r.username || `用户 #${r.user_id}` }}</td>
                <td>{{ r.content_title || r.title || `内容 #${r.content_id}` }}</td>
                <td>
                  <div class="progress-cell">
                    <div class="progress-track"><span :style="{ width: `${Math.min(Number(r.progress || 0), 100)}%` }" /></div>
                    <span class="num">{{ r.progress ?? 0 }}%</span>
                  </div>
                </td>
                <td class="num">{{ r.duration_seconds ?? 0 }}s</td>
                <td><UiBadge :tone="r.completed ? 'green' : 'gray'">{{ r.completed ? '已完成' : '学习中' }}</UiBadge></td>
                <td><button type="button" class="ui-link-btn" @click="showRecord(r.id)">详情</button></td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="ui-card"><UiEmpty title="暂无学习记录" description="用户在公众端浏览学习内容后将生成学习记录。" icon="book" /></div>
        <UiPagination :page="recordPage" :page-size="10" :total="recordTotal" @update:page="changeRecordPage" />
      </template>
    </template>

    <!-- 反馈处理抽屉 -->
    <UiDrawer
      v-model="showFeedbackDrawer"
      :title="fbForm.id ? `反馈详情 #${fbForm.id}` : '反馈详情'"
      description="查看反馈内容并更新处理状态与回复。"
    >
      <div class="ui-stack">
        <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
        <template v-if="feedbackDetail">
          <div class="ui-detail-grid">
            <div class="ui-detail-item">
              <span class="ui-detail-label">提交人</span>
              <span class="ui-detail-value">{{ feedbackDetail.user_id ?? feedbackDetail.user?.username ?? '-' }}</span>
            </div>
            <div class="ui-detail-item">
              <span class="ui-detail-label">提交时间</span>
              <span class="ui-detail-value">{{ formatDateTime(feedbackDetail.created_at) }}</span>
            </div>
            <div class="ui-detail-item">
              <span class="ui-detail-label">类型</span>
              <UiBadge :tone="feedbackTypeTone(feedbackDetail.type)">{{ feedbackTypeLabel(feedbackDetail.type) }}</UiBadge>
            </div>
            <div class="ui-detail-item">
              <span class="ui-detail-label">当前状态</span>
              <UiBadge :tone="statusTone(feedbackDetail.status)">{{ statusLabel(feedbackDetail.status) }}</UiBadge>
            </div>
            <div class="ui-detail-item ui-detail-item--span">
              <span class="ui-detail-label">标题</span>
              <span class="ui-detail-value">{{ feedbackDetail.title }}</span>
            </div>
            <div class="ui-detail-item ui-detail-item--span">
              <span class="ui-detail-label">反馈内容</span>
              <span class="ui-detail-value">{{ feedbackDetail.content }}</span>
            </div>
          </div>
          <UiField label="处理状态">
            <select v-model="fbForm.status" class="ui-select">
              <option value="pending">待处理</option>
              <option value="processing">处理中</option>
              <option value="resolved">已解决</option>
              <option value="closed">已关闭</option>
            </select>
          </UiField>
          <UiField label="回复内容">
            <textarea v-model="fbForm.reply" class="ui-textarea" rows="4" placeholder="填写给用户的处理回复" />
          </UiField>
        </template>
        <UiSkeleton v-else :rows="4" />
      </div>
      <template #footer>
        <UiButton @click="showFeedbackDrawer = false">取消</UiButton>
        <UiButton
          v-if="fbForm.status !== 'processing'"
          @click="fbForm.status = 'processing'; handleFeedback('processing')"
        >开始处理</UiButton>
        <UiButton
          v-if="fbForm.status !== 'resolved'"
          @click="fbForm.status = 'resolved'; handleFeedback('resolved')"
        >标记已解决</UiButton>
        <UiButton variant="primary" :loading="loading" @click="handleFeedback()">保存处理</UiButton>
      </template>
    </UiDrawer>

    <!-- 积分规则抽屉 -->
    <UiDrawer v-model="showRuleForm" :title="ruleForm.id ? '编辑积分规则' : '新增积分规则'" description="配置规则编码、触发事件与积分数值。">
      <form class="ui-stack" @submit.prevent="saveRule">
        <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
        <div class="ui-form-grid">
          <UiField label="规则编码" :required="!ruleForm.id" hint="创建后不可修改">
            <input v-model.trim="ruleForm.code" class="ui-input" :disabled="!!ruleForm.id" placeholder="如 quiz_pass" />
          </UiField>
          <UiField label="规则名称" required>
            <input v-model="ruleForm.name" class="ui-input" placeholder="规则名称" />
          </UiField>
          <UiField label="触发事件">
            <input v-model="ruleForm.event" class="ui-input" placeholder="如 manual / quiz_pass" />
          </UiField>
          <UiField label="积分">
            <input v-model.number="ruleForm.points" class="ui-input" type="number" />
          </UiField>
          <UiField label="说明" span>
            <input v-model="ruleForm.description" class="ui-input" placeholder="规则说明" />
          </UiField>
        </div>
        <label class="ui-check"><input v-model="ruleForm.enabled" type="checkbox" /> 启用该规则</label>
      </form>
      <template #footer>
        <UiButton @click="showRuleForm = false">取消</UiButton>
        <UiButton variant="primary" :loading="loading" @click="saveRule">{{ ruleForm.id ? '保存规则' : '创建规则' }}</UiButton>
      </template>
    </UiDrawer>

    <!-- 积分调整抽屉 -->
    <UiDrawer v-model="showAdjustForm" title="调整积分" description="按用户手动增减积分，调整记录将写入积分流水。">
      <form class="ui-stack" @submit.prevent="adjustPoints">
        <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
        <div class="ui-form-grid">
          <UiField label="用户 ID" required>
            <input v-model="adjustForm.user_id" class="ui-input" type="number" placeholder="用户 ID" />
          </UiField>
          <UiField label="调整积分" required hint="正数为增加，负数为扣减">
            <input v-model.number="adjustForm.points" class="ui-input" type="number" />
          </UiField>
          <UiField label="规则 ID" hint="选填">
            <input v-model="adjustForm.rule_id" class="ui-input" type="number" placeholder="不关联可留空" />
          </UiField>
          <UiField label="调整原因" required span>
            <input v-model="adjustForm.reason" class="ui-input" placeholder="请填写调整原因" />
          </UiField>
        </div>
      </form>
      <template #footer>
        <UiButton @click="showAdjustForm = false">取消</UiButton>
        <UiButton variant="primary" :loading="loading" @click="adjustPoints">提交调整</UiButton>
      </template>
    </UiDrawer>

    <!-- 徽章抽屉 -->
    <UiDrawer v-model="showBadgeForm" :title="badgeForm.id ? '编辑徽章' : '新增徽章'" description="配置勋章名称、图标与获得条件说明。">
      <form class="ui-stack" @submit.prevent="saveBadge">
        <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
        <div class="ui-form-grid">
          <UiField label="徽章编码" :required="!badgeForm.id" hint="创建后不可修改">
            <input v-model.trim="badgeForm.code" class="ui-input" :disabled="!!badgeForm.id" placeholder="如 first_quiz" />
          </UiField>
          <UiField label="徽章名称" required>
            <input v-model="badgeForm.name" class="ui-input" placeholder="徽章名称" />
          </UiField>
          <UiField label="描述" span>
            <input v-model="badgeForm.description" class="ui-input" placeholder="徽章描述" />
          </UiField>
          <UiField label="徽章图标" as="div">
            <UiImageUpload v-model="badgeForm.icon_url" scene="other" shape="square" />
          </UiField>
          <UiField label="获得条件说明">
            <input v-model="badgeForm.condition_text" class="ui-input" placeholder="如 完成首次答题" />
          </UiField>
        </div>
        <label class="ui-check"><input v-model="badgeForm.enabled" type="checkbox" /> 启用该徽章</label>
      </form>
      <template #footer>
        <UiButton @click="showBadgeForm = false">取消</UiButton>
        <UiButton variant="primary" :loading="loading" @click="saveBadge">{{ badgeForm.id ? '保存徽章' : '创建徽章' }}</UiButton>
      </template>
    </UiDrawer>

    <!-- 徽章发放记录抽屉 -->
    <UiDrawer v-model="showGrantsDrawer" :title="`「${grantBadgeName}」发放记录`" description="查看已获得该徽章的用户，并支持发放与回收。">
      <div class="ui-stack">
        <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
        <div class="grant-box">
          <UiField label="发放给用户 ID">
            <input v-model="grantUserId" class="ui-input" type="number" placeholder="用户 ID" />
          </UiField>
          <UiButton variant="primary" icon="plus" :loading="loading" @click="grant">发放徽章</UiButton>
        </div>
        <UiEmpty v-if="!grants.length" title="尚未发放" description="填写用户 ID 为其发放该徽章。" icon="award" />
        <div v-else class="ui-table-wrap">
          <table class="ui-table">
            <thead><tr><th>用户 ID</th><th>用户名</th><th>发放时间</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="g in grants" :key="g.id">
                <td class="num">{{ g.user_id }}</td>
                <td>{{ g.username || '-' }}</td>
                <td class="num">{{ formatDateTime(g.granted_at || g.created_at) }}</td>
                <td><button type="button" class="ui-link-btn ui-link-btn--danger" @click="revoke(g.user_id)">回收</button></td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
      <template #footer>
        <UiButton @click="showGrantsDrawer = false">关闭</UiButton>
      </template>
    </UiDrawer>

    <!-- 学习记录详情抽屉 -->
    <UiDrawer v-model="showRecordDetail" title="学习记录详情" description="查看该条学习记录的完整字段。">
      <UiSkeleton v-if="loading && !recordDetail" :rows="4" />
      <div v-else-if="recordDetail" class="ui-stack">
        <div class="ui-detail-grid">
          <div class="ui-detail-item">
            <span class="ui-detail-label">记录 ID</span>
            <span class="ui-detail-value">{{ recordDetail.id }}</span>
          </div>
          <div class="ui-detail-item">
            <span class="ui-detail-label">用户</span>
            <span class="ui-detail-value">{{ recordDetail.username || `用户 #${recordDetail.user_id}` }}</span>
          </div>
          <div class="ui-detail-item">
            <span class="ui-detail-label">内容</span>
            <span class="ui-detail-value">{{ recordDetail.content_title || recordDetail.title || `内容 #${recordDetail.content_id}` }}</span>
          </div>
          <div class="ui-detail-item">
            <span class="ui-detail-label">学习进度</span>
            <span class="ui-detail-value">{{ recordDetail.progress ?? 0 }}%</span>
          </div>
          <div class="ui-detail-item">
            <span class="ui-detail-label">学习时长</span>
            <span class="ui-detail-value">{{ recordDetail.duration_seconds ?? 0 }} 秒</span>
          </div>
          <div class="ui-detail-item">
            <span class="ui-detail-label">完成状态</span>
            <UiBadge :tone="recordDetail.completed ? 'green' : 'gray'">{{ recordDetail.completed ? '已完成' : '学习中' }}</UiBadge>
          </div>
        </div>
        <UiField label="原始数据" as="div">
          <pre class="ui-pre">{{ JSON.stringify(recordDetail, null, 2) }}</pre>
        </UiField>
      </div>
      <template #footer>
        <UiButton @click="showRecordDetail = false">关闭</UiButton>
      </template>
    </UiDrawer>
  </section>
</template>

<style scoped>
.mono { font-family: var(--font-mono); font-size: 12px; color: var(--c-text-2); }
.narrow { width: 110px; min-width: 0 !important; flex: none; }
.delta-plus { color: #15803d; font-weight: 600; }
.delta-minus { color: #b91c1c; font-weight: 600; }
.progress-cell { display: flex; align-items: center; gap: 8px; min-width: 120px; }
.progress-track {
  flex: 1;
  height: 6px;
  overflow: hidden;
  border-radius: 99px;
  background: var(--c-panel-3);
}
.progress-track span {
  display: block;
  height: 100%;
  border-radius: 99px;
  background: linear-gradient(90deg, #60a5fa, #2563eb);
}
.grant-box {
  display: flex;
  align-items: flex-end;
  gap: 10px;
  padding: 12px;
  border: 1px solid var(--c-border);
  border-radius: 10px;
  background: var(--c-panel-2);
}
.grant-box .ui-field { flex: 1; }
</style>
