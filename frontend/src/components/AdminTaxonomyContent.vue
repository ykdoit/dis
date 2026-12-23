<script setup lang="ts">
import { computed, inject, onMounted, ref } from 'vue'
import {
  api,
  type CategoryItem,
  type ContentItem,
  type DisasterItem,
  type FileItem,
} from '../api/client'
import { useAdminNav } from '../composables/useAdminNav'
import { confirmDialog } from '../composables/useConfirm'
import { toast } from '../composables/useToast'
import { contentTypeLabel, formatDateTime, statusLabel, statusTone } from '../utils/admin'
import ContentPreviewDrawer from './ContentPreviewDrawer.vue'
import RichTextEditor from './RichTextEditor.vue'
import UiAlert from './ui/UiAlert.vue'
import UiBadge from './ui/UiBadge.vue'
import UiButton from './ui/UiButton.vue'
import UiDrawer from './ui/UiDrawer.vue'
import UiEmpty from './ui/UiEmpty.vue'
import UiField from './ui/UiField.vue'
import UiIcon from './ui/UiIcon.vue'
import UiImageUpload from './ui/UiImageUpload.vue'
import UiModal from './ui/UiModal.vue'
import UiPageHeader from './ui/UiPageHeader.vue'
import UiPagination from './ui/UiPagination.vue'
import UiSkeleton from './ui/UiSkeleton.vue'

const can = inject<(code: string) => boolean>('adminCan', () => true)
const nav = useAdminNav()
const sub = computed<'taxonomy' | 'content'>({
  get: () => (nav.activeSub.value === 'taxonomy' ? 'taxonomy' : 'content'),
  set: (value) => {
    nav.activeSub.value = value === 'taxonomy' ? 'taxonomy' : 'contents'
  },
})

const loading = ref(false)
const error = ref('')

const disasters = ref<DisasterItem[]>([])
const categories = ref<CategoryItem[]>([])

const disasterForm = ref({
  id: 0,
  code: '',
  name: '',
  icon_url: '',
  summary: '',
  description: '',
  sort_order: 0,
  enabled: true,
})
const showDisasterForm = ref(false)

const categoryForm = ref({
  id: 0,
  code: '',
  name: '',
  disaster_id: '' as number | '',
  sort_order: 0,
  enabled: true,
})
const showCategoryForm = ref(false)

const contentFilters = ref({
  keyword: '',
  status: '',
  content_type: '',
  disaster_id: '' as number | '',
  category_id: '' as number | '',
})
const contents = ref<ContentItem[]>([])
const page = ref(1)
const pageSize = 10
const total = ref(0)
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))

const showContentForm = ref(false)
const uploadingAttachment = ref(false)
const contentForm = ref({
  id: 0,
  title: '',
  summary: '',
  body: '',
  cover_url: '',
  content_type: 'article',
  disaster_id: '' as number | '',
  category_id: '' as number | '',
  tags: '',
  learning_minutes: 0,
  attachments: [] as { id?: string; filename?: string; name?: string; url?: string; mime_type?: string }[],
})

const showRejectDialog = ref(false)
const rejectTarget = ref<ContentItem | null>(null)
const rejectComment = ref('')
const showPreview = ref(false)
const previewItem = ref<ContentItem | null>(null)

function resetMessages() {
  error.value = ''
}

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

async function loadTaxonomy() {
  const [d, c] = await Promise.all([api.adminDisasters(), api.adminCategories()])
  disasters.value = d
  categories.value = c
}

async function loadContents() {
  const params: Record<string, unknown> = {
    page: page.value,
    page_size: pageSize,
    keyword: contentFilters.value.keyword,
    status: contentFilters.value.status,
    content_type: contentFilters.value.content_type,
    disaster_id: contentFilters.value.disaster_id,
    category_id: contentFilters.value.category_id,
  }
  const result = await api.adminContents(params)
  contents.value = result.items
  total.value = result.total
}

async function loadAll() {
  await run(async () => {
    await Promise.all([loadTaxonomy(), loadContents()])
  })
}

function openCreateDisaster() {
  resetMessages()
  disasterForm.value = {
    id: 0, code: '', name: '', icon_url: '', summary: '', description: '', sort_order: 0, enabled: true,
  }
  showDisasterForm.value = true
}

function editDisaster(row: DisasterItem) {
  resetMessages()
  disasterForm.value = {
    id: row.id,
    code: row.code,
    name: row.name,
    icon_url: row.icon_url || '',
    summary: row.summary || '',
    description: row.description || '',
    sort_order: row.sort_order ?? 0,
    enabled: row.enabled !== false,
  }
  showDisasterForm.value = true
}

async function saveDisaster() {
  const form = disasterForm.value
  if (!form.name.trim()) {
    error.value = '请填写灾种名称'
    return
  }
  if (!form.id && form.code.trim().length < 2) {
    error.value = '请填写至少 2 位灾种编码'
    return
  }
  await run(async () => {
    if (form.id) {
      await api.updateDisaster(form.id, {
        name: form.name,
        icon_url: form.icon_url || null,
        summary: form.summary,
        description: form.description,
        sort_order: form.sort_order,
        enabled: form.enabled,
      })
      toast.success(`灾种「${form.name}」已更新`)
    } else {
      await api.createDisaster({
        code: form.code,
        name: form.name,
        icon_url: form.icon_url || null,
        summary: form.summary,
        description: form.description,
        sort_order: form.sort_order,
        enabled: form.enabled,
      })
      toast.success(`灾种「${form.name}」已创建`)
    }
    showDisasterForm.value = false
    await loadTaxonomy()
  })
}

async function removeDisaster(row: DisasterItem) {
  const confirmed = await confirmDialog({
    title: '删除灾种',
    message: `确认删除灾种「${row.name}」？关联分类或内容存在时后端将拒绝删除。`,
    confirmText: '删除',
  })
  if (!confirmed) return
  await run(async () => {
    await api.deleteDisaster(row.id)
    toast.success(`灾种「${row.name}」已删除`)
    await loadTaxonomy()
  })
}

function openCreateCategory() {
  resetMessages()
  categoryForm.value = {
    id: 0, code: '', name: '', disaster_id: disasters.value[0]?.id ?? '', sort_order: 0, enabled: true,
  }
  showCategoryForm.value = true
}

function editCategory(row: CategoryItem) {
  resetMessages()
  categoryForm.value = {
    id: row.id,
    code: row.code,
    name: row.name,
    disaster_id: row.disaster_id ?? '',
    sort_order: row.sort_order,
    enabled: row.enabled,
  }
  showCategoryForm.value = true
}

async function saveCategory() {
  const form = categoryForm.value
  if (!form.name.trim()) {
    error.value = '请填写分类名称'
    return
  }
  if (!form.id && form.code.trim().length < 2) {
    error.value = '请填写至少 2 位分类编码'
    return
  }
  await run(async () => {
    const payload = {
      name: form.name,
      disaster_id: form.disaster_id === '' ? null : Number(form.disaster_id),
      sort_order: form.sort_order,
      enabled: form.enabled,
    }
    if (form.id) {
      await api.updateCategory(form.id, payload)
      toast.success(`分类「${form.name}」已更新`)
    } else {
      await api.createCategory({ code: form.code, ...payload })
      toast.success(`分类「${form.name}」已创建`)
    }
    showCategoryForm.value = false
    await Promise.all([loadTaxonomy(), loadContents()])
  })
}

async function removeCategory(row: CategoryItem) {
  const confirmed = await confirmDialog({
    title: '删除分类',
    message: `确认删除分类「${row.name}」？`,
    confirmText: '删除',
  })
  if (!confirmed) return
  await run(async () => {
    await api.deleteCategory(row.id)
    toast.success(`分类「${row.name}」已删除`)
    await Promise.all([loadTaxonomy(), loadContents()])
  })
}

function resetContentForm() {
  contentForm.value = {
    id: 0,
    title: '',
    summary: '',
    body: '',
    cover_url: '',
    content_type: contentFilters.value.content_type || 'article',
    disaster_id: '',
    category_id: '',
    tags: '',
    learning_minutes: 0,
    attachments: [],
  }
}

function openPreview(row: ContentItem) {
  previewItem.value = row
  showPreview.value = true
}

function openCreateContent(type = 'article') {
  resetMessages()
  resetContentForm()
  contentForm.value.content_type = type
  showContentForm.value = true
}

function editContent(row: ContentItem) {
  resetMessages()
  contentForm.value = {
    id: row.id,
    title: row.title,
    summary: row.summary || '',
    body: row.body || '',
    cover_url: row.cover_url || '',
    content_type: row.content_type || 'article',
    disaster_id: row.disaster_id ?? '',
    category_id: row.category_id ?? '',
    tags: (row.tags || []).join(', '),
    learning_minutes: row.learning_minutes || 0,
    attachments: Array.isArray(row.attachments)
      ? row.attachments.filter((item): item is { id?: string; filename?: string; name?: string; url?: string; mime_type?: string } => typeof item === 'object')
      : [],
  }
  showContentForm.value = true
}

async function saveContent() {
  const form = contentForm.value
  if (!form.title.trim()) {
    error.value = '请填写内容标题'
    return
  }
  await run(async () => {
    const payload = {
      title: form.title,
      summary: form.summary,
      body: form.body,
      cover_url: form.cover_url || null,
      content_type: form.content_type,
      disaster_id: form.disaster_id === '' ? null : Number(form.disaster_id),
      category_id: form.category_id === '' ? null : Number(form.category_id),
      tags: form.tags.split(',').map((v) => v.trim()).filter(Boolean),
      attachments: form.attachments,
      learning_minutes: Number(form.learning_minutes) || 0,
    }
    if (form.id) {
      await api.updateContent(form.id, payload)
      toast.success(`《${form.title}》已保存`)
    } else {
      await api.createContent(payload)
      toast.success(`《${form.title}》草稿已创建`)
    }
    showContentForm.value = false
    await loadContents()
  })
}

async function uploadAttachment(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  uploadingAttachment.value = true
  error.value = ''
  try {
    const uploaded: FileItem = await api.uploadFile(file, 'content')
    contentForm.value.attachments.push({
      id: uploaded.id,
      filename: uploaded.filename,
      name: uploaded.filename,
      url: uploaded.url,
      mime_type: uploaded.mime_type,
    })
    toast.success(`附件「${uploaded.filename}」已上传`)
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    uploadingAttachment.value = false
    input.value = ''
  }
}

function removeAttachment(index: number) {
  contentForm.value.attachments.splice(index, 1)
}

async function submitReview(row: ContentItem) {
  await run(async () => {
    await api.submitContentReview(row.id)
    toast.success(`《${row.title}》已提交审核`)
    await loadContents()
  })
}

async function review(row: ContentItem, action: 'approve' | 'reject') {
  if (action === 'approve') {
    await run(async () => {
      await api.reviewContent(row.id, 'approve', '审核通过')
      toast.success(`《${row.title}》已发布`)
      await loadContents()
    })
    return
  }
  rejectTarget.value = row
  rejectComment.value = '需要修改'
  showRejectDialog.value = true
}

async function confirmReject() {
  const row = rejectTarget.value
  if (!row) return
  const comment = rejectComment.value.trim() || '需要修改'
  showRejectDialog.value = false
  await run(async () => {
    await api.reviewContent(row.id, 'reject', comment)
    toast.success(`《${row.title}》已驳回`)
    await loadContents()
  })
}

async function setStatus(row: ContentItem, status: 'published' | 'offline') {
  const label = status === 'published' ? '重新上架' : '下架'
  const confirmed = await confirmDialog({
    title: label,
    message: `确认${label}《${row.title}》？`,
    confirmText: label,
    tone: status === 'published' ? 'primary' : 'danger',
  })
  if (!confirmed) return
  await run(async () => {
    await api.setContentStatus(row.id, status)
    toast.success(`《${row.title}》已${label}`)
    await loadContents()
  })
}

async function archiveContent(row: ContentItem) {
  const confirmed = await confirmDialog({
    title: '归档内容',
    message: `确认归档《${row.title}》？归档后将从公众端下线。`,
    confirmText: '归档',
  })
  if (!confirmed) return
  await run(async () => {
    await api.deleteContent(row.id)
    toast.success(`《${row.title}》已归档`)
    await loadContents()
  })
}

function applyFilters() {
  page.value = 1
  run(loadContents)
}

function quickHistoryCases() {
  contentFilters.value = { ...contentFilters.value, content_type: 'case', status: '' }
  page.value = 1
  run(loadContents)
}

function resetFilters() {
  contentFilters.value = { keyword: '', status: '', content_type: '', disaster_id: '', category_id: '' }
  page.value = 1
  run(loadContents)
}

function goPage(next: number) {
  if (next < 1 || next > totalPages.value) return
  page.value = next
  run(loadContents)
}

function disasterName(id?: number | null): string {
  if (!id) return '未指定'
  return disasters.value.find((item) => item.id === id)?.name || String(id)
}

function categoryName(id?: number | null): string {
  if (!id) return '未分类'
  return categories.value.find((item) => item.id === id)?.name || String(id)
}

onMounted(() => {
  loadAll()
})
</script>

<template>
  <section class="panel">
    <!-- 灾种与分类 -->
    <template v-if="sub === 'taxonomy'">
      <UiPageHeader
        title="灾种与分类"
        description="维护自然灾害类型与科普分类，用于科普内容归类与公众端筛选。"
      >
        <template #actions>
          <UiButton icon="refresh" :loading="loading" @click="loadAll">刷新</UiButton>
        </template>
      </UiPageHeader>

      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <UiSkeleton v-if="loading && !disasters.length && !categories.length" :rows="5" />

      <div v-else class="taxonomy-grid">
        <section class="ui-card">
          <header class="ui-card__head">
            <div>
              <h2 class="ui-card__title">灾种管理</h2>
              <p class="ui-card__desc">共 {{ disasters.length }} 个灾种</p>
            </div>
            <UiButton
              v-if="can('cms:taxonomy:manage')"
              variant="primary"
              size="sm"
              icon="plus"
              @click="openCreateDisaster"
            >新增灾种</UiButton>
          </header>
          <UiEmpty v-if="!disasters.length" title="暂无灾种" description="点击「新增灾种」创建第一个灾种。" icon="layers" />
          <div v-else class="ui-table-wrap card-table">
            <table class="ui-table">
              <thead><tr><th>编码</th><th>名称</th><th class="num">排序</th><th>状态</th><th>操作</th></tr></thead>
              <tbody>
                <tr v-for="d in disasters" :key="d.id">
                  <td class="mono">{{ d.code }}</td>
                  <td><span class="ui-cell-main">{{ d.name }}</span><span v-if="d.summary" class="ui-cell-sub">{{ d.summary }}</span></td>
                  <td class="num">{{ d.sort_order ?? 0 }}</td>
                  <td><UiBadge :tone="d.enabled === false ? 'gray' : 'green'">{{ d.enabled === false ? '停用' : '启用' }}</UiBadge></td>
                  <td>
                    <div v-if="can('cms:taxonomy:manage')" class="ui-actions">
                      <button type="button" class="ui-link-btn" @click="editDisaster(d)">编辑</button>
                      <button type="button" class="ui-link-btn ui-link-btn--danger" @click="removeDisaster(d)">删除</button>
                    </div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <section class="ui-card">
          <header class="ui-card__head">
            <div>
              <h2 class="ui-card__title">科普分类</h2>
              <p class="ui-card__desc">共 {{ categories.length }} 个分类</p>
            </div>
            <UiButton
              v-if="can('cms:taxonomy:manage')"
              variant="primary"
              size="sm"
              icon="plus"
              @click="openCreateCategory"
            >新增分类</UiButton>
          </header>
          <UiEmpty v-if="!categories.length" title="暂无分类" description="点击「新增分类」创建科普分类。" icon="folder" />
          <div v-else class="ui-table-wrap card-table">
            <table class="ui-table">
              <thead><tr><th>编码</th><th>名称</th><th>所属灾种</th><th class="num">排序</th><th>状态</th><th>操作</th></tr></thead>
              <tbody>
                <tr v-for="c in categories" :key="c.id">
                  <td class="mono">{{ c.code }}</td>
                  <td class="ui-cell-main">{{ c.name }}</td>
                  <td>{{ disasterName(c.disaster_id) }}</td>
                  <td class="num">{{ c.sort_order }}</td>
                  <td><UiBadge :tone="c.enabled ? 'green' : 'gray'">{{ c.enabled ? '启用' : '停用' }}</UiBadge></td>
                  <td>
                    <div v-if="can('cms:taxonomy:manage')" class="ui-actions">
                      <button type="button" class="ui-link-btn" @click="editCategory(c)">编辑</button>
                      <button type="button" class="ui-link-btn ui-link-btn--danger" @click="removeCategory(c)">删除</button>
                    </div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </template>

    <!-- 科普内容 -->
    <template v-else>
      <UiPageHeader
        title="科普内容与历史案例"
        description="创建、编辑并管理图文、案例、指南与视频内容，支持送审、审核发布与归档。"
      >
        <template #actions>
          <UiButton icon="book" @click="quickHistoryCases">历史案例</UiButton>
          <UiButton icon="refresh" :loading="loading" @click="loadAll">刷新</UiButton>
          <UiButton v-if="can('cms:content:write')" variant="primary" icon="plus" @click="openCreateContent('article')">
            新增内容
          </UiButton>
        </template>
      </UiPageHeader>

      <div class="ui-filter-bar">
        <div class="ui-filter-search">
          <UiIcon name="search" :size="15" />
          <input
            v-model="contentFilters.keyword"
            class="ui-input"
            placeholder="标题 / 摘要关键词"
            @keyup.enter="applyFilters"
          />
        </div>
        <select v-model="contentFilters.status" class="ui-select" aria-label="内容状态">
          <option value="">全部状态</option>
          <option value="draft">草稿</option>
          <option value="pending_review">待审核</option>
          <option value="published">已发布</option>
          <option value="rejected">已驳回</option>
          <option value="offline">已下架</option>
        </select>
        <select v-model="contentFilters.content_type" class="ui-select" aria-label="内容类型">
          <option value="">全部类型</option>
          <option value="article">图文</option>
          <option value="case">历史案例</option>
          <option value="guide">指南</option>
          <option value="video">视频</option>
        </select>
        <select v-model="contentFilters.disaster_id" class="ui-select" aria-label="灾种">
          <option value="">全部灾种</option>
          <option v-for="d in disasters" :key="d.id" :value="d.id">{{ d.name }}</option>
        </select>
        <select v-model="contentFilters.category_id" class="ui-select" aria-label="分类">
          <option value="">全部分类</option>
          <option v-for="c in categories" :key="c.id" :value="c.id">{{ c.name }}</option>
        </select>
        <UiButton variant="primary" icon="search" @click="applyFilters">查询</UiButton>
        <UiButton icon="refresh" @click="resetFilters">重置</UiButton>
      </div>

      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>

      <UiSkeleton v-if="loading && !contents.length" :rows="6" />
      <template v-else>
        <div v-if="contents.length" class="ui-table-wrap">
          <table class="ui-table">
            <thead>
              <tr>
                <th>标题</th><th>类型</th><th>灾种 / 分类</th><th>状态</th><th class="num">浏览</th><th>更新时间</th><th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in contents" :key="item.id">
                <td>
                  <div class="content-title ui-cell-main">{{ item.title }}</div>
                  <span v-if="item.summary" class="ui-cell-sub">{{ item.summary }}</span>
                </td>
                <td><UiBadge tone="blue">{{ contentTypeLabel(item.content_type) }}</UiBadge></td>
                <td>
                  {{ item.disaster_name || disasterName(item.disaster_id) }}
                  <span class="ui-cell-sub">{{ item.category_name || categoryName(item.category_id) }}</span>
                </td>
                <td><UiBadge :tone="statusTone(item.status)">{{ statusLabel(item.status) }}</UiBadge></td>
                <td class="num">{{ item.view_count ?? 0 }}</td>
                <td class="num">{{ formatDateTime(item.updated_at || item.created_at) }}</td>
                <td>
                  <div class="ui-actions">
                    <button type="button" class="ui-link-btn" @click="openPreview(item)">
                      <UiIcon name="eye" :size="14" />预览
                    </button>
                    <button v-if="can('cms:content:write')" type="button" class="ui-link-btn" @click="editContent(item)">编辑</button>
                    <button
                      v-if="can('cms:content:write') && ['draft', 'rejected'].includes(item.status)"
                      type="button"
                      class="ui-link-btn"
                      @click="submitReview(item)"
                    >送审</button>
                    <button
                      v-if="can('cms:content:review') && item.status === 'pending_review'"
                      type="button"
                      class="ui-link-btn"
                      @click="review(item, 'approve')"
                    >通过</button>
                    <button
                      v-if="can('cms:content:review') && item.status === 'pending_review'"
                      type="button"
                      class="ui-link-btn ui-link-btn--danger"
                      @click="review(item, 'reject')"
                    >驳回</button>
                    <button
                      v-if="can('cms:content:review') && item.status === 'published'"
                      type="button"
                      class="ui-link-btn ui-link-btn--muted"
                      @click="setStatus(item, 'offline')"
                    >下架</button>
                    <button
                      v-if="can('cms:content:review') && item.status === 'offline'"
                      type="button"
                      class="ui-link-btn"
                      @click="setStatus(item, 'published')"
                    >上架</button>
                    <button
                      v-if="can('cms:content:write')"
                      type="button"
                      class="ui-link-btn ui-link-btn--danger"
                      @click="archiveContent(item)"
                    >归档</button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="ui-card">
          <UiEmpty
            title="暂无符合条件的内容"
            description="调整筛选条件，或创建一条新的科普内容草稿。"
            icon="book"
          />
        </div>
        <UiPagination :page="page" :page-size="pageSize" :total="total" @update:page="goPage" />
      </template>
    </template>

    <!-- 灾种抽屉 -->
    <UiDrawer v-model="showDisasterForm" :title="disasterForm.id ? '编辑灾种' : '新增灾种'" description="灾种用于科普内容归类与公众端分类筛选。">
      <form class="ui-stack" @submit.prevent="saveDisaster">
        <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
        <div class="ui-form-grid">
          <UiField label="灾种编码" :required="!disasterForm.id" hint="小写英文编码，如 earthquake，创建后不可修改">
            <input v-model.trim="disasterForm.code" class="ui-input" :disabled="!!disasterForm.id" placeholder="如 earthquake" />
          </UiField>
          <UiField label="灾种名称" required>
            <input v-model="disasterForm.name" class="ui-input" placeholder="如 地震" />
          </UiField>
          <UiField label="灾种图标" as="div">
            <UiImageUpload v-model="disasterForm.icon_url" scene="other" shape="square" />
          </UiField>
          <UiField label="排序">
            <input v-model.number="disasterForm.sort_order" class="ui-input" type="number" placeholder="0" />
          </UiField>
          <UiField label="一句话简介" span>
            <input v-model="disasterForm.summary" class="ui-input" placeholder="展示在公众端灾种卡片上的简介" />
          </UiField>
          <UiField label="详细说明" span>
            <textarea v-model="disasterForm.description" class="ui-textarea" rows="3" placeholder="灾种说明" />
          </UiField>
        </div>
        <label class="ui-check"><input v-model="disasterForm.enabled" type="checkbox" /> 启用该灾种</label>
      </form>
      <template #footer>
        <UiButton @click="showDisasterForm = false">取消</UiButton>
        <UiButton variant="primary" :loading="loading" @click="saveDisaster">保存</UiButton>
      </template>
    </UiDrawer>

    <!-- 分类抽屉 -->
    <UiDrawer v-model="showCategoryForm" :title="categoryForm.id ? '编辑分类' : '新增分类'" description="科普分类可关联到具体灾种或作为通用分类。">
      <form class="ui-stack" @submit.prevent="saveCategory">
        <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
        <div class="ui-form-grid">
          <UiField label="分类编码" :required="!categoryForm.id" hint="小写英文编码，如 basics，创建后不可修改">
            <input v-model.trim="categoryForm.code" class="ui-input" :disabled="!!categoryForm.id" placeholder="如 basics" />
          </UiField>
          <UiField label="分类名称" required>
            <input v-model="categoryForm.name" class="ui-input" placeholder="如 防灾常识" />
          </UiField>
          <UiField label="所属灾种">
            <select v-model="categoryForm.disaster_id" class="ui-select">
              <option value="">通用（不关联灾种）</option>
              <option v-for="d in disasters" :key="d.id" :value="d.id">{{ d.name }}</option>
            </select>
          </UiField>
          <UiField label="排序">
            <input v-model.number="categoryForm.sort_order" class="ui-input" type="number" placeholder="0" />
          </UiField>
        </div>
        <label class="ui-check"><input v-model="categoryForm.enabled" type="checkbox" /> 启用该分类</label>
      </form>
      <template #footer>
        <UiButton @click="showCategoryForm = false">取消</UiButton>
        <UiButton variant="primary" :loading="loading" @click="saveCategory">保存</UiButton>
      </template>
    </UiDrawer>

    <!-- 内容抽屉 -->
    <UiDrawer
      v-model="showContentForm"
      :title="contentForm.id ? '编辑内容' : '新增内容'"
      description="填写内容基本信息与正文，保存后以草稿形式进入审核流程。"
      size="lg"
    >
      <form class="ui-stack" @submit.prevent="saveContent">
        <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
        <div class="ui-form-grid">
          <UiField label="内容标题" required span>
            <input v-model="contentForm.title" class="ui-input" placeholder="请输入内容标题" />
          </UiField>
          <UiField label="内容类型">
            <select v-model="contentForm.content_type" class="ui-select">
              <option value="article">图文</option>
              <option value="case">历史案例</option>
              <option value="guide">指南</option>
              <option value="video">视频</option>
            </select>
          </UiField>
          <UiField label="所属灾种">
            <select v-model="contentForm.disaster_id" class="ui-select">
              <option value="">选择灾种</option>
              <option v-for="d in disasters" :key="d.id" :value="d.id">{{ d.name }}</option>
            </select>
          </UiField>
          <UiField label="所属分类">
            <select v-model="contentForm.category_id" class="ui-select">
              <option value="">选择分类</option>
              <option v-for="c in categories" :key="c.id" :value="c.id">{{ c.name }}</option>
            </select>
          </UiField>
          <UiField label="封面图" span as="div">
            <UiImageUpload v-model="contentForm.cover_url" scene="cover" />
          </UiField>
          <UiField label="标签" hint="多个标签用逗号分隔">
            <input v-model="contentForm.tags" class="ui-input" placeholder="地震, 避险, 自救" />
          </UiField>
          <UiField label="预计学习时长（分钟）">
            <input v-model.number="contentForm.learning_minutes" class="ui-input" type="number" min="0" />
          </UiField>
          <UiField label="摘要" span>
            <textarea v-model="contentForm.summary" class="ui-textarea" rows="2" placeholder="展示在列表中的内容摘要" />
          </UiField>
        </div>

        <UiField label="正文（富文本）" span as="div">
          <RichTextEditor v-model="contentForm.body" placeholder="撰写科普正文，可插入图片" />
        </UiField>

        <div class="attachment-box">
          <div class="attachment-head">
            <div>
              <strong>课件 / 媒体附件</strong>
              <span>支持 PDF、Word、Excel、音视频等文件</span>
            </div>
            <label class="ui-btn ui-btn--secondary ui-btn--sm upload-label">
              <UiIcon name="upload" :size="14" />
              <span>{{ uploadingAttachment ? '上传中…' : '上传附件' }}</span>
              <input type="file" :disabled="uploadingAttachment" @change="uploadAttachment" />
            </label>
          </div>
          <ul v-if="contentForm.attachments.length" class="attachment-list">
            <li v-for="(file, index) in contentForm.attachments" :key="file.id || index">
              <UiIcon name="file" :size="15" />
              <a :href="file.url" target="_blank" rel="noopener">{{ file.filename || file.name || file.id }}</a>
              <span class="mime">{{ file.mime_type }}</span>
              <button type="button" class="ui-link-btn ui-link-btn--danger" @click="removeAttachment(index)">移除</button>
            </li>
          </ul>
          <p v-else class="attachment-empty">尚未添加附件</p>
        </div>
      </form>
      <template #footer>
        <UiButton @click="showContentForm = false">取消</UiButton>
        <UiButton variant="primary" :loading="loading" @click="saveContent">保存内容</UiButton>
      </template>
    </UiDrawer>

    <!-- 驳回原因弹窗 -->
    <UiModal v-model="showRejectDialog" title="驳回内容" description="请填写驳回原因，作者将据此修改后重新送审。">
      <div class="ui-stack">
        <UiField label="驳回原因" required>
          <textarea v-model="rejectComment" class="ui-textarea" rows="4" placeholder="请输入驳回原因" />
        </UiField>
      </div>
      <template #footer>
        <UiButton @click="showRejectDialog = false">取消</UiButton>
        <UiButton variant="danger" :loading="loading" @click="confirmReject">确认驳回</UiButton>
      </template>
    </UiModal>

    <!-- H5 内容预览 -->
    <ContentPreviewDrawer
      v-model="showPreview"
      :content="previewItem"
      :disaster-name="previewItem?.disaster_name || disasterName(previewItem?.disaster_id)"
      :category-name="previewItem?.category_name || categoryName(previewItem?.category_id)"
    />
  </section>
</template>

<style scoped>
.taxonomy-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(420px, 1fr));
  gap: 18px;
  align-items: start;
}
.card-table {
  border: none;
  border-radius: 0 0 12px 12px;
  box-shadow: none;
}
.content-title {
  max-width: 420px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.mono { font-family: var(--font-mono); font-size: 12px; color: var(--c-text-2); }
.attachment-box {
  display: grid;
  gap: 10px;
  padding: 14px;
  border: 1px solid var(--c-border);
  border-radius: 10px;
  background: var(--c-panel-2);
}
.attachment-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.attachment-head strong { display: block; font-size: 12.5px; color: var(--c-text); }
.attachment-head span { color: var(--c-text-3); font-size: 12px; }
.upload-label { cursor: pointer; position: relative; overflow: hidden; }
.upload-label input { display: none; }
.attachment-list { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
.attachment-list li {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 9px;
  border: 1px solid var(--c-border);
  border-radius: 8px;
  background: var(--c-panel);
  color: var(--c-text);
  font-size: 12.5px;
}
.attachment-list a { color: var(--c-primary); text-decoration: none; flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.attachment-list a:hover { text-decoration: underline; }
.attachment-list .mime { color: var(--c-text-3); font-size: 11.5px; }
.attachment-empty { margin: 0; color: var(--c-text-3); font-size: 12.5px; text-align: center; padding: 8px 0; }
@media (max-width: 720px) {
  .taxonomy-grid { grid-template-columns: 1fr; }
  .content-title { max-width: 220px; }
}
</style>
