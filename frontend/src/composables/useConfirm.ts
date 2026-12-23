import { reactive } from 'vue'

export interface ConfirmOptions {
  title?: string
  message: string
  confirmText?: string
  cancelText?: string
  tone?: 'danger' | 'primary'
}

interface ConfirmState {
  open: boolean
  title: string
  message: string
  confirmText: string
  cancelText: string
  tone: 'danger' | 'primary'
  resolve: ((value: boolean) => void) | null
}

export const confirmState = reactive<ConfirmState>({
  open: false,
  title: '请确认',
  message: '',
  confirmText: '确认',
  cancelText: '取消',
  tone: 'danger',
  resolve: null,
})

export function confirmDialog(options: ConfirmOptions | string): Promise<boolean> {
  const opts: ConfirmOptions = typeof options === 'string' ? { message: options } : options
  return new Promise((resolve) => {
    confirmState.open = true
    confirmState.title = opts.title || '请确认'
    confirmState.message = opts.message
    confirmState.confirmText = opts.confirmText || '确认'
    confirmState.cancelText = opts.cancelText || '取消'
    confirmState.tone = opts.tone || 'danger'
    confirmState.resolve = resolve
  })
}

export function settleConfirm(result: boolean) {
  const resolver = confirmState.resolve
  confirmState.open = false
  confirmState.resolve = null
  if (resolver) resolver(result)
}
