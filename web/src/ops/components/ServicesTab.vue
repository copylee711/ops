<script setup lang="ts">
import { ref } from 'vue'
import Sparkline from '../../components/Sparkline.vue'
import UptimeBar from '../../components/UptimeBar.vue'
import { apiFetch, formatTime, statusClass, statusLabel } from '../../lib/api'

defineProps<{
  data: any
}>()

const emit = defineEmits<{
  (e: 'refresh'): void
}>()

const busyId = ref('')
const feedback = ref('')

async function probeNow(id: string) {
  busyId.value = id
  feedback.value = ''
  try {
    const res = await apiFetch<any>(`/api/ops/monitors/${id}/check`, { method: 'POST' })
    feedback.value = `Probed ${id}: ${res.ok ? 'OK' : 'FAIL'} (${res.latencyMs ?? '—'} ms)`
    emit('refresh')
  } catch (e: any) {
    feedback.value = e?.message || 'Probe failed'
  } finally {
    busyId.value = ''
  }
}

async function toggleMaintenance(m: any) {
  busyId.value = m.id
  try {
    const enabled = m.status !== 'maintenance'
    await apiFetch(`/api/ops/monitors/${m.id}/maintenance`, {
      method: 'POST',
      body: JSON.stringify({
        enabled,
        duration_minutes: 60,
        note: enabled ? 'Planned maintenance (60m)' : '',
      }),
    })
    emit('refresh')
  } finally {
    busyId.value = ''
  }
}
</script>

<template>
  <div class="stack">
    <div v-if="feedback" class="card toast mono">{{ feedback }}</div>

    <!-- Monitors List -->
    <div class="card section">
      <div class="sec-head">
        <div>
          <h2>Monitored Services & Probes</h2>
          <p>HTTP, TCP, and SSH reverse tunnel checks (30s interval, 3-fail outage / 2-pass recovery)</p>
        </div>
      </div>

      <div class="mon-list">
        <div v-for="m in data.monitors || []" :key="m.id" class="mon-row">
          <div class="mon-head">
            <div>
              <div class="mon-title-line">
                <span class="mon-name">{{ m.name }}</span>
                <span class="pill neutral mono">{{ m.type.toUpperCase() }}</span>
                <span class="pill neutral">{{ m.public ? 'Public' : 'Internal' }}</span>
                <span class="pill neutral mono">node:{{ m.hostId }}</span>
              </div>
              <div class="mon-target mono">{{ m.target }}</div>
            </div>
            <div class="mon-actions">
              <span class="pill" :class="statusClass(m.status)">
                <span class="dot" :class="statusClass(m.status)" />
                {{ statusLabel(m.status) }}
              </span>
              <button class="btn btn-sm" :disabled="busyId === m.id" @click="probeNow(m.id)">
                Probe Now
              </button>
              <button class="btn btn-sm" :disabled="busyId === m.id" @click="toggleMaintenance(m)">
                {{ m.status === 'maintenance' ? 'End Maint' : 'Maint 1h' }}
              </button>
            </div>
          </div>

          <div class="mon-metrics">
            <div class="mon-bar">
              <div class="sub-lbl">30-Day Uptime ({{ m.uptime30d != null ? `${m.uptime30d.toFixed(2)}%` : '—' }})</div>
              <UptimeBar :days="m.days" :height="22" />
            </div>
            <div class="mon-spark">
              <div class="sub-lbl mono">
                Latency: {{ m.lastLatencyMs != null ? `${m.lastLatencyMs} ms` : '—' }}
                <span v-if="m.lastStatusCode"> · HTTP {{ m.lastStatusCode }}</span>
              </div>
              <Sparkline :values="(m.recent || []).map((r: any) => r.latency_ms)" :height="26" />
            </div>
          </div>

          <div v-if="m.lastError" class="mon-err mono">Last error: {{ m.lastError }}</div>
        </div>
      </div>
    </div>

    <!-- SSL Certificates -->
    <div class="card section">
      <div class="sec-head">
        <div>
          <h2>HTTPS Certificates</h2>
          <p>Automatic TLS expiration monitoring (warning alert &lt; 14 days)</p>
        </div>
      </div>

      <div class="table-wrap">
        <table class="tbl">
          <thead>
            <tr>
              <th>Service</th>
              <th>Subject</th>
              <th>Issuer</th>
              <th>Expires</th>
              <th>Days Left</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="c in data.certificates || []" :key="c.monitorId">
              <td class="bold">{{ c.name }}</td>
              <td class="mono">{{ c.subject || '—' }}</td>
              <td>{{ c.issuer || '—' }}</td>
              <td class="mono">{{ formatTime(c.expiresAt) }}</td>
              <td>
                <span
                  v-if="c.daysLeft != null"
                  class="pill mono"
                  :class="c.daysLeft < 14 ? 'warn' : 'ok'"
                >
                  {{ c.daysLeft }}d
                </span>
                <span v-else class="mono muted">—</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<style scoped>
.stack {
  display: flex;
  flex-direction: column;
  gap: 18px;
}
.toast {
  padding: 10px 14px;
  font-size: 12.5px;
  background: var(--bg-subtle);
}
.section {
  overflow: hidden;
}
.sec-head {
  padding: 18px 20px;
  border-bottom: 1px solid var(--line);
}
.sec-head h2 {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
}
.sec-head p {
  margin: 4px 0 0;
  font-size: 12.5px;
  color: var(--muted);
}
.mon-row {
  padding: 16px 20px;
  border-bottom: 1px solid var(--line);
}
.mon-row:last-child { border-bottom: none; }
.mon-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  flex-wrap: wrap;
}
.mon-title-line {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.mon-name {
  font-weight: 600;
  font-size: 14.5px;
}
.mon-target {
  margin-top: 3px;
  font-size: 12px;
  color: var(--muted);
}
.mon-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}
.mon-metrics {
  margin-top: 12px;
  display: grid;
  grid-template-columns: 1.5fr 1fr;
  gap: 16px;
  align-items: end;
}
@media (max-width: 720px) {
  .mon-metrics { grid-template-columns: 1fr; }
}
.sub-lbl {
  font-size: 11.5px;
  color: var(--muted);
  margin-bottom: 5px;
}
.mon-err {
  margin-top: 10px;
  padding: 7px 10px;
  border-radius: 8px;
  background: var(--err-soft);
  color: var(--err);
  font-size: 12px;
}
.table-wrap {
  overflow-x: auto;
}
.tbl {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}
.tbl th,
.tbl td {
  text-align: left;
  padding: 12px 20px;
  border-bottom: 1px solid var(--line);
}
.tbl th {
  font-size: 11.5px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--muted);
  font-weight: 600;
}
.tbl tr:last-child td { border-bottom: none; }
.bold { font-weight: 600; }
.muted { color: var(--muted); }
</style>
