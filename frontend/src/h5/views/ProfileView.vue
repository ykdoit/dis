<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { api } from '../../api/client'
import UiIcon from '../../components/ui/UiIcon.vue'
import H5Loading from '../components/H5Loading.vue'
import { clearH5Session, h5Auth, isLoggedIn, loadProfile, setH5Token } from '../auth'
import { h5Route, navigate } from '../router'
import { toast } from '../../composables/useToast'
import { formatDuration } from '../format'

const loggedIn = ref(isLoggedIn())
const loading = ref(false)
const submitting = ref(false)
const error = ref('')
const fieldErrors = reactive<Record<string, string>>({})
const authMode = ref<'login' | 'register'>('login')
const authForm = ref({ account: '', password: '', username: '', phone: '', nickname: '' })

const profile = computed(() => h5Auth.profile)
const displayName = computed(() => profile.value?.nickname || profile.value?.username || '公众用户')
const initial = computed(() => displayName.value.slice(0, 1).toUpperCase())
const redirectTarget = computed(() => h5Route.query.redirect || '')
const submitLabel = computed(() => {
  if (submitting.value) return authMode.value === 'register' ? '注册中…' : '登录中…'
  return authMode.value === 'login' ? '登录' : '注册并登录'
})

const stats = computed(() => {
  const learning = profile.value?.learning
  const quiz = profile.value?.quiz
  return [
    { label: '学习记录', value: learning?.records ?? 0 },
    { label: '学习时长', value: formatDuration(learning?.duration_seconds || 0) },
    { label: '答题次数', value: quiz?.attempts ?? 0 },
    { label: '平均得分', value: quiz?.average_score ?? 0 },
    { label: '答对通过', value: quiz?.passed ?? 0 },
    { label: '意见反馈', value: profile.value?.feedback_count ?? 0 },
  ]
})

const menus = [
  { label: '学习记录', desc: '查看内容学习进度与时长', icon: 'book', path: '/profile/learning' },
  { label: '答题记录', desc: '查看历史答题成绩与解析', icon: 'clipboard', path: '/quiz/records' },
  { label: '编辑资料', desc: '修改昵称与头像', icon: 'edit', path: '/profile/edit' },
  { label: '意见反馈', desc: '提交建议并查看处理进度', icon: 'message', path: '/feedback' },
]

const fieldDomIds: Record<string, string> = {
  account: 'h5-login-account',
  username: 'h5-reg-username',
  phone: 'h5-reg-phone',
  nickname: 'h5-reg-nickname',
  password: 'h5-login-password',
}

function clearErrors() {
  Object.keys(fieldErrors).forEach((key) => delete fieldErrors[key])
  error.value = ''
}

function clearFieldError(field: string) {
  if (fieldErrors[field]) delete fieldErrors[field]
  if (error.value) error.value = ''
}

function switchMode(mode: 'login' | 'register') {
  authMode.value = mode
  clearErrors()
}

function validateAuth(): string[] {
  const form = authForm.value
  const errors: Record<string, string> = {}
  const account = form.account.trim()
  const username = form.username.trim()
  const phone = form.phone.trim().replace(/[\s-]/g, '')
  const nickname = form.nickname.trim()

  if (authMode.value === 'login') {
    if (!account) errors.account = '请输入账号或手机号'
    if (!form.password) errors.password = '请输入密码'
  } else {
    if (!username) errors.username = '请输入用户名'
    else if (username.length < 3 || username.length > 32) errors.username = '用户名长度需为 3–32 个字符'
    else if (!/^[A-Za-z0-9_\u4e00-\u9fa5]+$/.test(username)) errors.username = '用户名仅支持字母、数字、下划线和中文'
    if (!phone) errors.phone = '请输入手机号'
    else if (!/^\d{6,20}$/.test(phone)) errors.phone = '手机号格式不正确（6–20 位数字）'
    if (!form.password) errors.password = '请输入密码'
    else if (form.password.length < 8) errors.password = '密码至少 8 位'
    else if (!/[A-Za-z]/.test(form.password) || !/\d/.test(form.password)) errors.password = '密码需同时包含字母和数字'
    if (nickname.length > 64) errors.nickname = '昵称不能超过 64 个字符'
  }

  Object.keys(fieldErrors).forEach((key) => delete fieldErrors[key])
  Object.assign(fieldErrors, errors)
  return Object.keys(errors)
}

async function focusFirstError(keys: string[]) {
  await nextTick()
  const id = fieldDomIds[keys[0] || '']
  const el = id ? document.getElementById(id) : null
  if (el) {
    el.focus()
    el.scrollIntoView({ block: 'center', behavior: 'smooth' })
  }
}

async function ensureProfile() {
  if (!isLoggedIn()) {
    loggedIn.value = false
    return
  }
  loading.value = true
  try {
    const data = await loadProfile(true)
    loggedIn.value = !!data
  } finally {
    loading.value = false
  }
}

async function submitAuth() {
  error.value = ''
  const invalidKeys = validateAuth()
  if (invalidKeys.length) {
    await focusFirstError(invalidKeys)
    return
  }
  submitting.value = true
  try {
    const form = authForm.value
    if (authMode.value === 'register') {
      await api.register({
        username: form.username.trim(),
        password: form.password,
        phone: form.phone.trim().replace(/[\s-]/g, ''),
        nickname: form.nickname.trim(),
      })
    }
    const account = authMode.value === 'register' ? form.username.trim() : form.account.trim()
    const tokens = await api.login(account, form.password, 'public')
    setH5Token(tokens.access_token)
    await loadProfile(true)
    loggedIn.value = true
    authForm.value.password = ''
    toast.success(authMode.value === 'register' ? '注册并登录成功' : '登录成功')
    if (redirectTarget.value) {
      window.location.hash = redirectTarget.value.startsWith('/') ? redirectTarget.value : `/${redirectTarget.value}`
    }
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    submitting.value = false
  }
}

async function logout() {
  try {
    await api.logout()
  } catch {
    // 本地清理登录态
  }
  clearH5Session()
  loggedIn.value = false
  toast.success('已退出登录')
}

onMounted(ensureProfile)
</script>

<template>
  <div class="h5-page h5-page--narrow">
    <div v-if="loading" class="h5-card h5-card--pad"><H5Loading :rows="5" /></div>

    <template v-else-if="!loggedIn">
      <section class="h5-card h5-auth-card">
        <div>
          <h1 class="h5-page-title" style="font-size: 20px">{{ authMode === 'login' ? '登录公众账号' : '注册公众账号' }}</h1>
          <p class="h5-page-desc">登录后可记录学习进度、参加答题并提交意见反馈。</p>
        </div>
        <div class="h5-auth-tabs" role="tablist" aria-label="登录方式">
          <button type="button" role="tab" :aria-selected="authMode === 'login'" :class="{ active: authMode === 'login' }" @click="switchMode('login')">登录</button>
          <button type="button" role="tab" :aria-selected="authMode === 'register'" :class="{ active: authMode === 'register' }" @click="switchMode('register')">注册</button>
        </div>
        <div v-if="error" class="h5-form-error" role="alert">
          <UiIcon name="alert" :size="16" /><span>{{ error }}</span>
        </div>
        <form class="h5-form" novalidate @submit.prevent="submitAuth">
          <template v-if="authMode === 'login'">
            <div class="h5-field" :class="{ 'is-invalid': !!fieldErrors.account }">
              <label for="h5-login-account">账号 / 手机号 <span class="h5-field__required">*</span></label>
              <input
                id="h5-login-account"
                v-model.trim="authForm.account"
                class="h5-input"
                placeholder="请输入账号或手机号"
                autocomplete="username"
                maxlength="64"
                aria-required="true"
                :aria-invalid="!!fieldErrors.account"
                @input="clearFieldError('account')"
              />
              <p v-if="fieldErrors.account" class="h5-field__error" role="alert">
                <UiIcon name="alert" :size="13" />{{ fieldErrors.account }}
              </p>
            </div>
          </template>
          <template v-else>
            <div class="h5-field" :class="{ 'is-invalid': !!fieldErrors.username }">
              <label for="h5-reg-username">用户名 <span class="h5-field__required">*</span></label>
              <input
                id="h5-reg-username"
                v-model.trim="authForm.username"
                class="h5-input"
                placeholder="3–32 位字母、数字或下划线"
                autocomplete="username"
                maxlength="32"
                aria-required="true"
                :aria-invalid="!!fieldErrors.username"
                @input="clearFieldError('username')"
              />
              <p v-if="fieldErrors.username" class="h5-field__error" role="alert">
                <UiIcon name="alert" :size="13" />{{ fieldErrors.username }}
              </p>
            </div>
            <div class="h5-field" :class="{ 'is-invalid': !!fieldErrors.phone }">
              <label for="h5-reg-phone">手机号 <span class="h5-field__required">*</span></label>
              <input
                id="h5-reg-phone"
                v-model.trim="authForm.phone"
                class="h5-input"
                type="tel"
                inputmode="tel"
                placeholder="请输入手机号"
                autocomplete="tel"
                maxlength="20"
                aria-required="true"
                :aria-invalid="!!fieldErrors.phone"
                @input="clearFieldError('phone')"
              />
              <p v-if="fieldErrors.phone" class="h5-field__error" role="alert">
                <UiIcon name="alert" :size="13" />{{ fieldErrors.phone }}
              </p>
            </div>
            <div class="h5-field" :class="{ 'is-invalid': !!fieldErrors.nickname }">
              <label for="h5-reg-nickname">昵称（选填）</label>
              <input
                id="h5-reg-nickname"
                v-model.trim="authForm.nickname"
                class="h5-input"
                placeholder="如何称呼您"
                maxlength="64"
                :aria-invalid="!!fieldErrors.nickname"
                @input="clearFieldError('nickname')"
              />
              <p v-if="fieldErrors.nickname" class="h5-field__error" role="alert">
                <UiIcon name="alert" :size="13" />{{ fieldErrors.nickname }}
              </p>
            </div>
          </template>
          <div class="h5-field" :class="{ 'is-invalid': !!fieldErrors.password }">
            <label for="h5-login-password">密码 <span class="h5-field__required">*</span></label>
            <input
              id="h5-login-password"
              v-model="authForm.password"
              class="h5-input"
              type="password"
              :placeholder="authMode === 'register' ? '至少 8 位，包含字母和数字' : '请输入密码'"
              :autocomplete="authMode === 'login' ? 'current-password' : 'new-password'"
              maxlength="128"
              aria-required="true"
              :aria-invalid="!!fieldErrors.password"
              @input="clearFieldError('password')"
            />
            <p v-if="fieldErrors.password" class="h5-field__error" role="alert">
              <UiIcon name="alert" :size="13" />{{ fieldErrors.password }}
            </p>
            <span v-else-if="authMode === 'register'" class="h5-field__hint">至少 8 位，需同时包含字母和数字</span>
          </div>
          <button type="submit" class="h5-btn h5-btn--primary h5-btn--block" :disabled="submitting">
            <UiIcon name="user" :size="16" />{{ submitLabel }}
          </button>
        </form>
      </section>
    </template>

    <template v-else>
      <section class="h5-profile-card">
        <span class="h5-avatar">
          <img v-if="profile?.avatar_url" :src="profile.avatar_url" alt="" />
          <template v-else>{{ initial }}</template>
        </span>
        <div style="min-width: 0">
          <h1 class="h5-profile-card__name">{{ displayName }}</h1>
          <p class="h5-profile-card__sub">{{ profile?.phone || profile?.username || '公众用户' }}</p>
        </div>
      </section>

      <section class="h5-stats-grid">
        <div v-for="item in stats" :key="item.label" class="h5-stat">
          <strong>{{ item.value }}</strong>
          <span>{{ item.label }}</span>
        </div>
      </section>

      <section class="h5-section">
        <div class="h5-list">
          <button
            v-for="menu in menus"
            :key="menu.path"
            type="button"
            class="h5-row"
            @click="navigate(menu.path)"
          >
            <span class="h5-row__icon"><UiIcon :name="menu.icon" :size="19" /></span>
            <span class="h5-row__body">
              <span class="h5-row__title">{{ menu.label }}</span>
              <span class="h5-row__sub">{{ menu.desc }}</span>
            </span>
            <UiIcon name="chevron-right" :size="15" class="h5-row__arrow" />
          </button>
          <button type="button" class="h5-row" style="color: var(--h5-red)" @click="logout">
            <span class="h5-row__icon" style="background: var(--h5-red-soft); color: var(--h5-red)">
              <UiIcon name="logout" :size="19" />
            </span>
            <span class="h5-row__body">
              <span class="h5-row__title" style="color: var(--h5-red)">退出登录</span>
              <span class="h5-row__sub">退出当前公众账号</span>
            </span>
          </button>
        </div>
      </section>
    </template>
  </div>
</template>
