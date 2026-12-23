<script setup lang="ts">
import { computed } from 'vue'
import UiButton from './UiButton.vue'

const props = withDefaults(
  defineProps<{
    page: number
    pageSize?: number
    total: number
  }>(),
  { pageSize: 10 },
)

const emit = defineEmits<{ (e: 'update:page', value: number): void }>()

const totalPages = computed(() => Math.max(1, Math.ceil((props.total || 0) / Math.max(props.pageSize, 1))))

function go(next: number) {
  if (next < 1 || next > totalPages.value || next === props.page) return
  emit('update:page', next)
}
</script>

<template>
  <div class="ui-pagination">
    <span class="ui-pagination__info">共 {{ total }} 条 · 第 {{ page }} / {{ totalPages }} 页</span>
    <div class="ui-pagination__actions">
      <UiButton size="sm" variant="ghost" icon="chevron-left" :disabled="page <= 1" @click="go(page - 1)">上一页</UiButton>
      <UiButton size="sm" variant="ghost" :disabled="page >= totalPages" @click="go(page + 1)">下一页</UiButton>
    </div>
  </div>
</template>
