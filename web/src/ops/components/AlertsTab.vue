<script setup lang="ts">
import { ref } from 'vue'
import { apiFetch, formatTime, statusClass } from '../../lib/api'

defineProps<{
  data: any
}>()

const emit = defineEmits<{
  (e: 'refresh'): void
}>()

const sending = ref(false)
const testResult = ref('')
const testError = ref('')

async function sendTest() {
  sending.value = true
  testResult.value = ''
  testError.value = ''
  try {
    const res = await apiFetch<any>('/api/ops/alerts/test', {
      method: 'POST',
      body: JSON.stringify({}),
    })
    testResult.value = `测试邮件已发送：${res.subject}`
    emit('refresh')
  } catch (e: any) {
    testError.value = e?.message || '发送失败'
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <div class="stack">
    <div class="card cfg-card">
      <div class="cfg-head">
        <div>
          <h2>Email Alerting Channel (Independent SMTP)</h2>
          <p>Ops sends alerts directly through SMTP — never dependent on Homepage API availability.</p>
        </div>
        <button class="btn btn-primary" :disabled="sending || !data.alertConfig?.smtpConfigured" @click="sendTest">
          {{ sending ? 'Sending...' : 'Send Test Email' }}
        </button>
      </div>

      <div v-if="testResult" class="msg ok">{{ testResult }}</div>
      <div v-if="testError" class="msg err">{{ testError }}</div>

      <div class="cfg-grid mono">
        <div class="cfg-item">
          <span class="lbl">Status</span>
          <span class="pill" :class="data.alertConfig?.smtpConfigured ? 'ok' : 'warn'">
            {{ data.alertConfig?.smtpConfigured ? 'Configured' : 'Not Configured' }}
          </span>
        </div>
        <div class="cfg-item">
          <span class="lbl">SMTP Server</span>
          <span>{{ data.alertConfig?.smtpHost || '—' }}:{{ data.alertConfig?.smtpPort }} ({{ data.alertConfig?.smtpSecurity }})</span>
        </div>
        <div class="cfg-item">
          <span class="lbl">From</span>
          <span>{{ data.alertConfig?.smtpFrom || '—' }}</span>
        </div>
        <div class="cfg-item">
          <span class="lbl">Recipients</span>
          <span>{{ (data.alertConfig?.recipients || []).join(', ') || '—' }}</span>
        </div>
        <div class="cfg-item">
          <span class="lbl">Host Thresholds</span>
          <span>CPU ≥ {{ data.alertConfig?.cpuThreshold }}% · RAM ≥ {{ data.alertConfig?.memoryThreshold }}% · Disk ≥ {{ data.alertConfig?.diskThreshold }}%</span>
        </div>
        <div class="cfg-item">
          <span class="lbl">SSL Warning</span>
          <span>&lt; {{ data.alertConfig?.certWarnDays }} days before expiry</span>
        </div>
      </div>
    </div>

    <div class="card log-card">
      <div class="sec-head">
        <h2>Alert Delivery History</h2>
      </div>
      <div v-if="!data.alerts?.length" class="empty">No alert events recorded yet.</div>
      <div v-else class="table-wrap">
        <table class="tbl">
          <thead>
            <tr>
              <th>Time</th>
              <th>Severity</th>
              <th>Target</th>
              <th>Subject</th>
              <th>Delivery</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="a in data.alerts" :key="a.id">
              <td class="mono">{{ formatTime(a.created_at) }}</td>
              <td>
                <span class="pill" :class="statusClass(a.severity === 'resolved' ? 'operational' : a.severity)">
                  {{ a.severity }}
                </span>
              </td>
              <td class="mono">{{ a.target_type }}:{{ a.target_id }}</td>
              <td>{{ a.subject }}</td>
              <td>
                <span class="pill mono" :class="a.delivery_status === 'sent' ? 'ok' : a.delivery_status === 'failed' ? 'err' : 'neutral'">
                  {{ a.delivery_status }}
                </span>
                <div v-if="a.delivery_error" class="err-sub mono">{{ a.delivery_error }}</div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<style scoped>
.stack { display: flex; flex-direction: column; gap: 18px; }
.cfg-card { padding: 20px; }
.cfg-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; flex-wrap: wrap; }
.cfg-head h2 { margin: 0; font-size: 15px; }
.cfg-head p { margin: 4px 0 0; font-size: 12.5px; color: var(--muted); }
.msg { margin-top: 12px; padding: 10px 14px; border-radius: 10px; font-size: 13px; }
.msg.ok { background: var(--ok-soft); color: var(--ok); }
.msg.err { background: var(--err-soft); color: var(--err); }
.cfg-grid {
  margin-top: 16px;
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12px;
}
@media (max-width: 720px) { .cfg-grid { grid-template-columns: 1fr; } }
.cfg-item {
  padding: 12px;
  border-radius: 10px;
  background: var(--bg-subtle);
  border: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  gap: 5px;
  font-size: 12.5px;
}
.lbl { font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); }
.log-card { overflow: hidden; }
.sec-head { padding: 16px 20px; border-bottom: 1px solid var(--line); }
.sec-head h2 { margin: 0; font-size: 15px; }
.empty { padding: 24px; text-align: center; color: var(--muted); font-size: 13px; }
.table-wrap { overflow-x: auto; }
.tbl { width: 100%; border-collapse: collapse; font-size: 13px; }
.tbl th, .tbl td { text-align: left; padding: 12px 18px; border-bottom: 1px solid var(--line); }
.tbl th { font-size: 11.5px; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); }
.tbl tr:last-child td { border-bottom: none; }
.err-sub { margin-top: 4px; font-size: 11px; color: var(--err); }
</style>
