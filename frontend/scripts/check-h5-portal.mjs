// 公众端 H5 覆盖检查：node scripts/check-h5-portal.mjs
import fs from 'node:fs'
import path from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const read = (rel) => fs.readFileSync(path.join(root, rel), 'utf8')

const failures = []

const requiredViews = [
  'src/h5/H5App.vue',
  'src/h5/router.ts',
  'src/h5/views/HomeView.vue',
  'src/h5/views/ContentsView.vue',
  'src/h5/views/ContentDetailView.vue',
  'src/h5/views/GuidesView.vue',
  'src/h5/views/GuideDetailView.vue',
  'src/h5/views/SuppliesView.vue',
  'src/h5/views/PlacesView.vue',
  'src/h5/views/PlaceDetailView.vue',
  'src/h5/views/QuizListView.vue',
  'src/h5/views/QuizPlayView.vue',
  'src/h5/views/QuizRecordsView.vue',
  'src/h5/views/NewsView.vue',
  'src/h5/views/ActivitiesView.vue',
  'src/h5/views/ActivityDetailView.vue',
  'src/h5/views/ProfileView.vue',
  'src/h5/views/ProfileEditView.vue',
  'src/h5/views/LearningRecordsView.vue',
  'src/h5/views/FeedbackView.vue',
]

for (const file of requiredViews) {
  if (!fs.existsSync(path.join(root, file))) failures.push(`缺少 H5 文件 ${file}`)
}

const app = read('src/h5/H5App.vue')
for (const view of requiredViews.filter((file) => file.endsWith('View.vue'))) {
  const name = path.basename(view, '.vue')
  if (!app.includes(name)) failures.push(`H5App 未接入 ${name}`)
}

const viewsWithFeedback = requiredViews.filter((file) => file.endsWith('View.vue'))
for (const file of viewsWithFeedback) {
  const source = read(file)
  if (!/error/.test(source)) failures.push(`${file} 缺少错误反馈`)
  if (!/loading|Loading|Skeleton/.test(source)) failures.push(`${file} 缺少加载态`)
}

const client = read('src/api/client.ts')
const publicApis = [
  'publicHome',
  'publicContents',
  'publicContent',
  'searchPublic',
  'publicDisasters',
  'publicCategories',
  'publicGuides',
  'publicGuide',
  'publicSupplies',
  'publicPlaces',
  'publicPlace',
  'publicPlaceRoute',
  'publicActivities',
  'publicActivity',
  'publicNews',
  'publicPromoColumns',
  'quizActivities',
  'quizActivity',
  'submitAttempt',
  'quizAttempt',
  'quizRecords',
  'publicLearningRecords',
  'submitLearningRecord',
  'profile',
  'updateProfile',
  'publicFeedbackList',
  'submitFeedback',
  'trackAccess',
  'trackPromotion',
]
for (const token of publicApis) {
  if (!client.includes(`${token}:`)) failures.push(`client.ts 缺少公众端接口 ${token}`)
}

const checks = [
  ['HomeView.vue', ['publicHome', 'publicNews', 'publicPromoColumns']],
  ['ContentsView.vue', ['publicContents', 'publicCases', 'publicDisasters', 'publicCategories']],
  ['ContentDetailView.vue', ['publicContent', 'submitLearningRecord', 'publicLearningRecords']],
  ['GuidesView.vue', ['publicGuides', 'publicDisasters']],
  ['GuideDetailView.vue', ['publicGuide']],
  ['SuppliesView.vue', ['publicSupplies', 'publicDisasters']],
  ['PlacesView.vue', ['publicPlaces', 'publicDisasters']],
  ['PlaceDetailView.vue', ['publicPlace', 'publicPlaceRoute']],
  ['QuizListView.vue', ['quizActivities']],
  ['QuizPlayView.vue', ['quizActivity', 'submitAttempt', 'quizRecords']],
  ['QuizRecordsView.vue', ['quizRecords', 'quizAttempt']],
  ['NewsView.vue', ['publicNews']],
  ['ActivitiesView.vue', ['publicActivities']],
  ['ActivityDetailView.vue', ['publicActivity']],
  ['ProfileView.vue', ['login', 'register', 'logout', 'profile']],
  ['ProfileEditView.vue', ['updateProfile']],
  ['LearningRecordsView.vue', ['publicLearningRecords']],
  ['FeedbackView.vue', ['submitFeedback', 'publicFeedbackList']],
]
for (const [view, tokens] of checks) {
  const source = read(`src/h5/views/${view}`)
  for (const token of tokens) {
    if (!source.includes(token)) failures.push(`${view} 未接入 ${token}`)
  }
}

if (failures.length) {
  console.error('H5_PORTAL_FAIL:')
  for (const failure of failures) console.error(`- ${failure}`)
  process.exit(1)
}
console.log('H5_PORTAL_OK')
