<script setup lang="ts">
import { onBeforeUnmount, watch } from 'vue'
import UiIcon from '../../components/ui/UiIcon.vue'

const props = defineProps<{
  modelValue: boolean
  title?: string
}>()

const emit = defineEmits<{ (e: 'update:modelValue', value: boolean): void }>()

function close() {
  emit('update:modelValue', false)
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape' && props.modelValue) close()
}

watch(
  () => props.modelValue,
  (open) => {
    if (typeof document === 'undefined') return
    document.body.style.overflow = open ? 'hidden' : ''
    if (open) window.addEventListener('keydown', onKeydown)
    else window.removeEventListener('keydown', onKeydown)
  },
)

onBeforeUnmount(() => {
  if (typeof document !== 'undefined') document.body.style.overflow = ''
  window.removeEventListener('keydown', onKeydown)
})
</script>

<template>
  <Teleport to="body">
    <div v-if="modelValue" class="h5-sheet-overlay" @click.self="close">
      <section class="h5-sheet h5-sheet--open" role="dialog" aria-modal="true" :aria-label="title || '详情'">
        <header class="h5-sheet__head">
          <h2>{{ title }}</h2>
          <button type="button" class="h5-sheet__close" aria-label="关闭" @click="close">
            <UiIcon name="close" :size="16" />
          </button>
        </header>
        <div class="h5-sheet__body">
          <slot />
        </div>
      </section>
    </div>
  </Teleport>
</template>
