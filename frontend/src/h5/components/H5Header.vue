<script setup lang="ts">
import { computed } from 'vue'
import UiIcon from '../../components/ui/UiIcon.vue'
import { h5Auth } from '../auth'
import { navigate } from '../router'

const props = defineProps<{ activeTab: string }>()

const navItems = [
  { key: 'home', label: '首页', path: '/home' },
  { key: 'contents', label: '科普', path: '/contents' },
  { key: 'places', label: '场所', path: '/places' },
  { key: 'quiz', label: '答题', path: '/quiz' },
  { key: 'profile', label: '我的', path: '/profile' },
]

const displayName = computed(() => h5Auth.profile?.nickname || h5Auth.profile?.username || '登录 / 注册')
const initial = computed(() => displayName.value.slice(0, 1).toUpperCase())
const profileLoading = computed(() => !h5Auth.ready)
</script>

<template>
  <header class="h5-header">
    <div class="h5-header__inner">
      <button type="button" class="h5-brand" aria-label="返回首页" @click="navigate('/home')">
        <span class="h5-brand-mark"><UiIcon name="shield" :size="20" /></span>
        <span>
          <span class="h5-brand-name">自然灾害公众科普</span>
          <span class="h5-brand-sub">防灾减灾 · 守护生命</span>
        </span>
      </button>

      <nav class="h5-top-nav" aria-label="主导航">
        <button
          v-for="item in navItems"
          :key="item.key"
          type="button"
          :class="{ active: props.activeTab === item.key }"
          @click="navigate(item.path)"
        >
          {{ item.label }}
        </button>
      </nav>

      <div class="h5-header-right">
        <div v-if="profileLoading" class="h5-user-btn h5-user-btn--loading" aria-label="加载用户信息">
          <span class="h5-user-btn__avatar"><span class="h5-skeleton" style="width: 26px; height: 26px; border-radius: 50%" /></span>
          <span class="h5-skeleton" style="width: 54px; height: 12px" />
        </div>
        <button v-else type="button" class="h5-user-btn" @click="navigate('/profile')">
          <span class="h5-user-btn__avatar">
            <img v-if="h5Auth.profile?.avatar_url" :src="h5Auth.profile.avatar_url" alt="" />
            <template v-else>{{ initial }}</template>
          </span>
          <span>{{ displayName }}</span>
        </button>
      </div>
    </div>
  </header>
</template>
