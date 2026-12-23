<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api, type DisasterItem, type SupplyItem } from '../../api/client'
import UiIcon from '../../components/ui/UiIcon.vue'
import H5Empty from '../components/H5Empty.vue'
import H5Loading from '../components/H5Loading.vue'

const loading = ref(true)
const error = ref('')
const disasters = ref<DisasterItem[]>([])
const supplies = ref<SupplyItem[]>([])
const disasterId = ref<number | ''>('')

async function loadTaxonomy() {
  try {
    disasters.value = await api.publicDisasters()
  } catch {
    disasters.value = []
  }
}

async function loadSupplies() {
  loading.value = true
  error.value = ''
  try {
    supplies.value = await api.publicSupplies({ disaster_id: disasterId.value })
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
}

function selectDisaster(id: number | '') {
  disasterId.value = id
  loadSupplies()
}

onMounted(() => {
  loadTaxonomy()
  loadSupplies()
})
</script>

<template>
  <div class="h5-page">
    <div class="h5-page-head">
      <div>
        <h1 class="h5-page-title">应急物资</h1>
        <p class="h5-page-desc">家庭应急储备建议清单，提前准备更从容。</p>
      </div>
    </div>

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

    <div v-if="loading" class="h5-card h5-card--pad"><H5Loading :rows="5" /></div>
    <div v-else-if="error" class="h5-card h5-card--pad">
      <div class="h5-form-error">{{ error }}</div>
      <button type="button" class="h5-btn h5-btn--secondary h5-btn--sm" style="margin-top: 12px" @click="loadSupplies">重新加载</button>
    </div>
    <template v-else>
      <div v-if="supplies.length" class="supply-grid">
        <div v-for="item in supplies" :key="item.id" class="supply-card">
          <span class="supply-check"><UiIcon name="check" :size="15" :stroke-width="2.4" /></span>
          <div class="supply-body">
            <div class="supply-head">
              <strong>{{ item.name }}</strong>
              <span class="h5-badge" :class="item.required ? 'is-orange' : 'is-gray'">
                {{ item.required ? '必备' : '可选' }}
              </span>
            </div>
            <div class="supply-meta">
              <span v-if="item.disaster_name" class="h5-badge is-blue">{{ item.disaster_name }}</span>
              <span class="supply-qty">建议储备：{{ item.quantity }} {{ item.unit }}</span>
            </div>
            <p v-if="item.note" class="supply-note">{{ item.note }}</p>
          </div>
        </div>
      </div>
      <div v-else class="h5-card">
        <H5Empty title="暂无物资建议" description="当前灾种下暂无应急物资清单。" icon="shield" />
      </div>
    </template>
  </div>
</template>

<style scoped>
.supply-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 10px;
}
.supply-card {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 14px;
  border: 1px solid var(--h5-line);
  border-radius: 16px;
  background: #fff;
  box-shadow: var(--h5-shadow);
}
.supply-check {
  flex: none;
  width: 30px;
  height: 30px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  background: var(--h5-green-soft);
  color: var(--h5-green);
}
.supply-body {
  flex: 1;
  min-width: 0;
  display: grid;
  gap: 4px;
}
.supply-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.supply-head strong {
  color: var(--h5-ink);
  font-size: 14px;
  font-weight: 650;
}
.supply-qty {
  color: var(--h5-primary);
  font-size: 12.5px;
  font-weight: 550;
}
.supply-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}
.supply-note {
  margin: 2px 0 0;
  color: var(--h5-ink-2);
  font-size: 12.5px;
  line-height: 1.6;
}
@media (min-width: 720px) {
  .supply-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
