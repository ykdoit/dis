<script setup lang="ts">
withDefaults(defineProps<{ rows?: number; cover?: boolean }>(), { rows: 3, cover: false })
</script>

<template>
  <div class="h5-loading" aria-label="加载中">
    <div v-if="cover" class="h5-skeleton h5-skeleton--cover" />
    <template v-for="index in rows" :key="index">
      <div class="h5-skeleton" :style="{ width: index === rows ? '68%' : index === 1 ? '88%' : '100%' }" />
      <div v-if="index === 1" class="h5-skeleton h5-skeleton--sm" />
    </template>
  </div>
</template>
