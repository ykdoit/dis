export function newsCategoryLabel(category?: string | null): string {
  if (!category) return '公告'
  const map: Record<string, string> = {
    notice: '通知公告',
    news: '科普动态',
    activity: '活动资讯',
  }
  return map[category] || category
}

export function formatClock(seconds?: number | null): string {
  const value = Math.max(0, Math.round(Number(seconds || 0)))
  const minutes = Math.floor(value / 60)
  const rest = value % 60
  return `${String(minutes).padStart(2, '0')}:${String(rest).padStart(2, '0')}`
}

export function formatDuration(seconds?: number | null): string {
  const value = Math.max(0, Math.round(Number(seconds || 0)))
  if (value < 60) return `${value} 秒`
  const minutes = Math.floor(value / 60)
  if (minutes < 60) return `${minutes} 分钟`
  const hours = Math.floor(minutes / 60)
  const rest = minutes % 60
  return rest ? `${hours} 小时 ${rest} 分钟` : `${hours} 小时`
}
