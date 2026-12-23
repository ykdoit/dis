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

interface MenuNode {
  key: string
  name: string
  path: string
  permission: string
  children: MenuNode[]
  [key: string]: unknown
}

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
const menuTree = ref<MenuNode[]>([])
const menuMode = ref<'visual' | 'json'>('visual')
const menuJsonError = ref('')
const menuCollapsed = ref<Record<string, boolean>>({})
const menuSavedSnapshot = ref('[]')
const showMenuForm = ref(false)
const menuForm = ref({
  mode: 'create' as 'create' | 'edit',
  parentKey: '',
  originalKey: '',
  key: '',
  name: '',
  path: '',
  permission: '',
})
const menuFormExtra = ref<Record<string, unknown>>({})

const configs = ref<Row[]>([])
const configValues = ref<Record<string, string>>({})
const configOriginal = ref<Record<string, string>>({})
const configMeta = ref<Record<string, { description?: string; sensitive?: boolean }>>({})
const configSearch = ref('')
const revealedSecrets = ref<Record<string, boolean>>({})
const configImageFailed = ref<Record<string, boolean>>({})

type ConfigKind = 'string' | 'secret' | 'json' | 'boolean' | 'number'

interface ConfigGroupDef {
  id: string
  title: string
  description: string
  icon: string
  match: (key: string) => boolean
}

const CONFIG_LABELS: Record<string, string> = {
  site_title: '站点标题',
  site_logo: '站点 Logo',
  site_contact_phone: '联系电话',
  site_contact_email: '联系邮箱',
  site_footer_text: '页脚文案',
  'share.config': '分享信息',
  'quiz.scoring': '评分规则',
  'quiz.competition': '知识竞赛',
  'leaderboard.config': '排行榜规则',
  admin_menu_tree: '后台菜单树',
}

const CONFIG_GROUPS: ConfigGroupDef[] = [
  {
    id: 'site',
    title: '站点信息',
    description: '站点名称、Logo、联系方式与页脚文案，展示在公众端页面。',
    icon: 'home',
    match: (key) => key.startsWith('site_'),
  },
  {
    id: 'share',
    title: '分享配置',
    description: '页面转发与社交平台分享时的标题、描述、关键词与封面。',
    icon: 'external',
    match: (key) => key.startsWith('share.'),
  },
  {
    id: 'quiz',
    title: '答题规则',
    description: '答题计分方式与知识竞赛相关参数。',
    icon: 'award',
    match: (key) => key.startsWith('quiz.'),
  },
  {
    id: 'leaderboard',
    title: '排行榜',
    description: '排行榜排序维度与展示数量。',
    icon: 'chart',
    match: (key) => key.startsWith('leaderboard.'),
  },
  {
    id: 'system',
    title: '系统菜单',
    description: '后台导航菜单树配置，也可在「菜单管理」中以可视化方式维护。',
    icon: 'list',
    match: (key) => key.startsWith('admin_'),
  },
  {
    id: 'other',
    title: '其他配置',
    description: '未归类的系统运行参数。',
    icon: 'sliders',
    match: () => true,
  },
]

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

function cloneMenuTree(raw: unknown): MenuNode[] {
  if (!Array.isArray(raw)) return []
  return raw.map((entry) => {
    const item = entry && typeof entry === 'object' ? (entry as Record<string, unknown>) : {}
    const children = Array.isArray(item.children) ? cloneMenuTree(item.children) : []
    return {
      ...item,
      key: String(item.key || ''),
      name: String(item.name || ''),
      path: String(item.path || ''),
      permission: String(item.permission || ''),
      children,
    } as MenuNode
  })
}

function findMenuNode(nodes: MenuNode[], key: string): MenuNode | null {
  for (const node of nodes) {
    if (node.key === key) return node
    const found = findMenuNode(node.children || [], key)
    if (found) return found
  }
  return null
}

function collectMenuKeys(nodes: MenuNode[], keys = new Set<string>()): Set<string> {
  for (const node of nodes) {
    keys.add(node.key)
    collectMenuKeys(node.children || [], keys)
  }
  return keys
}

function removeMenuByKey(nodes: MenuNode[], key: string): MenuNode[] {
  return nodes
    .filter((node) => node.key !== key)
    .map((node) => ({ ...node, children: removeMenuByKey(node.children || [], key) }))
}

function moveArrayItem<T>(items: T[], index: number, delta: number): T[] {
  const target = index + delta
  if (index < 0 || target < 0 || target >= items.length) return items
  const next = [...items]
  const [item] = next.splice(index, 1)
  next.splice(target, 0, item)
  return next
}

function normalizeMenuNode(node: MenuNode): Record<string, unknown> {
  const { children, key, name, path, permission, ...rest } = node
  return {
    ...rest,
    key: key.trim(),
    name: name.trim(),
    path: path.trim(),
    permission: (permission || '').trim(),
    children: (children || []).map(normalizeMenuNode),
  }
}

function permissionLabel(code?: string): string {
  if (!code) return '不限制权限'
  return PERMISSION_OPTIONS.find((item) => item.code === code)?.name || code
}

const menuPermissionOptions = computed(() => {
  const seen = new Set(PERMISSION_OPTIONS.map((item) => item.code))
  const extra: { code: string; name: string }[] = []
  const collect = (nodes: MenuNode[]) => {
    for (const node of nodes) {
      if (node.permission && !seen.has(node.permission)) {
        seen.add(node.permission)
        extra.push({ code: node.permission, name: '自定义权限' })
      }
      collect(node.children || [])
    }
  }
  collect(menuTree.value)
  const current = menuForm.value.permission
  if (current && !seen.has(current)) extra.push({ code: current, name: '自定义权限' })
  return [...PERMISSION_OPTIONS, ...extra]
})

const menuStats = computed(() => {
  let total = 0
  let withPermission = 0
  const walk = (nodes: MenuNode[]) => {
    for (const node of nodes) {
      total += 1
      if (node.permission) withPermission += 1
      walk(node.children || [])
    }
  }
  walk(menuTree.value)
  return {
    top: menuTree.value.length,
    children: Math.max(0, total - menuTree.value.length),
    total,
    withPermission,
  }
})

const menuDirty = computed(() => {
  let current = ''
  if (menuMode.value === 'json') {
    try {
      current = JSON.stringify(JSON.parse(menusText.value))
    } catch {
      current = menusText.value
    }
  } else {
    current = JSON.stringify(menuTree.value)
  }
  return current !== menuSavedSnapshot.value
})

async function loadMenus() {
  const res = await api.adminMenus()
  const tree = cloneMenuTree(res.tree || res.items)
  menuTree.value = tree
  menusText.value = JSON.stringify(tree, null, 2)
  menuSavedSnapshot.value = JSON.stringify(tree)
  menuJsonError.value = ''
}

function validateMenuJsonText(): MenuNode[] | null {
  try {
    const parsed = JSON.parse(menusText.value)
    if (!Array.isArray(parsed)) throw new Error('菜单数据必须为 JSON 数组')
    menuJsonError.value = ''
    return cloneMenuTree(parsed)
  } catch (e) {
    menuJsonError.value = e instanceof Error ? e.message : String(e)
    return null
  }
}

function switchMenuMode(mode: 'visual' | 'json') {
  if (menuMode.value === mode) return
  menuJsonError.value = ''
  if (mode === 'json') {
    menusText.value = JSON.stringify(menuTree.value, null, 2)
    menuMode.value = 'json'
    return
  }
  const tree = validateMenuJsonText()
  if (!tree) return
  menuTree.value = tree
  menuMode.value = 'visual'
}

function formatMenuJson() {
  const tree = validateMenuJsonText()
  if (!tree) return
  menusText.value = JSON.stringify(tree, null, 2)
  toast.success('JSON 已格式化')
}

function applyMenuJson() {
  const tree = validateMenuJsonText()
  if (!tree) return
  menuTree.value = tree
  menusText.value = JSON.stringify(tree, null, 2)
  menuMode.value = 'visual'
  toast.success('JSON 已应用到可视化菜单，保存后生效')
}

function toggleMenuCollapsed(key: string) {
  menuCollapsed.value = { ...menuCollapsed.value, [key]: !menuCollapsed.value[key] }
}

function isMenuCollapsed(key: string): boolean {
  return !!menuCollapsed.value[key]
}

function openMenuForm(mode: 'create' | 'edit', parentKey = '', node?: MenuNode) {
  error.value = ''
  const known = new Set(['key', 'name', 'path', 'permission', 'children'])
  const extra: Record<string, unknown> = {}
  if (node) {
    Object.entries(node).forEach(([k, v]) => {
      if (!known.has(k)) extra[k] = v
    })
  }
  menuForm.value = {
    mode,
    parentKey,
    originalKey: node?.key || '',
    key: node?.key || '',
    name: node?.name || '',
    path: node?.path || '',
    permission: node?.permission || '',
  }
  menuFormExtra.value = extra
  showMenuForm.value = true
}

function addTopMenu() {
  openMenuForm('create', '')
}

function addChildMenu(parent: MenuNode) {
  openMenuForm('create', parent.key)
}

function editMenuNode(node: MenuNode, parentKey = '') {
  openMenuForm('edit', parentKey, node)
}

function moveMenu(node: MenuNode, parentKey: string, delta: number) {
  if (parentKey) {
    const parent = findMenuNode(menuTree.value, parentKey)
    if (!parent) return
    const index = (parent.children || []).findIndex((child) => child.key === node.key)
    if (index < 0) return
    parent.children = moveArrayItem(parent.children || [], index, delta)
  } else {
    const index = menuTree.value.findIndex((item) => item.key === node.key)
    if (index < 0) return
    menuTree.value = moveArrayItem(menuTree.value, index, delta)
  }
  menusText.value = JSON.stringify(menuTree.value, null, 2)
}

function saveMenuNode() {
  const form = menuForm.value
  const key = form.key.trim()
  const name = form.name.trim()
  const path = form.path.trim()
  error.value = ''
  if (!/^[A-Za-z0-9_-]{2,64}$/.test(key)) {
    error.value = '菜单标识需为 2–64 位字母、数字、下划线或短横线'
    return
  }
  if (!name) {
    error.value = '请填写菜单名称'
    return
  }
  if (!path) {
    error.value = '请填写路由地址'
    return
  }
  if (/\s/.test(path)) {
    error.value = '路由地址不能包含空格'
    return
  }
  const duplicateKey = collectMenuKeys(menuTree.value).has(key) && !(form.mode === 'edit' && form.originalKey === key)
  if (duplicateKey) {
    error.value = `菜单标识「${key}」已存在，请更换`
    return
  }
  const base = {
    ...menuFormExtra.value,
    key,
    name,
    path,
    permission: form.permission || '',
  }
  if (form.mode === 'edit') {
    const target = findMenuNode(menuTree.value, form.originalKey)
    if (!target) {
      error.value = '未找到要编辑的菜单'
      return
    }
    Object.assign(target, base)
    toast.success(`菜单「${name}」已更新，保存后生效`)
  } else {
    const node: MenuNode = { ...base, children: [] }
    if (form.parentKey) {
      const parent = findMenuNode(menuTree.value, form.parentKey)
      if (!parent) {
        error.value = '父级菜单不存在'
        return
      }
      parent.children = [...(parent.children || []), node]
      menuCollapsed.value = { ...menuCollapsed.value, [parent.key]: false }
    } else {
      menuTree.value = [...menuTree.value, node]
    }
    toast.success(`菜单「${name}」已新增，保存后生效`)
  }
  menusText.value = JSON.stringify(menuTree.value, null, 2)
  showMenuForm.value = false
}

async function removeMenu(node: MenuNode) {
  const childCount = (node.children || []).length
  const confirmed = await confirmDialog({
    title: '删除菜单',
    message: childCount
      ? `确认删除菜单「${node.name}」及其 ${childCount} 个子菜单？保存后生效。`
      : `确认删除菜单「${node.name}」？保存后生效。`,
    confirmText: '删除',
  })
  if (!confirmed) return
  menuTree.value = removeMenuByKey(menuTree.value, node.key)
  menusText.value = JSON.stringify(menuTree.value, null, 2)
  toast.success(`菜单「${node.name}」已删除，保存后生效`)
}

function configStringify(value: unknown): string {
  return typeof value === 'string' ? value : JSON.stringify(value, null, 2)
}

async function loadConfigs() {
  const res = await api.adminConfigs()
  configs.value = res.items || []
  const values: Record<string, string> = {}
  const meta: Record<string, { description?: string; sensitive?: boolean }> = {}
  Object.entries(res.values || {}).forEach(([k, v]) => {
    values[k] = configStringify(v)
  })
  configs.value.forEach((c) => {
    if (values[c.key] === undefined) values[c.key] = configStringify(c.value)
    meta[c.key] = { description: c.description, sensitive: c.sensitive || c.value === '******' }
  })
  configValues.value = values
  configOriginal.value = { ...values }
  configMeta.value = meta
  revealedSecrets.value = {}
  configImageFailed.value = {}
}

const configKinds = computed<Record<string, ConfigKind>>(() => {
  const kinds: Record<string, ConfigKind> = {}
  for (const c of configs.value) {
    if (configMeta.value[c.key]?.sensitive) kinds[c.key] = 'secret'
    else if (c.value !== null && typeof c.value === 'object') kinds[c.key] = 'json'
    else if (typeof c.value === 'boolean') kinds[c.key] = 'boolean'
    else if (typeof c.value === 'number') kinds[c.key] = 'number'
    else kinds[c.key] = 'string'
  }
  return kinds
})

function configKind(c: Row): ConfigKind {
  return configKinds.value[c.key] || 'string'
}

function configLabel(c: Row): string {
  return (c.description || CONFIG_LABELS[c.key] || c.key).trim()
}

function configLabelByKey(key: string): string {
  const row = configs.value.find((c) => c.key === key)
  return row ? configLabel(row) : CONFIG_LABELS[key] || key
}

function isImageConfig(key: string): boolean {
  return /(^|[._-])(logo|image|cover|avatar|icon)([._-]|$)/i.test(key)
}

function isConfigDirty(key: string): boolean {
  return (configValues.value[key] ?? '') !== (configOriginal.value[key] ?? '')
}

const changedConfigKeys = computed(() =>
  configs.value
    .map((c) => c.key)
    .filter((key) => isConfigDirty(key)),
)
const configDirty = computed(() => changedConfigKeys.value.length > 0)

const configJsonErrors = computed<Record<string, string>>(() => {
  const errors: Record<string, string> = {}
  for (const c of configs.value) {
    if (configKinds.value[c.key] !== 'json') continue
    try {
      JSON.parse(configValues.value[c.key] ?? '')
    } catch (e) {
      errors[c.key] = e instanceof Error ? e.message : String(e)
    }
  }
  return errors
})

const configGroups = computed(() => {
  const query = configSearch.value.trim().toLowerCase()
  const groups = CONFIG_GROUPS.map((group) => ({ ...group, items: [] as Row[] }))
  for (const c of configs.value) {
    if (query) {
      const haystack = `${configLabel(c)} ${c.key} ${c.description || ''}`.toLowerCase()
      if (!haystack.includes(query)) continue
    }
    const target = groups.find((group) => group.match(c.key)) || groups[groups.length - 1]
    target.items.push(c)
  }
  return groups.filter((group) => group.items.length > 0)
})

function configJsonRows(key: string): number {
  const lines = (configValues.value[key] || '').split('\n').length
  return Math.min(14, Math.max(4, lines + 1))
}

function toggleConfigBool(key: string) {
  configValues.value[key] = configValues.value[key] === 'true' ? 'false' : 'true'
}

function formatConfigJson(key: string) {
  try {
    configValues.value[key] = JSON.stringify(JSON.parse(configValues.value[key] || ''), null, 2)
  } catch {
    // 格式有误时保留原文，由字段下方提示具体错误
  }
}

function resetConfigs() {
  configValues.value = { ...configOriginal.value }
  error.value = ''
  toast.info('已还原未保存的修改')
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
  error.value = ''
  let tree = menuTree.value
  if (menuMode.value === 'json') {
    const parsed = validateMenuJsonText()
    if (!parsed) {
      error.value = menuJsonError.value || '菜单 JSON 格式不正确'
      return
    }
    tree = parsed
  }
  const payload = tree.map((node) => normalizeMenuNode(node))
  await run(async () => {
    await api.updateMenus(payload)
    menuMode.value = 'visual'
    toast.success('菜单已保存')
    await loadMenus()
  })
}

async function saveConfigs() {
  if (!configDirty.value) return
  error.value = ''
  const invalidKeys = Object.keys(configJsonErrors.value)
  if (invalidKeys.length) {
    error.value = `以下配置项的 JSON 格式有误，请修正后再保存：${invalidKeys.map((key) => `「${configLabelByKey(key)}」`).join('、')}`
    return
  }
  for (const key of changedConfigKeys.value) {
    if (configKinds.value[key] !== 'number') continue
    const raw = (configValues.value[key] ?? '').trim()
    if (!raw || Number.isNaN(Number(raw))) {
      error.value = `配置项「${configLabelByKey(key)}」需要填写有效数字。`
      return
    }
  }
  await run(async () => {
    const items = changedConfigKeys.value.map((key) => {
      const row = configs.value.find((item) => item.key === key)
      const raw = configValues.value[key] ?? ''
      const kind = configKinds.value[key]
      let value: unknown = raw
      if (kind === 'json') value = JSON.parse(raw)
      else if (kind === 'boolean') value = raw === 'true'
      else if (kind === 'number') value = Number(raw)
      return { key, value, description: configMeta.value[key]?.description ?? row?.description ?? '' }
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
      <UiPageHeader title="菜单管理" description="可视化维护后台导航菜单结构、路由地址与访问权限，支持排序与子菜单配置。">
        <template #actions>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
          <UiButton v-if="can('system:config:manage')" variant="primary" icon="save" :loading="loading" @click="saveMenus">保存菜单</UiButton>
        </template>
      </UiPageHeader>
      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>

      <div class="menu-stats">
        <div class="menu-stat"><span>顶级菜单</span><strong>{{ menuStats.top }}</strong></div>
        <div class="menu-stat"><span>子菜单</span><strong>{{ menuStats.children }}</strong></div>
        <div class="menu-stat"><span>菜单总数</span><strong>{{ menuStats.total }}</strong></div>
        <div class="menu-stat"><span>已配置权限</span><strong>{{ menuStats.withPermission }}</strong></div>
      </div>

      <div class="menu-toolbar">
        <div class="menu-mode-switch" role="tablist" aria-label="菜单编辑模式">
          <button type="button" role="tab" :aria-selected="menuMode === 'visual'" :class="{ active: menuMode === 'visual' }" @click="switchMenuMode('visual')">
            <UiIcon name="list" :size="14" />可视化编辑
          </button>
          <button type="button" role="tab" :aria-selected="menuMode === 'json'" :class="{ active: menuMode === 'json' }" @click="switchMenuMode('json')">
            <UiIcon name="file" :size="14" />JSON 高级
          </button>
        </div>
        <div class="menu-toolbar__right">
          <UiBadge v-if="menuDirty" tone="amber">有未保存修改</UiBadge>
          <UiBadge v-else tone="green">已同步</UiBadge>
          <UiButton v-if="can('system:config:manage')" size="sm" icon="plus" @click="addTopMenu">新增顶级菜单</UiButton>
        </div>
      </div>

      <UiSkeleton v-if="loading && !menuTree.length && menuMode === 'visual'" :rows="6" />
      <template v-else>
        <div v-if="menuMode === 'visual'">
          <div v-if="!menuTree.length" class="ui-card">
            <UiEmpty title="暂无菜单配置" description="点击「新增顶级菜单」开始配置后台导航。">
              <UiButton v-if="can('system:config:manage')" variant="primary" icon="plus" @click="addTopMenu">新增顶级菜单</UiButton>
            </UiEmpty>
          </div>
          <div v-else class="menu-tree">
            <section v-for="(node, index) in menuTree" :key="node.key" class="menu-card">
              <header class="menu-card__head">
                <button
                  type="button"
                  class="menu-collapse"
                  :aria-label="isMenuCollapsed(node.key) ? `展开${node.name}子菜单` : `收起${node.name}子菜单`"
                  @click="toggleMenuCollapsed(node.key)"
                >
                  <UiIcon :name="isMenuCollapsed(node.key) ? 'chevron-right' : 'chevron-down'" :size="15" />
                </button>
                <span class="menu-order">{{ index + 1 }}</span>
                <div class="menu-card__title">
                  <div class="menu-name-line">
                    <strong>{{ node.name || '未命名菜单' }}</strong>
                    <code>{{ node.key }}</code>
                  </div>
                  <div class="menu-meta-line">
                    <span><UiIcon name="navigation" :size="12" />{{ node.path || '未配置路由地址' }}</span>
                    <span class="menu-perm" :class="{ 'is-empty': !node.permission }">
                      <UiIcon name="shield" :size="12" />{{ permissionLabel(node.permission) }}
                    </span>
                    <span><UiIcon name="list" :size="12" />{{ (node.children || []).length }} 个子菜单</span>
                  </div>
                </div>
                <div v-if="can('system:config:manage')" class="ui-actions menu-card__actions">
                  <button type="button" class="ui-link-btn" :disabled="index === 0" @click="moveMenu(node, '', -1)">上移</button>
                  <button type="button" class="ui-link-btn" :disabled="index === menuTree.length - 1" @click="moveMenu(node, '', 1)">下移</button>
                  <button type="button" class="ui-link-btn" @click="editMenuNode(node)">编辑</button>
                  <button type="button" class="ui-link-btn ui-link-btn--danger" @click="removeMenu(node)">删除</button>
                </div>
              </header>
              <div v-if="!isMenuCollapsed(node.key)" class="menu-children">
                <div v-if="(node.children || []).length" class="menu-child-list">
                  <div v-for="(child, cIndex) in node.children" :key="child.key" class="menu-child-row">
                    <span class="menu-child-order">{{ index + 1 }}.{{ cIndex + 1 }}</span>
                    <div class="menu-child-main">
                      <div class="menu-name-line">
                        <strong>{{ child.name || '未命名菜单' }}</strong>
                        <code>{{ child.key }}</code>
                      </div>
                      <div class="menu-meta-line">
                        <span><UiIcon name="navigation" :size="12" />{{ child.path || '未配置路由地址' }}</span>
                        <span class="menu-perm" :class="{ 'is-empty': !child.permission }">
                          <UiIcon name="shield" :size="12" />{{ permissionLabel(child.permission) }}
                        </span>
                      </div>
                    </div>
                    <div v-if="can('system:config:manage')" class="ui-actions">
                      <button type="button" class="ui-link-btn" :disabled="cIndex === 0" @click="moveMenu(child, node.key, -1)">上移</button>
                      <button type="button" class="ui-link-btn" :disabled="cIndex === node.children.length - 1" @click="moveMenu(child, node.key, 1)">下移</button>
                      <button type="button" class="ui-link-btn" @click="editMenuNode(child, node.key)">编辑</button>
                      <button type="button" class="ui-link-btn ui-link-btn--danger" @click="removeMenu(child)">删除</button>
                    </div>
                  </div>
                </div>
                <div v-else class="menu-child-empty">暂无子菜单，可点击下方按钮添加。</div>
                <div v-if="can('system:config:manage')" class="menu-child-add">
                  <UiButton size="sm" icon="plus" @click="addChildMenu(node)">新增子菜单</UiButton>
                </div>
              </div>
            </section>
          </div>
        </div>

        <section v-else class="ui-card">
          <header class="ui-card__head">
            <div>
              <h2 class="ui-card__title">JSON 高级编辑</h2>
              <p class="ui-card__desc">直接编辑菜单树 JSON 数组，包含 key、name、path、permission 与 children 字段。</p>
            </div>
            <UiButton size="sm" icon="refresh" @click="formatMenuJson">格式化</UiButton>
          </header>
          <div class="ui-card__body ui-stack">
            <UiAlert v-if="menuJsonError" tone="danger">{{ menuJsonError }}</UiAlert>
            <textarea
              v-model="menusText"
              class="ui-textarea ui-textarea--mono menu-json-editor"
              rows="24"
              aria-label="后台菜单树 JSON"
              spellcheck="false"
              @input="menuJsonError = ''"
            />
            <div class="menu-json-foot">
              <span>保存前会自动校验 JSON 格式，切换回可视化编辑也会同步应用。</span>
              <UiButton v-if="can('system:config:manage')" size="sm" icon="check" @click="applyMenuJson">校验并应用</UiButton>
            </div>
          </div>
        </section>
      </template>
    </template>

    <!-- 系统配置 -->
    <template v-if="sub === 'configs'">
      <UiPageHeader title="系统配置" description="维护站点信息与业务规则；敏感配置以密文显示，保留 ****** 表示不修改。">
        <template #actions>
          <UiButton icon="refresh" :loading="loading" @click="refresh">刷新</UiButton>
          <UiButton
            v-if="can('system:config:manage')"
            variant="primary"
            icon="save"
            :loading="loading"
            :disabled="!configDirty"
            @click="saveConfigs"
          >保存配置</UiButton>
        </template>
      </UiPageHeader>
      <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
      <UiSkeleton v-if="loading && !configs.length" :rows="5" />
      <template v-else-if="configs.length">
        <div class="cfg-toolbar">
          <div class="ui-filter-search cfg-search">
            <UiIcon name="search" :size="15" />
            <input v-model="configSearch" class="ui-input" placeholder="搜索配置名称或键名" aria-label="搜索配置项" />
          </div>
          <div class="cfg-toolbar__right">
            <UiBadge v-if="configDirty" tone="amber" dot>有 {{ changedConfigKeys.length }} 项未保存</UiBadge>
            <UiBadge v-else tone="green" dot>已同步</UiBadge>
            <UiButton v-if="configDirty" size="sm" icon="refresh" @click="resetConfigs">还原修改</UiButton>
          </div>
        </div>

        <template v-if="configGroups.length">
          <section v-for="group in configGroups" :key="group.id" class="ui-card cfg-group">
            <header class="ui-card__head cfg-group__head">
              <div class="cfg-group__heading">
                <span class="cfg-group__icon"><UiIcon :name="group.icon" :size="16" /></span>
                <div>
                  <h2 class="ui-card__title">{{ group.title }}<em class="cfg-group__count">{{ group.items.length }} 项</em></h2>
                  <p class="ui-card__desc">{{ group.description }}</p>
                </div>
              </div>
            </header>
            <div class="ui-card__body cfg-grid">
              <div
                v-for="c in group.items"
                :key="c.key"
                class="cfg-item"
                :class="{ 'cfg-item--wide': configKind(c) === 'json', 'is-dirty': isConfigDirty(c.key) }"
              >
                <div class="cfg-head">
                  <label
                    :id="`cfg-label-${c.key}`"
                    class="cfg-label"
                    :for="`cfg-input-${c.key}`"
                  >
                    {{ configLabel(c) }}
                    <span v-if="isConfigDirty(c.key)" class="cfg-dirty">已修改</span>
                  </label>
                  <div class="cfg-meta">
                    <code>{{ c.key }}</code>
                    <UiBadge v-if="configMeta[c.key]?.sensitive" tone="amber">敏感</UiBadge>
                    <UiBadge v-if="configKind(c) === 'json'" tone="gray">JSON</UiBadge>
                  </div>
                </div>

                <div v-if="configKind(c) === 'json'" class="cfg-json">
                  <textarea
                    :id="`cfg-input-${c.key}`"
                    v-model="configValues[c.key]"
                    class="ui-textarea ui-textarea--mono cfg-json__editor"
                    :class="{ 'is-invalid': !!configJsonErrors[c.key] }"
                    :rows="configJsonRows(c.key)"
                    spellcheck="false"
                    :aria-label="configLabel(c)"
                  />
                  <div class="cfg-json__foot">
                    <span v-if="configJsonErrors[c.key]" class="cfg-json__status is-error">
                      <UiIcon name="alert" :size="13" />JSON 格式错误：{{ configJsonErrors[c.key] }}
                    </span>
                    <span v-else class="cfg-json__status is-ok">
                      <UiIcon name="check" :size="13" />JSON 格式正确
                    </span>
                    <button type="button" class="ui-link-btn" @click="formatConfigJson(c.key)">格式化</button>
                  </div>
                </div>

                <div v-else-if="configKind(c) === 'secret'" class="cfg-secret">
                  <input
                    :id="`cfg-input-${c.key}`"
                    v-model="configValues[c.key]"
                    class="ui-input"
                    :type="revealedSecrets[c.key] ? 'text' : 'password'"
                    autocomplete="new-password"
                    :aria-label="configLabel(c)"
                    placeholder="保留 ****** 表示不修改"
                  />
                  <button
                    type="button"
                    class="ui-link-btn cfg-secret__toggle"
                    :aria-label="revealedSecrets[c.key] ? '隐藏敏感内容' : '显示敏感内容'"
                    @click="revealedSecrets[c.key] = !revealedSecrets[c.key]"
                  >{{ revealedSecrets[c.key] ? '隐藏' : '显示' }}</button>
                </div>

                <div v-else-if="configKind(c) === 'boolean'" class="cfg-bool">
                  <button
                    type="button"
                    role="switch"
                    class="cfg-switch"
                    :class="{ 'is-on': configValues[c.key] === 'true' }"
                    :aria-checked="configValues[c.key] === 'true'"
                    :aria-labelledby="`cfg-label-${c.key}`"
                    @click="toggleConfigBool(c.key)"
                  >
                    <span class="cfg-switch__thumb" />
                  </button>
                  <span class="cfg-bool__state">{{ configValues[c.key] === 'true' ? '已开启' : '已关闭' }}</span>
                </div>

                <div v-else-if="isImageConfig(c.key)" class="cfg-image">
                  <span class="cfg-image__thumb">
                    <img
                      v-if="configValues[c.key] && !configImageFailed[c.key]"
                      :src="configValues[c.key]"
                      alt=""
                      @error="configImageFailed[c.key] = true"
                    />
                    <UiIcon v-else name="image" :size="18" />
                  </span>
                  <input
                    :id="`cfg-input-${c.key}`"
                    v-model="configValues[c.key]"
                    class="ui-input"
                    type="text"
                    :aria-label="configLabel(c)"
                    placeholder="图片地址或 URL"
                    @input="configImageFailed[c.key] = false"
                  />
                </div>

                <input
                  v-else
                  :id="`cfg-input-${c.key}`"
                  v-model="configValues[c.key]"
                  class="ui-input"
                  :type="configKind(c) === 'number' ? 'number' : 'text'"
                  :step="configKind(c) === 'number' ? 'any' : undefined"
                  :aria-label="configLabel(c)"
                />
              </div>
            </div>
          </section>
        </template>
        <div v-else class="ui-card">
          <UiEmpty title="没有匹配的配置项" description="换个关键词试试，或清空搜索条件查看全部配置。" icon="search">
            <UiButton size="sm" icon="close" @click="configSearch = ''">清空搜索</UiButton>
          </UiEmpty>
        </div>
      </template>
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

    <!-- 菜单编辑抽屉 -->
    <UiDrawer
      v-model="showMenuForm"
      :title="menuForm.mode === 'edit' ? '编辑菜单' : menuForm.parentKey ? '新增子菜单' : '新增顶级菜单'"
      description="配置菜单名称、唯一标识、路由地址与访问权限。"
      size="lg"
    >
      <form class="ui-stack" @submit.prevent="saveMenuNode">
        <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>
        <div class="ui-form-grid">
          <UiField label="菜单标识" required hint="全局唯一，仅支持 2–64 位字母、数字、下划线和短横线">
            <input v-model.trim="menuForm.key" class="ui-input" placeholder="如 cms-contents" />
          </UiField>
          <UiField label="菜单名称" required>
            <input v-model="menuForm.name" class="ui-input" placeholder="如 内容与案例" />
          </UiField>
          <UiField label="路由地址" required span hint="后台入口地址，例如 /admin.html#cms/contents">
            <input v-model.trim="menuForm.path" class="ui-input" placeholder="/admin.html#cms/contents" />
          </UiField>
          <UiField label="访问权限" span hint="留空表示不限制权限；选择后拥有对应权限的账号才可见">
            <select v-model="menuForm.permission" class="ui-select">
              <option value="">不限制权限</option>
              <option v-for="item in menuPermissionOptions" :key="item.code" :value="item.code">
                {{ item.name }}（{{ item.code }}）
              </option>
            </select>
          </UiField>
        </div>
      </form>
      <template #footer>
        <UiButton @click="showMenuForm = false">取消</UiButton>
        <UiButton v-if="can('system:config:manage')" variant="primary" :loading="loading" @click="saveMenuNode">保存菜单</UiButton>
      </template>
    </UiDrawer>
  </section>
</template>

<style scoped>
.mono { font-family: var(--font-mono); font-size: 12px; color: var(--c-text-2); }
.muted { color: var(--c-text-3); font-size: 12px; }
.more { color: var(--c-text-3); font-size: 11.5px; }
.role-badges { display: flex; align-items: center; gap: 4px; flex-wrap: wrap; }
.cfg-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.cfg-search { flex: 0 1 320px; width: 320px; max-width: 100%; }
.cfg-search .ui-input { width: 100%; min-width: 0; min-height: 34px; padding-top: 6px; padding-bottom: 6px; }
.cfg-toolbar__right { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.cfg-group__heading { display: flex; align-items: flex-start; gap: 12px; min-width: 0; }
.cfg-group__icon {
  flex: none;
  width: 32px;
  height: 32px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 9px;
  background: var(--c-primary-weak);
  color: var(--c-primary);
}
.cfg-group__count {
  margin-left: 8px;
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--c-panel-2);
  color: var(--c-text-3);
  font-size: 11px;
  font-style: normal;
  font-weight: 500;
  vertical-align: middle;
}
.cfg-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 320px), 1fr)); gap: 14px; align-items: start; }
.cfg-item {
  display: grid;
  gap: 10px;
  min-width: 0;
  padding: 14px;
  border: 1px solid var(--c-border);
  border-radius: 10px;
  background: var(--c-panel-2);
  transition: border-color var(--t-fast), box-shadow var(--t-fast);
}
.cfg-item:focus-within { border-color: #93b4f5; box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.08); }
.cfg-item.is-dirty { border-color: #f3cf8a; background: #fffaf0; }
.cfg-item--wide { grid-column: 1 / -1; }
.cfg-head { display: grid; gap: 5px; min-width: 0; }
.cfg-label {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  color: var(--c-text);
  font-size: 13px;
  font-weight: 600;
  line-height: 1.4;
}
.cfg-dirty {
  display: inline-flex;
  align-items: center;
  height: 18px;
  padding: 0 6px;
  border-radius: 999px;
  background: #fef3c7;
  color: #b45309;
  font-size: 11px;
  font-weight: 550;
}
.cfg-meta { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; min-width: 0; }
.cfg-meta code {
  max-width: 100%;
  padding: 1px 6px;
  border: 1px solid var(--c-border);
  border-radius: 5px;
  background: var(--c-panel);
  color: var(--c-text-3);
  font-family: var(--font-mono);
  font-size: 11px;
  line-height: 1.5;
  overflow-wrap: anywhere;
}
.cfg-json { display: grid; gap: 8px; min-width: 0; }
.cfg-json__editor { min-height: 120px; line-height: 1.6; tab-size: 2; resize: vertical; }
.cfg-json__editor.is-invalid { border-color: #f0a5a5; }
.cfg-json__editor.is-invalid:focus { border-color: var(--c-danger); box-shadow: 0 0 0 3px rgba(220, 38, 38, 0.12); }
.cfg-json__foot { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
.cfg-json__status { display: inline-flex; align-items: center; gap: 4px; min-width: 0; font-size: 11.5px; line-height: 1.45; }
.cfg-json__status.is-ok { color: #15803d; }
.cfg-json__status.is-error { color: #b91c1c; word-break: break-word; }
.cfg-secret { position: relative; display: flex; align-items: center; min-width: 0; }
.cfg-secret .ui-input { padding-right: 54px; }
.cfg-secret__toggle { position: absolute; right: 5px; top: 50%; transform: translateY(-50%); }
.cfg-bool { display: flex; align-items: center; gap: 10px; min-height: 36px; }
.cfg-switch {
  position: relative;
  flex: none;
  width: 42px;
  height: 24px;
  padding: 0;
  border: 0;
  border-radius: 999px;
  background: var(--c-border-strong);
  cursor: pointer;
  transition: background var(--t-fast);
}
.cfg-switch:focus-visible { outline: none; box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.2); }
.cfg-switch__thumb {
  position: absolute;
  top: 3px;
  left: 3px;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: #fff;
  box-shadow: 0 1px 2px rgba(16, 24, 40, 0.2);
  transition: transform var(--t-fast);
}
.cfg-switch.is-on { background: var(--c-primary); }
.cfg-switch.is-on .cfg-switch__thumb { transform: translateX(18px); }
.cfg-bool__state { color: var(--c-text-2); font-size: 12.5px; }
.cfg-image { display: flex; align-items: center; gap: 10px; min-width: 0; }
.cfg-image__thumb {
  flex: none;
  width: 44px;
  height: 44px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  border: 1px solid var(--c-border);
  border-radius: 8px;
  background: var(--c-panel);
  color: var(--c-text-3);
}
.cfg-image__thumb img { width: 100%; height: 100%; object-fit: contain; }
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
.dict-item-list { display: grid; gap:6px; }
.dict-item-row { display: flex; align-items: center; gap:10px; padding: 8px 10px; border: 1px solid var(--c-border); border-radius: 8px; background: var(--c-panel-2); }
.dict-item-row .ui-cell-main { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.menu-stats { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
.menu-stat {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 12px 14px;
  border: 1px solid var(--c-border);
  border-radius: 10px;
  background: var(--c-panel);
  box-shadow: var(--shadow-1);
}
.menu-stat span { color: var(--c-text-3); font-size: 12px; }
.menu-stat strong { color: var(--c-text); font-size: 18px; font-weight: 650; font-variant-numeric: tabular-nums; }
.menu-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.menu-mode-switch {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 3px;
  border: 1px solid var(--c-border);
  border-radius: 9px;
  background: var(--c-panel-2);
}
.menu-mode-switch button {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 6px 10px;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: var(--c-text-2);
  font-family: inherit;
  font-size: 12px;
  cursor: pointer;
  transition: background var(--t-fast), color var(--t-fast);
}
.menu-mode-switch button:hover { color: var(--c-text); }
.menu-mode-switch button.active { background: var(--c-panel); color: var(--c-primary); font-weight: 600; box-shadow: var(--shadow-1); }
.menu-toolbar__right { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.menu-tree { display: grid; gap: 12px; }
.menu-card { overflow: hidden; border: 1px solid var(--c-border); border-radius: 12px; background: var(--c-panel); box-shadow: var(--shadow-1); }
.menu-card__head { display: flex; align-items: flex-start; gap: 10px; padding: 14px 16px; }
.menu-collapse {
  flex: none;
  width: 26px;
  height: 26px;
  margin-top: 2px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--c-border);
  border-radius: 7px;
  background: var(--c-panel-2);
  color: var(--c-text-2);
  cursor: pointer;
}
.menu-collapse:hover { border-color: var(--c-primary); color: var(--c-primary); }
.menu-order {
  flex: none;
  width: 24px;
  height: 24px;
  margin-top: 2px;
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
.menu-card__title { flex: 1; min-width: 0; display: grid; gap: 5px; }
.menu-name-line { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; min-width: 0; }
.menu-name-line strong { color: var(--c-text); font-size: 13.5px; font-weight: 620; }
.menu-name-line code { padding: 1px 6px; border-radius: 5px; background: var(--c-panel-2); color: var(--c-text-2); font-family: var(--font-mono); font-size: 11px; }
.menu-meta-line { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; color: var(--c-text-3); font-size: 11.5px; line-height: 1.5; }
.menu-meta-line > span { display: inline-flex; align-items: center; gap: 4px; min-width: 0; word-break: break-all; }
.menu-perm { padding: 1px 7px; border-radius: 999px; background: rgba(37, 99, 235, 0.08); color: var(--c-primary); }
.menu-perm.is-empty { background: var(--c-panel-2); color: var(--c-text-3); }
.menu-card__actions { flex: none; flex-wrap: wrap; justify-content: flex-end; }
.menu-children { display: grid; gap: 8px; padding: 10px 14px 12px 50px; border-top: 1px solid var(--c-border); background: var(--c-panel-2); }
.menu-child-list { display: grid; gap: 8px; }
.menu-child-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border: 1px solid var(--c-border);
  border-radius: 9px;
  background: var(--c-panel);
}
.menu-child-order { flex: none; width: 34px; color: var(--c-text-3); font-size: 11.5px; font-variant-numeric: tabular-nums; }
.menu-child-main { flex: 1; min-width: 0; display: grid; gap: 4px; }
.menu-child-row .ui-actions { flex: none; }
.menu-child-empty { padding: 10px 12px; border: 1px dashed var(--c-border-strong); border-radius: 9px; color: var(--c-text-3); font-size: 12px; text-align: center; }
.menu-child-add { display: flex; justify-content: flex-start; }
.menu-json-editor { min-height: 440px; line-height: 1.55; tab-size: 2; }
.menu-json-foot { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; color: var(--c-text-3); font-size: 12px; }
@media (max-width: 1100px) {
  .menu-card__head { flex-wrap: wrap; }
  .menu-card__actions { width: 100%; justify-content: flex-start; padding-left: 70px; }
}
@media (max-width: 720px) {
  .perm-grid { grid-template-columns: 1fr; }
  .ua-cell { max-width: 220px; }
  .cfg-grid { grid-template-columns: minmax(0, 1fr); }
  .cfg-search { flex: 1 1 100%; width: 100%; }
  .cfg-toolbar__right { width: 100%; }
  .menu-stats { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .menu-children { padding-left: 14px; }
  .menu-child-row { flex-wrap: wrap; }
  .menu-child-row .ui-actions { width: 100%; padding-left: 44px; }
  .menu-card__actions { padding-left: 0; }
}
@media (prefers-reduced-motion: reduce) {
  .cfg-item,
  .cfg-switch,
  .cfg-switch__thumb { transition: none; }
}
</style>
