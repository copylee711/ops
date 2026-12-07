<script setup lang="ts">
import Sparkline from '../../components/Sparkline.vue'
import { formatUptimeSec } from '../../lib/api'
import { useI18n } from '../../lib/i18n'

const { t, tHostRole } = useI18n()

defineProps<{
  data: any
}>()
</script>

<template>
  <div class="server-grid">
    <div v-for="h in data.hosts || []" :key="h.id" class="card srv-card">
      <div class="srv-head">
        <div>
          <div class="srv-name">{{ h.name }}</div>
          <div class="srv-meta mono">{{ h.id }} · {{ tHostRole(h.id, h.role) }} · {{ h.specs }}</div>
        </div>
        <span class="pill" :class="h.online ? 'ok' : 'err'">
          <span class="dot" :class="h.online ? 'ok' : 'err'" />
          {{ h.online ? t('common.online') : t('common.offline') }}
        </span>
      </div>

      <template v-if="h.metrics">
        <div class="stat-strip mono">
          <div><span class="lbl">{{ t('servers.uptime') }}</span> {{ formatUptimeSec(h.metrics.uptime_seconds) }}</div>
          <div><span class="lbl">{{ t('servers.load') }}</span> {{ h.metrics.load_1m }} / {{ h.metrics.load_5m }} / {{ h.metrics.load_15m }}</div>
          <div><span class="lbl">{{ t('servers.net') }}</span> ↓{{ h.metrics.net_rx_kbps }} ↑{{ h.metrics.net_tx_kbps }} KB/s</div>
          <div>
            <span class="lbl">{{ t('servers.heartbeat') }}</span>
            {{ h.heartbeatAgeSec != null ? t('servers.ago', { s: Math.round(h.heartbeatAgeSec) }) : '—' }}
          </div>
        </div>

        <div class="charts-grid">
          <div class="chart-box">
            <div class="chart-top">
              <span>{{ t('servers.cpu') }}</span>
              <span class="mono">{{ h.metrics.cpu_percent }}%</span>
            </div>
            <Sparkline :values="(h.history || []).map((x: any) => x.cpu_percent)" :max="100" color="var(--accent)" :height="42" />
          </div>

          <div class="chart-box">
            <div class="chart-top">
              <span>{{ t('servers.memory') }}</span>
              <span class="mono">{{ h.metrics.memory_percent }}% ({{ Math.round(h.metrics.memory_used_mb) }}/{{ Math.round(h.metrics.memory_total_mb) }} MB)</span>
            </div>
            <Sparkline :values="(h.history || []).map((x: any) => x.memory_percent)" :max="100" color="var(--ok)" :height="42" />
          </div>

          <div class="chart-box">
            <div class="chart-top">
              <span>{{ t('servers.diskRoot') }}</span>
              <span class="mono" :class="h.metrics.disk_percent >= 85 ? 'warn-txt' : ''">
                {{ h.metrics.disk_percent }}% ({{ h.metrics.disk_used_gb }}/{{ h.metrics.disk_total_gb }} GB)
              </span>
            </div>
            <div class="disk-bar">
              <div
                class="disk-fill"
                :class="h.metrics.disk_percent >= 85 ? 'warn' : ''"
                :style="{ width: `${Math.min(100, h.metrics.disk_percent)}%` }"
              />
            </div>
          </div>
        </div>

        <div v-if="h.metrics.extra?.tunnel_unit" class="extra-row mono">
          <span>{{ t('servers.systemdTunnel') }} ({{ h.metrics.extra.tunnel_unit }}):</span>
          <span class="pill" :class="h.metrics.extra.tunnel_unit_state === 'active' ? 'ok' : 'err'">
            {{ h.metrics.extra.tunnel_unit_state }}
          </span>
        </div>

        <div v-if="h.metrics.containers?.length" class="containers">
          <div class="sub-head">{{ t('servers.containers') }}</div>
          <div class="c-list">
            <div v-for="c in h.metrics.containers" :key="c.name" class="c-row mono">
              <span class="dot" :class="c.state === 'running' ? 'ok' : 'err'" />
              <span class="c-name">{{ c.name }}</span>
              <span class="c-status">{{ c.status }}</span>
            </div>
          </div>
        </div>
      </template>

      <div v-else class="empty-srv">
        {{ t('servers.empty', { id: h.id }) }}
      </div>
    </div>
  </div>
</template>

<style scoped>
.server-grid { display: grid; grid-template-columns: 1fr; gap: 18px; }
.srv-card { padding: 20px; }
.srv-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; }
.srv-name { font-size: 16px; font-weight: 600; }
.srv-meta { margin-top: 3px; font-size: 12px; color: var(--muted); }
.stat-strip {
  margin-top: 14px;
  padding: 10px 14px;
  border-radius: 10px;
  background: var(--bg-subtle);
  border: 1px solid var(--line);
  display: flex;
  flex-wrap: wrap;
  gap: 18px;
  font-size: 12px;
}
.lbl { color: var(--muted); margin-right: 4px; }
.charts-grid { margin-top: 16px; display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }
@media (max-width: 820px) { .charts-grid { grid-template-columns: 1fr; } }
.chart-box { padding: 14px; border-radius: 10px; border: 1px solid var(--line); background: var(--bg); }
.chart-top { display: flex; justify-content: space-between; font-size: 12.5px; margin-bottom: 10px; }
.warn-txt { color: var(--warn); font-weight: 600; }
.disk-bar { margin-top: 16px; height: 10px; border-radius: 99px; background: var(--line); overflow: hidden; }
.disk-fill { height: 100%; background: var(--text); border-radius: 99px; }
.disk-fill.warn { background: var(--warn); }
.extra-row { margin-top: 14px; display: flex; align-items: center; gap: 10px; font-size: 12.5px; }
.containers { margin-top: 16px; }
.sub-head { font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); margin-bottom: 8px; }
.c-list { display: flex; flex-direction: column; gap: 6px; }
.c-row { display: flex; align-items: center; gap: 8px; padding: 8px 12px; border-radius: 8px; background: var(--bg-subtle); border: 1px solid var(--line); font-size: 12.5px; }
.c-name { font-weight: 600; }
.c-status { margin-left: auto; color: var(--muted); }
.empty-srv { margin-top: 16px; font-size: 13px; color: var(--muted); }
</style>
