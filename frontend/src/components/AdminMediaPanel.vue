<script setup lang="ts">
import { inject, onMounted, ref } from 'vue'
import { api, type FileItem } from '../api/client'
import { confirmDialog } from '../composables/useConfirm'
import { toast } from '../composables/useToast'
import { fileSceneLabel, formatBytes, formatDateTime } from '../utils/admin'
import UiAlert from './ui/UiAlert.vue'
import UiButton from './ui/UiButton.vue'
import UiDrawer from './ui/UiDrawer.vue'
import UiEmpty from './ui/UiEmpty.vue'
import UiIcon from './ui/UiIcon.vue'
import UiPageHeader from './ui/UiPageHeader.vue'
import UiPagination from './ui/UiPagination.vue'
import UiSkeleton from './ui/UiSkeleton.vue'

const loading = ref(false)
const can = inject<(code: string) => boolean>('adminCan', () => true)
const error = ref('')
const files = ref<FileItem[]>([])
const total = ref(0)
const page = ref(1)
const filters = ref({ keyword: '', mime: '', scene: '' })
const uploadScene = ref('content')
const uploading = ref(false)
const preview = ref<FileItem | null>(null)
const associations = ref<{ module: string; title: string; id: number | string }[]>([])
const showAssoc = ref(false)
const showPreview = ref(false)

const SCENE_OPTIONS = [
  { value: 'content', label: '内容图片' },
  { value: 'banner', label: '轮播图' },
  { value: 'cover', label: '封面' },
  { value: 'video', label: '视频' },
  { value: 'audio', label: '音频' },
  { value: 'attachment', label: '附件' },
]

async function run(task: () => Promise<void>) {
  loading.value = true
  error.value = ''
  try { await task() } catch (e) { error.value = e instanceof Error ? e.message : String(e) } finally { loading.value = false }
}

async function load() {
  await run(async () => {
    const params: Record<string, unknown> = { page: page.value, page_size: 12 }
    if (filters.value.keyword) params.keyword = filters.value.keyword
    if (filters.value.scene) params.scene = filters.value.scene
    if (filters.value.mime) params.mime_type = filters.value.mime
    const res = await api.adminFiles(params)
    files.value = res.items
    total.value = res.total
  })
}

async function onFileChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  uploading.value = true
  error.value = ''
  try {
    await api.uploadFile(file, uploadScene.value)
    toast.success('文件已上传')
    input.value = ''
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
    toast.error(error.value)
  } finally {
    uploading.value = false
  }
}

async function remove(item: FileItem) {
  const confirmed = await confirmDialog({
    title: '删除媒体文件',
    message: `确认删除「${nameOf(item)}」？删除后将无法在内容中引用。`,
    confirmText: '删除',
  })
  if (!confirmed) return
  await run(async () => {
    await api.deleteFile(item.id)
    toast.success('文件已删除')
    if (preview.value?.id === item.id) { preview.value = null; showAssoc.value = false }
    await load()
  })
}

async function showAssociations(item: FileItem) {
  await run(async () => {
    preview.value = item
    const res = await api.fileAssociations(item.id)
    associations.value = res.items
    showAssoc.value = true
  })
}

function isImage(item: FileItem) { return (item.mime_type || '').startsWith('image/') }
function isVideo(item: FileItem) { return (item.mime_type || '').startsWith('video/') }
function isAudio(item: FileItem) { return (item.mime_type || '').startsWith('audio/') }
function nameOf(item: FileItem) { return item.filename || item.id }

function openPreview(item: FileItem) {
  preview.value = item
  showPreview.value = true
}

function changePage(next: number) {
  page.value = next
  load()
}

onMounted(load)
</script>

<template>
  <section class="panel">
    <UiPageHeader title="媒体库" description="统一管理图片、视频、音频与课件附件，支持按场景与类型筛选及引用查询。">
      <template #actions>
        <select v-model="uploadScene" class="ui-select scene-select" aria-label="上传场景">
          <option v-for="s in SCENE_OPTIONS" :key="s.value" :value="s.value">{{ s.label }}</option>
        </select>
        <label v-if="can('file:manage')" class="ui-btn ui-btn--primary ui-btn--md upload-trigger" :class="{ 'is-disabled': uploading }">
          <UiIcon :name="uploading ? 'refresh' : 'upload'" :size="16" />
          <span>{{ uploading ? '上传中…' : '上传文件' }}</span>
          <input type="file" :disabled="uploading" @change="onFileChange" />
        </label>
        <UiButton icon="refresh" :loading="loading" @click="load">刷新</UiButton>
      </template>
    </UiPageHeader>

    <div class="ui-filter-bar">
      <div class="ui-filter-search">
        <UiIcon name="search" :size="15" />
        <input v-model="filters.keyword" class="ui-input" placeholder="文件名关键字" @keyup.enter="page = 1; load()" />
      </div>
      <select v-model="filters.mime" class="ui-select" aria-label="文件类型">
        <option value="">全部类型</option>
        <option value="image/">图片</option>
        <option value="video/">视频</option>
        <option value="audio/">音频</option>
      </select>
      <input v-model="filters.scene" class="ui-input" placeholder="场景，如 content" />
      <UiButton variant="primary" icon="search" @click="page = 1; load()">查询</UiButton>
    </div>

    <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>

    <UiSkeleton v-if="loading && !files.length" :rows="6" />
    <template v-else>
      <div v-if="files.length" class="ui-file-grid">
        <article v-for="f in files" :key="f.id" class="ui-file-card">
          <div class="ui-file-thumb">
            <img v-if="isImage(f)" :src="f.url" :alt="nameOf(f)" />
            <video v-else-if="isVideo(f)" :src="f.url" controls />
            <audio v-else-if="isAudio(f)" :src="f.url" controls />
            <UiIcon v-else name="file" :size="30" :stroke-width="1.4" />
          </div>
          <div class="ui-file-meta">
            <strong :title="nameOf(f)">{{ nameOf(f) }}</strong>
            <small>{{ fileSceneLabel(f.scene) }} · {{ formatBytes(f.size) }}</small>
            <small>{{ f.mime_type }} · {{ formatDateTime(f.created_at) }}</small>
          </div>
          <div class="ui-actions">
            <button type="button" class="ui-link-btn" @click="showAssociations(f)">引用关系</button>
            <button type="button" class="ui-link-btn" @click="openPreview(f)"><UiIcon name="eye" :size="14" />预览</button>
            <button v-if="can('file:manage')" type="button" class="ui-link-btn ui-link-btn--danger" @click="remove(f)">删除</button>
          </div>
        </article>
      </div>
      <div v-else class="ui-card">
        <UiEmpty title="暂无媒体文件" description="点击右上角「上传文件」，将图片、视频或课件附件加入媒体库。" icon="image" />
      </div>
      <UiPagination :page="page" :page-size="12" :total="total" @update:page="changePage" />
    </template>

    <!-- 引用关系抽屉 -->
    <UiDrawer v-model="showAssoc" title="引用关系" :description="preview ? nameOf(preview) : ''">
      <UiEmpty v-if="!associations.length" title="暂无引用" description="该文件尚未被内容、场所或轮播图引用。" icon="folder" />
      <ul v-else class="assoc-list">
        <li v-for="a in associations" :key="`${a.module}-${a.id}`">
          <span class="assoc-module">{{ a.module }}</span>
          <span class="assoc-title">{{ a.title }}</span>
          <span class="assoc-id">#{{ a.id }}</span>
        </li>
      </ul>
      <template #footer>
        <UiButton @click="showAssoc = false">关闭</UiButton>
      </template>
    </UiDrawer>

    <!-- 预览抽屉 -->
    <UiDrawer v-model="showPreview" title="文件预览" :description="preview ? nameOf(preview) : ''" size="lg">
      <div v-if="preview" class="ui-stack">
        <div class="preview-stage">
          <img v-if="isImage(preview)" :src="preview.url" :alt="nameOf(preview)" />
          <video v-else-if="isVideo(preview)" :src="preview.url" controls />
          <audio v-else-if="isAudio(preview)" :src="preview.url" controls />
          <div v-else class="preview-file">
            <UiIcon name="file" :size="36" :stroke-width="1.4" />
            <span>{{ preview.mime_type }}</span>
          </div>
        </div>
        <div class="ui-detail-grid">
          <div class="ui-detail-item">
            <span class="ui-detail-label">文件名</span>
            <span class="ui-detail-value">{{ nameOf(preview) }}</span>
          </div>
          <div class="ui-detail-item">
            <span class="ui-detail-label">文件类型</span>
            <span class="ui-detail-value">{{ preview.mime_type }}</span>
          </div>
          <div class="ui-detail-item">
            <span class="ui-detail-label">大小</span>
            <span class="ui-detail-value">{{ formatBytes(preview.size) }}</span>
          </div>
          <div class="ui-detail-item">
            <span class="ui-detail-label">使用场景</span>
            <span class="ui-detail-value">{{ fileSceneLabel(preview.scene) }}</span>
          </div>
          <div class="ui-detail-item ui-detail-item--span">
            <span class="ui-detail-label">访问地址</span>
            <a class="ui-detail-value preview-link" :href="preview.url" target="_blank" rel="noopener">{{ preview.url }}</a>
          </div>
        </div>
      </div>
      <template #footer>
        <UiButton v-if="preview" icon="folder" @click="preview && showAssociations(preview)">查看引用关系</UiButton>
        <UiButton @click="showPreview = false">关闭</UiButton>
      </template>
    </UiDrawer>
  </section>
</template>

<style scoped>
.scene-select { width: 132px; min-height: 36px; }
.upload-trigger { position: relative; overflow: hidden; cursor: pointer; }
.upload-trigger.is-disabled { opacity: 0.6; pointer-events: none; }
.upload-trigger input { position: absolute; inset: 0; opacity: 0; cursor: pointer; }
.assoc-list { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
.assoc-list li {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border: 1px solid var(--c-border);
  border-radius: 9px;
  background: var(--c-panel-2);
  font-size: 13px;
}
.assoc-module {
  flex: none;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--c-primary-weak);
  color: var(--c-primary);
  font-size: 11.5px;
  font-weight: 600;
}
.assoc-title { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--c-text); }
.assoc-id { color: var(--c-text-3); font-family: var(--font-mono); font-size: 12px; }
.preview-stage {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 220px;
  max-height: 440px;
  padding: 12px;
  overflow: hidden;
  border: 1px solid var(--c-border);
  border-radius: 10px;
  background: var(--c-panel-2);
}
.preview-stage img,
.preview-stage video { max-width: 100%; max-height: 420px; border-radius: 6px; }
.preview-stage audio { width: 100%; }
.preview-file { display: grid; gap: 8px; justify-items: center; color: var(--c-text-3); font-size: 12.5px; }
.preview-link { color: var(--c-primary); text-decoration: none; word-break: break-all; }
.preview-link:hover { text-decoration: underline; }
</style>
