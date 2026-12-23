<script setup lang="ts">
import { computed, inject, onMounted, ref } from 'vue'
import { api } from '../api/client'
import { useAdminNav } from '../composables/useAdminNav'
import { confirmDialog } from '../composables/useConfirm'
import { toast } from '../composables/useToast'
import {
  formatDateTime,
  formatJson,
  userStatusLabel,
  userStatusTone,
  userTypeLabel,
  userTypeTone,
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
type Sub = 'users' | 'roles' | 'menus' | 'configs' | 'dicts' | 'share' | 'logs'

const VALID_SUBS: Sub[] = ['users', 'roles', 'menus', 'configs', 'dicts', 'share', 'logs']

const PERMISSION_OPTIONS = [
  { code: 'cms:content:read', name: '查看科普内容' },
  { code: 'cms:content:write', name: '编辑科普内容' },
  { code: 'cms:content:review', name: '审核科普内容' },
  { code: 'cms:taxonomy:manage', name: '管理灾种与分类' },
  { code: 'cms:promotion:manage', name: '管理轮播与活动' },
  { code: 'place:place:manage', name: '管理避难场所' },
  { code: 'quiz:manage', name: '管理题库与答题活动' },
  { code: 'feedback:manage', name: '处理用户反馈' },
  { code: 'statistics:read', name: '查看统计数据' },
  { code: 'file:manage', name: '管理文件' },
  { code: 'system:user:manage', name: '管理用户' },
  { code: 'system:role:manage', name: '管理角色权限' },
  { code: 'system:config:manage', name: '管理系统配置' },
  { code: 'system:log:read', name: '查看系统日志' },
  { code: 'profile:read', name: '查看个人资料' },
]

const loading = ref(false)
const can = inject<(code: string) => boolean>('adminCan', () => true)
const error = ref('')
const nav = useAdminNav()
const sub = computed<Sub>({
  get: () => {
    const value = nav.activeSub.value as Sub
    return VALID_SUBS.includes(value) ? value : 'users'
  },
  set: (value) => { nav.activeSub.value = value },
})

const users = ref<Row[]>([])
const userTotal = ref(0)
const userPage = ref(1)
const userFilters = ref({ keyword: '', status: '' })
const showUserForm = ref(false)
const userForm = ref({
  id: 0,
  username: '',
  password: '',
  nickname: '',
  phone: '',
  user_type: 'admin',
  status: 'active',
  role_ids: [] as number[],
})
const userDetail = ref<Row | null>(null)
const showUserDetail = ref(false)

const roles = ref<Row[]>([])
const showRoleForm = ref(false)
const roleForm = ref({ id: 0, code: '', name: '', description: '', permission_codes: [] as string[] })

const menusText = ref('[]')

const configs = ref<Row[]>([])
const configValues = ref<Record<string, string>>({})
const configMeta = ref<Record<string, { description?: string; sensitive?: boolean }>>({})

const dicts = ref<Row[]>([])
const dictForm = ref({ code: '', name: '', description: '' })
const showDictForm = ref(false)
const activeDict = ref(0)
const activeDictName = ref('')
const dictItemsText = ref('[]')
const showDictItems = ref(false)

const share = ref<Row>({
  title: '',
  description: '',
  keywords: '',
  share_image: '',
  base_url: '',
})

const opLogs = ref<Row[]>([])
const opTotal = ref(0)
const opPage = ref(1)
const opFilters = ref({ operator: '', action: '', resource: '' })
const loginLogs = ref<Row[]>([])
const loginTotal = ref(0)
const loginPage = ref(1)
const loginFilters = ref({ account: '', ip: '' })
const logMode = ref<'operation' | 'login'>('operation')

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

async function loadUsers() {
  const params: Record<string, unknown> = { page: userPage.value, page_size: 10 }
  Object.entries(userFilters.value).forEach(([k, v]) => { if (v !== '') params[k] = v })
  const res = await api.adminUsers(params)
  users.value = res.items
  userTotal.value = res.total
}

async function loadRoles() {
  const res = await api.adminRoles()
  roles.value = res.items
}

async function loadMenus() {
  const res = await api.adminMenus()
  menusText.value = JSON.stringify(res.tree || res.items, null, 2)
}

async function loadConfigs() {
  const res = await api.adminConfigs()
  configs.value = res.items || []
  const values: Record<string, string> = {}
  const meta: Record<string, { description?: string; sensitive?: boolean }> = {}
  Object.entries(res.values || {}).forEach(([k, v]) => {
    values[k] = typeof v === 'string' ? v : JSON.stringify(v)
  })
  configs.value.forEach((c) => {
    if (values[c.key] === undefined) values[c.key] = typeof c.value === 'string' ? c.value : JSON.stringify(c.value)
    meta[c.key] = { description: c.description, sensitive: c.sensitive || c.value === '******' }
  })
  configValues.value = values
  configMeta.value = meta
}

async function loadDicts() {
  const res = await api.adminDicts({ page: 1, page_size: 100 })
  dicts.value = res.items
  if (activeDict.value && !dicts.value.some((d) => d.id === activeDict.value)) {
    activeDict.value = 0
  }
}

async function loadDictItems() {
  if (!activeDict.value) { dictItemsText.value = '[]'; return }
  const res = await api.adminDictItems(activeDict.value)
  dictItemsText.value = JSON.stringify(res.items || res, null, 2)
}

async function loadShare() {
  share.value = await api.shareConfig()
}

async function loadLogs() {
  if (logMode.value === 'operation') {
    const params: Record<string, unknown> = { page: opPage.value, page_size: 10 }
    Object.entries(opFilters.value).forEach(([k, v]) => { if (v !== '') params[k] = v })
    const res = await api.operationLogs(params)
    opLogs.value = res.items
    opTotal.value = res.total
  } else {
    const params: Record<string, unknown> = { page: loginPage.value, page_size: 10 }
    Object.entries(loginFilters.value).forEach(([k, v]) => { if (v !== '') params[k] = v })
    const res = await api.loginLogs(params)
    loginLogs.value = res.items
    loginTotal.value = res.total
  }
}

async function refresh() {
  await run(async () => {
    const tasks: Promise<unknown>[] = []
    if (can('system:user:manage')) tasks.push(loadUsers())
    if (can('system:role:manage') || can('system:user:manage')) tasks.push(loadRoles())
    if (can('system:config:manage')) tasks.push(loadMenus(), loadConfigs(), loadDicts(), loadShare())
    if (can('system:log:read')) tasks.push(loadLogs())
    await Promise.all(tasks)
  })
}

function roleNameList(row: Row): string[] {
  const raw = row.roles
  if (!Array.isArray(raw)) return []
  return raw
    .map((item: any) => (typeof item === 'string' ? item : item.name || item.code || ''))
    .filter(Boolean)
}

function editUser(row?: Row) {
  error.value = ''
  userForm.value = row
    ? {
        id: row.id,
        username: row.username,
        password: '',
        nickname: row.nickname || '',
        phone: row.phone || '',
        user_type: row.user_type || 'admin',
        status: row.status || 'active',
        role_ids: Array.isArray(row.role_ids)
          ? [...row.role_ids]
          : Array.isArray(row.roles)
            ? row.roles.map((r: Row) => r.id).filter(Boolean)
            : [],
      }
    : { id: 0, username: '', password: '', nickname: '', phone: '', user_type: 'admin', status: 'active', role_ids: [] }
  showUserForm.value = true
}

function toggleUserRole(roleId: number) {
  const ids = userForm.value.role_ids
  userForm.value.role_ids = ids.includes(roleId) ? ids.filter((id) => id !== roleId) : [...ids, roleId]
}

async function saveUser() {
  const f = userForm.value
  if (!f.id && f.username.trim().length < 3) { error.value = '用户名至少 3 个字符'; return }
  if (!f.id && f.password.length < 6) { error.value = '密码至少 6 位'; return }
  if (f.id && f.password && f.password.length < 6) { error.value = '新密码至少 6 位'; return }
  await run(async () => {
    if (f.id) {
      const body: Record<string, unknown> = {
        nickname: f.nickname,
        phone: f.phone || null,
        user_type: f.user_type,
        status: f.status,
        role_ids: f.role_ids,
      }
      if (f.password) body.password = f.password
      await api.updateUser(f.id, body)
    } else {
      await api.createUser({
        username: f.username,
        password: f.password,
        nickname: f.nickname,
        phone: f.phone || null,
        user_type: f.user_type,
        status: f.status,
        role_ids: f.role_ids,
      })
    }
    toast.success(f.id ? '用户已更新' : '用户已创建')
    showUserForm.value = false
    await loadUsers()
  })
}

async function toggleUserStatus(row: Row) {
  const next = row.status === 'active' ? 'disabled' : 'active'
  if (next === 'disabled') {
    const confirmed = await confirmDialog({ title: '停用账号', message: `确认停用账号「${row.username}」？停用后该账号将无法登录。`, confirmText: '停用' })
    if (!confirmed) return
  }
  await run(async () => {
    await api.setUserStatus(row.id, next)
    toast.success(next === 'active' ? '账号已启用' : '账号已停用')
    await loadUsers()
  })
}

async function removeUser(row: Row) {
  const confirmed = await confirmDialog({ title: '删除用户', message: `确认删除用户「${row.username}」？此操作不可恢复。`, confirmText: '删除' })
  if (!confirmed) return
  await run(async () => {
    await api.deleteUser(row.id)
    toast.success('用户已删除')
    await loadUsers()
  })
}

async function showDetail(id: number) {
  error.value = ''
  userDetail.value = null
  showUserDetail.value = true
  await run(async () => { userDetail.value = await api.adminUserDetail(id) })
}

function editRole(row?: Row) {
  error.value = ''
  roleForm.value = row
    ? {
        id: row.id,
        code: row.code,
        name: row.name,
        description: row.description || '',
        permission_codes: Array.isArray(row.permission_codes) ? [...row.permission_codes] : [],
      }
    : { id: 0, code: '', name: '', description: '', permission_codes: [] }
  showRoleForm.value = true
}

const permissionOptions = computed(() => {
  const list = [...PERMISSION_OPTIONS]
  for (const code of roleForm.value.permission_codes) {
    if (!list.some((item) => item.code === code)) list.push({ code, name: code })
  }
  return list
})

function togglePermission(code: string) {
  const codes = roleForm.value.permission_codes
  roleForm.value.permission_codes = codes.includes(code) ? codes.filter((c) => c !== code) : [...codes, code]
}

async function saveRole() {
  const f = roleForm.value
  if (!f.id && f.code.trim().length < 2) { error.value = '请填写至少 2 位角色编码'; return }
  if (!f.name.trim()) { error.value = '请填写角色名称'; return }
  await run(async () => {
    if (f.id) {
      await api.updateRole(f.id, { name: f.name, description: f.description, permission_codes: f.permission_codes })
    } else {
      await api.createRole({ code: f.code, name: f.name, description: f.description, permission_codes: f.permission_codes })
    }
    toast.success(f.id ? '角色已更新' : '角色已创建')
    showRoleForm.value = false
    await Promise.all([loadRoles(), loadUsers()])
  })
}

async function removeRole(row: Row) {
  const confirmed = await confirmDialog({ title: '删除角色', message: `确认删除角色「${row.name}」？`, confirmText: '删除' })
  if (!confirmed) return
  await run(async () => {
    await api.deleteRole(row.id)
    toast.success('角色已删除')
    await loadRoles()
  })
}

async function saveMenus() {
  await run(async () => {
    await api.updateMenus(JSON.parse(menusText.value))
    toast.success('菜单已保存')
    await loadMenus()
  })
}

async function saveConfigs() {
  await run(async () => {
    const items = configs.value.map((c) => {
      const raw = configValues.value[c.key] ?? ''
      let value: unknown = raw
      try { value = JSON.parse(raw) } catch { value = raw }
      return { key: c.key, value, description: configMeta.value[c.key]?.description ?? c.description ?? '' }
    })
    await api.updateConfigs(items)
    toast.success('系统配置已保存')
    await loadConfigs()
  })
}

async function saveDictItems() {
  await run(async () => {
    const parsed = JSON.parse(dictItemsText.value)
    if (!Array.isArray(parsed)) { throw new Error('字典项必须为 JSON 数组') }
    await api.updateDictItems(activeDict.value, parsed)
    toast.success('字典项已保存')
    await loadDictItems()
  })
}

function openCreateDict() {
  error.value = ''
  dictForm.value = { code: '', name: '', description: '' }
  showDictForm.value = true
}

async function createDict() {
  if (!dictForm.value.code.trim() || !dictForm.value.name.trim()) { error.value = '请填写字典编码与名称'; return }
  await run(async () => {
    await api.createDict(dictForm.value)
    toast.success('字典类型已创建')
    showDictForm.value = false
    await loadDicts()
  })
}

async function openDictItems(row: Row) {
  error.value = ''
  activeDict.value = row.id
  activeDictName.value = row.name || row.code || `#${row.id}`
  showDictItems.value = true
  await run(async () => { await loadDictItems() })
}

const parsedDictItems = computed<Row[]>(() => {
  try {
    const parsed = JSON.parse(dictItemsText.value)
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
})

async function deleteDictItem(itemId: number) {
  const confirmed = await confirmDialog({ title: '删除字典项', message: '确认删除该字典项？', confirmText: '删除' })
  if (!confirmed) return
  await run(async () => {
    await api.deleteDictItem(activeDict.value, itemId)
    toast.success('字典项已删除')
    await loadDictItems()
  })
}

async function saveShare() {
  await run(async () => {
    await api.updateShareConfig(share.value)
    toast.success('分享配置已保存')
    await loadShare()
  })
}

function switchLogMode(mode: 'operation' | 'login') {
  logMode.value = mode
  loadLogs()
}

function changeUserPage(next: number) { userPage.value = next; run(loadUsers) }
function changeOpPage(next: number) { opPage.value = next; run(loadLogs) }
function changeLoginPage(next: number) { loginPage.value = next; run(loadLogs) }

onMounted(refresh)
</script>

<template>
  <section class="panel">
    <!-- 用户管理 -->
    <template v-if="sub === 'users'">
      <UiPageHeader title="用户管理" description="维护后台账号与公众用户，配置角色、启停状态与账号信息。">
        <template #actions>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
          <UiButton v-if="can('system:user:manage')" variant="primary" icon="plus" @click="editUser()">新增用户</UiButton>
        </template>
      </UiPageHeader>
      <div class="ui-filter-bar">
        <div class="ui-filter-search">
          <UiIcon name="search" :size="15" />
          <input v-model="userFilters.keyword" class="ui-input" placeholder="用户名 / 昵称 / 手机号" @keyup.enter="userPage = 1; loadUsers()" />
        </div>
        <select v-model="userFilters.status" class="ui-select" aria-label="账号状态">
          <option value="">全部状态</option>
          <option value="active">正常</option>
          <option value="disabled">停用</option>
        </select>
        <UiButton variant="primary" icon="search" @click="userPage = 1; loadUsers()">查询</UiButton>
      </div>
      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <UiSkeleton v-if="loading && !users.length" :rows="5" />
      <template v-else>
        <div v-if="users.length" class="ui-table-wrap">
          <table class="ui-table">
            <thead><tr><th class="num">ID</th><th>账号</th><th>类型</th><th>角色</th><th>状态</th><th>创建时间</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="u in users" :key="u.id">
                <td class="num">{{ u.id }}</td>
                <td>
                  <span class="ui-cell-main">{{ u.username }}</span>
                  <span class="ui-cell-sub">{{ u.nickname || '未设置昵称' }}<template v-if="u.phone"> · {{ u.phone }}</template></span>
                </td>
                <td><UiBadge :tone="userTypeTone(u.user_type)">{{ userTypeLabel(u.user_type) }}</UiBadge></td>
                <td>
                  <div class="role-badges">
                    <UiBadge v-for="name in roleNameList(u)" :key="name" tone="violet">{{ name }}</UiBadge>
                    <span v-if="!roleNameList(u).length" class="muted">未分配</span>
                  </div>
                </td>
                <td><UiBadge :tone="userStatusTone(u.status)">{{ userStatusLabel(u.status) }}</UiBadge></td>
                <td class="num">{{ formatDateTime(u.created_at) }}</td>
                <td>
                  <div class="ui-actions">
                    <button type="button" class="ui-link-btn" @click="showDetail(u.id)">详情</button>
                    <button type="button" class="ui-link-btn" @click="editUser(u)">编辑</button>
                    <button
                      type="button"
                      class="ui-link-btn"
                      :class="u.status === 'active' ? 'ui-link-btn--muted' : ''"
                      @click="toggleUserStatus(u)"
                    >{{ u.status === 'active' ? '停用' : '启用' }}</button>
                    <button type="button" class="ui-link-btn ui-link-btn--danger" @click="removeUser(u)">删除</button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="ui-card"><UiEmpty title="暂无用户" description="调整筛选条件，或新增一个后台账号。" icon="users" /></div>
        <UiPagination :page="userPage" :page-size="10" :total="userTotal" @update:page="changeUserPage" />
      </template>
    </template>

    <!-- 角色权限 -->
    <template v-if="sub === 'roles'">
      <UiPageHeader title="角色权限" description="配置后台角色及其功能权限，权限变更将在用户下次登录后生效。">
        <template #actions>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
          <UiButton v-if="can('system:role:manage')" variant="primary" icon="plus" @click="editRole()">新增角色</UiButton>
        </template>
      </UiPageHeader>
      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <UiSkeleton v-if="loading && !roles.length" :rows="4" />
      <template v-else>
        <div v-if="roles.length" class="ui-table-wrap">
          <table class="ui-table">
            <thead><tr><th class="num">ID</th><th>角色编码</th><th>角色名称</th><th>权限</th><th class="num">用户数</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="r in roles" :key="r.id">
                <td class="num">{{ r.id }}</td>
                <td class="mono">{{ r.code }}</td>
                <td>
                  <span class="ui-cell-main">{{ r.name }}</span>
                  <span v-if="r.description" class="ui-cell-sub">{{ r.description }}</span>
                </td>
                <td>
                  <div class="role-badges">
                    <UiBadge v-for="code in (r.permission_codes || []).slice(0, 3)" :key="code" tone="gray">{{ code }}</UiBadge>
                    <span v-if="(r.permission_codes || []).length > 3" class="more">+{{ (r.permission_codes || []).length - 3 }}</span>
                  </div>
                </td>
                <td class="num">{{ r.user_count ?? '-' }}</td>
                <td>
                  <div class="ui-actions">
                    <button type="button" class="ui-link-btn" @click="editRole(r)">编辑</button>
                    <button
                      type="button"
                      class="ui-link-btn ui-link-btn--danger"
                      :disabled="r.is_system"
                      @click="removeRole(r)"
                    >删除</button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="ui-card"><UiEmpty title="暂无角色" description="点击「新增角色」创建角色并分配权限。" icon="shield" /></div>
      </template>
    </template>

    <!-- 菜单管理 -->
    <template v-if="sub === 'menus'">
      <UiPageHeader title="菜单管理" description="维护后台菜单树配置（JSON），保存后用于后台菜单与权限映射。">
        <template #actions>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
          <UiButton v-if="can('system:config:manage')" variant="primary" icon="save" :loading="loading" @click="saveMenus">保存菜单</UiButton>
        </template>
      </UiPageHeader>
      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <section class="ui-card">
        <header class="ui-card__head">
          <div>
            <h2 class="ui-card__title">后台菜单树</h2>
            <p class="ui-card__desc">JSON 数组结构，包含 key、name、path 与 permission 字段。</p>
          </div>
        </header>
        <div class="ui-card__body">
          <textarea v-model="menusText" class="ui-textarea ui-textarea--mono" rows="20" aria-label="后台菜单树 JSON" />
        </div>
      </section>
    </template>

    <!-- 系统配置 -->
    <template v-if="sub === 'configs'">
      <UiPageHeader title="系统配置" description="维护系统运行参数；敏感配置以密文显示，保留 ****** 表示不修改。">
        <template #actions>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
          <UiButton v-if="can('system:config:manage')" variant="primary" icon="save" :loading="loading" @click="saveConfigs">保存配置</UiButton>
        </template>
      </UiPageHeader>
      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <UiSkeleton v-if="loading && !configs.length" :rows="5" />
      <div v-else-if="configs.length" class="ui-card ui-card--pad config-list">
        <div v-for="c in configs" :key="c.key" class="config-item">
          <div class="config-head">
            <div>
              <strong>{{ c.key }}</strong>
              <span v-if="c.description">{{ c.description }}</span>
            </div>
            <UiBadge v-if="configMeta[c.key]?.sensitive" tone="amber">敏感</UiBadge>
          </div>
          <input
            v-model="configValues[c.key]"
            class="ui-input"
            :type="configMeta[c.key]?.sensitive ? 'password' : 'text'"
            :aria-label="c.key"
          />
        </div>
      </div>
      <div v-else class="ui-card"><UiEmpty title="暂无系统配置" description="系统中尚未生成配置项。" icon="sliders" /></div>
    </template>

    <!-- 数据字典 -->
    <template v-if="sub === 'dicts'">
      <UiPageHeader title="数据字典" description="维护公共枚举与字典项，统一管理下拉选项与状态枚举。">
        <template #actions>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
          <UiButton v-if="can('system:config:manage')" variant="primary" icon="plus" @click="openCreateDict">新增字典类型</UiButton>
        </template>
      </UiPageHeader>
      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <UiSkeleton v-if="loading && !dicts.length" :rows="4" />
      <template v-else>
        <div v-if="dicts.length" class="ui-table-wrap">
          <table class="ui-table">
            <thead><tr><th class="num">ID</th><th>字典编码</th><th>字典名称</th><th>描述</th><th class="num">字典项</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="d in dicts" :key="d.id">
                <td class="num">{{ d.id }}</td>
                <td class="mono">{{ d.code }}</td>
                <td class="ui-cell-main">{{ d.name }}</td>
                <td class="wrap">{{ d.description || '-' }}</td>
                <td class="num">{{ (d.items || []).length }}</td>
                <td>
                  <div class="ui-actions">
                    <button type="button" class="ui-link-btn" @click="openDictItems(d)">维护字典项</button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="ui-card"><UiEmpty title="暂无字典类型" description="点击「新增字典类型」创建字典。" icon="database" /></div>
      </template>
    </template>

    <!-- 分享配置 -->
    <template v-if="sub === 'share'">
      <UiPageHeader title="分享配置" description="配置公众端页面分享时的标题、描述、关键词与封面。">
        <template #actions>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
          <UiButton v-if="can('system:config:manage')" variant="primary" icon="save" :loading="loading" @click="saveShare">保存分享配置</UiButton>
        </template>
      </UiPageHeader>
      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <section class="ui-card">
        <header class="ui-card__head">
          <div>
            <h2 class="ui-card__title">分享信息</h2>
            <p class="ui-card__desc">用于公众端页面转发与社交平台展示。</p>
          </div>
        </header>
        <div class="ui-card__body">
          <div class="ui-form-grid">
            <UiField label="分享标题" span>
              <input v-model="share.title" class="ui-input" placeholder="自然灾害公众科普" />
            </UiField>
            <UiField label="分享描述" span>
              <textarea v-model="share.description" class="ui-textarea" rows="2" placeholder="学习防灾减灾知识，查询避难场所" />
            </UiField>
            <UiField label="分享关键词" hint="多个关键词用逗号分隔" span>
              <input v-model="share.keywords" class="ui-input" placeholder="防灾减灾,应急避险,避难场所" />
            </UiField>
            <UiField label="分享封面图" span as="div">
              <UiImageUpload v-model="share.share_image" scene="cover" />
            </UiField>
            <UiField label="站点访问地址" span>
              <input v-model="share.base_url" class="ui-input" placeholder="https://..." />
            </UiField>
          </div>
        </div>
      </section>
    </template>

    <!-- 系统日志 -->
    <template v-if="sub === 'logs'">
      <UiPageHeader title="系统日志" description="查询后台操作日志与登录日志，追溯关键操作与登录记录。">
        <template #actions>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
        </template>
      </UiPageHeader>
      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <div class="ui-segmented log-switch">
        <button type="button" :class="{ active: logMode === 'operation' }" @click="switchLogMode('operation')">操作日志</button>
        <button type="button" :class="{ active: logMode === 'login' }" @click="switchLogMode('login')">登录日志</button>
      </div>

      <template v-if="logMode === 'operation'">
        <div class="ui-filter-bar">
          <input v-model="opFilters.operator" class="ui-input" placeholder="操作人" />
          <input v-model="opFilters.action" class="ui-input" placeholder="动作，如 auth.login" />
          <input v-model="opFilters.resource" class="ui-input" placeholder="资源类型" />
          <UiButton variant="primary" icon="search" @click="opPage = 1; loadLogs()">查询</UiButton>
        </div>
        <UiSkeleton v-if="loading && !opLogs.length" :rows="5" />
        <template v-else>
          <div v-if="opLogs.length" class="ui-table-wrap">
            <table class="ui-table">
              <thead><tr><th>时间</th><th>操作人</th><th>动作</th><th>资源</th><th>详情</th></tr></thead>
              <tbody>
                <tr v-for="l in opLogs" :key="l.id">
                  <td class="num">{{ formatDateTime(l.created_at || l.operated_at) }}</td>
                  <td>{{ l.operator_name || '-' }}</td>
                  <td class="mono">{{ l.action }}</td>
                  <td>{{ l.resource || '-' }}<span v-if="l.resource_id" class="ui-cell-sub">#{{ l.resource_id }}</span></td>
                  <td class="wrap">{{ typeof l.detail === 'string' ? l.detail : formatJson(l.detail) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-else class="ui-card"><UiEmpty title="暂无操作日志" description="暂无符合筛选条件的操作日志。" icon="clock" /></div>
          <UiPagination :page="opPage" :page-size="10" :total="opTotal" @update:page="changeOpPage" />
        </template>
      </template>

      <template v-else>
        <div class="ui-filter-bar">
          <div class="ui-filter-search">
            <UiIcon name="search" :size="15" />
            <input v-model="loginFilters.account" class="ui-input" placeholder="账号" @keyup.enter="loginPage = 1; loadLogs()" />
          </div>
          <input v-model="loginFilters.ip" class="ui-input" placeholder="IP 地址" />
          <UiButton variant="primary" icon="search" @click="loginPage = 1; loadLogs()">查询</UiButton>
        </div>
        <UiSkeleton v-if="loading && !loginLogs.length" :rows="5" />
        <template v-else>
          <div v-if="loginLogs.length" class="ui-table-wrap">
            <table class="ui-table">
              <thead><tr><th>时间</th><th>账号</th><th>IP</th><th>结果</th><th>User Agent</th></tr></thead>
              <tbody>
                <tr v-for="l in loginLogs" :key="l.id">
                  <td class="num">{{ formatDateTime(l.created_at || l.login_at) }}</td>
                  <td>{{ l.account }}</td>
                  <td class="num">{{ l.ip || '-' }}</td>
                  <td><UiBadge :tone="l.success ? 'green' : 'red'">{{ l.success ? '成功' : '失败' }}</UiBadge></td>
                  <td class="wrap ua-cell">{{ l.user_agent || '-' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-else class="ui-card"><UiEmpty title="暂无登录日志" description="暂无符合筛选条件的登录日志。" icon="clock" /></div>
          <UiPagination :page="loginPage" :page-size="10" :total="loginTotal" @update:page="changeLoginPage" />
        </template>
      </template>
    </template>

    <!-- 用户抽屉 -->
    <UiDrawer v-model="showUserForm" :title="userForm.id ? '编辑用户' : '新增用户'" description="配置账号基本信息、类型与角色权限。">
      <form class="ui-stack" @submit.prevent="saveUser">
        <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
        <div class="ui-form-grid">
          <UiField label="用户名" :required="!userForm.id" hint="创建后不可修改">
            <input v-model.trim="userForm.username" class="ui-input" :disabled="!!userForm.id" placeholder="用户名" />
          </UiField>
          <UiField :label="userForm.id ? '新密码' : '密码'" :required="!userForm.id" :hint="userForm.id ? '留空则不修改密码' : '至少 6 位'">
            <input v-model="userForm.password" class="ui-input" type="password" :placeholder="userForm.id ? '留空不修改' : '至少 6 位'" />
          </UiField>
          <UiField label="昵称">
            <input v-model="userForm.nickname" class="ui-input" placeholder="昵称" />
          </UiField>
          <UiField label="手机号">
            <input v-model="userForm.phone" class="ui-input" placeholder="手机号" />
          </UiField>
          <UiField label="账号类型">
            <select v-model="userForm.user_type" class="ui-select">
              <option value="admin">后台账号</option>
              <option value="public">公众用户</option>
            </select>
          </UiField>
          <UiField label="状态">
            <select v-model="userForm.status" class="ui-select">
              <option value="active">正常</option>
              <option value="disabled">停用</option>
            </select>
          </UiField>
          <UiField label="角色" span as="div">
            <div v-if="roles.length" class="role-picker">
              <label v-for="r in roles" :key="r.id" class="ui-check role-option">
                <input type="checkbox" :checked="userForm.role_ids.includes(Number(r.id))" @change="toggleUserRole(Number(r.id))" />
                <span>{{ r.name }}<em v-if="r.is_system">（系统）</em></span>
              </label>
            </div>
            <span v-else class="muted">暂无可用角色</span>
          </UiField>
        </div>
      </form>
      <template #footer>
        <UiButton @click="showUserForm = false">取消</UiButton>
        <UiButton variant="primary" :loading="loading" @click="saveUser">{{ userForm.id ? '保存用户' : '创建用户' }}</UiButton>
      </template>
    </UiDrawer>

    <!-- 用户详情抽屉 -->
    <UiDrawer v-model="showUserDetail" title="用户详情" description="查看账号资料与学习、答题、反馈概况。">
      <UiSkeleton v-if="loading && !userDetail" :rows="5" />
      <div v-else-if="userDetail" class="ui-stack">
        <div class="ui-detail-grid">
          <div class="ui-detail-item">
            <span class="ui-detail-label">用户 ID</span>
            <span class="ui-detail-value">{{ userDetail.id }}</span>
          </div>
          <div class="ui-detail-item">
            <span class="ui-detail-label">用户名</span>
            <span class="ui-detail-value">{{ userDetail.username }}</span>
          </div>
          <div class="ui-detail-item">
            <span class="ui-detail-label">昵称</span>
            <span class="ui-detail-value">{{ userDetail.nickname || '-' }}</span>
          </div>
          <div class="ui-detail-item">
            <span class="ui-detail-label">手机号</span>
            <span class="ui-detail-value">{{ userDetail.phone || '-' }}</span>
          </div>
          <div class="ui-detail-item">
            <span class="ui-detail-label">账号类型</span>
            <UiBadge :tone="userTypeTone(userDetail.user_type)">{{ userTypeLabel(userDetail.user_type) }}</UiBadge>
          </div>
          <div class="ui-detail-item">
            <span class="ui-detail-label">状态</span>
            <UiBadge :tone="userStatusTone(userDetail.status)">{{ userStatusLabel(userDetail.status) }}</UiBadge>
          </div>
          <div class="ui-detail-item">
            <span class="ui-detail-label">创建时间</span>
            <span class="ui-detail-value">{{ formatDateTime(userDetail.created_at) }}</span>
          </div>
          <div class="ui-detail-item">
            <span class="ui-detail-label">最近登录</span>
            <span class="ui-detail-value">{{ formatDateTime(userDetail.last_login_at) }}</span>
          </div>
          <div class="ui-detail-item">
            <span class="ui-detail-label">学习记录</span>
            <span class="ui-detail-value">{{ (userDetail.learning_records || userDetail.learning || []).length }} 条</span>
          </div>
          <div class="ui-detail-item">
            <span class="ui-detail-label">答题记录</span>
            <span class="ui-detail-value">{{ (userDetail.quiz_attempts || userDetail.attempts || []).length }} 条</span>
          </div>
          <div class="ui-detail-item ui-detail-item--span">
            <span class="ui-detail-label">角色</span>
            <div class="role-badges">
              <UiBadge v-for="name in roleNameList(userDetail)" :key="name" tone="violet">{{ name }}</UiBadge>
              <span v-if="!roleNameList(userDetail).length" class="muted">未分配角色</span>
            </div>
          </div>
        </div>
        <UiField label="原始数据" as="div">
          <pre class="ui-pre">{{ JSON.stringify(userDetail, null, 2) }}</pre>
        </UiField>
      </div>
      <template #footer>
        <UiButton @click="showUserDetail = false">关闭</UiButton>
      </template>
    </UiDrawer>

    <!-- 角色抽屉 -->
    <UiDrawer v-model="showRoleForm" :title="roleForm.id ? '编辑角色' : '新增角色'" description="配置角色名称、说明与功能权限。" size="lg">
      <form class="ui-stack" @submit.prevent="saveRole">
        <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
        <div class="ui-form-grid">
          <UiField label="角色编码" :required="!roleForm.id" hint="小写英文编码，创建后不可修改">
            <input v-model.trim="roleForm.code" class="ui-input" :disabled="!!roleForm.id" placeholder="如 content_editor" />
          </UiField>
          <UiField label="角色名称" required>
            <input v-model="roleForm.name" class="ui-input" placeholder="如 内容编辑" />
          </UiField>
          <UiField label="描述" span>
            <input v-model="roleForm.description" class="ui-input" placeholder="角色职责说明" />
          </UiField>
        </div>
        <UiField label="功能权限" as="div">
          <div class="perm-grid">
            <label v-for="item in permissionOptions" :key="item.code" class="ui-check perm-item">
              <input type="checkbox" :checked="roleForm.permission_codes.includes(item.code)" @change="togglePermission(item.code)" />
              <span class="perm-text">
                <strong>{{ item.name }}</strong>
                <small>{{ item.code }}</small>
              </span>
            </label>
          </div>
        </UiField>
      </form>
      <template #footer>
        <UiButton @click="showRoleForm = false">取消</UiButton>
        <UiButton variant="primary" :loading="loading" @click="saveRole">{{ roleForm.id ? '保存角色' : '创建角色' }}</UiButton>
      </template>
    </UiDrawer>

    <!-- 字典类型抽屉 -->
    <UiDrawer v-model="showDictForm" title="新增字典类型" description="创建后可在字典项中维护枚举选项。">
      <form class="ui-stack" @submit.prevent="createDict">
        <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
        <div class="ui-form-grid">
          <UiField label="字典编码" required>
            <input v-model.trim="dictForm.code" class="ui-input" placeholder="如 feedback_type" />
          </UiField>
          <UiField label="字典名称" required>
            <input v-model="dictForm.name" class="ui-input" placeholder="如 反馈类型" />
          </UiField>
          <UiField label="描述" span>
            <input v-model="dictForm.description" class="ui-input" placeholder="字典说明" />
          </UiField>
        </div>
      </form>
      <template #footer>
        <UiButton @click="showDictForm = false">取消</UiButton>
        <UiButton variant="primary" :loading="loading" @click="createDict">创建字典</UiButton>
      </template>
    </UiDrawer>

    <!-- 字典项抽屉 -->
    <UiDrawer v-model="showDictItems" :title="`「${activeDictName}」字典项`" description="编辑 JSON 数组，每项包含 label、value、sort_order、enabled。" size="lg">
      <div class="ui-stack">
        <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
        <textarea v-model="dictItemsText" class="ui-textarea ui-textarea--mono" rows="14" aria-label="字典项 JSON" />
        <template v-if="parsedDictItems.some((it) => it.id)">
          <div class="dict-item-list">
            <div v-for="it in parsedDictItems.filter((item) => item.id)" :key="it.id" class="dict-item-row">
              <span class="ui-cell-main">{{ it.label }}</span>
              <span class="muted">{{ it.value }}</span>
              <button type="button" class="ui-link-btn ui-link-btn--danger" @click="deleteDictItem(Number(it.id))">删除</button>
            </div>
          </div>
        </template>
      </div>
      <template #footer>
        <UiButton @click="showDictItems = false">取消</UiButton>
        <UiButton variant="primary" icon="save" :loading="loading" @click="saveDictItems">保存字典项</UiButton>
      </template>
    </UiDrawer>
  </section>
</template>

<style scoped>
.mono { font-family: var(--font-mono); font-size: 12px; color: var(--c-text-2); }
.muted { color: var(--c-text-3); font-size: 12px; }
.more { color: var(--c-text-3); font-size: 11.5px; }
.role-badges { display: flex; align-items: center; gap: 4px; flex-wrap: wrap; }
.config-list { display: grid; gap: 16px; }
.config-item { display: grid; gap: 7px; }
.config-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.config-head strong { display: block; font-size: 12.5px; color: var(--c-text); font-family: var(--font-mono); }
.config-head span { display: block; margin-top: 2px; color: var(--c-text-3); font-size: 12px; }
.log-switch { align-self: flex-start; }
.ua-cell { max-width: 320px; font-size: 12px; color: var(--c-text-2); }
.role-picker { display: flex; flex-wrap: wrap; gap: 8px 16px; padding: 10px 12px; border: 1px solid var(--c-border); border-radius: 8px; background: var(--c-panel-2); }
.role-option { font-size: 12.5px; }
.role-option em { color: var(--c-text-3); font-style: normal; font-size: 11.5px; }
.perm-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; padding: 10px; border: 1px solid var(--c-border); border-radius: 8px; background: var(--c-panel-2); }
.perm-item { align-items: flex-start; padding: 6px; border-radius: 7px; }
.perm-item:hover { background: var(--c-panel); }
.perm-item input { margin-top: 2px; }
.perm-text { display: grid; gap: 2px; min-width: 0; }
.perm-text strong { font-size: 12.5px; font-weight: 550; color: var(--c-text); }
.perm-text small { font-size: 11px; color: var(--c-text-3); font-family: var(--font-mono); }
.dict-item-list { display: grid; gap: 6px; }
.dict-item-row { display: flex; align-items: center; gap: 10px; padding: 8px 10px; border: 1px solid var(--c-border); border-radius: 8px; background: var(--c-panel-2); }
.dict-item-row .ui-cell-main { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
@media (max-width: 720px) {
  .perm-grid { grid-template-columns: 1fr; }
  .ua-cell { max-width: 220px; }
}
</style>
