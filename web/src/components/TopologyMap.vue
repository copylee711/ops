<script setup lang="ts">
import { computed } from 'vue'
import { formatUptimeSec, statusClass } from '../lib/api'
import { useI18n } from '../lib/i18n'

const props = defineProps<{
  hosts: any[]
  monitors: any[]
}>()

const { t, tStatus, tHostRole } = useI18n()

const gzHost = computed(() => props.hosts.find((h) => h.id === 'gz'))
const xaHost = computed(() => props.hosts.find((h) => h.id === 'xa'))
const tunnelMon = computed(() => props.monitors.find((m) => m.isTunnel))
const gzMonitors = computed(() => props.monitors.filter((m) => m.hostId === 'gz'))
const xaMonitors = computed(() => props.monitors.filter((m) => m.hostId === 'xa' && !m.isTunnel))
const xaExtra = computed(() => xaHost.value?.metrics?.extra || {})
const watchdogOk = computed(() => {
  const tg = xaExtra.value?.watchdog_targets
  if (!tg || !Object.keys(tg).length) return null
  return Object.values(tg).every((x: any) => x?.status === 'operational')
})
</script>

<template>
  <div class="card topo-card">
    <div class="topo-head">
      <div>
        <div class="topo-title">{{ t('topo.title') }}</div>
        <div class="topo-sub">{{ t('topo.sub') }}</div>
      </div>
      <div class="topo-badges">
        <span v-if="watchdogOk !== null" class="pill" :class="watchdogOk ? 'ok' : 'err'">
          <span class="dot" :class="watchdogOk ? 'ok' : 'err'" />
          {{ watchdogOk ? t('topo.watchdogOk') : t('topo.watchdogWarn') }}
        </span>
        <span class="pill neutral mono">gz ↔ xa</span>
      </div>
    </div>

    <div class="topo-grid">
      <div class="node-box">
        <div class="node-top">
          <div>
            <div class="node-name">{{ gzHost?.name || 'Alibaba Cloud ECS' }}</div>
            <div class="node-role">{{ tHostRole('gz', gzHost?.role || '') }}</div>
          </div>
          <span class="pill" :class="gzHost?.online ? 'ok' : 'err'">
            <span class="dot" :class="gzHost?.online ? 'ok' : 'err'" />
            {{ gzHost?.online ? t('common.online') : t('common.offline') }}
          </span>
        </div>
        <div v-if="gzHost?.metrics" class="node-stats mono">
          <span>CPU {{ gzHost.metrics.cpu_percent }}%</span>
          <span>{{ t('overview.ram') }} {{ gzHost.metrics.memory_percent }}%</span>
          <span>{{ t('overview.disk') }} {{ gzHost.metrics.disk_percent }}%</span>
        </div>
        <div class="node-svcs">
          <div v-for="m in gzMonitors" :key="m.id" class="svc-chip">
            <span class="dot" :class="statusClass(m.status)" />
            <span>{{ m.name }}</span>
            <span class="mono muted">{{ m.lastLatencyMs != null ? `${m.lastLatencyMs}ms` : '—' }}</span>
          </div>
        </div>
      </div>

      <div class="tunnel-col">
        <div class="tunnel-line" :class="statusClass(tunnelMon?.status || 'unknown')" />
        <div class="tunnel-badge card">
          <div class="tunnel-top">
            <span class="dot" :class="statusClass(tunnelMon?.status || 'unknown')" />
            <span class="tunnel-title">{{ t('topo.tunnelTitle') }}</span>
          </div>
          <div class="mono tunnel-meta">
            <span>{{ tStatus(tunnelMon?.status || 'unknown') }}</span>
            <span v-if="tunnelMon?.lastLatencyMs != null">RTT {{ tunnelMon.lastLatencyMs }} ms</span>
          </div>
          <div v-if="xaExtra.tunnel_uptime_seconds != null" class="mono tunnel-meta">
            <span>Up {{ formatUptimeSec(xaExtra.tunnel_uptime_seconds) }}</span>
            <span>{{ t('topo.restarts', { n: xaExtra.tunnel_restarts ?? 0 }) }}</span>
          </div>
          <div class="mono tunnel-ports">gz:18081 → xa:18080</div>
        </div>
        <div class="tunnel-line" :class="statusClass(tunnelMon?.status || 'unknown')" />
      </div>

      <div class="node-box">
        <div class="node-top">
          <div>
            <div class="node-name">{{ xaHost?.name || "Xi'an Compute Node" }}</div>
            <div class="node-role">{{ tHostRole('xa', xaHost?.role || '') }}</div>
          </div>
          <span class="pill" :class="xaHost?.online ? 'ok' : 'err'">
            <span class="dot" :class="xaHost?.online ? 'ok' : 'err'" />
            {{ xaHost?.online ? t('common.online') : t('common.waitingAgent') }}
          </span>
        </div>
        <div v-if="xaHost?.metrics" class="node-stats mono">
          <span>CPU {{ xaHost.metrics.cpu_percent }}%</span>
          <span>{{ t('overview.ram') }} {{ xaHost.metrics.memory_percent }}%</span>
          <span>{{ t('overview.disk') }} {{ xaHost.metrics.disk_percent }}%</span>
        </div>
        <div class="node-svcs">
          <div v-for="m in xaMonitors" :key="m.id" class="svc-chip">
            <span class="dot" :class="statusClass(m.status)" />
            <span>{{ m.name }}</span>
            <span class="mono muted">{{ m.lastLatencyMs != null ? `${m.lastLatencyMs}ms` : '—' }}</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.topo-card { padding: 20px; }
.topo-head { display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 18px; }
.topo-badges { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.topo-title { font-size: 15px; font-weight: 600; }
.topo-sub { font-size: 12.5px; color: var(--muted); }
.topo-grid { display: grid; grid-template-columns: 1fr 220px 1fr; gap: 14px; align-items: center; }
@media (max-width: 900px) { .topo-grid { grid-template-columns: 1fr; } }
.node-box { border: 1px solid var(--line); background: var(--bg-subtle); border-radius: 12px; padding: 14px; }
.node-top { display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }
.node-name { font-weight: 600; font-size: 14px; }
.node-role { font-size: 12px; color: var(--muted); }
.node-stats { display: flex; gap: 12px; margin-top: 10px; font-size: 12px; color: var(--text-2); }
.node-svcs { margin-top: 12px; display: flex; flex-direction: column; gap: 6px; }
.svc-chip { display: flex; align-items: center; gap: 8px; padding: 6px 10px; border-radius: 8px; background: var(--surface); border: 1px solid var(--line); font-size: 12.5px; }
.svc-chip .muted { margin-left: auto; color: var(--muted); font-size: 11.5px; }
.tunnel-col { display: flex; flex-direction: column; align-items: center; gap: 6px; }
.tunnel-line { width: 2px; height: 18px; background: var(--line-strong); }
.tunnel-line.ok { background: var(--ok); }
.tunnel-line.err { background: var(--err); }
.tunnel-line.warn { background: var(--warn); }
.tunnel-badge { width: 100%; padding: 12px; text-align: center; }
.tunnel-top { display: flex; align-items: center; justify-content: center; gap: 6px; font-size: 12.5px; font-weight: 600; }
.tunnel-meta { margin-top: 6px; display: flex; justify-content: center; gap: 10px; font-size: 11.5px; color: var(--text-2); }
.tunnel-ports { margin-top: 4px; font-size: 11px; color: var(--muted); }
</style>
