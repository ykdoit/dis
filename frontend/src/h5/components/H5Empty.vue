<script setup lang="ts">
import UiIcon from '../../components/ui/UiIcon.vue'

withDefaults(
  defineProps<{
    title?: string
    description?: string
    icon?: string
  }>(),
  { title: '暂无内容', icon: 'folder' },
)
</script>

<template>
  <div class="h5-empty">
    <span class="h5-empty__icon"><UiIcon :name="icon" :size="24" :stroke-width="1.6" /></span>
    <strong>{{ title }}</strong>
    <p v-if="description">{{ description }}</p>
    <div v-if="$slots.default"><slot /></div>
  </div>
</template>
