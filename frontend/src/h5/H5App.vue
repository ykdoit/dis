<script setup lang="ts">
import { computed, onMounted, watch } from 'vue'
import { api } from '../api/client'
import H5Header from './components/H5Header.vue'
import H5TabBar from './components/H5TabBar.vue'
import H5ToastHost from './components/H5ToastHost.vue'
import HomeView from './views/HomeView.vue'
import ContentsView from './views/ContentsView.vue'
import ContentDetailView from './views/ContentDetailView.vue'
import GuidesView from './views/GuidesView.vue'
import GuideDetailView from './views/GuideDetailView.vue'
import SuppliesView from './views/SuppliesView.vue'
import PlacesView from './views/PlacesView.vue'
import PlaceDetailView from './views/PlaceDetailView.vue'
import QuizListView from './views/QuizListView.vue'
import QuizPlayView from './views/QuizPlayView.vue'
import QuizRecordsView from './views/QuizRecordsView.vue'
import NewsView from './views/NewsView.vue'
import ActivitiesView from './views/ActivitiesView.vue'
import ActivityDetailView from './views/ActivityDetailView.vue'
import ProfileView from './views/ProfileView.vue'
import ProfileEditView from './views/ProfileEditView.vue'
import LearningRecordsView from './views/LearningRecordsView.vue'
import FeedbackView from './views/FeedbackView.vue'
import { loadProfile } from './auth'
import { h5Route, initRouter } from './router'

initRouter()

const activeTab = computed(() => {
  const name = h5Route.name
  if (name === 'home') return 'home'
  if (name === 'places' || name === 'place-detail') return 'places'
  if (name === 'quiz' || name === 'quiz-play' || name === 'quiz-records') return 'quiz'
  if (name === 'profile' || name === 'profile-edit' || name === 'learning-records' || name === 'feedback') return 'profile'
  return 'contents'
})

function trackAccess() {
  api.trackAccess({ path: h5Route.path, page: h5Route.name, source: 'h5' }).catch(() => undefined)
}

watch(
  () => h5Route.name,
  () => trackAccess(),
  { immediate: true },
)

onMounted(() => {
  loadProfile()
})
</script>

<template>
  <div class="h5-app">
    <H5Header :active-tab="activeTab" />
    <main class="h5-main">
      <HomeView v-if="h5Route.name === 'home'" />
      <ContentsView v-else-if="h5Route.name === 'contents'" key="contents" mode="all" />
      <ContentsView v-else-if="h5Route.name === 'cases'" key="cases" mode="case" />
      <ContentDetailView
        v-else-if="h5Route.name === 'content-detail'"
        :key="h5Route.fullPath"
        :id="h5Route.params.id"
        :from="h5Route.params.from"
      />
      <GuidesView v-else-if="h5Route.name === 'guides'" />
      <GuideDetailView v-else-if="h5Route.name === 'guide-detail'" :key="h5Route.fullPath" :id="h5Route.params.id" />
      <SuppliesView v-else-if="h5Route.name === 'supplies'" />
      <PlacesView v-else-if="h5Route.name === 'places'" />
      <PlaceDetailView
        v-else-if="h5Route.name === 'place-detail'"
        :key="h5Route.fullPath"
        :id="h5Route.params.id"
        :lat="h5Route.query.lat"
        :lng="h5Route.query.lng"
      />
      <QuizListView v-else-if="h5Route.name === 'quiz'" />
      <QuizPlayView v-else-if="h5Route.name === 'quiz-play'" :key="h5Route.fullPath" :id="h5Route.params.id" />
      <QuizRecordsView v-else-if="h5Route.name === 'quiz-records'" />
      <NewsView v-else-if="h5Route.name === 'news'" />
      <ActivitiesView v-else-if="h5Route.name === 'activities'" />
      <ActivityDetailView
        v-else-if="h5Route.name === 'activity-detail'"
        :key="h5Route.fullPath"
        :id="h5Route.params.id"
      />
      <ProfileView v-else-if="h5Route.name === 'profile'" />
      <ProfileEditView v-else-if="h5Route.name === 'profile-edit'" />
      <LearningRecordsView v-else-if="h5Route.name === 'learning-records'" />
      <FeedbackView v-else-if="h5Route.name === 'feedback'" />
      <HomeView v-else />
    </main>
    <H5TabBar :active-tab="activeTab" />
    <H5ToastHost />
  </div>
</template>
