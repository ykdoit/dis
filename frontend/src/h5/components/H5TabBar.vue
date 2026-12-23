<script setup lang="ts">
import UiIcon from '../../components/ui/UiIcon.vue'
import { navigate } from '../router'

const props = defineProps<{ activeTab: string }>()

const items = [
  { key: 'home', label: '首页', icon: 'home', path: '/home' },
  { key: 'contents', label: '科普', icon: 'book', path: '/contents' },
  { key: 'places', label: '场所', icon: 'pin', path: '/places' },
  { key: 'quiz', label: '答题', icon: 'clipboard', path: '/quiz' },
  { key: 'profile', label: '我的', icon: 'user', path: '/profile' },
]
</script>

<template>
  <nav class="h5-tabbar" aria-label="底部导航">
    <button
      v-for="item in items"
      :key="item.key"
      type="button"
      class="h5-tabbar__item"
      :class="{ active: props.activeTab === item.key }"
      @click="navigate(item.path)"
    >
      <span class="h5-tabbar__icon"><UiIcon :name="item.icon" :size="20" /></span>
      <span>{{ item.label }}</span>
    </button>
  </nav>
</template>
