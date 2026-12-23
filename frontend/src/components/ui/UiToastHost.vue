<script setup lang="ts">
import { dismissToast, toastState, type ToastType } from '../../composables/useToast'
import UiIcon from './UiIcon.vue'

const ICON_BY_TYPE: Record<ToastType, string> = {
  success: 'check',
  error: 'alert',
  warning: 'alert',
  info: 'info',
}
</script>

<template>
  <Teleport to="body">
    <div class="ui-toast-stack" aria-live="polite">
      <TransitionGroup name="ui-toast">
        <div v-for="item in toastState.items" :key="item.id" class="ui-toast" :class="`ui-toast--${item.type}`">
          <UiIcon :name="ICON_BY_TYPE[item.type]" :size="18" />
          <span class="ui-toast__msg">{{ item.message }}</span>
          <button type="button" class="ui-toast__close" aria-label="关闭" @click="dismissToast(item.id)">
            <UiIcon name="close" :size="14" />
          </button>
        </div>
      </TransitionGroup>
    </div>
  </Teleport>
</template>
