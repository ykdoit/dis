<script setup lang="ts">
withDefaults(
  defineProps<{
    label: string
    required?: boolean
    hint?: string
    error?: string
    span?: boolean
    as?: 'label' | 'div'
  }>(),
  { required: false, span: false, as: 'label' },
)
</script>

<template>
  <component :is="as" class="ui-field" :class="{ 'ui-field--span': span }">
    <span class="ui-field__label">
      {{ label }}
      <em v-if="required" class="ui-field__required" aria-hidden="true">*</em>
    </span>
    <slot />
    <span v-if="error" class="ui-field__error">{{ error }}</span>
    <span v-else-if="hint" class="ui-field__hint">{{ hint }}</span>
  </component>
</template>
