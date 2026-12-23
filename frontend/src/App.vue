<script setup lang="ts">
import { onMounted } from 'vue'
import H5App from './h5/H5App.vue'

onMounted(() => {
  // 兼容旧链接：管理后台、推演工作台分别使用独立入口
  const hash = window.location.hash.replace(/^#\/?/, '')
  if (hash.startsWith('admin')) window.location.replace(`/admin.html${window.location.search}`)
  else if (hash.startsWith('workspace')) window.location.replace(`/workspace.html${window.location.search}`)
})
</script>

<template>
  <H5App />
</template>
