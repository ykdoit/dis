<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { api, type Scenario, type SimRun, type Snapshot } from '../api/client'
import TopBar from '../components/TopBar.vue'
import ScenarioPanel from '../components/ScenarioPanel.vue'
import MapCanvas from '../components/MapCanvas.vue'
import DetailPanel from '../components/DetailPanel.vue'
import TimelineBar from '../components/TimelineBar.vue'

const scenarios = ref<Scenario[]>([])
const selectedId = ref<number | null>(null)
const run = ref<SimRun | null>(null)
const snapshots = ref<Snapshot[]>([])
const stepIndex = ref(0)

let pollTimer: number | undefined

const selected = computed(() => scenarios.value.find((s) => s.id === selectedId.value) ?? null)
const running = computed(
  () => !!run.value && (run.value.status === 'pending' || run.value.status === 'running'),
)
const currentSnapshot = computed<Snapshot | null>(
  () => snapshots.value[stepIndex.value] ?? null,
)

async function loadScenarios() {
  scenarios.value = await api.listScenarios()
  if (!selectedId.value && scenarios.value.length > 0) {
    selectScenario(scenarios.value[0].id)
  }
}

function selectScenario(id: number) {
  selectedId.value = id
  run.value = null
  snapshots.value = []
  stepIndex.value = 0
}

function stopPolling() {
  if (pollTimer !== undefined) {
    window.clearTimeout(pollTimer)
    pollTimer = undefined
  }
}

function poll() {
  stopPolling()
  if (!run.value) return
  if (run.value.status === 'success' || run.value.status === 'failed' || run.value.status === 'cancelled') {
    return
  }
  pollTimer = window.setTimeout(async () => {
    if (!run.value) return
    try {
      const latest = await api.getRun(run.value.id)
      run.value = latest
      if (latest.status === 'success') {
        snapshots.value = await api.getSnapshots(latest.id)
        stepIndex.value = 0
      } else if (latest.status === 'pending' || latest.status === 'running') {
        poll()
      }
    } catch {
      poll()
    }
  }, 2000)
}

async function startRun() {
  if (!selected.value || running.value) return
  try {
    run.value = await api.createRun(selected.value.id)
    snapshots.value = []
    stepIndex.value = 0
    poll()
  } catch (err) {
    window.alert(err instanceof Error ? err.message : '提交推演失败')
  }
}

onMounted(loadScenarios)
onUnmounted(stopPolling)
</script>

<template>
  <div class="workspace">
    <TopBar :scenario="selected" :run="run" />

    <div class="workspace__body">
      <ScenarioPanel
        :scenarios="scenarios"
        :selected-id="selectedId"
        @select="selectScenario"
        @refresh="loadScenarios"
      />

      <main class="workspace__map">
        <MapCanvas :scenario="selected" :snapshot="currentSnapshot" />
        <div class="workspace__actions">
          <button class="btn btn--primary" :disabled="!selected || running" @click="startRun">
            {{ running ? '推演中…' : '开始推演' }}
          </button>
        </div>
      </main>

      <DetailPanel :scenario="selected" :run="run" :snapshot="currentSnapshot" />
    </div>

    <TimelineBar
      :snapshots="snapshots"
      :model-value="stepIndex"
      @update:model-value="stepIndex = $event"
    />
  </div>
</template>

<style scoped>
.workspace {
  display: flex;
  flex-direction: column;
  height: 100%;
  overflow: hidden;
  position: relative;
}

.workspace__body {
  display: grid;
  grid-template-columns: 272px minmax(0, 1fr) 320px;
  gap: var(--space-3);
  flex: 1;
  min-height: 0;
  padding: var(--space-3) var(--space-3) var(--space-2);
}

.workspace__map {
  position: relative;
  min-width: 0;
  background: var(--c-panel);
  border: 1px solid var(--c-border);
  border-radius: var(--radius-lg);
  overflow: hidden;
  box-shadow: var(--shadow-1);
}

.workspace__actions {
  position: absolute;
  top: var(--space-4);
  right: var(--space-4);
  display: flex;
  gap: var(--space-2);
  z-index: 2;
}

.workspace__actions .btn {
  height: 38px;
  padding: 0 20px;
  border-radius: var(--radius);
  font-size: 13px;
  font-weight: 600;
  letter-spacing: 0.02em;
}

@media (max-width: 1280px) {
  .workspace__body {
    grid-template-columns: 232px minmax(0, 1fr) 284px;
  }
}

@media (max-width: 1024px) {
  .workspace__body {
    grid-template-columns: 208px minmax(0, 1fr);
  }

  .workspace__body > :last-child {
    display: none;
  }
}
</style>
