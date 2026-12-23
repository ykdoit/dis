<script setup lang="ts">
import { onBeforeUnmount, watch } from 'vue'
import UiIcon from './UiIcon.vue'

const props = withDefaults(
  defineProps<{
    modelValue: boolean
    title: string
    description?: string
    size?: 'md' | 'lg'
  }>(),
  { size: 'md' },
)

const emit = defineEmits<{ (e: 'update:modelValue', value: boolean): void }>()

function close() {
  emit('update:modelValue', false)
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape' && props.modelValue) close()
}

function bindBody(open: boolean) {
  if (typeof document === 'undefined') return
  document.body.style.overflow = open ? 'hidden' : ''
  if (open) window.addEventListener('keydown', onKeydown)
  else window.removeEventListener('keydown', onKeydown)
}

watch(
  () => props.modelValue,
  (open) => bindBody(open),
)

onBeforeUnmount(() => {
  if (typeof document !== 'undefined') document.body.style.overflow = ''
  window.removeEventListener('keydown', onKeydown)
})
</script>

<template>
  <Teleport to="body">
    <Transition name="ui-fade">
      <div v-if="modelValue" class="ui-overlay ui-overlay--drawer" @click.self="close">
        <aside
          class="ui-drawer-panel"
          :class="{ 'ui-drawer-panel--wide': size === 'lg' }"
          role="dialog"
          aria-modal="true"
          :aria-label="title"
        >
          <header class="ui-drawer-head">
            <div class="ui-drawer-heading">
              <h2>{{ title }}</h2>
              <p v-if="description">{{ description }}</p>
            </div>
            <button type="button" class="ui-icon-btn" aria-label="关闭" @click="close">
              <UiIcon name="close" :size="18" />
            </button>
          </header>
          <div class="ui-drawer-body">
            <slot />
          </div>
          <footer v-if="$slots.footer" class="ui-drawer-foot">
            <slot name="footer" />
          </footer>
        </aside>
      </div>
    </Transition>
  </Teleport>
</template>
