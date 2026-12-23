<script setup lang="ts">
import type { BadgeTone } from '../../utils/admin'

withDefaults(
  defineProps<{
    tone?: BadgeTone
    dot?: boolean
  }>(),
  { tone: 'gray', dot: false },
)
</script>

<template>
  <span class="ui-badge" :class="`ui-badge--${tone}`">
    <i v-if="dot" class="ui-badge__dot" aria-hidden="true" />
    <slot />
  </span>
</template>
