<script setup lang="ts">
import { computed } from 'vue'
import { statusClass, statusLabel } from '../lib/api'

const props = defineProps<{
  hosts: any[]
  monitors: any[]
}>()

const gzHost = computed(() => props.hosts.find((h) => h.id === 'gz'))
const xaHost = computed(() => props.hosts.find((h) => h.id === 'xa'))
const tunnelMon = computed(() => props.monitors.find((m) => m.isTunnel))
const gzMonitors = computed(() => props.monitors.filter((m) => m.hostId === 'gz'))
const xaMonitors = computed(() => props.monitors.filter((m) => m.hostId === 'xa' && !m.isTunnel))
</script>

<template>
  <div class="card topo-card">
    <div class="topo-head">
      <div>
        <div class="topo-title">Infrastructure Topology</div>
        <div class="topo-sub">Public Gateway → SSH Reverse Tunnel → Xi'an Compute Node</div>
      </div>
      <span class="pill neutral mono">gz ↔ xa</span>
    </div>

    <div class="topo-grid">
      <!-- Gateway Node -->
      <div class="node-box">
        <div class="node-top">
          <div>
            <div class="node-name">{{ gzHost?.name || 'Alibaba Cloud ECS' }}</div>
            <div class="node-role">{{ gzHost?.role || 'Public Gateway' }}</div>
          </div>
          <span class="pill" :class="gzHost?.online ? 'ok' : 'err'">
            <span class="dot" :class="gzHost?.online ? 'ok' : 'err'" />
            {{ gzHost?.online ? 'Online' : 'Offline' }}
          </span>
        </div>
        <div v-if="gzHost?.metrics" class="node-stats mono">
          <span>CPU {{ gzHost.metrics.cpu_percent }}%</span>
          <span>RAM {{ gzHost.metrics.memory_percent }}%</span>
          <span>DISK {{ gzHost.metrics.disk_percent }}%</span>
        </div>
        <div class="node-svcs">
          <div v-for="m in gzMonitors" :key="m.id" class="svc-chip">
            <span class="dot" :class="statusClass(m.status)" />
            <span>{{ m.name }}</span>
            <span class="mono muted">{{ m.lastLatencyMs != null ? `${m.lastLatencyMs}ms` : '—' }}</span>
          </div>
        </div>
      </div>

      <!-- SSH Tunnel Link -->
      <div class="tunnel-col">
        <div class="tunnel-line" :class="statusClass(tunnelMon?.status || 'unknown')" />
        <div class="tunnel-badge card">
          <div class="tunnel-top">
            <span class="dot" :class="statusClass(tunnelMon?.status || 'unknown')" />
            <span class="tunnel-title">SSH Reverse Tunnel</span>
          </div>
          <div class="mono tunnel-meta">
            <span>{{ statusLabel(tunnelMon?.status || 'unknown') }}</span>
            <span v-if="tunnelMon?.lastLatencyMs != null">RTT {{ tunnelMon.lastLatencyMs }} ms</span>
          </div>
          <div class="mono tunnel-ports">gz:18081 → xa:18080</div>
        </div>
        <div class="tunnel-line" :class="statusClass(tunnelMon?.status || 'unknown')" />
      </div>

      <!-- Compute Node -->
      <div class="node-box">
        <div class="node-top">
          <div>
            <div class="node-name">{{ xaHost?.name || "Xi'an Compute Node" }}</div>
            <div class="node-role">{{ xaHost?.role || 'NAT Compute' }}</div>
          </div>
          <span class="pill" :class="xaHost?.online ? 'ok' : 'err'">
            <span class="dot" :class="xaHost?.online ? 'ok' : 'err'" />
            {{ xaHost?.online ? 'Online' : 'Waiting Agent' }}
          </span>
        </div>
        <div v-if="xaHost?.metrics" class="node-stats mono">
          <span>CPU {{ xaHost.metrics.cpu_percent }}%</span>
          <span>RAM {{ xaHost.metrics.memory_percent }}%</span>
          <span>DISK {{ xaHost.metrics.disk_percent }}%</span>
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
.topo-card {
  padding: 20px;
}
.topo-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 18px;
}
.topo-title {
  font-size: 15px;
  font-weight: 600;
}
.topo-sub {
  font-size: 12.5px;
  color: var(--muted);
}
.topo-grid {
  display: grid;
  grid-template-columns: 1fr 220px 1fr;
  gap: 14px;
  align-items: center;
}
@media (max-width: 900px) {
  .topo-grid {
    grid-template-columns: 1fr;
  }
}
.node-box {
  border: 1px solid var(--line);
  background: var(--bg-subtle);
  border-radius: 12px;
  padding: 14px;
}
.node-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 8px;
}
.node-name {
  font-weight: 600;
  font-size: 14px;
}
.node-role {
  font-size: 12px;
  color: var(--muted);
}
.node-stats {
  display: flex;
  gap: 12px;
  margin-top: 10px;
  font-size: 12px;
  color: var(--text-2);
}
.node-svcs {
  margin-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.svc-chip {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  border-radius: 8px;
  background: var(--surface);
  border: 1px solid var(--line);
  font-size: 12.5px;
}
.svc-chip .muted {
  margin-left: auto;
  color: var(--muted);
  font-size: 11.5px;
}
.tunnel-col {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
}
.tunnel-line {
  width: 2px;
  height: 18px;
  background: var(--line-strong);
}
.tunnel-line.ok { background: var(--ok); }
.tunnel-line.err { background: var(--err); }
.tunnel-line.warn { background: var(--warn); }
.tunnel-badge {
  width: 100%;
  padding: 12px;
  text-align: center;
}
.tunnel-top {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  font-size: 12.5px;
  font-weight: 600;
}
.tunnel-meta {
  margin-top: 6px;
  display: flex;
  justify-content: center;
  gap: 10px;
  font-size: 11.5px;
  color: var(--text-2);
}
.tunnel-ports {
  margin-top: 4px;
  font-size: 11px;
  color: var(--muted);
}
</style>
