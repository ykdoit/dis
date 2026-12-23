<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, type PlaceItem, type PlaceRoute } from '../../api/client'
import UiIcon from '../../components/ui/UiIcon.vue'
import H5Empty from '../components/H5Empty.vue'
import H5Loading from '../components/H5Loading.vue'
import { toast } from '../../composables/useToast'
import { goBack, navigate } from '../router'

const props = defineProps<{ id: string; lat?: string; lng?: string }>()

const LOCATION_KEY = 'natdis_h5_location'
const loading = ref(true)
const error = ref('')
const place = ref<PlaceItem | null>(null)
const routeResult = ref<PlaceRoute | null>(null)
const routeLoading = ref(false)
const routeError = ref('')
const mode = ref<'walking' | 'driving'>('walking')
const fromLat = ref(39.9042)
const fromLng = ref(116.4074)

const facilities = computed(() => place.value?.facilities || [])
const images = computed(() => place.value?.images || [])

function restoreOrigin() {
  if (props.lat && props.lng && !Number.isNaN(Number(props.lat)) && !Number.isNaN(Number(props.lng))) {
    fromLat.value = Number(props.lat)
    fromLng.value = Number(props.lng)
    return
  }
  try {
    const raw = localStorage.getItem(LOCATION_KEY)
    if (!raw) return
    const saved = JSON.parse(raw)
    if (typeof saved.lat === 'number' && typeof saved.lng === 'number') {
      fromLat.value = saved.lat
      fromLng.value = saved.lng
    }
  } catch {
    // 忽略本地缓存异常
  }
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    place.value = await api.publicPlace(Number(props.id))
    api.trackPromotion({ event_type: 'view', target_type: 'place', target_id: Number(props.id) }).catch(() => undefined)
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
}

async function estimateRoute() {
  if (!place.value) return
  if (Number.isNaN(Number(fromLat.value)) || Number.isNaN(Number(fromLng.value))) {
    toast.warning('请输入正确的起点经纬度')
    return
  }
  routeLoading.value = true
  routeError.value = ''
  try {
    routeResult.value = await api.publicPlaceRoute(place.value.id, Number(fromLat.value), Number(fromLng.value), mode.value)
  } catch (e) {
    routeError.value = e instanceof Error ? e.message : String(e)
    routeResult.value = null
  } finally {
    routeLoading.value = false
  }
}

function setMode(value: 'walking' | 'driving') {
  mode.value = value
  if (routeResult.value) estimateRoute()
}

onMounted(() => {
  restoreOrigin()
  load()
})
</script>

<template>
  <div class="h5-page h5-page--narrow">
    <button type="button" class="h5-back" @click="goBack('/places')">
      <UiIcon name="arrow-left" :size="16" />返回避难场所
    </button>

    <div v-if="loading" class="h5-card h5-card--pad"><H5Loading :rows="6" /></div>
    <div v-else-if="error" class="h5-card h5-card--pad">
      <H5Empty title="场所加载失败" :description="error" icon="alert">
        <div class="h5-toolbar" style="justify-content: center">
          <button type="button" class="h5-btn h5-btn--secondary h5-btn--sm" @click="load">重新加载</button>
          <button type="button" class="h5-btn h5-btn--ghost h5-btn--sm" @click="navigate('/places')">返回列表</button>
        </div>
      </H5Empty>
    </div>

    <template v-else-if="place">
      <article class="h5-article">
        <div class="h5-article__body">
          <div class="h5-toolbar">
            <span v-if="place.category_name" class="h5-badge is-green">{{ place.category_name }}</span>
            <span v-if="place.disaster_name" class="h5-badge is-orange">{{ place.disaster_name }}</span>
            <span v-if="place.level" class="h5-badge is-gray">{{ place.level }}</span>
          </div>
          <h1 class="h5-article__title">{{ place.name }}</h1>
          <p v-if="place.address" class="h5-page-desc" style="font-size: 13.5px">{{ place.address }}</p>

          <div class="h5-info-grid">
            <div class="h5-info-item">
              <span class="h5-info-label">场所类别</span>
              <span class="h5-info-value">{{ place.category_name || '未分类' }}</span>
            </div>
            <div class="h5-info-item">
              <span class="h5-info-label">适用灾种</span>
              <span class="h5-info-value">{{ place.disaster_name || '通用' }}</span>
            </div>
            <div class="h5-info-item">
              <span class="h5-info-label">容纳人数</span>
              <span class="h5-info-value">{{ place.capacity ? `${place.capacity} 人` : '-' }}</span>
            </div>
            <div class="h5-info-item">
              <span class="h5-info-label">开放时间</span>
              <span class="h5-info-value">{{ place.open_hours || '以现场公告为准' }}</span>
            </div>
            <div class="h5-info-item">
              <span class="h5-info-label">联系电话</span>
              <span class="h5-info-value">
                <a v-if="place.contact_phone" :href="`tel:${place.contact_phone}`" style="color: var(--h5-primary); text-decoration: none">
                  {{ place.contact_phone }}
                </a>
                <template v-else>-</template>
              </span>
            </div>
            <div class="h5-info-item">
              <span class="h5-info-label">坐标</span>
              <span class="h5-info-value">{{ place.longitude }}, {{ place.latitude }}</span>
            </div>
            <div v-if="place.description" class="h5-info-item h5-info-item--span">
              <span class="h5-info-label">场所说明</span>
              <span class="h5-info-value">{{ place.description }}</span>
            </div>
          </div>

          <div v-if="facilities.length" class="h5-chips">
            <span v-for="item in facilities" :key="item" class="h5-chip">设施 · {{ item }}</span>
          </div>

          <div v-if="images.length" class="place-images">
            <img v-for="(src, index) in images" :key="index" :src="src" :alt="`${place.name} 图片 ${index + 1}`" loading="lazy" />
          </div>
        </div>
      </article>

      <section class="h5-route-box">
        <div class="h5-location-title"><UiIcon name="navigation" :size="17" />路线估算</div>
        <div class="h5-location-coords">
          <div class="h5-field">
            <label for="route-lat">起点纬度</label>
            <input id="route-lat" v-model.number="fromLat" class="h5-input" type="number" step="0.0001" />
          </div>
          <div class="h5-field">
            <label for="route-lng">起点经度</label>
            <input id="route-lng" v-model.number="fromLng" class="h5-input" type="number" step="0.0001" />
          </div>
        </div>
        <div class="h5-chips">
          <button type="button" class="h5-chip h5-chip--soft" :class="{ active: mode === 'walking' }" @click="setMode('walking')">
            步行估算
          </button>
          <button type="button" class="h5-chip h5-chip--soft" :class="{ active: mode === 'driving' }" @click="setMode('driving')">
            驾车估算
          </button>
        </div>
        <button type="button" class="h5-btn h5-btn--primary" :disabled="routeLoading" @click="estimateRoute">
          <UiIcon name="navigation" :size="16" />{{ routeLoading ? '估算中…' : '估算路线' }}
        </button>
        <div v-if="routeError" class="h5-form-error">{{ routeError }}</div>
        <div v-if="routeResult" class="h5-route-result">
          <div>
            <span>直线距离</span>
            <strong>{{ routeResult.distance_km }} km</strong>
          </div>
          <div>
            <span>预计耗时</span>
            <strong>{{ routeResult.estimated_minutes }} 分钟</strong>
          </div>
          <div style="flex-basis: 100%; color: var(--h5-ink-2); font-size: 12px">
            {{ routeResult.message || (routeResult.mode === 'walking' ? '按步行速度估算' : '按驾车速度估算') }}
          </div>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.place-images {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(140px, 1fr));
  gap: 8px;
}
.place-images img {
  width: 100%;
  aspect-ratio: 4 / 3;
  object-fit: cover;
  border-radius: 12px;
  border: 1px solid var(--h5-line);
  background: #e8f1ff;
}
</style>
