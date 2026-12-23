<script setup lang="ts">
import UiIcon from './UiIcon.vue'

const props = withDefaults(
  defineProps<{
    variant?: 'primary' | 'secondary' | 'ghost' | 'danger' | 'subtle'
    size?: 'sm' | 'md'
    icon?: string
    loading?: boolean
    disabled?: boolean
    type?: 'button' | 'submit' | 'reset'
  }>(),
  { variant: 'secondary', size: 'md', type: 'button' },
)
</script>

<template>
  <button
    :type="props.type"
    class="ui-btn"
    :class="[`ui-btn--${props.variant}`, `ui-btn--${props.size}`, { 'is-loading': props.loading }]"
    :disabled="props.disabled || props.loading"
  >
    <span v-if="props.loading" class="ui-btn__spinner" aria-hidden="true" />
    <UiIcon v-else-if="props.icon" :name="props.icon" :size="props.size === 'sm' ? 14 : 16" />
    <span v-if="$slots.default" class="ui-btn__label"><slot /></span>
  </button>
</template>
