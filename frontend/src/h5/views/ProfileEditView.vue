<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { api } from '../../api/client'
import UiIcon from '../../components/ui/UiIcon.vue'
import H5Empty from '../components/H5Empty.vue'
import H5Loading from '../components/H5Loading.vue'
import { h5Auth, isLoggedIn, loadProfile } from '../auth'
import { goBack, navigate } from '../router'
import { toast } from '../../composables/useToast'

const loggedIn = ref(isLoggedIn())
const loading = ref(true)
const submitting = ref(false)
const error = ref('')
const fieldErrors = reactive<Record<string, string>>({})
const form = ref({ nickname: '', avatar_url: '' })

function clearFieldError(field: string) {
  if (fieldErrors[field]) delete fieldErrors[field]
  if (error.value) error.value = ''
}

const profile = computed(() => h5Auth.profile)

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await loadProfile(true)
    if (!data) {
      loggedIn.value = false
      return
    }
    form.value = { nickname: data.nickname || '', avatar_url: data.avatar_url || '' }
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
}

async function save() {
  error.value = ''
  const nickname = form.value.nickname.trim()
  if (!nickname) {
    fieldErrors.nickname = '请输入昵称'
  } else if (nickname.length > 64) {
    fieldErrors.nickname = '昵称不能超过 64 个字符'
  } else {
    delete fieldErrors.nickname
  }
  if (fieldErrors.nickname) {
    await nextTick()
    const el = document.getElementById('h5-edit-nickname')
    if (el) {
      el.focus()
      el.scrollIntoView({ block: 'center', behavior: 'smooth' })
    }
    return
  }
  submitting.value = true
  try {
    const updated = await api.updateProfile({
      nickname: form.value.nickname.trim(),
      avatar_url: form.value.avatar_url.trim(),
    })
    h5Auth.profile = updated
    toast.success('资料已保存')
    goBack('/profile')
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
    toast.error(error.value)
  } finally {
    submitting.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="h5-page h5-page--narrow">
    <button type="button" class="h5-back" @click="goBack('/profile')">
      <UiIcon name="arrow-left" :size="16" />返回个人中心
    </button>

    <div v-if="loading" class="h5-card h5-card--pad"><H5Loading :rows="4" /></div>
    <div v-else-if="!loggedIn" class="h5-card">
      <H5Empty title="请先登录" description="登录后可编辑个人资料。" icon="user">
        <button type="button" class="h5-btn h5-btn--primary h5-btn--sm" @click="navigate('/profile', { redirect: '/profile/edit' })">
          去登录
        </button>
      </H5Empty>
    </div>
    <section v-else class="h5-card h5-card--pad">
      <h1 class="h5-page-title" style="font-size: 18px; margin-bottom: 4px">编辑资料</h1>
      <p class="h5-page-desc" style="margin-bottom: 14px">修改展示在个人中心的昵称与头像。</p>
      <div v-if="error" class="h5-form-error" style="margin-bottom: 12px" role="alert">
        <UiIcon name="alert" :size="16" /><span>{{ error }}</span>
      </div>
      <form class="h5-form" novalidate @submit.prevent="save">
        <div class="h5-field" :class="{ 'is-invalid': !!fieldErrors.nickname }">
          <label for="h5-edit-nickname">昵称 <span class="h5-field__required">*</span></label>
          <input
            id="h5-edit-nickname"
            v-model="form.nickname"
            class="h5-input"
            placeholder="请输入昵称"
            maxlength="64"
            aria-required="true"
            :aria-invalid="!!fieldErrors.nickname"
            @input="clearFieldError('nickname')"
          />
          <p v-if="fieldErrors.nickname" class="h5-field__error" role="alert">
            <UiIcon name="alert" :size="13" />{{ fieldErrors.nickname }}
          </p>
        </div>
        <div class="h5-field">
          <label for="h5-edit-avatar">头像 URL（选填）</label>
          <input id="h5-edit-avatar" v-model="form.avatar_url" class="h5-input" placeholder="https://..." maxlength="255" @input="clearFieldError('avatar_url')" />
          <span class="h5-form-hint">当前账号：{{ profile?.username }} · {{ profile?.phone || '未绑定手机号' }}</span>
        </div>
        <button type="submit" class="h5-btn h5-btn--primary h5-btn--block" :disabled="submitting">
          <UiIcon name="save" :size="16" />{{ submitting ? '保存中…' : '保存资料' }}
        </button>
      </form>
    </section>
  </div>
</template>
