<script setup lang="ts">
import { ref } from 'vue'
import { apiFetch, formatTime, statusClass } from '../../lib/api'

defineProps<{
  data: any
}>()

const emit = defineEmits<{
  (e: 'refresh'): void
}>()

const title = ref('')
const message = ref('')
const severity = ref('minor')
const status = ref('investigating')
const isPublic = ref(true)
const submitting = ref(false)

async function create() {
  if (!title.value.trim()) return
  submitting.value = true
  try {
    await apiFetch('/api/ops/incidents', {
      method: 'POST',
      body: JSON.stringify({
        title: title.value.trim(),
        message: message.value.trim(),
        severity: severity.value,
        status: status.value,
        is_public: isPublic.value,
      }),
    })
    title.value = ''
    message.value = ''
    emit('refresh')
  } finally {
    submitting.value = false
  }
}

async function resolveIncident(id: number) {
  await apiFetch(`/api/ops/incidents/${id}`, {
    method: 'PATCH',
    body: JSON.stringify({ status: 'resolved' }),
  })
  emit('refresh')
}
</script>

<template>
  <div class="stack">
    <form class="card form-card" @submit.prevent="create">
      <h2>Create Incident / Maintenance Notice</h2>
      <div class="form-grid">
        <input v-model="title" class="input" placeholder="Incident or maintenance title..." required />
        <select v-model="severity" class="select">
          <option value="minor">Minor</option>
          <option value="major">Major</option>
          <option value="critical">Critical</option>
          <option value="maintenance">Maintenance</option>
        </select>
        <select v-model="status" class="select">
          <option value="investigating">Investigating</option>
          <option value="identified">Identified</option>
          <option value="monitoring">Monitoring</option>
          <option value="scheduled">Scheduled</option>
          <option value="resolved">Resolved</option>
        </select>
      </div>
      <textarea v-model="message" class="textarea" rows="3" placeholder="Public impact details or maintenance window..." />
      <div class="form-foot">
        <label class="chk">
          <input v-model="isPublic" type="checkbox" />
          Show on public <code>status.copylee.cn</code>
        </label>
        <button class="btn btn-primary" type="submit" :disabled="submitting">Publish</button>
      </div>
    </form>

    <div class="card list-card">
      <div class="sec-head">
        <h2>Incident History</h2>
      </div>
      <div v-if="!data.incidents?.length" class="empty">No incidents recorded.</div>
      <div v-else>
        <div v-for="inc in data.incidents" :key="inc.id" class="inc-row">
          <div class="inc-top">
            <div class="inc-left">
              <span class="inc-title">{{ inc.title }}</span>
              <span class="pill" :class="inc.status === 'resolved' ? 'ok' : statusClass(inc.severity)">
                {{ inc.status }}
              </span>
              <span class="pill neutral">{{ inc.is_public ? 'Public' : 'Internal' }}</span>
              <span v-if="inc.is_auto" class="pill neutral">Auto</span>
            </div>
            <button v-if="inc.status !== 'resolved'" class="btn btn-sm" @click="resolveIncident(inc.id)">
              Mark Resolved
            </button>
          </div>
          <p v-if="inc.message" class="inc-msg">{{ inc.message }}</p>
          <div class="inc-time mono">
            <span>Started: {{ formatTime(inc.started_at) }}</span>
            <span v-if="inc.resolved_at">Resolved: {{ formatTime(inc.resolved_at) }}</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.stack { display: flex; flex-direction: column; gap: 18px; }
.form-card { padding: 20px; display: flex; flex-direction: column; gap: 12px; }
.form-card h2 { margin: 0; font-size: 15px; }
.form-grid { display: grid; grid-template-columns: 2fr 1fr 1fr; gap: 10px; }
@media (max-width: 720px) { .form-grid { grid-template-columns: 1fr; } }
.form-foot { display: flex; justify-content: space-between; align-items: center; gap: 12px; }
.chk { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--text-2); }
.list-card { overflow: hidden; }
.sec-head { padding: 16px 20px; border-bottom: 1px solid var(--line); }
.sec-head h2 { margin: 0; font-size: 15px; }
.empty { padding: 24px; text-align: center; color: var(--muted); font-size: 13px; }
.inc-row { padding: 16px 20px; border-bottom: 1px solid var(--line); }
.inc-row:last-child { border-bottom: none; }
.inc-top { display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; }
.inc-left { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.inc-title { font-weight: 600; font-size: 14px; }
.inc-msg { margin: 8px 0 0; font-size: 13px; color: var(--text-2); white-space: pre-line; }
.inc-time { margin-top: 8px; display: flex; gap: 16px; font-size: 11.5px; color: var(--faint); }
</style>
