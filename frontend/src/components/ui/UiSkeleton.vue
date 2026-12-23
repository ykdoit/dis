<script setup lang="ts">
withDefaults(defineProps<{ rows?: number }>(), { rows: 4 })
</script>

<template>
  <div class="ui-skeleton" aria-label="加载中">
    <div v-for="index in rows" :key="index" class="ui-skeleton__row">
      <span class="ui-skeleton__bar ui-skeleton__bar--w1" />
      <span class="ui-skeleton__bar ui-skeleton__bar--w2" />
      <span class="ui-skeleton__bar ui-skeleton__bar--w3" />
    </div>
  </div>
</template>
