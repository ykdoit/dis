import { reactive } from 'vue'

export type ToastType = 'success' | 'error' | 'info' | 'warning'

export interface ToastItem {
  id: number
  type: ToastType
  message: string
}

export const toastState = reactive<{ items: ToastItem[] }>({ items: [] })

let seq = 0

export function dismissToast(id: number) {
  const index = toastState.items.findIndex((item) => item.id === id)
  if (index >= 0) toastState.items.splice(index, 1)
}

export function showToast(type: ToastType, message: string, timeout = 3600) {
  const id = ++seq
  toastState.items.push({ id, type, message })
  if (timeout > 0) {
    window.setTimeout(() => dismissToast(id), timeout)
  }
}

export const toast = {
  success: (message: string) => showToast('success', message),
  error: (message: string) => showToast('error', message),
  warning: (message: string) => showToast('warning', message),
  info: (message: string) => showToast('info', message),
}
