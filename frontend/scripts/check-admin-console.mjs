// 管理后台前端覆盖检查：node scripts/check-admin-console.mjs
import fs from 'node:fs'
import path from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const read = (rel) => fs.readFileSync(path.join(root, rel), 'utf8')

const consoleFile = read('src/views/AdminConsole.vue')
const requiredPanels = [
  ['AdminTaxonomyContent.vue', '科普内容'],
  ['AdminContentPanel.vue', '内容运营'],
  ['AdminMediaPanel.vue', '媒体库'],
  ['AdminPlacesPanel.vue', '科普场所'],
  ['AdminQuizPanel.vue', '答题题库'],
  ['AdminGrowthPanel.vue', '用户与反馈'],
  ['AdminStatsPanel.vue', '数据看板'],
  ['AdminSystemPanel.vue', '系统管理'],
]

const failures = []
for (const [panel, label] of requiredPanels) {
  const rel = `src/components/${panel}`
  if (!consoleFile.includes(panel)) failures.push(`AdminConsole 未接入 ${label} (${panel})`)
  if (!fs.existsSync(path.join(root, rel))) {
    failures.push(`缺少组件 ${rel}`)
    continue
  }
  const source = read(rel)
  if (!/api\.\w+\(/.test(source)) failures.push(`${panel} 未接入真实 API`)
  if (!/error/.test(source)) failures.push(`${panel} 缺少错误反馈`)
  if (!/loading/.test(source)) failures.push(`${panel} 缺少加载态`)
}

const consoleRequired = ['hasPermission', 'visibleTabs', 'permissions', 'admin', 'sendSmsCode', 'smsLogin']
for (const token of consoleRequired) {
  if (!consoleFile.includes(token)) failures.push(`AdminConsole 缺少权限控制标记: ${token}`)
}

const panelsWithConfirm = ['AdminTaxonomyContent.vue', 'AdminContentPanel.vue', 'AdminMediaPanel.vue', 'AdminPlacesPanel.vue', 'AdminQuizPanel.vue', 'AdminGrowthPanel.vue', 'AdminSystemPanel.vue']
for (const panel of panelsWithConfirm) {
  const source = read(`src/components/${panel}`)
  if (!source.includes('confirm')) failures.push(`${panel} 缺少危险操作确认`)
}

const listPanels = panelsWithConfirm
for (const panel of listPanels) {
  const source = read(`src/components/${panel}`)
  if (!/page|pagination|Page/.test(source)) failures.push(`${panel} 缺少分页`)
  if (!/keyword|filter|search/.test(source)) failures.push(`${panel} 缺少搜索或筛选`)
}

const taxonomy = read('src/components/AdminTaxonomyContent.vue')
for (const token of ['adminDisasters', 'adminCategories', 'adminContents', 'createContent', 'updateContent', 'submitContentReview', 'reviewContent', 'deleteContent']) {
  if (!taxonomy.includes(token)) failures.push(`AdminTaxonomyContent 缺少内容管理能力 ${token}`)
}

const stats = read('src/components/AdminStatsPanel.vue')
for (const token of ['statisticsOverview', 'statisticsContents', 'statisticsQuiz', 'statisticsPlaces', 'statisticsAccess', 'promotionStats', 'exportStatistics']) {
  if (!stats.includes(token)) failures.push(`AdminStatsPanel 缺少统计接口 ${token}`)
}

const system = read('src/components/AdminSystemPanel.vue')
for (const token of ['adminUserDetail', 'adminRoles', 'adminMenus', 'adminConfigs', 'adminDicts', 'shareConfig', 'updateShareConfig', 'operationLogs', 'loginLogs', 'setUserStatus']) {
  if (!system.includes(token)) failures.push(`AdminSystemPanel 缺少系统管理能力 ${token}`)
}
const growth = read('src/components/AdminGrowthPanel.vue')
for (const token of ['adminFeedbacks', 'adminFeedbackDetail', 'handleFeedback', 'adminPointRules', 'adminBadges', 'adminLearningRecords']) {
  if (!growth.includes(token)) failures.push(`AdminGrowthPanel 缺少用户反馈与成长能力 ${token}`)
}

if (failures.length) {
  console.error('ADMIN_CONSOLE_FAIL:')
  for (const failure of failures) console.error(`- ${failure}`)
  process.exit(1)
}
console.log('ADMIN_CONSOLE_OK')
