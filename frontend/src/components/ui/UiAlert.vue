<script setup lang="ts">
import { computed } from 'vue'
import UiIcon from './UiIcon.vue'

const props = withDefaults(
  defineProps<{
    tone?: 'info' | 'success' | 'warning' | 'danger'
  }>(),
  { tone: 'info' },
)

const iconName = computed(() => {
  if (props.tone === 'success') return 'check'
  if (props.tone === 'danger' || props.tone === 'warning') return 'alert'
  return 'info'
})
</script>

<template>
  <div class="ui-alert" :class="`ui-alert--${tone}`" role="alert">
    <UiIcon :name="iconName" :size="16" />
    <div class="ui-alert__body"><slot /></div>
  </div>
</template>
