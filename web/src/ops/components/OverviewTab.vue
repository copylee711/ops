<script setup lang="ts">
import { computed } from 'vue'
import DependencyGraph from '../../components/DependencyGraph.vue'
import TopologyMap from '../../components/TopologyMap.vue'
import { formatTime, statusClass } from '../../lib/api'
import { useI18n } from '../../lib/i18n'

const { t, tDelivery } = useI18n()

const props = defineProps<{
  data: any
}>()

const emit = defineEmits<{
  (e: 'navigate', tab: string): void
}>()

const healthyCount = computed(
  () => (props.data?.monitors || []).filter((m: any) => m.status === 'operational').length,
)
const totalMonitors = computed(() => (props.data?.monitors || []).length)

const onlineHosts = computed(
  () => (props.data?.hosts || []).filter((h: any) => h.online).length,
)
const totalHosts = computed(() => (props.data?.hosts || []).length)

const activeIncidents = computed(
  () => (props.data?.incidents || []).filter((i: any) => i.status !== 'resolved').length,
)

const minCertDays = computed(() => {
  const days = (props.data?.certificates || [])
    .map((c: any) => c.daysLeft)
    .filter((d: any) => typeof d === 'number')
  return days.length ? Math.min(...days) : null
})

const recentAlerts = computed(() => (props.data?.alerts || []).slice(0, 6))
</script>

<template>
  <div class="stack">
    <div class="kpi-grid">
      <div class="card kpi" @click="emit('navigate', 'services')">
        <div class="kpi-label">{{ t('overview.kpi.services') }}</div>
        <div class="kpi-val mono">
          <span>{{ healthyCount }}</span>
          <span class="kpi-dim">/{{ totalMonitors }}</span>
        </div>
        <div class="kpi-sub">{{ t('overview.kpi.servicesSub') }}</div>
      </div>

      <div class="card kpi" @click="emit('navigate', 'servers')">
        <div class="kpi-label">{{ t('overview.kpi.nodes') }}</div>
        <div class="kpi-val mono">
          <span>{{ onlineHosts }}</span>
          <span class="kpi-dim">/{{ totalHosts }}</span>
        </div>
        <div class="kpi-sub">{{ t('overview.kpi.nodesSub') }}</div>
      </div>

      <div class="card kpi" @click="emit('navigate', 'incidents')">
        <div class="kpi-label">{{ t('overview.kpi.incidents') }}</div>
        <div class="kpi-val mono" :class="activeIncidents > 0 ? 'txt-err' : 'txt-ok'">
          {{ activeIncidents }}
        </div>
        <div class="kpi-sub">
          {{ activeIncidents > 0 ? t('overview.kpi.incidentsAttn') : t('overview.kpi.incidentsClear') }}
        </div>
      </div>

      <div class="card kpi" @click="emit('navigate', 'services')">
        <div class="kpi-label">{{ t('overview.kpi.ssl') }}</div>
        <div class="kpi-val mono" :class="minCertDays != null && minCertDays < 14 ? 'txt-warn' : ''">
          {{ minCertDays != null ? `${minCertDays}d` : '—' }}
        </div>
        <div class="kpi-sub">{{ t('overview.kpi.sslSub') }}</div>
      </div>
    </div>

    <TopologyMap :hosts="data.hosts || []" :monitors="data.monitors || []" />

    <DependencyGraph :hosts="data.hosts || []" :monitors="data.monitors || []" />

    <div class="two-col">
      <div class="card panel">
        <div class="panel-head">
          <span>{{ t('overview.nodesTitle') }}</span>
          <button class="link-btn" @click="emit('navigate', 'servers')">{{ t('overview.viewAll') }}</button>
        </div>
        <div class="node-list">
          <div v-for="h in data.hosts || []" :key="h.id" class="node-row">
            <div class="node-top">
              <div>
                <div class="node-name">{{ h.name }}</div>
                <div class="node-meta mono">{{ h.id }} · {{ h.specs }}</div>
              </div>
              <span class="pill" :class="h.online ? 'ok' : 'err'">
                <span class="dot" :class="h.online ? 'ok' : 'err'" />
                {{ h.online ? t('common.online') : t('common.offline') }}
              </span>
            </div>
            <div v-if="h.metrics" class="meters">
              <div class="meter">
                <div class="meter-label"><span>CPU</span><span class="mono">{{ h.metrics.cpu_percent }}%</span></div>
                <div class="track"><div class="fill" :style="{ width: `${Math.min(100, h.metrics.cpu_percent)}%` }" /></div>
              </div>
              <div class="meter">
                <div class="meter-label"><span>{{ t('overview.ram') }}</span><span class="mono">{{ h.metrics.memory_percent }}%</span></div>
                <div class="track"><div class="fill" :style="{ width: `${Math.min(100, h.metrics.memory_percent)}%` }" /></div>
              </div>
              <div class="meter">
                <div class="meter-label">
                  <span>{{ t('overview.disk') }}</span>
                  <span class="mono" :class="h.metrics.disk_percent >= 85 ? 'txt-warn' : ''">{{ h.metrics.disk_percent }}%</span>
                </div>
                <div class="track">
                  <div
                    class="fill"
                    :class="h.metrics.disk_percent >= 85 ? 'fill-warn' : ''"
                    :style="{ width: `${Math.min(100, h.metrics.disk_percent)}%` }"
                  />
                </div>
              </div>
            </div>
            <div v-else class="empty-sm">{{ t('overview.waitingHeartbeat') }}</div>
          </div>
        </div>
      </div>

      <div class="card panel">
        <div class="panel-head">
          <span>{{ t('overview.recentAlerts') }}</span>
          <button class="link-btn" @click="emit('navigate', 'alerts')">{{ t('overview.alertSettings') }}</button>
        </div>
        <div v-if="!recentAlerts.length" class="empty-sm">{{ t('overview.noAlerts') }}</div>
        <div v-else class="alert-list">
          <div v-for="a in recentAlerts" :key="a.id" class="alert-row">
            <div class="alert-top">
              <span class="pill" :class="statusClass(a.severity === 'resolved' ? 'operational' : a.severity)">
                {{ a.severity }}
              </span>
              <span class="mono time">{{ formatTime(a.created_at) }}</span>
            </div>
            <div class="alert-subj">{{ a.subject }}</div>
            <div class="alert-delivery mono">
              email: {{ tDelivery(a.delivery_status) }}
              <span v-if="a.delivery_error"> · {{ a.delivery_error }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.stack { display: flex; flex-direction: column; gap: 18px; }
.kpi-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; }
@media (max-width: 860px) { .kpi-grid { grid-template-columns: repeat(2, 1fr); } }
.kpi { padding: 18px; cursor: pointer; transition: border-color 0.15s; }
.kpi:hover { border-color: var(--line-strong); }
.kpi-label { font-size: 12.5px; color: var(--muted); }
.kpi-val { margin-top: 6px; font-size: 28px; font-weight: 600; line-height: 1.1; }
.kpi-dim { font-size: 18px; color: var(--faint); }
.kpi-sub { margin-top: 6px; font-size: 12px; color: var(--faint); }
.txt-ok { color: var(--ok); }
.txt-warn { color: var(--warn); }
.txt-err { color: var(--err); }

.two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
@media (max-width: 860px) { .two-col { grid-template-columns: 1fr; } }
.panel { padding: 18px; }
.panel-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px; font-size: 14.5px; font-weight: 600; }
.link-btn { background: none; border: none; font-size: 12.5px; color: var(--muted); cursor: pointer; }
.link-btn:hover { color: var(--text); }

.node-list { display: flex; flex-direction: column; gap: 14px; }
.node-row { padding: 12px; border-radius: 10px; background: var(--bg-subtle); border: 1px solid var(--line); }
.node-top { display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }
.node-name { font-weight: 600; font-size: 13.5px; }
.node-meta { font-size: 11.5px; color: var(--muted); }
.meters { margin-top: 12px; display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
.meter-label { display: flex; justify-content: space-between; font-size: 11.5px; color: var(--text-2); margin-bottom: 4px; }
.track { height: 5px; border-radius: 99px; background: var(--line); overflow: hidden; }
.fill { height: 100%; border-radius: 99px; background: var(--text); }
.fill-warn { background: var(--warn); }

.alert-list { display: flex; flex-direction: column; gap: 10px; }
.alert-row { padding: 10px 12px; border-radius: 10px; background: var(--bg-subtle); border: 1px solid var(--line); }
.alert-top { display: flex; justify-content: space-between; align-items: center; }
.time { font-size: 11.5px; color: var(--faint); }
.alert-subj { margin-top: 6px; font-size: 13px; font-weight: 500; }
.alert-delivery { margin-top: 3px; font-size: 11px; color: var(--muted); }
.empty-sm { padding: 16px 0; font-size: 13px; color: var(--muted); }
</style>
