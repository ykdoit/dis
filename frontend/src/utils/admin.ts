export type BadgeTone = 'green' | 'amber' | 'red' | 'blue' | 'gray' | 'violet'

const STATUS_LABELS: Record<string, string> = {
  draft: '草稿',
  pending_review: '待审核',
  published: '已发布',
  rejected: '已驳回',
  offline: '已下架',
  pending: '待处理',
  processing: '处理中',
  resolved: '已解决',
  closed: '已关闭',
  active: '启用',
  disabled: '停用',
  enabled: '启用',
  open: '开放',
  full: '已满',
  success: '成功',
  failed: '失败',
  ended: '已结束',
}

const STATUS_TONES: Record<string, BadgeTone> = {
  published: 'green',
  active: 'green',
  enabled: 'green',
  resolved: 'green',
  open: 'green',
  success: 'green',
  pending_review: 'blue',
  pending: 'amber',
  processing: 'amber',
  draft: 'gray',
  offline: 'gray',
  ended: 'gray',
  rejected: 'red',
  disabled: 'red',
  closed: 'red',
  full: 'red',
  failed: 'red',
}

export function statusLabel(status?: string | null): string {
  if (!status) return '-'
  return STATUS_LABELS[status] || status
}

export function statusTone(status?: string | null): BadgeTone {
  if (!status) return 'gray'
  return STATUS_TONES[status] || 'gray'
}

export function userStatusLabel(status?: string | null): string {
  if (!status) return '-'
  return status === 'active' ? '正常' : status === 'disabled' ? '停用' : statusLabel(status)
}

export function userStatusTone(status?: string | null): BadgeTone {
  return status === 'active' ? 'green' : 'red'
}

const CONTENT_TYPE_LABELS: Record<string, string> = {
  article: '图文',
  case: '历史案例',
  guide: '指南',
  video: '视频',
}

export function contentTypeLabel(type?: string | null): string {
  if (!type) return '-'
  return CONTENT_TYPE_LABELS[type] || type
}

export function questionTypeLabel(type?: string | null): string {
  if (!type) return '-'
  return { single: '单选', multiple: '多选', judge: '判断' }[type] || type
}

export function difficultyLabel(level?: string | null): string {
  if (!level) return '-'
  return { easy: '简单', medium: '中等', hard: '困难' }[level] || level
}

export function questionTypeTone(type?: string | null): BadgeTone {
  const map: Record<string, BadgeTone> = { single: 'blue', multiple: 'violet', judge: 'amber' }
  return map[type || ''] || 'gray'
}

export function difficultyTone(level?: string | null): BadgeTone {
  const map: Record<string, BadgeTone> = { easy: 'green', medium: 'amber', hard: 'red' }
  return map[level || ''] || 'gray'
}

export function userTypeLabel(type?: string | null): string {
  if (!type) return '-'
  return { admin: '后台账号', public: '公众用户' }[type] || type
}

export function userTypeTone(type?: string | null): BadgeTone {
  return type === 'admin' ? 'violet' : 'gray'
}

export function feedbackTypeLabel(type?: string | null): string {
  if (!type) return '-'
  return { suggestion: '建议', bug: '问题', other: '其他', complaint: '投诉', praise: '表扬' }[type] || type
}

export function feedbackTypeTone(type?: string | null): BadgeTone {
  const map: Record<string, BadgeTone> = { suggestion: 'blue', bug: 'red', other: 'gray', complaint: 'amber', praise: 'green' }
  return map[type || ''] || 'gray'
}

export function fileSceneLabel(scene?: string | null): string {
  if (!scene) return '-'
  return {
    content: '内容图片',
    banner: '轮播图',
    cover: '封面',
    video: '视频',
    audio: '音频',
    attachment: '附件',
    feedback: '反馈附件',
    avatar: '头像',
    place: '场所图片',
    other: '其他',
    animation: '动画',
    courseware: '课件',
  }[scene] || scene
}

export function formatDateTime(value?: string | null): string {
  if (!value) return '-'
  const normalized = String(value).replace('T', ' ').replace(/\.\d+.*$/, '').replace(/Z$/, '')
  return normalized.slice(0, 16) || '-'
}

export function formatBytes(bytes?: number | null): string {
  const size = Number(bytes || 0)
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / 1024 / 1024).toFixed(1)} MB`
}

export function formatJson(value: unknown): string {
  if (value === null || value === undefined) return '-'
  if (typeof value === 'string') return value
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}
