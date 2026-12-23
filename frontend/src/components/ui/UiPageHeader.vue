<script setup lang="ts">
defineProps<{
  title: string
  description?: string
}>()
</script>

<template>
  <header class="ui-page-head">
    <div class="ui-page-heading">
      <h1 class="ui-page-title">{{ title }}</h1>
      <p v-if="description" class="ui-page-desc">{{ description }}</p>
    </div>
    <div v-if="$slots.actions" class="ui-page-actions">
      <slot name="actions" />
    </div>
  </header>
</template>
