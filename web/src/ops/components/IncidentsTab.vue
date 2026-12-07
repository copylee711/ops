<script setup lang="ts">
import { computed, ref } from 'vue'
import SelectMenu from '../../components/SelectMenu.vue'
import { apiFetch, formatTime, statusClass } from '../../lib/api'
import { useI18n } from '../../lib/i18n'

const { t, tIncStatus } = useI18n()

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

const severityOptions = computed(() => [
  { value: 'minor', label: t('severity.minor') },
  { value: 'major', label: t('severity.major') },
  { value: 'critical', label: t('severity.critical') },
  { value: 'maintenance', label: t('severity.maintenance') },
])

const statusOptions = computed(() => [
  { value: 'investigating', label: t('incStatus.investigating') },
  { value: 'identified', label: t('incStatus.identified') },
  { value: 'monitoring', label: t('incStatus.monitoring') },
  { value: 'scheduled', label: t('incStatus.scheduled') },
  { value: 'resolved', label: t('incStatus.resolved') },
])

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

function exportIncident(id: number, fmt: 'json' | 'markdown' = 'markdown') {
  window.location.href = `/api/ops/export?incident_id=${id}&format=${fmt}`
}
</script>

<template>
  <div class="stack">
    <form class="card form-card" @submit.prevent="create">
      <h2>{{ t('incidents.createTitle') }}</h2>
      <div class="form-grid">
        <input v-model="title" class="input" :placeholder="t('incidents.titlePlaceholder')" required />
        <SelectMenu v-model="severity" :options="severityOptions" />
        <SelectMenu v-model="status" :options="statusOptions" />
      </div>
      <textarea v-model="message" class="textarea" rows="3" :placeholder="t('incidents.msgPlaceholder')" />
      <div class="form-foot">
        <label class="chk">
          <input v-model="isPublic" type="checkbox" class="cb" />
          <span>{{ t('incidents.showPublic') }}</span>
          <code>status.copylee.cn</code>
        </label>
        <button class="btn btn-primary" type="submit" :disabled="submitting">
          {{ t('incidents.publish') }}
        </button>
      </div>
    </form>

    <div class="card list-card">
      <div class="sec-head">
        <h2>{{ t('incidents.historyTitle') }}</h2>
      </div>
      <div v-if="!data.incidents?.length" class="empty">{{ t('incidents.empty') }}</div>
      <div v-else>
        <div v-for="inc in data.incidents" :key="inc.id" class="inc-row">
          <div class="inc-top">
            <div class="inc-left">
              <span class="inc-title">{{ inc.title }}</span>
              <span class="pill" :class="inc.status === 'resolved' ? 'ok' : statusClass(inc.severity)">
                {{ tIncStatus(inc.status) }}
              </span>
              <span class="pill neutral">{{ inc.is_public ? t('common.public') : t('common.internal') }}</span>
              <span v-if="inc.is_auto" class="pill neutral">{{ t('common.auto') }}</span>
            </div>
            <div class="inc-actions">
              <button class="btn btn-sm" @click="exportIncident(inc.id, 'markdown')">
                {{ t('export.incidentBtn') }} (.md)
              </button>
              <button class="btn btn-sm" @click="exportIncident(inc.id, 'json')">
                JSON
              </button>
              <button v-if="inc.status !== 'resolved'" class="btn btn-sm" @click="resolveIncident(inc.id)">
                {{ t('incidents.markResolved') }}
              </button>
            </div>
          </div>
          <p v-if="inc.message" class="inc-msg">{{ inc.message }}</p>
          <div class="inc-time mono">
            <span>{{ t('statusPage.started') }}: {{ formatTime(inc.started_at) }}</span>
            <span v-if="inc.resolved_at">{{ t('statusPage.resolved') }}: {{ formatTime(inc.resolved_at) }}</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.stack { display: flex; flex-direction: column; gap: 18px; }
.form-card { padding: 20px; display: flex; flex-direction: column; gap: 12px; }
.form-card h2 { margin: 0; font-size: 15px; font-weight: 600; }
.form-grid { display: grid; grid-template-columns: 2fr 1fr 1fr; gap: 10px; }
@media (max-width: 720px) { .form-grid { grid-template-columns: 1fr; } }
.form-foot { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
.chk { display: inline-flex; align-items: center; gap: 8px; font-size: 13px; color: var(--text-2); cursor: pointer; }
.list-card { overflow: hidden; }
.sec-head { padding: 16px 20px; border-bottom: 1px solid var(--line); }
.sec-head h2 { margin: 0; font-size: 15px; font-weight: 600; }
.empty { padding: 28px; text-align: center; color: var(--muted); font-size: 13px; }
.inc-row { padding: 16px 20px; border-bottom: 1px solid var(--line); }
.inc-row:last-child { border-bottom: none; }
.inc-top { display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; }
.inc-left { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.inc-actions { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.inc-title { font-weight: 600; font-size: 14px; }
.inc-msg { margin: 8px 0 0; font-size: 13px; color: var(--text-2); white-space: pre-line; }
.inc-time { margin-top: 8px; display: flex; gap: 16px; font-size: 11.5px; color: var(--faint); }
</style>
