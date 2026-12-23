<script setup lang="ts">
import { computed, inject, onMounted, ref } from 'vue'
import { api, type PlaceItem } from '../api/client'
import { useAdminNav } from '../composables/useAdminNav'
import { confirmDialog } from '../composables/useConfirm'
import { toast } from '../composables/useToast'
import { statusLabel, statusTone } from '../utils/admin'
import UiAlert from './ui/UiAlert.vue'
import UiBadge from './ui/UiBadge.vue'
import UiButton from './ui/UiButton.vue'
import UiDrawer from './ui/UiDrawer.vue'
import UiEmpty from './ui/UiEmpty.vue'
import UiField from './ui/UiField.vue'
import UiIcon from './ui/UiIcon.vue'
import UiImageListUpload from './ui/UiImageListUpload.vue'
import UiPageHeader from './ui/UiPageHeader.vue'
import UiPagination from './ui/UiPagination.vue'
import UiSkeleton from './ui/UiSkeleton.vue'

type Row = Record<string, any>

const loading = ref(false)
const can = inject<(code: string) => boolean>('adminCan', () => true)
const error = ref('')
const nav = useAdminNav()
const sub = computed<'places' | 'categories'>({
  get: () => (nav.activeSub.value || 'places') as 'places' | 'categories',
  set: (value) => { nav.activeSub.value = value },
})

const categories = ref<Row[]>([])
const places = ref<PlaceItem[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 10
const filters = ref({ keyword: '', status: '', category_id: '' as number | '', operation_status: '' })
const importFile = ref<File | null>(null)
const importing = ref(false)

const showCategoryForm = ref(false)
const catForm = ref({ id: 0, code: '', name: '', capacity: 0, level: '', sort_order: 0 })
const showPlaceForm = ref(false)
const placeForm = ref({
  id: 0,
  name: '',
  address: '',
  longitude: 116.4,
  latitude: 39.9,
  category_id: '' as number | '',
  disaster_id: '' as number | '',
  capacity: 100,
  level: '',
  contact_phone: '',
  open_hours: '',
  description: '',
  images: [] as string[],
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

async function loadCategories() {
  categories.value = await api.adminPlaceCategories()
}

async function loadPlaces() {
  const params: Record<string, unknown> = { page: page.value, page_size: pageSize }
  Object.entries(filters.value).forEach(([k, v]) => {
    if (v !== '' && v !== null) params[k] = v
  })
  const res = await api.adminPlaces(
    '?' + new URLSearchParams(Object.entries(params).map(([k, v]) => [k, String(v)])).toString(),
  )
  places.value = res.items
  total.value = res.total
}

async function refresh() {
  await run(async () => {
    await Promise.all([loadCategories(), loadPlaces()])
  })
}

function categoryName(id?: number | null): string {
  if (!id) return '未分类'
  return categories.value.find((c) => c.id === id)?.name || String(id)
}

function editCategory(row?: Row) {
  error.value = ''
  catForm.value = row
    ? {
        id: row.id,
        code: row.code,
        name: row.name,
        capacity: row.capacity || 0,
        level: row.level || '',
        sort_order: row.sort_order || 0,
      }
    : { id: 0, code: '', name: '', capacity: 0, level: '', sort_order: 0 }
  showCategoryForm.value = true
}

async function saveCategory() {
  if (!catForm.value.name.trim()) { error.value = '请填写分类名称'; return }
  await run(async () => {
    const { id, ...body } = catForm.value
    if (id) await api.updatePlaceCategory(id, body)
    else await api.createPlaceCategory(body)
    toast.success(id ? '分类已更新' : '分类已创建')
    showCategoryForm.value = false
    await loadCategories()
  })
}

async function removeCategory(row: Row) {
  const confirmed = await confirmDialog({
    title: '删除场所分类',
    message: `确认删除分类「${row.name}」？`,
    confirmText: '删除',
  })
  if (!confirmed) return
  await run(async () => {
    await api.deletePlaceCategory(row.id)
    toast.success('分类已删除')
    await loadCategories()
  })
}

async function moveCategory(index: number, delta: number) {
  await run(async () => {
    const ids = categories.value.map((c) => c.id)
    const target = index + delta
    if (target < 0 || target >= ids.length) return
    ;[ids[index], ids[target]] = [ids[target], ids[index]]
    await api.reorderPlaceCategories(ids)
    toast.success('分类顺序已更新')
    await loadCategories()
  })
}

function editPlace(row?: PlaceItem) {
  error.value = ''
  placeForm.value = row
    ? {
        id: row.id,
        name: row.name,
        address: row.address || '',
        longitude: row.longitude,
        latitude: row.latitude,
        category_id: row.category_id ?? '',
        disaster_id: row.disaster_id ?? '',
        capacity: row.capacity || 0,
        level: row.level || '',
        contact_phone: row.contact_phone || '',
        open_hours: row.open_hours || '',
        description: row.description || '',
        images: Array.isArray(row.images) ? [...row.images] : [],
      }
    : {
        id: 0,
        name: '',
        address: '',
        longitude: 116.4,
        latitude: 39.9,
        category_id: categories.value[0]?.id ?? '',
        disaster_id: '',
        capacity: 100,
        level: '',
        contact_phone: '',
        open_hours: '',
        description: '',
        images: [],
      }
  showPlaceForm.value = true
}

function pickCoordinate(event: MouseEvent) {
  const el = event.currentTarget as SVGSVGElement
  const rect = el.getBoundingClientRect()
  const x = Math.min(Math.max((event.clientX - rect.left) / rect.width, 0), 1)
  const y = Math.min(Math.max((event.clientY - rect.top) / rect.height, 0), 1)
  placeForm.value.longitude = Number((73 + x * (135 - 73)).toFixed(4))
  placeForm.value.latitude = Number((54 - y * (54 - 18)).toFixed(4))
}

async function savePlace() {
  if (!placeForm.value.name.trim()) { error.value = '请填写场所名称'; return }
  await run(async () => {
    const { id, ...body } = placeForm.value
    const payload = {
      ...body,
      category_id: body.category_id === '' ? null : body.category_id,
      disaster_id: body.disaster_id === '' ? null : body.disaster_id,
    }
    if (id) await api.updatePlace(id, payload)
    else await api.createPlace(payload)
    toast.success(id ? '场所已更新' : '场所已创建')
    showPlaceForm.value = false
    await loadPlaces()
  })
}

function changeOperation(row: PlaceItem, value: string) {
  if (!can('place:place:manage')) return
  if (value === 'closed') {
    confirmDialog({ title: '关闭场所', message: `确认将「${row.name}」设为关闭？`, confirmText: '关闭' }).then((ok) => {
      if (!ok) { row.operation_status = row.operation_status || 'open'; return }
      applyOperation(row, value)
    })
    return
  }
  applyOperation(row, value)
}

async function applyOperation(row: PlaceItem, value: string) {
  const labels: Record<string, string> = { open: '开放', closed: '关闭', full: '满员' }
  await run(async () => {
    await api.setPlaceOperationStatus(row.id, value)
    toast.success(`「${row.name}」已设为${labels[value] || value}`)
    await loadPlaces()
  })
}

async function act(task: () => Promise<unknown>, text: string, confirmMessage?: string) {
  if (confirmMessage) {
    const confirmed = await confirmDialog({ title: '请确认', message: confirmMessage, confirmText: '确认' })
    if (!confirmed) return
  }
  await run(async () => {
    await task()
    toast.success(text)
    await loadPlaces()
  })
}

async function onImportChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  importFile.value = file
  importing.value = true
  await run(async () => {
    try {
      const res = await api.importPlaces(file)
      toast.success(`导入完成：成功 ${res.success ?? 0}，失败 ${res.failed ?? 0}`)
      await loadPlaces()
    } finally {
      importing.value = false
      importFile.value = null
      input.value = ''
    }
  })
}

async function doExport() {
  await run(async () => {
    await api.exportPlaces()
    toast.success('场所数据已导出')
  })
}

function changePage(next: number) {
  page.value = next
  loadPlaces()
}

onMounted(refresh)
</script>

<template>
  <section class="panel">
    <!-- 场所分类 -->
    <template v-if="sub === 'categories'">
      <UiPageHeader title="场所分类" description="维护应急避难场所、室内避险点、室外避险点等分类及排序、容量信息。">
        <template #actions>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
          <UiButton v-if="can('place:place:manage')" variant="primary" icon="plus" @click="editCategory()">新增分类</UiButton>
        </template>
      </UiPageHeader>
      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <UiSkeleton v-if="loading && !categories.length" :rows="4" />
      <template v-else>
        <div v-if="categories.length" class="ui-table-wrap">
          <table class="ui-table">
            <thead><tr><th>编码</th><th>名称</th><th class="num">容量</th><th>级别</th><th class="num">排序</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="(c, i) in categories" :key="c.id">
                <td class="mono">{{ c.code }}</td>
                <td class="ui-cell-main">{{ c.name }}</td>
                <td class="num">{{ c.capacity }}</td>
                <td>{{ c.level || '-' }}</td>
                <td class="num">{{ c.sort_order }}</td>
                <td>
                  <div v-if="can('place:place:manage')" class="ui-actions">
                    <button type="button" class="ui-link-btn ui-link-btn--muted" :disabled="i === 0" title="上移" @click="moveCategory(i, -1)">
                      <UiIcon name="arrow-up" :size="14" />
                    </button>
                    <button type="button" class="ui-link-btn ui-link-btn--muted" :disabled="i === categories.length - 1" title="下移" @click="moveCategory(i, 1)">
                      <UiIcon name="arrow-down" :size="14" />
                    </button>
                    <button type="button" class="ui-link-btn" @click="editCategory(c)">编辑</button>
                    <button type="button" class="ui-link-btn ui-link-btn--danger" @click="removeCategory(c)">删除</button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="ui-card"><UiEmpty title="暂无场所分类" description="点击「新增分类」维护场所类型。" icon="folder" /></div>
      </template>
    </template>

    <!-- 避难场所 -->
    <template v-else>
      <UiPageHeader title="避难场所" description="维护避难场所位置、容量与开放状态，支持审核发布与批量导入导出。">
        <template #actions>
          <UiButton icon="download" :loading="loading" @click="doExport">导出</UiButton>
          <label v-if="can('place:place:manage')" class="ui-btn ui-btn--secondary ui-btn--md upload-trigger" :class="{ 'is-disabled': importing }">
            <UiIcon :name="importing ? 'refresh' : 'upload'" :size="16" />
            <span>{{ importing ? '导入中…' : '导入' }}</span>
            <input type="file" accept=".csv,.xlsx,.json" :disabled="importing" @change="onImportChange" />
          </label>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
          <UiButton v-if="can('place:place:manage')" variant="primary" icon="plus" @click="editPlace()">新增场所</UiButton>
        </template>
      </UiPageHeader>

      <div class="ui-filter-bar">
        <div class="ui-filter-search">
          <UiIcon name="search" :size="15" />
          <input v-model="filters.keyword" class="ui-input" placeholder="场所名称 / 地址关键字" @keyup.enter="page = 1; loadPlaces()" />
        </div>
        <select v-model="filters.status" class="ui-select" aria-label="审核状态">
          <option value="">全部状态</option>
          <option value="draft">草稿</option>
          <option value="pending_review">待审核</option>
          <option value="published">已发布</option>
          <option value="rejected">已驳回</option>
          <option value="offline">已下架</option>
        </select>
        <select v-model="filters.category_id" class="ui-select" aria-label="场所分类">
          <option value="">全部分类</option>
          <option v-for="c in categories" :key="c.id" :value="c.id">{{ c.name }}</option>
        </select>
        <select v-model="filters.operation_status" class="ui-select" aria-label="开放状态">
          <option value="">全部开放状态</option>
          <option value="open">开放</option>
          <option value="closed">关闭</option>
          <option value="full">已满</option>
        </select>
        <UiButton variant="primary" icon="search" @click="page = 1; loadPlaces()">查询</UiButton>
      </div>

      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <UiSkeleton v-if="loading && !places.length" :rows="6" />
      <template v-else>
        <div v-if="places.length" class="ui-table-wrap">
          <table class="ui-table">
            <thead><tr><th>场所</th><th>分类</th><th>状态</th><th>开放状态</th><th>坐标</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="p in places" :key="p.id">
                <td>
                  <span class="ui-cell-main">{{ p.name }}</span>
                  <span class="ui-cell-sub">{{ p.address || '未填写地址' }}</span>
                </td>
                <td>{{ categoryName(p.category_id) }}</td>
                <td><UiBadge :tone="statusTone(p.status)">{{ statusLabel(p.status) }}</UiBadge></td>
                <td>
                  <select
                    v-if="can('place:place:manage')"
                    class="ui-select op-select"
                    :value="p.operation_status || 'open'"
                    aria-label="开放状态"
                    @change="changeOperation(p, ($event.target as HTMLSelectElement).value)"
                  >
                    <option value="open">开放</option>
                    <option value="closed">关闭</option>
                    <option value="full">已满</option>
                  </select>
                  <UiBadge v-else :tone="p.operation_status === 'open' ? 'green' : p.operation_status === 'full' ? 'red' : 'gray'">
                    {{ p.operation_status === 'open' ? '开放' : p.operation_status === 'full' ? '已满' : '关闭' }}
                  </UiBadge>
                </td>
                <td class="num coord">{{ p.longitude }}, {{ p.latitude }}</td>
                <td>
                  <div v-if="can('place:place:manage')" class="ui-actions">
                    <button type="button" class="ui-link-btn" @click="editPlace(p)">编辑</button>
                    <button
                      v-if="['draft', 'rejected'].includes(p.status)"
                      type="button"
                      class="ui-link-btn"
                      @click="act(() => api.submitPlaceReview(p.id), '已提交审核')"
                    >提交审核</button>
                    <button
                      v-if="p.status === 'pending_review'"
                      type="button"
                      class="ui-link-btn"
                      @click="act(() => api.reviewPlace(p.id, 'approve'), '审核通过')"
                    >通过</button>
                    <button
                      v-if="p.status === 'pending_review'"
                      type="button"
                      class="ui-link-btn ui-link-btn--danger"
                      @click="act(() => api.reviewPlace(p.id, 'reject', '后台驳回'), '已驳回', `确认驳回场所「${p.name}」？`)"
                    >驳回</button>
                    <button
                      v-if="p.status !== 'published'"
                      type="button"
                      class="ui-link-btn"
                      @click="act(() => api.setPlaceStatus(p.id, 'published'), '已发布')"
                    >发布</button>
                    <button
                      v-if="p.status === 'published'"
                      type="button"
                      class="ui-link-btn ui-link-btn--muted"
                      @click="act(() => api.setPlaceStatus(p.id, 'offline'), '已下架', `确认下架场所「${p.name}」？`)"
                    >下架</button>
                    <button
                      type="button"
                      class="ui-link-btn ui-link-btn--danger"
                      @click="act(() => api.deletePlace(p.id), '场所已删除', `确认删除场所「${p.name}」？`)"
                    >删除</button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="ui-card">
          <UiEmpty title="暂无避难场所" description="调整筛选条件，或点击「新增场所」录入新的避难场所。" icon="pin" />
        </div>
        <UiPagination :page="page" :page-size="pageSize" :total="total" @update:page="changePage" />
      </template>
    </template>

    <!-- 分类抽屉 -->
    <UiDrawer v-model="showCategoryForm" :title="catForm.id ? '编辑分类' : '新增分类'" description="维护场所分类的名称、容量、级别与排序。">
      <form class="ui-stack" @submit.prevent="saveCategory">
        <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
        <div class="ui-form-grid">
          <UiField label="分类编码" :required="!catForm.id" hint="创建后不可修改">
            <input v-model.trim="catForm.code" class="ui-input" :disabled="!!catForm.id" placeholder="如 emergency_shelter" />
          </UiField>
          <UiField label="分类名称" required>
            <input v-model="catForm.name" class="ui-input" placeholder="如 应急避难场所" />
          </UiField>
          <UiField label="容量">
            <input v-model.number="catForm.capacity" class="ui-input" type="number" />
          </UiField>
          <UiField label="级别">
            <input v-model="catForm.level" class="ui-input" placeholder="如 市级 / 区级" />
          </UiField>
          <UiField label="排序">
            <input v-model.number="catForm.sort_order" class="ui-input" type="number" />
          </UiField>
        </div>
      </form>
      <template #footer>
        <UiButton @click="showCategoryForm = false">取消</UiButton>
        <UiButton variant="primary" :loading="loading" @click="saveCategory">{{ catForm.id ? '更新分类' : '新增分类' }}</UiButton>
      </template>
    </UiDrawer>

    <!-- 场所抽屉 -->
    <UiDrawer
      v-model="showPlaceForm"
      :title="placeForm.id ? '编辑场所' : '新增场所'"
      description="维护避难场所的基本信息、位置坐标与开放状态。"
      size="lg"
    >
      <form class="ui-stack" @submit.prevent="savePlace">
        <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
        <div class="ui-form-grid">
          <UiField label="场所名称" required span>
            <input v-model="placeForm.name" class="ui-input" placeholder="请输入场所名称" />
          </UiField>
          <UiField label="地址" span>
            <input v-model="placeForm.address" class="ui-input" placeholder="详细地址" />
          </UiField>
          <UiField label="场所分类">
            <select v-model="placeForm.category_id" class="ui-select">
              <option value="">未分类</option>
              <option v-for="c in categories" :key="c.id" :value="c.id">{{ c.name }}</option>
            </select>
          </UiField>
          <UiField label="容纳人数">
            <input v-model.number="placeForm.capacity" class="ui-input" type="number" />
          </UiField>
          <UiField label="级别">
            <input v-model="placeForm.level" class="ui-input" placeholder="如 市级 / 区级" />
          </UiField>
          <UiField label="联系电话">
            <input v-model="placeForm.contact_phone" class="ui-input" placeholder="联系电话" />
          </UiField>
          <UiField label="开放时间" span>
            <input v-model="placeForm.open_hours" class="ui-input" placeholder="如 全天开放 / 08:00-18:00" />
          </UiField>
          <UiField label="描述" span>
            <textarea v-model="placeForm.description" class="ui-textarea" rows="3" placeholder="场所说明" />
          </UiField>
          <UiField label="场所图片" span as="div" hint="最多 6 张，支持本地上传，将展示在公众端场所详情页。">
            <UiImageListUpload v-model="placeForm.images" scene="place" :max="6" />
          </UiField>
        </div>

        <div class="map-picker">
          <div class="map-picker-head">
            <div>
              <strong>位置选点</strong>
              <span>点击示意图自动填入经纬度，也可直接输入数值</span>
            </div>
            <span class="coords">{{ placeForm.longitude }}, {{ placeForm.latitude }}</span>
          </div>
          <div class="ui-form-grid">
            <UiField label="经度">
              <input v-model.number="placeForm.longitude" class="ui-input" type="number" step="0.0001" />
            </UiField>
            <UiField label="纬度">
              <input v-model.number="placeForm.latitude" class="ui-input" type="number" step="0.0001" />
            </UiField>
          </div>
          <svg viewBox="0 0 620 360" @click="pickCoordinate">
            <rect x="0" y="0" width="620" height="360" fill="#f8fafc" stroke="#d3d9e3" />
            <path d="M40,260 L180,120 L330,230 L470,90 L590,220" fill="none" stroke="#bfdbfe" stroke-width="2" />
            <text x="12" y="20" font-size="12" fill="#8b95a7">经纬度范围：东经 73°~135°，北纬 18°~54°</text>
            <circle
              :cx="((Number(placeForm.longitude) - 73) / 62) * 620"
              :cy="((54 - Number(placeForm.latitude)) / 36) * 360"
              r="7"
              fill="#dc2626"
              stroke="#fff"
              stroke-width="2"
            />
          </svg>
        </div>
      </form>
      <template #footer>
        <UiButton @click="showPlaceForm = false">取消</UiButton>
        <UiButton variant="primary" :loading="loading" @click="savePlace">{{ placeForm.id ? '保存修改' : '创建场所' }}</UiButton>
      </template>
    </UiDrawer>
  </section>
</template>

<style scoped>
.mono { font-family: var(--font-mono); font-size: 12px; color: var(--c-text-2); }
.coord { font-size: 12px; color: var(--c-text-2); white-space: nowrap; }
.op-select { width: 96px; min-height: 30px; padding: 4px 26px 4px 9px; font-size: 12.5px; background-position: right 7px center; }
.upload-trigger { position: relative; overflow: hidden; cursor: pointer; }
.upload-trigger.is-disabled { opacity: 0.6; pointer-events: none; }
.upload-trigger input { position: absolute; inset: 0; opacity: 0; cursor: pointer; }
.map-picker {
  display: grid;
  gap: 12px;
  padding: 14px;
  border: 1px solid var(--c-border);
  border-radius: 10px;
  background: var(--c-panel-2);
}
.map-picker-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
.map-picker-head strong { display: block; font-size: 12.5px; color: var(--c-text); }
.map-picker-head span { color: var(--c-text-3); font-size: 12px; }
.map-picker-head .coords { font-family: var(--font-mono); color: var(--c-primary); font-size: 12px; }
.map-picker svg { width: 100%; max-height: 260px; display: block; border-radius: 8px; border: 1px solid var(--c-border); cursor: crosshair; }
</style>
