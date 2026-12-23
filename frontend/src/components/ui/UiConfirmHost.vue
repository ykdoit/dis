<script setup lang="ts">
import { onBeforeUnmount, onMounted } from 'vue'
import { confirmState, settleConfirm } from '../../composables/useConfirm'
import UiIcon from './UiIcon.vue'
import UiButton from './UiButton.vue'

function onKeydown(event: KeyboardEvent) {
  if (confirmState.open && event.key === 'Escape') settleConfirm(false)
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <Teleport to="body">
    <Transition name="ui-fade">
      <div v-if="confirmState.open" class="ui-overlay ui-overlay--modal" @click.self="settleConfirm(false)">
        <div class="ui-modal-panel ui-confirm-panel" role="alertdialog" aria-modal="true" :aria-label="confirmState.title">
          <div class="ui-confirm-icon" :class="{ 'is-danger': confirmState.tone === 'danger' }">
            <UiIcon :name="confirmState.tone === 'danger' ? 'alert' : 'info'" :size="22" />
          </div>
          <h2>{{ confirmState.title }}</h2>
          <p>{{ confirmState.message }}</p>
          <div class="ui-confirm-actions">
            <UiButton @click="settleConfirm(false)">{{ confirmState.cancelText }}</UiButton>
            <UiButton :variant="confirmState.tone === 'danger' ? 'danger' : 'primary'" @click="settleConfirm(true)">
              {{ confirmState.confirmText }}
            </UiButton>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>
