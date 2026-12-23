<script setup lang="ts">
import UiIcon from './UiIcon.vue'

withDefaults(
  defineProps<{
    title?: string
    description?: string
    icon?: string
  }>(),
  { title: '暂无数据', icon: 'folder' },
)
</script>

<template>
  <div class="ui-empty">
    <span class="ui-empty__icon"><UiIcon :name="icon" :size="26" :stroke-width="1.5" /></span>
    <strong class="ui-empty__title">{{ title }}</strong>
    <p v-if="description" class="ui-empty__desc">{{ description }}</p>
    <div v-if="$slots.default" class="ui-empty__actions"><slot /></div>
  </div>
</template>
