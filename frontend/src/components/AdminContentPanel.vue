<script setup lang="ts">
import { computed, inject, onMounted, ref } from 'vue'
import { api, type ActivityItem, type BannerAdminItem, type NewsItem, type PromoColumnItem } from '../api/client'
import { useAdminNav } from '../composables/useAdminNav'
import { confirmDialog } from '../composables/useConfirm'
import { toast } from '../composables/useToast'
import { formatDateTime, statusLabel, statusTone } from '../utils/admin'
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

type Sub = 'banners' | 'news' | 'columns' | 'activities'

const loading = ref(false)
const can = inject<(code: string) => boolean>('adminCan', () => true)
const error = ref('')
const nav = useAdminNav()
const sub = computed<Sub>({
  get: () => (nav.activeSub.value || 'banners') as Sub,
  set: (value) => { nav.activeSub.value = value },
})

const banners = ref<BannerAdminItem[]>([])
const showBannerForm = ref(false)
const bannerForm = ref({
  id: 0, title: '', image_url: '', link_url: '', position: 'home', sort_order: 0, status: 'draft',
})

const news = ref<NewsItem[]>([])
const newsTotal = ref(0)
const newsPage = ref(1)
const newsFilters = ref({ keyword: '', status: '', category: '' })
const showNewsForm = ref(false)
const newsForm = ref({
  id: 0, title: '', summary: '', content: '', cover_url: '', category: 'notice', is_top: false, sort_order: 0, status: 'draft',
})

const columns = ref<PromoColumnItem[]>([])
const showColumnForm = ref(false)
const columnForm = ref({
  id: 0, code: '', name: '', description: '', cover_url: '', link_url: '', sort_order: 0, status: 'draft',
})

const activities = ref<ActivityItem[]>([])
const showActivityForm = ref(false)
const activityForm = ref({
  id: 0, title: '', summary: '', content: '', cover_url: '', location: '', start_at: '', end_at: '', status: 'draft',
})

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

async function loadBanners() {
  banners.value = await api.adminBanners()
}

async function loadNews() {
  const params: Record<string, unknown> = { page: newsPage.value, page_size: 10 }
  Object.entries(newsFilters.value).forEach(([k, v]) => { if (v !== '') params[k] = v })
  const res = await api.adminNews(params)
  news.value = res.items
  newsTotal.value = res.total
}

async function loadColumns() {
  columns.value = await api.adminPromoColumns()
}

async function loadActivities() {
  activities.value = await api.adminActivities()
}

async function refresh() {
  await run(async () => {
    await Promise.all([loadBanners(), loadNews(), loadColumns(), loadActivities()])
  })
}

function editBanner(row?: BannerAdminItem) {
  error.value = ''
  bannerForm.value = row
    ? { id: row.id, title: row.title, image_url: row.image_url || '', link_url: row.link_url || '', position: row.position || 'home', sort_order: row.sort_order || 0, status: row.status || 'draft' }
    : { id: 0, title: '', image_url: '', link_url: '', position: 'home', sort_order: 0, status: 'draft' }
  showBannerForm.value = true
}

async function saveBanner() {
  if (!bannerForm.value.title.trim()) { error.value = '请填写轮播图标题'; return }
  await run(async () => {
    const { id, ...body } = bannerForm.value
    if (id) await api.updateBanner(id, body)
    else await api.createBanner(body)
    toast.success(id ? '轮播图已更新' : '轮播图已创建')
    showBannerForm.value = false
    await loadBanners()
  })
}

async function deleteBanner(id: number) {
  const confirmed = await confirmDialog({ title: '删除轮播图', message: '确认删除该轮播图？删除后前台将不再展示。', confirmText: '删除' })
  if (!confirmed) return
  await run(async () => { await api.deleteBanner(id); toast.success('轮播图已删除'); await loadBanners() })
}

function editNews(row?: NewsItem) {
  error.value = ''
  newsForm.value = row
    ? { id: row.id, title: row.title, summary: row.summary || '', content: row.content || '', cover_url: row.cover_url || '', category: row.category || 'notice', is_top: row.is_top, sort_order: row.sort_order || 0, status: row.status || 'draft' }
    : { id: 0, title: '', summary: '', content: '', cover_url: '', category: 'notice', is_top: false, sort_order: 0, status: 'draft' }
  showNewsForm.value = true
}

async function saveNews() {
  if (!newsForm.value.title.trim()) { error.value = '请填写资讯标题'; return }
  await run(async () => {
    const { id, ...body } = newsForm.value
    if (id) await api.updateNews(id, body)
    else await api.createNews(body)
    toast.success(id ? '资讯已更新' : '资讯已创建')
    showNewsForm.value = false
    await loadNews()
  })
}

async function setNewsStatus(row: NewsItem, status: string) {
  const label = status === 'published' ? '发布' : '下线'
  if (status === 'offline') {
    const confirmed = await confirmDialog({ title: '下线资讯', message: `确认下线《${row.title}》？`, confirmText: '下线' })
    if (!confirmed) return
  }
  await run(async () => { await api.setNewsStatus(row.id, status); toast.success(`《${row.title}》已${label}`); await loadNews() })
}

async function deleteNews(row: NewsItem) {
  const confirmed = await confirmDialog({ title: '删除资讯', message: `确认删除《${row.title}》？`, confirmText: '删除' })
  if (!confirmed) return
  await run(async () => { await api.deleteNews(row.id); toast.success('资讯已删除'); await loadNews() })
}

function editColumn(row?: PromoColumnItem) {
  error.value = ''
  columnForm.value = row
    ? { id: row.id, code: row.code, name: row.name, description: row.description || '', cover_url: row.cover_url || '', link_url: row.link_url || '', sort_order: row.sort_order || 0, status: row.status || 'draft' }
    : { id: 0, code: '', name: '', description: '', cover_url: '', link_url: '', sort_order: 0, status: 'draft' }
  showColumnForm.value = true
}

async function saveColumn() {
  if (!columnForm.value.name.trim()) { error.value = '请填写栏目名称'; return }
  if (!columnForm.value.id && columnForm.value.code.trim().length < 2) { error.value = '请填写至少 2 位栏目编码'; return }
  await run(async () => {
    const { id, ...body } = columnForm.value
    if (id) await api.updatePromoColumn(id, body)
    else await api.createPromoColumn(body)
    toast.success(id ? '栏目已更新' : '栏目已创建')
    showColumnForm.value = false
    await loadColumns()
  })
}

async function deleteColumn(row: PromoColumnItem) {
  const confirmed = await confirmDialog({ title: '删除宣传栏目', message: `确认删除宣传栏目「${row.name}」？`, confirmText: '删除' })
  if (!confirmed) return
  await run(async () => { await api.deletePromoColumn(row.id); toast.success('栏目已删除'); await loadColumns() })
}

function editActivity(row?: ActivityItem) {
  error.value = ''
  activityForm.value = row
    ? { id: row.id, title: row.title, summary: row.summary || '', content: row.content || '', cover_url: row.cover_url || '', location: row.location || '', start_at: row.start_at || '', end_at: row.end_at || '', status: row.status || 'draft' }
    : { id: 0, title: '', summary: '', content: '', cover_url: '', location: '', start_at: '', end_at: '', status: 'draft' }
  showActivityForm.value = true
}

async function saveActivity() {
  if (!activityForm.value.title.trim()) { error.value = '请填写活动标题'; return }
  await run(async () => {
    const { id, ...rest } = activityForm.value
    const body = { ...rest, start_at: rest.start_at || null, end_at: rest.end_at || null }
    if (id) await api.updateActivity(id, body)
    else await api.createActivity(body)
    toast.success(id ? '活动已更新' : '活动已创建')
    showActivityForm.value = false
    await loadActivities()
  })
}

async function activityAction(task: () => Promise<unknown>, text: string, confirmMessage?: string) {
  if (confirmMessage) {
    const confirmed = await confirmDialog({ title: text.replace(/^已/, ''), message: confirmMessage, confirmText: '确认' })
    if (!confirmed) return
  }
  await run(async () => { await task(); toast.success(text); await loadActivities() })
}

onMounted(refresh)
</script>

<template>
  <section class="panel">
    <!-- 轮播图 -->
    <template v-if="sub === 'banners'">
      <UiPageHeader title="轮播图" description="管理首页与栏目轮播位，控制展示顺序与上下线状态。">
        <template #actions>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
          <UiButton v-if="can('cms:promotion:manage')" variant="primary" icon="plus" @click="editBanner()">新增轮播图</UiButton>
        </template>
      </UiPageHeader>
      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <UiSkeleton v-if="loading && !banners.length" :rows="4" />
      <template v-else>
        <div v-if="banners.length" class="ui-table-wrap">
          <table class="ui-table">
            <thead><tr><th>标题</th><th>图片</th><th>位置</th><th class="num">排序</th><th>状态</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="b in banners" :key="b.id">
                <td>
                  <span class="ui-cell-main">{{ b.title }}</span>
                  <span v-if="b.link_url" class="ui-cell-sub">{{ b.link_url }}</span>
                </td>
                <td class="wrap">{{ b.image_url || '-' }}</td>
                <td>{{ b.position || 'home' }}</td>
                <td class="num">{{ b.sort_order }}</td>
                <td><UiBadge :tone="statusTone(b.status)">{{ statusLabel(b.status) }}</UiBadge></td>
                <td>
                  <div v-if="can('cms:promotion:manage')" class="ui-actions">
                    <button type="button" class="ui-link-btn" @click="editBanner(b)">编辑</button>
                    <button type="button" class="ui-link-btn ui-link-btn--danger" @click="deleteBanner(b.id)">删除</button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="ui-card"><UiEmpty title="暂无轮播图" description="点击「新增轮播图」配置首页宣传位。" icon="image" /></div>
      </template>
    </template>

    <!-- 资讯公告 -->
    <template v-if="sub === 'news'">
      <UiPageHeader title="资讯公告" description="发布通知公告与科普资讯，支持置顶、排序与上下线状态流转。">
        <template #actions>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
          <UiButton v-if="can('cms:content:write')" variant="primary" icon="plus" @click="editNews()">新增资讯</UiButton>
        </template>
      </UiPageHeader>
      <div class="ui-filter-bar">
        <div class="ui-filter-search">
          <UiIcon name="search" :size="15" />
          <input v-model="newsFilters.keyword" class="ui-input" placeholder="标题关键字" @keyup.enter="newsPage = 1; loadNews()" />
        </div>
        <select v-model="newsFilters.status" class="ui-select" aria-label="状态">
          <option value="">全部状态</option>
          <option value="draft">草稿</option>
          <option value="published">已发布</option>
          <option value="offline">已下线</option>
        </select>
        <input v-model="newsFilters.category" class="ui-input" placeholder="分类" />
        <UiButton variant="primary" icon="search" @click="newsPage = 1; loadNews()">查询</UiButton>
      </div>
      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <UiSkeleton v-if="loading && !news.length" :rows="5" />
      <template v-else>
        <div v-if="news.length" class="ui-table-wrap">
          <table class="ui-table">
            <thead><tr><th>标题</th><th>分类</th><th>状态</th><th>置顶</th><th>更新时间</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="n in news" :key="n.id">
                <td>
                  <span class="ui-cell-main">{{ n.title }}</span>
                  <span v-if="n.summary" class="ui-cell-sub">{{ n.summary }}</span>
                </td>
                <td>{{ n.category || '-' }}</td>
                <td><UiBadge :tone="statusTone(n.status)">{{ statusLabel(n.status) }}</UiBadge></td>
                <td><UiBadge :tone="n.is_top ? 'blue' : 'gray'">{{ n.is_top ? '置顶' : '普通' }}</UiBadge></td>
                <td class="num">{{ formatDateTime(n.updated_at || n.published_at) }}</td>
                <td>
                  <div v-if="can('cms:content:write')" class="ui-actions">
                    <button type="button" class="ui-link-btn" @click="editNews(n)">编辑</button>
                    <button v-if="n.status !== 'published'" type="button" class="ui-link-btn" @click="setNewsStatus(n, 'published')">发布</button>
                    <button v-if="n.status === 'published'" type="button" class="ui-link-btn ui-link-btn--muted" @click="setNewsStatus(n, 'offline')">下线</button>
                    <button type="button" class="ui-link-btn ui-link-btn--danger" @click="deleteNews(n)">删除</button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="ui-card"><UiEmpty title="暂无资讯" description="调整筛选条件或新增一条资讯公告。" icon="file" /></div>
        <UiPagination :page="newsPage" :page-size="10" :total="newsTotal" @update:page="(p) => { newsPage = p; loadNews() }" />
      </template>
    </template>

    <!-- 宣传栏目 -->
    <template v-if="sub === 'columns'">
      <UiPageHeader title="宣传栏目" description="维护公众端宣传栏目入口与跳转链接。">
        <template #actions>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
          <UiButton v-if="can('cms:promotion:manage')" variant="primary" icon="plus" @click="editColumn()">新增栏目</UiButton>
        </template>
      </UiPageHeader>
      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <UiSkeleton v-if="loading && !columns.length" :rows="4" />
      <template v-else>
        <div v-if="columns.length" class="ui-table-wrap">
          <table class="ui-table">
            <thead><tr><th>编码</th><th>名称</th><th>描述</th><th class="num">排序</th><th>状态</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="c in columns" :key="c.id">
                <td class="mono">{{ c.code }}</td>
                <td class="ui-cell-main">{{ c.name }}</td>
                <td class="wrap">{{ c.description || '-' }}</td>
                <td class="num">{{ c.sort_order }}</td>
                <td><UiBadge :tone="statusTone(c.status)">{{ statusLabel(c.status) }}</UiBadge></td>
                <td>
                  <div v-if="can('cms:promotion:manage')" class="ui-actions">
                    <button type="button" class="ui-link-btn" @click="editColumn(c)">编辑</button>
                    <button type="button" class="ui-link-btn ui-link-btn--danger" @click="deleteColumn(c)">删除</button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="ui-card"><UiEmpty title="暂无宣传栏目" description="点击「新增栏目」创建第一个宣传栏目。" icon="layers" /></div>
      </template>
    </template>

    <!-- 线下活动 -->
    <template v-if="sub === 'activities'">
      <UiPageHeader title="线下活动" description="创建线下科普活动并完成送审、审核、发布与下线流程。">
        <template #actions>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
          <UiButton v-if="can('cms:promotion:manage')" variant="primary" icon="plus" @click="editActivity()">新增活动</UiButton>
        </template>
      </UiPageHeader>
      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <UiSkeleton v-if="loading && !activities.length" :rows="4" />
      <template v-else>
        <div v-if="activities.length" class="ui-table-wrap">
          <table class="ui-table">
            <thead><tr><th>活动</th><th>地点</th><th>时间</th><th>状态</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="a in activities" :key="a.id">
                <td>
                  <span class="ui-cell-main">{{ a.title }}</span>
                  <span v-if="a.summary" class="ui-cell-sub">{{ a.summary }}</span>
                </td>
                <td>{{ a.location || '-' }}</td>
                <td class="num">{{ formatDateTime(a.start_at) }}<span class="ui-cell-sub">至 {{ formatDateTime(a.end_at) }}</span></td>
                <td><UiBadge :tone="statusTone(a.status)">{{ statusLabel(a.status) }}</UiBadge></td>
                <td>
                  <div class="ui-actions">
                    <button v-if="can('cms:promotion:manage')" type="button" class="ui-link-btn" @click="editActivity(a)">编辑</button>
                    <button
                      v-if="can('cms:promotion:manage') && ['draft', 'rejected'].includes(a.status)"
                      type="button"
                      class="ui-link-btn"
                      @click="activityAction(() => api.submitActivityReview(a.id), '已提交审核')"
                    >提交审核</button>
                    <button
                      v-if="can('cms:content:review') && a.status === 'pending_review'"
                      type="button"
                      class="ui-link-btn"
                      @click="activityAction(() => api.reviewActivity(a.id, 'approve'), '审核通过')"
                    >通过</button>
                    <button
                      v-if="can('cms:content:review') && a.status === 'pending_review'"
                      type="button"
                      class="ui-link-btn ui-link-btn--danger"
                      @click="activityAction(() => api.reviewActivity(a.id, 'reject', '后台驳回'), '已驳回', '确认驳回该线下活动？')"
                    >驳回</button>
                    <button
                      v-if="can('cms:promotion:manage') && a.status === 'approved'"
                      type="button"
                      class="ui-link-btn"
                      @click="activityAction(() => api.publishActivity(a.id), '已发布')"
                    >发布</button>
                    <button
                      v-if="can('cms:promotion:manage') && a.status === 'published'"
                      type="button"
                      class="ui-link-btn ui-link-btn--muted"
                      @click="activityAction(() => api.offlineActivity(a.id), '已下线', '确认下线该线下活动？')"
                    >下线</button>
                    <button
                      v-if="can('cms:promotion:manage')"
                      type="button"
                      class="ui-link-btn ui-link-btn--danger"
                      @click="activityAction(() => api.deleteActivity(a.id), '活动已删除', '确认删除该线下活动？')"
                    >删除</button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="ui-card"><UiEmpty title="暂无线下活动" description="点击「新增活动」创建第一个线下科普活动。" icon="clipboard" /></div>
      </template>
    </template>

    <!-- 轮播图抽屉 -->
    <UiDrawer v-model="showBannerForm" :title="bannerForm.id ? '编辑轮播图' : '新增轮播图'" description="配置轮播图标题、图片地址与跳转链接。">
      <form class="ui-stack" @submit.prevent="saveBanner">
        <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
        <div class="ui-form-grid">
          <UiField label="标题" required span>
            <input v-model="bannerForm.title" class="ui-input" placeholder="轮播图标题" />
          </UiField>
          <UiField label="轮播图片" span as="div">
            <UiImageUpload v-model="bannerForm.image_url" scene="banner" />
          </UiField>
          <UiField label="跳转链接" span>
            <input v-model="bannerForm.link_url" class="ui-input" placeholder="https://..." />
          </UiField>
          <UiField label="展示位置">
            <input v-model="bannerForm.position" class="ui-input" placeholder="如 home" />
          </UiField>
          <UiField label="排序">
            <input v-model.number="bannerForm.sort_order" class="ui-input" type="number" />
          </UiField>
          <UiField label="状态">
            <select v-model="bannerForm.status" class="ui-select">
              <option value="draft">草稿</option>
              <option value="published">已发布</option>
              <option value="offline">已下线</option>
            </select>
          </UiField>
        </div>
      </form>
      <template #footer>
        <UiButton @click="showBannerForm = false">取消</UiButton>
        <UiButton variant="primary" :loading="loading" @click="saveBanner">{{ bannerForm.id ? '保存' : '创建' }}</UiButton>
      </template>
    </UiDrawer>

    <!-- 资讯抽屉 -->
    <UiDrawer v-model="showNewsForm" :title="newsForm.id ? '编辑资讯' : '新增资讯'" description="填写资讯标题、摘要与正文内容。" size="lg">
      <form class="ui-stack" @submit.prevent="saveNews">
        <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
        <div class="ui-form-grid">
          <UiField label="标题" required span>
            <input v-model="newsForm.title" class="ui-input" placeholder="资讯标题" />
          </UiField>
          <UiField label="摘要" span>
            <textarea v-model="newsForm.summary" class="ui-textarea" rows="2" placeholder="列表页展示的摘要" />
          </UiField>
          <UiField label="分类">
            <input v-model="newsForm.category" class="ui-input" placeholder="如 notice" />
          </UiField>
          <UiField label="封面图" span as="div">
            <UiImageUpload v-model="newsForm.cover_url" scene="cover" />
          </UiField>
          <UiField label="排序">
            <input v-model.number="newsForm.sort_order" class="ui-input" type="number" />
          </UiField>
          <UiField label="状态">
            <select v-model="newsForm.status" class="ui-select">
              <option value="draft">草稿</option>
              <option value="published">已发布</option>
              <option value="offline">已下线</option>
            </select>
          </UiField>
          <UiField label="正文" span>
            <textarea v-model="newsForm.content" class="ui-textarea" rows="8" placeholder="正文内容" />
          </UiField>
        </div>
        <label class="ui-check"><input v-model="newsForm.is_top" type="checkbox" /> 置顶显示</label>
      </form>
      <template #footer>
        <UiButton @click="showNewsForm = false">取消</UiButton>
        <UiButton variant="primary" :loading="loading" @click="saveNews">{{ newsForm.id ? '保存资讯' : '创建资讯' }}</UiButton>
      </template>
    </UiDrawer>

    <!-- 栏目抽屉 -->
    <UiDrawer v-model="showColumnForm" :title="columnForm.id ? '编辑栏目' : '新增栏目'" description="维护宣传栏目的编码、名称与跳转配置。">
      <form class="ui-stack" @submit.prevent="saveColumn">
        <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
        <div class="ui-form-grid">
          <UiField label="栏目编码" :required="!columnForm.id" hint="小写英文编码，创建后不可修改">
            <input v-model.trim="columnForm.code" class="ui-input" :disabled="!!columnForm.id" placeholder="如 safety_guide" />
          </UiField>
          <UiField label="栏目名称" required>
            <input v-model="columnForm.name" class="ui-input" placeholder="栏目名称" />
          </UiField>
          <UiField label="描述" span>
            <input v-model="columnForm.description" class="ui-input" placeholder="栏目说明" />
          </UiField>
          <UiField label="栏目封面" span as="div">
            <UiImageUpload v-model="columnForm.cover_url" scene="cover" />
          </UiField>
          <UiField label="链接">
            <input v-model="columnForm.link_url" class="ui-input" placeholder="https://..." />
          </UiField>
          <UiField label="排序">
            <input v-model.number="columnForm.sort_order" class="ui-input" type="number" />
          </UiField>
          <UiField label="状态">
            <select v-model="columnForm.status" class="ui-select">
              <option value="draft">草稿</option>
              <option value="published">已发布</option>
              <option value="offline">已下线</option>
            </select>
          </UiField>
        </div>
      </form>
      <template #footer>
        <UiButton @click="showColumnForm = false">取消</UiButton>
        <UiButton variant="primary" :loading="loading" @click="saveColumn">{{ columnForm.id ? '保存栏目' : '创建栏目' }}</UiButton>
      </template>
    </UiDrawer>

    <!-- 活动抽屉 -->
    <UiDrawer v-model="showActivityForm" :title="activityForm.id ? '编辑活动' : '新增活动'" description="填写活动信息，提交审核后可发布至公众端。" size="lg">
      <form class="ui-stack" @submit.prevent="saveActivity">
        <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
        <div class="ui-form-grid">
          <UiField label="活动标题" required span>
            <input v-model="activityForm.title" class="ui-input" placeholder="线下活动标题" />
          </UiField>
          <UiField label="摘要" span>
            <textarea v-model="activityForm.summary" class="ui-textarea" rows="2" placeholder="活动简介" />
          </UiField>
          <UiField label="活动地点">
            <input v-model="activityForm.location" class="ui-input" placeholder="活动地点" />
          </UiField>
          <UiField label="活动封面" span as="div">
            <UiImageUpload v-model="activityForm.cover_url" scene="cover" />
          </UiField>
          <UiField label="开始时间">
            <input v-model="activityForm.start_at" class="ui-input" type="datetime-local" />
          </UiField>
          <UiField label="结束时间">
            <input v-model="activityForm.end_at" class="ui-input" type="datetime-local" />
          </UiField>
          <UiField label="状态">
            <select v-model="activityForm.status" class="ui-select">
              <option value="draft">草稿</option>
              <option value="published">已发布</option>
              <option value="offline">已下线</option>
            </select>
          </UiField>
          <UiField label="活动内容" span>
            <textarea v-model="activityForm.content" class="ui-textarea" rows="6" placeholder="活动内容说明" />
          </UiField>
        </div>
      </form>
      <template #footer>
        <UiButton @click="showActivityForm = false">取消</UiButton>
        <UiButton variant="primary" :loading="loading" @click="saveActivity">{{ activityForm.id ? '保存活动' : '创建活动' }}</UiButton>
      </template>
    </UiDrawer>
  </section>
</template>

<style scoped>
.mono { font-family: var(--font-mono); font-size: 12px; color: var(--c-text-2); }
</style>
