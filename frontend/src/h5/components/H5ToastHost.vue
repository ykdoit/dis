<script setup lang="ts">
import { dismissToast, toastState, type ToastType } from '../../composables/useToast'
import UiIcon from '../../components/ui/UiIcon.vue'

const ICON_BY_TYPE: Record<ToastType, string> = {
  success: 'check',
  error: 'alert',
  warning: 'alert',
  info: 'info',
}
</script>

<template>
  <Teleport to="body">
    <div class="h5-toast-stack" aria-live="polite">
      <TransitionGroup name="h5-toast">
        <div v-for="item in toastState.items" :key="item.id" class="h5-toast" :class="`is-${item.type}`">
          <UiIcon :name="ICON_BY_TYPE[item.type]" :size="17" />
          <span class="h5-toast__msg">{{ item.message }}</span>
          <button type="button" class="h5-toast__close" aria-label="关闭" @click="dismissToast(item.id)">
            <UiIcon name="close" :size="13" />
          </button>
        </div>
      </TransitionGroup>
    </div>
  </Teleport>
</template>
