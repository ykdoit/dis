<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, type DisasterItem, type PlaceItem } from '../../api/client'
import UiIcon from '../../components/ui/UiIcon.vue'
import H5Empty from '../components/H5Empty.vue'
import H5Loading from '../components/H5Loading.vue'
import { toast } from '../../composables/useToast'
import { navigate } from '../router'

const LOCATION_KEY = 'natdis_h5_location'
const pageSize = 10
const loading = ref(true)
const loadingMore = ref(false)
const error = ref('')
const places = ref<PlaceItem[]>([])
const total = ref(0)
const page = ref(1)
const disasters = ref<DisasterItem[]>([])
const keyword = ref('')
const disasterId = ref<number | ''>('')
const radius = ref<number | ''>(20)
const lat = ref(39.9042)
const lng = ref(116.4074)
const locationLabel = ref('默认位置（北京）')
const locating = ref(false)

const radiusOptions: { value: number | ''; label: string }[] = [
  { value: 5, label: '5 km' },
  { value: 10, label: '10 km' },
  { value: 20, label: '20 km' },
  { value: 50, label: '50 km' },
  { value: '', label: '不限距离' },
]

const hasMore = computed(() => places.value.length < total.value)

function restoreLocation() {
  try {
    const raw = localStorage.getItem(LOCATION_KEY)
    if (!raw) return
    const saved = JSON.parse(raw)
    if (typeof saved.lat === 'number' && typeof saved.lng === 'number') {
      lat.value = saved.lat
      lng.value = saved.lng
      locationLabel.value = saved.label || '上次使用的位置'
    }
  } catch {
    // 忽略本地缓存异常
  }
}

function persistLocation(label: string) {
  try {
    localStorage.setItem(LOCATION_KEY, JSON.stringify({ lat: lat.value, lng: lng.value, label }))
  } catch {
    // 忽略本地存储异常
  }
}

async function loadTaxonomy() {
  try {
    disasters.value = await api.publicDisasters()
  } catch {
    disasters.value = []
  }
}

async function loadPlaces(reset = true) {
  if (reset) {
    page.value = 1
    loading.value = true
  } else {
    loadingMore.value = true
  }
  error.value = ''
  try {
    const res = await api.publicPlaces({
      page: page.value,
      page_size: pageSize,
      keyword: keyword.value.trim(),
      disaster_id: disasterId.value,
      lat: lat.value,
      lng: lng.value,
      radius_km: radius.value,
    })
    places.value = reset ? res.items : [...places.value, ...res.items]
    total.value = res.total
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
    loadingMore.value = false
  }
}

function applyLocation() {
  if (Number.isNaN(Number(lat.value)) || Number.isNaN(Number(lng.value))) {
    toast.warning('请输入正确的经纬度')
    return
  }
  locationLabel.value = '自定义位置'
  persistLocation(locationLabel.value)
  loadPlaces(true)
}

function useMyLocation() {
  if (!('geolocation' in navigator)) {
    toast.info('当前浏览器不支持定位，请手动输入经纬度')
    return
  }
  locating.value = true
  navigator.geolocation.getCurrentPosition(
    (position) => {
      lat.value = Number(position.coords.latitude.toFixed(4))
      lng.value = Number(position.coords.longitude.toFixed(4))
      locationLabel.value = '我的当前位置'
      persistLocation(locationLabel.value)
      locating.value = false
      toast.success('已定位当前位置')
      loadPlaces(true)
    },
    () => {
      locating.value = false
      toast.warning('无法获取定位，请手动输入经纬度或使用默认位置')
    },
    { timeout: 8000, maximumAge: 60000 },
  )
}

function selectDisaster(id: number | '') {
  disasterId.value = disasterId.value === id ? '' : id
  loadPlaces(true)
}

function selectRadius(value: number | '') {
  radius.value = value
  loadPlaces(true)
}

function loadMore() {
  if (loadingMore.value || !hasMore.value) return
  page.value += 1
  loadPlaces(false)
}

function openPlace(place: PlaceItem) {
  navigate(`/places/${place.id}`, { lat: lat.value, lng: lng.value })
}

onMounted(() => {
  restoreLocation()
  loadTaxonomy()
  loadPlaces(true)
})
</script>

<template>
  <div class="h5-page">
    <div class="h5-page-head">
      <div>
        <h1 class="h5-page-title">避难场所</h1>
        <p class="h5-page-desc">查询附近应急避难场所，查看距离、容量与开放信息。</p>
      </div>
    </div>

    <section class="h5-card h5-location">
      <div class="h5-location-head">
        <span class="h5-location-title"><UiIcon name="pin" :size="17" />{{ locationLabel }}</span>
        <button type="button" class="h5-btn h5-btn--soft h5-btn--sm" :disabled="locating" @click="useMyLocation">
          <UiIcon name="navigation" :size="14" />{{ locating ? '定位中…' : '使用我的定位' }}
        </button>
      </div>
      <div class="h5-location-coords">
        <div class="h5-field">
          <label for="place-lat">纬度</label>
          <input id="place-lat" v-model.number="lat" class="h5-input" type="number" step="0.0001" />
        </div>
        <div class="h5-field">
          <label for="place-lng">经度</label>
          <input id="place-lng" v-model.number="lng" class="h5-input" type="number" step="0.0001" />
        </div>
      </div>
      <div class="h5-toolbar">
        <button type="button" class="h5-btn h5-btn--secondary h5-btn--sm" @click="applyLocation">应用位置</button>
        <span class="h5-form-hint">定位由浏览器提供，场所距离为直线距离估算</span>
      </div>
    </section>

    <div class="h5-card h5-card--pad" style="display: grid; gap: 12px">
      <form class="h5-searchbar" @submit.prevent="loadPlaces(true)">
        <input v-model="keyword" class="h5-input" placeholder="搜索场所名称或地址" aria-label="搜索避难场所" />
        <button type="submit" class="h5-btn h5-btn--primary h5-btn--sm"><UiIcon name="search" :size="15" />搜索</button>
      </form>
      <div class="h5-chips">
        <button type="button" class="h5-chip" :class="{ active: disasterId === '' }" @click="selectDisaster('')">
          全部灾种
        </button>
        <button
          v-for="d in disasters"
          :key="d.id"
          type="button"
          class="h5-chip"
          :class="{ active: disasterId === d.id }"
          @click="selectDisaster(d.id)"
        >
          {{ d.name }}
        </button>
      </div>
      <div class="h5-chips">
        <button
          v-for="option in radiusOptions"
          :key="String(option.value)"
          type="button"
          class="h5-chip h5-chip--soft"
          :class="{ active: radius === option.value }"
          @click="selectRadius(option.value)"
        >
          {{ option.label }}
        </button>
      </div>
    </div>

    <div v-if="loading" class="h5-card h5-card--pad"><H5Loading :rows="5" /></div>
    <div v-else-if="error" class="h5-card h5-card--pad">
      <div class="h5-form-error">{{ error }}</div>
      <button type="button" class="h5-btn h5-btn--secondary h5-btn--sm" style="margin-top: 12px" @click="loadPlaces(true)">重新加载</button>
    </div>
    <template v-else>
      <div v-if="places.length" class="place-grid">
        <button v-for="place in places" :key="place.id" type="button" class="h5-place-card" @click="openPlace(place)">
          <div class="h5-place-card__head">
            <h3 class="h5-place-card__name">{{ place.name }}</h3>
            <span v-if="place.distance_km !== null && place.distance_km !== undefined" class="h5-place-card__dist">
              {{ place.distance_km }} km
            </span>
          </div>
          <div class="h5-place-card__meta">
            <span v-if="place.category_name" class="h5-badge is-green">{{ place.category_name }}</span>
            <span v-if="place.disaster_name" class="h5-badge is-orange">{{ place.disaster_name }}</span>
            <span v-if="place.capacity">容量 {{ place.capacity }} 人</span>
            <span v-if="place.level">{{ place.level }}</span>
          </div>
          <p v-if="place.address" class="h5-place-card__address">{{ place.address }}</p>
          <div class="h5-place-card__meta">
            <span v-if="place.open_hours"><UiIcon name="clock" :size="12" /> {{ place.open_hours }}</span>
            <span v-if="place.contact_phone"><UiIcon name="phone" :size="12" /> {{ place.contact_phone }}</span>
          </div>
        </button>
      </div>
      <div v-else class="h5-card">
        <H5Empty title="附近暂无避难场所" description="可尝试扩大查询半径、更换位置或清除筛选条件。" icon="pin" />
      </div>
      <div v-if="places.length" class="h5-loadmore">
        <button v-if="hasMore" type="button" class="h5-btn h5-btn--secondary h5-btn--sm" :disabled="loadingMore" @click="loadMore">
          {{ loadingMore ? '加载中…' : `加载更多（已显示 ${places.length} / ${total}）` }}
        </button>
        <span v-else>已显示全部 {{ total }} 个场所</span>
      </div>
    </template>
  </div>
</template>

<style scoped>
.place-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 12px;
}
@media (min-width: 720px) {
  .place-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
