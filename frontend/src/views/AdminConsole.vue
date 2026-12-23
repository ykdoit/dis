<script setup lang="ts">
import { computed, onMounted, onUnmounted, provide, reactive, ref } from 'vue'
import { api, getToken, setToken, type UserProfile } from '../api/client'
import { provideAdminNav } from '../composables/useAdminNav'
import AdminContentPanel from '../components/AdminContentPanel.vue'
import AdminTaxonomyContent from '../components/AdminTaxonomyContent.vue'
import AdminMediaPanel from '../components/AdminMediaPanel.vue'
import AdminPlacesPanel from '../components/AdminPlacesPanel.vue'
import AdminQuizPanel from '../components/AdminQuizPanel.vue'
import AdminGrowthPanel from '../components/AdminGrowthPanel.vue'
import AdminStatsPanel from '../components/AdminStatsPanel.vue'
import AdminSystemPanel from '../components/AdminSystemPanel.vue'
import UiAlert from '../components/ui/UiAlert.vue'
import UiButton from '../components/ui/UiButton.vue'
import UiConfirmHost from '../components/ui/UiConfirmHost.vue'
import UiEmpty from '../components/ui/UiEmpty.vue'
import UiField from '../components/ui/UiField.vue'
import UiIcon from '../components/ui/UiIcon.vue'
import UiSkeleton from '../components/ui/UiSkeleton.vue'
import UiToastHost from '../components/ui/UiToastHost.vue'

type TabKey = 'cms' | 'content' | 'media' | 'places' | 'quiz' | 'growth' | 'stats' | 'system'

interface MenuChild {
  key: string
  label: string
  permissions?: string[]
}

interface MenuTab {
  key: TabKey
  label: string
  icon: string
  permissions: string[]
  children?: MenuChild[]
}

const tabs: MenuTab[] = [
  { key: 'stats', label: '数据看板', icon: 'chart', permissions: ['statistics:read'] },
  {
    key: 'cms',
    label: '科普内容',
    icon: 'book',
    permissions: ['cms:content:read', 'cms:content:write', 'cms:content:review', 'cms:taxonomy:manage'],
    children: [
      { key: 'contents', label: '内容与案例', permissions: ['cms:content:read', 'cms:content:write', 'cms:content:review'] },
      { key: 'taxonomy', label: '灾种与分类', permissions: ['cms:content:read', 'cms:taxonomy:manage'] },
    ],
  },
  {
    key: 'content',
    label: '内容运营',
    icon: 'file',
    permissions: ['cms:content:read', 'cms:content:write', 'cms:content:review', 'cms:promotion:manage'],
    children: [
      { key: 'banners', label: '轮播图' },
      { key: 'news', label: '资讯公告' },
      { key: 'columns', label: '宣传栏目' },
      { key: 'activities', label: '线下活动' },
    ],
  },
  { key: 'media', label: '媒体库', icon: 'image', permissions: ['file:manage'] },
  {
    key: 'places',
    label: '科普场所',
    icon: 'pin',
    permissions: ['place:place:manage'],
    children: [
      { key: 'places', label: '避难场所' },
      { key: 'categories', label: '场所分类' },
    ],
  },
  {
    key: 'quiz',
    label: '答题题库',
    icon: 'clipboard',
    permissions: ['quiz:manage'],
    children: [
      { key: 'questions', label: '题库' },
      { key: 'exams', label: '试卷' },
      { key: 'activities', label: '答题活动' },
      { key: 'attempts', label: '答题记录' },
      { key: 'rules', label: '规则配置' },
    ],
  },
  {
    key: 'growth',
    label: '用户与反馈',
    icon: 'users',
    permissions: ['feedback:manage', 'statistics:read', 'system:user:manage'],
    children: [
      { key: 'feedback', label: '意见反馈', permissions: ['feedback:manage'] },
      { key: 'rules', label: '积分规则', permissions: ['statistics:read'] },
      { key: 'ledgers', label: '积分流水与调整', permissions: ['statistics:read'] },
      { key: 'badges', label: '勋章管理', permissions: ['statistics:read'] },
      { key: 'records', label: '学习记录', permissions: ['statistics:read', 'system:user:manage'] },
    ],
  },
  {
    key: 'system',
    label: '系统管理',
    icon: 'settings',
    permissions: ['system:user:manage', 'system:role:manage', 'system:config:manage', 'system:log:read'],
    children: [
      { key: 'users', label: '用户管理', permissions: ['system:user:manage'] },
      { key: 'roles', label: '角色权限', permissions: ['system:role:manage'] },
      { key: 'menus', label: '菜单管理', permissions: ['system:config:manage'] },
      { key: 'configs', label: '系统配置', permissions: ['system:config:manage'] },
      { key: 'dicts', label: '数据字典', permissions: ['system:config:manage'] },
      { key: 'share', label: '分享配置', permissions: ['system:config:manage'] },
      { key: 'logs', label: '系统日志', permissions: ['system:log:read'] },
    ],
  },
]

const loggedIn = ref(false)
const user = ref<UserProfile | null>(null)
const activeTab = ref<TabKey>('stats')
const subByTab = reactive<Record<string, string>>({})
const expanded = reactive<Record<string, boolean>>({})
const loading = ref(false)
const error = ref('')
const loginMode = ref<'password' | 'sms'>('password')
const loginForm = ref({ account: '', password: '' })
const smsForm = ref({ phone: '', code: '' })
const smsSending = ref(false)
const smsCooldown = ref(0)
const smsExpiresIn = ref(300)
const smsSent = ref(false)
const smsDebugCode = ref('')
let smsTimer: number | undefined
const sidebarCollapsed = ref(false)
const mobileNavOpen = ref(false)
const isMobile = ref(false)
const booting = ref(!!getToken())

const roleNames: Record<string, string> = {
  system_admin: '系统管理员',
  content_admin: '内容管理员',
  content_editor: '内容编辑',
  content_reviewer: '内容审核员',
  place_manager: '避难场所管理员',
  quiz_manager: '答题活动管理员',
  feedback_handler: '反馈处理员',
  media_manager: '媒体管理员',
}

const displayName = computed(() => user.value?.nickname || user.value?.username || '管理员')
const initial = computed(() => displayName.value.slice(0, 1).toUpperCase())
const roleLabels = computed(() =>
  (user.value?.roles || [])
    .filter((code) => code !== 'public_user')
    .map((code) => roleNames[code] || code),
)
const mainRole = computed(() => roleLabels.value[0] || '')
const extraRoles = computed(() => Math.max(roleLabels.value.length - 1, 0))

function hasPermission(codes: string[]): boolean {
  const owned = user.value?.permissions || []
  return owned.includes('*') || codes.some((code) => owned.includes(code))
}

provide('adminCan', (code: string) => hasPermission([code]))

const visibleTabs = computed<MenuTab[]>(() =>
  tabs
    .filter((tab) => hasPermission(tab.permissions))
    .map((tab) => ({
      ...tab,
      children: tab.children?.filter((child) => !child.permissions || hasPermission(child.permissions)),
    }))
    .filter((tab) => !tab.children || tab.children.length > 0),
)

const activeSub = computed<string>({
  get: () => subByTab[activeTab.value] || '',
  set: (value: string) => {
    subByTab[activeTab.value] = value
  },
})
provideAdminNav(activeSub)

const activeTabItem = computed(() => visibleTabs.value.find((tab) => tab.key === activeTab.value))
const activeTabLabel = computed(() => activeTabItem.value?.label || '')
const activeSubLabel = computed(
  () => activeTabItem.value?.children?.find((child) => child.key === activeSub.value)?.label || '',
)
const foldLabel = computed(() => {
  if (isMobile.value) return mobileNavOpen.value ? '关闭菜单' : '打开菜单'
  return sidebarCollapsed.value ? '展开侧栏' : '收起侧栏'
})

function isExpanded(tabKey: string): boolean {
  return !!expanded[tabKey]
}

function navigate(tabKey: TabKey, subKey?: string, syncHash = true) {
  const tab = visibleTabs.value.find((item) => item.key === tabKey) || visibleTabs.value[0]
  if (!tab) return
  const children = tab.children || []
  const child = children.find((item) => item.key === subKey) || children[0]
  const nextSub = child?.key || ''
  activeTab.value = tab.key
  if (nextSub) subByTab[tab.key] = nextSub
  for (const key of Object.keys(expanded)) expanded[key] = false
  expanded[tab.key] = true
  mobileNavOpen.value = false
  if (syncHash) {
    const nextHash = `#${tab.key}${nextSub ? `/${nextSub}` : ''}`
    if (window.location.hash !== nextHash) window.location.hash = nextHash
  }
}

function selectTab(tab: MenuTab) {
  if (tab.children?.length) {
    const collapsedDesktop = sidebarCollapsed.value && !isMobile.value
    if (activeTab.value === tab.key && expanded[tab.key] && !collapsedDesktop) {
      expanded[tab.key] = false
      return
    }
    navigate(tab.key, tab.children[0]?.key)
    if (isMobile.value) mobileNavOpen.value = false
    return
  }
  navigate(tab.key)
  if (isMobile.value) mobileNavOpen.value = false
}

function syncViewport() {
  isMobile.value = window.innerWidth <= 960
  if (!isMobile.value) mobileNavOpen.value = false
}

function toggleSidebar() {
  if (isMobile.value) {
    mobileNavOpen.value = !mobileNavOpen.value
  } else {
    sidebarCollapsed.value = !sidebarCollapsed.value
  }
}

function applyHash() {
  if (!loggedIn.value) return
  const raw = decodeURIComponent(window.location.hash.replace(/^#\/?/, ''))
  const [tabKey, subKey] = raw.split('/')
  const tab = visibleTabs.value.find((item) => item.key === tabKey)
  if (tab) navigate(tab.key, subKey, false)
  else navigate(visibleTabs.value[0]?.key || 'stats', undefined, false)
}

function switchLoginMode(mode: 'password' | 'sms') {
  if (loginMode.value === mode) return
  loginMode.value = mode
  error.value = ''
}

function finishLogin(tokens: { access_token: string; user: UserProfile }) {
  setToken(tokens.access_token)
  user.value = tokens.user
  loggedIn.value = true
  loginForm.value.password = ''
  smsForm.value.code = ''
  smsDebugCode.value = ''
  smsSent.value = false
  if (smsTimer !== undefined) {
    window.clearInterval(smsTimer)
    smsTimer = undefined
  }
  smsCooldown.value = 0
  applyHash()
}

function startSmsCooldown(seconds: number) {
  if (smsTimer !== undefined) window.clearInterval(smsTimer)
  smsCooldown.value = Math.max(0, Math.floor(seconds))
  if (smsCooldown.value === 0) return
  smsTimer = window.setInterval(() => {
    smsCooldown.value = Math.max(0, smsCooldown.value - 1)
    if (smsCooldown.value === 0 && smsTimer !== undefined) {
      window.clearInterval(smsTimer)
      smsTimer = undefined
    }
  }, 1000)
}

function onSmsPhoneInput() {
  smsSent.value = false
  smsDebugCode.value = ''
}

async function login() {
  error.value = ''
  loading.value = true
  try {
    const tokens = await api.login(loginForm.value.account, loginForm.value.password, 'admin')
    finishLogin(tokens)
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
}

async function sendSmsCode() {
  error.value = ''
  const phone = smsForm.value.phone.replace(/[\s-]/g, '')
  if (!/^\d{6,20}$/.test(phone)) {
    error.value = '请输入正确的手机号'
    return
  }
  smsSending.value = true
  try {
    const result = await api.sendSmsCode(phone)
    smsForm.value.phone = phone
    smsForm.value.code = ''
    smsDebugCode.value = result.debug_code || ''
    smsExpiresIn.value = result.expires_in || 300
    smsSent.value = true
    startSmsCooldown(result.resend_after || 60)
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    smsSending.value = false
  }
}

async function smsLogin() {
  error.value = ''
  const phone = smsForm.value.phone.replace(/[\s-]/g, '')
  const code = smsForm.value.code.trim()
  if (!/^\d{6,20}$/.test(phone)) {
    error.value = '请输入正确的手机号'
    return
  }
  if (!/^\d{6}$/.test(code)) {
    error.value = '请输入 6 位验证码'
    return
  }
  loading.value = true
  try {
    const tokens = await api.smsLogin(phone, code)
    finishLogin(tokens)
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
}

async function bootstrap() {
  if (!getToken()) {
    booting.value = false
    return
  }
  try {
    user.value = await api.me()
    loggedIn.value = true
    applyHash()
  } catch {
    setToken('')
  } finally {
    booting.value = false
  }
}

async function logout() {
  try {
    await api.logout()
  } catch {
    // 本地令牌直接清理
  }
  setToken('')
  loggedIn.value = false
  user.value = null
  error.value = ''
  smsForm.value = { phone: '', code: '' }
  smsDebugCode.value = ''
  smsSent.value = false
  if (smsTimer !== undefined) {
    window.clearInterval(smsTimer)
    smsTimer = undefined
  }
  smsCooldown.value = 0
  mobileNavOpen.value = false
}

onMounted(() => {
  syncViewport()
  window.addEventListener('hashchange', applyHash)
  window.addEventListener('resize', syncViewport)
  bootstrap()
})
onUnmounted(() => {
  window.removeEventListener('hashchange', applyHash)
  window.removeEventListener('resize', syncViewport)
  if (smsTimer !== undefined) window.clearInterval(smsTimer)
})
</script>

<template>
  <div class="admin-console">
    <div v-if="booting" class="admin-boot" aria-label="加载中">
      <aside class="admin-boot__side">
        <div class="admin-boot__logo" />
        <span v-for="i in 6" :key="i" class="admin-boot__bar" :style="{ width: i % 2 ? '84%' : '68%' }" />
      </aside>
      <div class="admin-boot__main">
        <div class="admin-boot__top" />
        <div class="admin-boot__body">
          <div class="admin-boot__title" />
          <div class="admin-boot__card"><UiSkeleton :rows="8" /></div>
        </div>
      </div>
    </div>
    <div v-else-if="!loggedIn" class="login-page">
      <section class="login-brand">
        <div class="login-brand-top">
          <span class="brand-logo"><UiIcon name="shield" :size="22" /></span>
          <span>自然灾害公众科普系统</span>
        </div>
        <div class="login-hero">
          <p class="eyebrow">NATDIS ADMIN CONSOLE</p>
          <h1>防灾科普内容<br />与运营管理中枢</h1>
          <p class="lead">统一管理科普内容、避难场所、答题活动与数据看板，让防灾减灾知识触达每一位公众。</p>
          <ul class="login-points">
            <li>
              <span><UiIcon name="book" :size="18" /></span>
              <div>
                <strong>内容生产与审核</strong>
                <p>内容草稿、送审、发布、下架全流程留痕</p>
              </div>
            </li>
            <li>
              <span><UiIcon name="pin" :size="18" /></span>
              <div>
                <strong>场所与题库管理</strong>
                <p>避难场所信息维护、答题活动与题库配置</p>
              </div>
            </li>
            <li>
              <span><UiIcon name="chart" :size="18" /></span>
              <div>
                <strong>数据看板与系统治理</strong>
                <p>访问、内容、答题、宣传效果统计与 RBAC 权限</p>
              </div>
            </li>
          </ul>
        </div>
        <p class="login-foot">自然灾害公众科普系统 · 管理后台</p>
      </section>

      <section class="login-panel">
        <div class="login-card">
          <div class="login-card-head">
            <h2>登录管理后台</h2>
            <p>使用管理员账号登录，管理内容、媒体、题库、场所与系统配置。</p>
          </div>
          <div class="login-mode-switch" role="tablist" aria-label="登录方式">
            <button
              type="button"
              role="tab"
              :aria-selected="loginMode === 'password'"
              :class="{ active: loginMode === 'password' }"
              @click="switchLoginMode('password')"
            >
              账号密码登录
            </button>
            <button
              type="button"
              role="tab"
              :aria-selected="loginMode === 'sms'"
              :class="{ active: loginMode === 'sms' }"
              @click="switchLoginMode('sms')"
            >
              手机号验证码登录
            </button>
          </div>
          <UiAlert v-if="error" tone="danger">{{ error }}</UiAlert>

          <form v-if="loginMode === 'password'" class="login-form" @submit.prevent="login">
            <UiField label="账号" required>
              <input
                v-model.trim="loginForm.account"
                class="ui-input login-input"
                placeholder="账号 / 手机号"
                autocomplete="username"
                required
              />
            </UiField>
            <UiField label="密码" required>
              <input
                v-model="loginForm.password"
                class="ui-input login-input"
                type="password"
                placeholder="请输入密码"
                autocomplete="current-password"
                required
              />
            </UiField>
            <UiButton type="submit" variant="primary" :loading="loading" class="login-submit">
              {{ loading ? '登录中…' : '登录' }}
            </UiButton>
          </form>

          <form v-else class="login-form" @submit.prevent="smsLogin">
            <UiField label="手机号" required>
              <input
                v-model.trim="smsForm.phone"
                class="ui-input login-input"
                placeholder="请输入绑定后台账号的手机号"
                inputmode="tel"
                autocomplete="tel"
                required
                @input="onSmsPhoneInput"
              />
            </UiField>
            <UiField label="验证码" required as="div">
              <div class="sms-code-row">
                <input
                  v-model.trim="smsForm.code"
                  class="ui-input login-input"
                  placeholder="6 位验证码"
                  inputmode="numeric"
                  maxlength="6"
                  autocomplete="one-time-code"
                  required
                />
                <UiButton
                  type="button"
                  variant="secondary"
                  :loading="smsSending"
                  :disabled="smsCooldown > 0"
                  class="sms-send-btn"
                  @click="sendSmsCode"
                >
                  {{ smsCooldown > 0 ? smsCooldown + 's 后重发' : '获取验证码' }}
                </UiButton>
              </div>
            </UiField>
            <p v-if="smsSent" class="sms-hint">
              验证码已发送至 {{ smsForm.phone }}，有效期 {{ Math.ceil(smsExpiresIn / 60) }} 分钟。
              <span v-if="smsDebugCode">
                开发模式验证码：<strong>{{ smsDebugCode }}</strong>
              </span>
            </p>
            <UiButton type="submit" variant="primary" :loading="loading" class="login-submit">
              {{ loading ? '登录中…' : '登录' }}
            </UiButton>
          </form>

          <p class="login-tip">仅限授权管理员使用，关键操作将记录审计日志。</p>
        </div>
      </section>
    </div>

    <template v-else>
      <div class="admin-workspace">
        <div v-if="mobileNavOpen" class="sidebar-scrim" @click="mobileNavOpen = false" />
        <aside class="admin-sidebar" :class="{ collapsed: sidebarCollapsed, 'mobile-open': mobileNavOpen }">
          <div class="brand">
            <span class="brand-mark"><UiIcon name="shield" :size="19" /></span>
            <span class="brand-text">
              <span class="name">自然灾害公众科普</span>
              <span class="sub">管理后台</span>
            </span>
          </div>
          <nav class="admin-nav" aria-label="管理后台菜单">
            <template v-for="tab in visibleTabs" :key="tab.key">
              <button
                type="button"
                class="nav-item"
                :class="{
                  active: activeTab === tab.key && !tab.children?.length,
                  'is-parent': !!tab.children?.length,
                  'has-current': activeTab === tab.key && !!tab.children?.length,
                }"
                :title="tab.label"
                @click="selectTab(tab)"
              >
                <UiIcon :name="tab.icon" :size="18" />
                <span class="nav-label">{{ tab.label }}</span>
                <UiIcon
                  v-if="tab.children?.length"
                  :name="isExpanded(tab.key) ? 'chevron-down' : 'chevron-right'"
                  :size="14"
                  class="nav-chevron"
                />
              </button>
              <div
                v-if="tab.children?.length && isExpanded(tab.key)"
                class="nav-children"
              >
                <button
                  v-for="child in tab.children"
                  :key="child.key"
                  type="button"
                  class="nav-child"
                  :class="{ active: activeTab === tab.key && activeSub === child.key }"
                  @click="navigate(tab.key, child.key)"
                >
                  {{ child.label }}
                </button>
              </div>
            </template>
          </nav>
          <div class="sidebar-foot">
            <span>自然灾害公众科普系统</span>
            <small>Admin Console · v1.0</small>
          </div>
        </aside>

        <div class="admin-shell-main">
          <header class="admin-topbar">
            <button
              class="topbar-fold"
              type="button"
              :aria-label="foldLabel"
              :title="foldLabel"
              @click="toggleSidebar"
            >
              <UiIcon name="collapse" :size="18" />
            </button>
            <nav class="admin-crumb" aria-label="当前位置">
              <span :class="{ 'is-current': !activeSubLabel }">{{ activeTabLabel }}</span>
              <template v-if="activeSubLabel">
                <UiIcon name="chevron-right" :size="13" />
                <span class="is-current">{{ activeSubLabel }}</span>
              </template>
            </nav>
            <span class="ui-spacer" />
            <span class="user-chip">
              <span class="avatar" aria-hidden="true">{{ initial }}</span>
              <span class="user-meta">
                <span class="user-name">{{ displayName }}</span>
                <span v-if="mainRole" class="user-role">
                  {{ mainRole }}<template v-if="extraRoles"> +{{ extraRoles }}</template>
                </span>
              </span>
            </span>
            <button class="logout-btn" type="button" title="退出登录" @click="logout">
              <UiIcon name="logout" :size="16" />
              <span>退出</span>
            </button>
          </header>

          <main class="admin-main">
            <div v-if="!visibleTabs.length" class="ui-card ui-card--pad">
              <UiEmpty
                title="暂无可访问的管理菜单"
                description="当前账号尚未分配后台功能权限，请联系系统管理员。"
                icon="shield"
              />
            </div>
            <template v-else>
              <AdminTaxonomyContent v-if="activeTab === 'cms'" />
              <AdminContentPanel v-else-if="activeTab === 'content'" />
              <AdminMediaPanel v-else-if="activeTab === 'media'" />
              <AdminPlacesPanel v-else-if="activeTab === 'places'" />
              <AdminQuizPanel v-else-if="activeTab === 'quiz'" />
              <AdminGrowthPanel v-else-if="activeTab === 'growth'" />
              <AdminStatsPanel v-else-if="activeTab === 'stats'" />
              <AdminSystemPanel v-else-if="activeTab === 'system'" />
            </template>
          </main>
        </div>
      </div>
    </template>
    <UiConfirmHost />
    <UiToastHost />
  </div>
</template>

<style scoped>
.admin-console {
  min-height: 100vh;
  background: var(--c-bg);
  color: var(--c-text);
}

/* ---------- 登录页 ---------- */
.login-page {
  min-height: 100vh;
  display: grid;
  grid-template-columns: minmax(420px, 46%) minmax(0, 1fr);
  background: var(--c-bg);
}
.login-brand {
  position: relative;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 32px;
  padding: 44px 48px;
  color: #e8f0fb;
  background:
    radial-gradient(700px 420px at 12% 0%, rgba(56, 189, 248, 0.22), transparent 60%),
    radial-gradient(620px 520px at 96% 100%, rgba(99, 102, 241, 0.26), transparent 62%),
    linear-gradient(160deg, #0b1628 0%, #10233d 55%, #0c1a2e 100%);
}
.login-brand::after {
  content: '';
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgba(255, 255, 255, 0.045) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255, 255, 255, 0.045) 1px, transparent 1px);
  background-size: 42px 42px;
  mask-image: radial-gradient(circle at 32% 34%, #000 0%, transparent 72%);
  pointer-events: none;
}
.login-brand-top {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 14px;
  font-weight: 600;
  letter-spacing: 0.01em;
}
.brand-logo {
  width: 38px;
  height: 38px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 11px;
  background: var(--grad-brand);
  color: #fff;
  box-shadow: 0 8px 24px rgba(37, 99, 235, 0.35);
}
.login-hero {
  position: relative;
  z-index: 1;
  max-width: 500px;
}
.eyebrow {
  margin: 0 0 14px;
  color: #7dd3fc;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.2em;
}
.login-hero h1 {
  margin: 0 0 16px;
  color: #f4f8ff;
  font-size: 34px;
  font-weight: 650;
  line-height: 1.28;
  letter-spacing: -0.02em;
}
.lead {
  margin: 0 0 30px;
  color: #a9bdd8;
  font-size: 14px;
  line-height: 1.8;
}
.login-points {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 16px;
}
.login-points li {
  display: flex;
  align-items: flex-start;
  gap: 12px;
}
.login-points li > span {
  flex: none;
  width: 34px;
  height: 34px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 9px;
  border: 1px solid rgba(148, 197, 255, 0.18);
  background: rgba(148, 197, 255, 0.12);
  color: #93c5fd;
}
.login-points strong {
  display: block;
  color: #e2ecfa;
  font-size: 13.5px;
  font-weight: 600;
}
.login-points p {
  margin: 2px 0 0;
  color: #8ea5c2;
  font-size: 12.5px;
  line-height: 1.5;
}
.login-foot {
  position: relative;
  z-index: 1;
  margin: 0;
  color: #6983a4;
  font-size: 12px;
}
.login-panel {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 40px 24px;
  background: #f6f8fb;
}
.login-card {
  width: min(400px, 100%);
  display: grid;
  gap: 16px;
  padding: 34px 34px 28px;
  background: #fff;
  border: 1px solid var(--c-border);
  border-radius: 16px;
  box-shadow: 0 20px 60px rgba(15, 23, 42, 0.08);
}
.login-card-head h2 {
  margin: 0;
  font-size: 20px;
  font-weight: 650;
  letter-spacing: -0.01em;
}
.login-card-head p {
  margin: 8px 0 0;
  color: var(--c-text-2);
  font-size: 13px;
  line-height: 1.6;
}
.login-mode-switch {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 4px;
  padding: 4px;
  background: var(--c-panel-3);
  border-radius: 10px;
}
.login-mode-switch button {
  padding: 8px 10px;
  border: none;
  border-radius: 7px;
  background: transparent;
  color: var(--c-text-2);
  font-family: inherit;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: background var(--t-fast), color var(--t-fast), box-shadow var(--t-fast);
}
.login-mode-switch button:hover {
  color: var(--c-text);
}
.login-mode-switch button.active {
  background: var(--c-panel);
  color: var(--c-text);
  font-weight: 600;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.12);
}
.login-form {
  display: grid;
  gap: 16px;
}
.login-input { min-height: 40px; }
.sms-code-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 8px;
}
.sms-send-btn {
  min-width: 104px;
  height: 40px;
  padding: 0 12px;
  white-space: nowrap;
  font-size: 12.5px;
}
.sms-hint {
  margin: -4px 0 0;
  padding: 8px 10px;
  border-radius: 8px;
  background: var(--c-primary-weak);
  color: var(--c-text-2);
  font-size: 12px;
  line-height: 1.6;
}
.sms-hint strong {
  color: var(--c-primary-strong);
  font-family: var(--font-mono);
  font-size: 13px;
  letter-spacing: 0.08em;
}
.login-submit { width: 100%; height: 40px; margin-top: 2px; font-size: 13.5px; }
.login-tip { margin: 0; text-align: center; color: var(--c-text-3); font-size: 12px; }

/* ---------- 工作台壳层 ---------- */
.admin-workspace {
  display: flex;
  height: 100vh;
  overflow: hidden;
}
.admin-sidebar {
  flex: 0 0 var(--ui-sidebar-w);
  width: var(--ui-sidebar-w);
  display: flex;
  flex-direction: column;
  background: linear-gradient(180deg, var(--c-sidebar) 0%, var(--c-sidebar-2) 100%);
  color: var(--c-sidebar-text);
  border-right: 1px solid rgba(255, 255, 255, 0.04);
  transition: width var(--t-base), flex-basis var(--t-base);
  z-index: 40;
}
.admin-sidebar.collapsed {
  flex-basis: var(--ui-sidebar-collapsed-w);
  width: var(--ui-sidebar-collapsed-w);
}
.brand {
  flex: none;
  height: var(--ui-topbar-h);
  padding: 0 18px;
  display: flex;
  align-items: center;
  gap: 10px;
  overflow: hidden;
  border-bottom: 1px solid var(--c-sidebar-border);
}
.brand-mark {
  flex: none;
  width: 32px;
  height: 32px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 9px;
  background: var(--grad-brand);
  color: #fff;
  box-shadow: 0 6px 18px rgba(37, 99, 235, 0.32);
}
.brand-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
  line-height: 1.25;
  white-space: nowrap;
}
.brand-text .name {
  color: var(--c-sidebar-text-strong);
  font-size: 13.5px;
  font-weight: 600;
  letter-spacing: 0.01em;
}
.brand-text .sub {
  margin-top: 1px;
  color: #7d93b0;
  font-size: 11px;
}
.admin-nav {
  flex: 1;
  overflow-y: auto;
  padding: 14px 10px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.admin-nav::-webkit-scrollbar-thumb { background: rgba(255, 255, 255, 0.12); }
.nav-item {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 9px 11px;
  border: 1px solid transparent;
  border-radius: 9px;
  background: transparent;
  color: var(--c-sidebar-text);
  font-size: 13px;
  font-weight: 500;
  text-align: left;
  cursor: pointer;
  transition: background var(--t-fast), color var(--t-fast), border-color var(--t-fast);
}
.nav-item:hover {
  background: rgba(255, 255, 255, 0.06);
  color: var(--c-sidebar-text-strong);
}
.nav-item.is-parent.has-current { color: var(--c-sidebar-text-strong); }
.nav-item.active {
  border-color: rgba(96, 165, 250, 0.25);
  background: var(--c-sidebar-active);
  color: #dbeafe;
  font-weight: 600;
  box-shadow: inset 3px 0 0 #60a5fa;
}
.nav-label {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.nav-chevron { color: #6f86a4; }
.nav-children {
  display: flex;
  flex-direction: column;
  gap: 2px;
  margin: 0 0 6px 22px;
  padding-left: 12px;
  border-left: 1px solid rgba(255, 255, 255, 0.08);
}
.nav-child {
  padding: 7px 10px;
  border: none;
  border-radius: 7px;
  background: transparent;
  color: #8ea3bf;
  font-size: 12.5px;
  text-align: left;
  cursor: pointer;
  transition: background var(--t-fast), color var(--t-fast);
}
.nav-child:hover {
  background: rgba(255, 255, 255, 0.05);
  color: var(--c-sidebar-text-strong);
}
.nav-child.active {
  background: var(--c-sidebar-active);
  color: #dbeafe;
  font-weight: 600;
}
.sidebar-foot {
  flex: none;
  padding: 12px 16px 14px;
  display: flex;
  flex-direction: column;
  gap: 2px;
  border-top: 1px solid var(--c-sidebar-border);
  color: #627b99;
  font-size: 11px;
}
.sidebar-foot small { color: #4f6684; }
.admin-sidebar.collapsed .brand { justify-content: center; padding: 0; }
.admin-sidebar.collapsed .brand-text,
.admin-sidebar.collapsed .nav-label,
.admin-sidebar.collapsed .nav-chevron,
.admin-sidebar.collapsed .nav-children,
.admin-sidebar.collapsed .sidebar-foot { display: none; }
.admin-sidebar.collapsed .admin-nav { padding: 12px 10px; }
.admin-sidebar.collapsed .nav-item { justify-content: center; padding: 10px 0; }

.admin-shell-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.admin-topbar {
  flex: none;
  height: var(--ui-topbar-h);
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 0 24px;
  background: var(--c-panel);
  border-bottom: 1px solid var(--c-border);
  box-shadow: 0 1px 2px rgba(16, 24, 40, 0.03);
  z-index: 30;
}
.topbar-fold {
  width: 32px;
  height: 32px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid transparent;
  border-radius: 8px;
  background: transparent;
  color: var(--c-text-2);
  cursor: pointer;
  transition: background var(--t-fast), color var(--t-fast);
}
.topbar-fold:hover { background: var(--c-panel-3); color: var(--c-text); }
.admin-crumb {
  display: flex;
  align-items: center;
  gap: 6px;
  color: var(--c-text-3);
  font-size: 12.5px;
  white-space: nowrap;
}
.admin-crumb .is-current { color: var(--c-text); font-weight: 600; font-size: 13px; }
.user-chip {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  min-width: 0;
}
.avatar {
  flex: none;
  width: 32px;
  height: 32px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid #bfdbfe;
  border-radius: 50%;
  background: linear-gradient(135deg, #dbeafe, #bfdbfe);
  color: #1d4ed8;
  font-size: 13px;
  font-weight: 650;
}
.user-meta {
  display: flex;
  flex-direction: column;
  min-width: 0;
  line-height: 1.25;
}
.user-name {
  color: var(--c-text);
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
}
.user-role {
  color: var(--c-text-3);
  font-size: 11px;
  white-space: nowrap;
}
.logout-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 10px;
  border: 1px solid transparent;
  border-radius: 8px;
  background: transparent;
  color: var(--c-text-2);
  font-size: 12.5px;
  cursor: pointer;
  transition: background var(--t-fast), color var(--t-fast), border-color var(--t-fast);
}
.logout-btn:hover { color: var(--c-danger); background: #fef2f2; border-color: #fecaca; }
.admin-main {
  flex: 1;
  min-width: 0;
  overflow: auto;
  padding: 24px 26px 40px;
  background: var(--c-bg);
}
.sidebar-scrim { display: none; }

@media (max-width: 960px) {
  .admin-workspace { height: auto; min-height: 100vh; }
  .admin-sidebar {
    position: fixed;
    left: 0;
    top: 0;
    bottom: 0;
    flex-basis: var(--ui-sidebar-w);
    width: var(--ui-sidebar-w);
    transform: translateX(-100%);
    transition: transform var(--t-base);
  }
  .admin-sidebar.mobile-open {
    transform: translateX(0);
    box-shadow: 20px 0 50px rgba(0, 0, 0, 0.28);
  }
  .admin-sidebar.collapsed {
    flex-basis: var(--ui-sidebar-w);
    width: var(--ui-sidebar-w);
  }
  .admin-sidebar.collapsed .brand { padding: 0 18px; justify-content: flex-start; }
  .admin-sidebar.collapsed .brand-text { display: flex; }
  .admin-sidebar.collapsed .nav-label,
  .admin-sidebar.collapsed .nav-chevron { display: inline; }
  .admin-sidebar.collapsed .nav-children { display: flex; }
  .admin-sidebar.collapsed .sidebar-foot { display: flex; }
  .admin-sidebar.collapsed .nav-item { justify-content: flex-start; padding: 9px 11px; }
  .sidebar-scrim {
    display: block;
    position: fixed;
    inset: 0;
    z-index: 35;
    background: rgba(15, 23, 42, 0.42);
  }
  .admin-shell-main { overflow: visible; }
  .admin-main { overflow: visible; padding: 18px 16px 32px; }
  .admin-topbar { padding: 0 14px; }
  .user-meta { display: none; }
  .logout-btn span { display: none; }
}

@media (max-width: 860px) {
  .login-page { grid-template-columns: 1fr; }
  .login-brand { display: none; }
  .login-panel { padding: 24px; background: var(--c-bg); }
  .login-card { padding: 28px 24px 24px; }
}

/* ---------- 启动骨架屏 ---------- */
.admin-boot {
  display: flex;
  height: 100vh;
  overflow: hidden;
  background: var(--c-bg);
}
.admin-boot__side {
  flex: 0 0 var(--ui-sidebar-w);
  width: var(--ui-sidebar-w);
  padding: 18px 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  background: linear-gradient(180deg, var(--c-sidebar), var(--c-sidebar-2));
}
.admin-boot__logo {
  width: 32px;
  height: 32px;
  margin: 0 4px 12px;
  border-radius: 9px;
  background: rgba(255, 255, 255, 0.14);
}
.admin-boot__bar {
  height: 34px;
  border-radius: 8px;
  background: linear-gradient(90deg, rgba(255, 255, 255, 0.07), rgba(255, 255, 255, 0.14), rgba(255, 255, 255, 0.07));
  background-size: 200% 100%;
  animation: ui-shimmer 1.4s ease infinite;
}
.admin-boot__main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.admin-boot__top {
  height: var(--ui-topbar-h);
  background: var(--c-panel);
  border-bottom: 1px solid var(--c-border);
}
.admin-boot__body {
  flex: 1;
  padding: 24px 26px;
  display: grid;
  gap: 18px;
  align-content: start;
}
.admin-boot__title {
  width: 180px;
  height: 26px;
  border-radius: 8px;
  background: var(--c-panel-3);
}
.admin-boot__card {
  padding: 18px;
  border: 1px solid var(--c-border);
  border-radius: 12px;
  background: var(--c-panel);
  box-shadow: var(--shadow-1);
}
@media (max-width: 960px) {
  .admin-boot__side { display: none; }
}
</style>
