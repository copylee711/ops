<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from '../../lib/i18n'

const { t } = useI18n()

defineProps<{
  open: boolean
}>()

const emit = defineEmits<{
  (e: 'close'): void
}>()

const scope = ref<'current' | 'recent' | 'anomalies'>('current')
const hours = ref<number>(24)
const format = ref<'json' | 'markdown'>('json')
const downloading = ref(false)
const err = ref('')

const hourChoices = computed(() =>
  scope.value === 'anomalies' ? [24, 72, 168] : [1, 6, 24, 72],
)

function selectScope(next: 'current' | 'recent' | 'anomalies') {
  scope.value = next
  if (next === 'anomalies' && ![24, 72, 168].includes(hours.value)) {
    hours.value = 168
  } else if (next === 'recent' && ![1, 6, 24, 72].includes(hours.value)) {
    hours.value = 24
  }
}

async function download() {
  downloading.value = true
  err.value = ''
  try {
    const qs = new URLSearchParams({
      scope: scope.value,
      format: format.value,
      hours: String(hours.value),
    })
    const resp = await fetch(`/api/ops/export?${qs.toString()}`, {
      credentials: 'include',
    })
    if (!resp.ok) {
      throw new Error(`HTTP ${resp.status}`)
    }
    const cd = resp.headers.get('content-disposition') || ''
    const match = cd.match(/filename="([^"]+)"/)
    const filename = match?.[1] || `copylee-ops-${scope.value}.${format.value === 'markdown' ? 'md' : 'json'}`
    const blob = await resp.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
    emit('close')
  } catch (e: any) {
    err.value = e?.message || t('export.failed')
  } finally {
    downloading.value = false
  }
}
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="backdrop" @click.self="emit('close')">
      <div class="card modal">
        <div class="m-head">
          <div>
            <h3>{{ t('export.title') }}</h3>
            <p>{{ t('export.sub') }}</p>
          </div>
          <button type="button" class="close-btn" @click="emit('close')">✕</button>
        </div>

        <div class="section">
          <div class="lbl">{{ t('export.scope') }}</div>
          <div class="scope-grid">
            <button
              type="button"
              class="choice"
              :class="{ active: scope === 'current' }"
              @click="selectScope('current')"
            >
              <span class="c-title">{{ t('export.scope.current') }}</span>
              <span class="c-desc">{{ t('export.scope.currentDesc') }}</span>
            </button>
            <button
              type="button"
              class="choice"
              :class="{ active: scope === 'recent' }"
              @click="selectScope('recent')"
            >
              <span class="c-title">{{ t('export.scope.recent') }}</span>
              <span class="c-desc">{{ t('export.scope.recentDesc') }}</span>
            </button>
            <button
              type="button"
              class="choice"
              :class="{ active: scope === 'anomalies' }"
              @click="selectScope('anomalies')"
            >
              <span class="c-title">{{ t('export.scope.anomalies') }}</span>
              <span class="c-desc">{{ t('export.scope.anomaliesDesc') }}</span>
            </button>
          </div>
        </div>

        <div v-if="scope !== 'current'" class="section">
          <div class="lbl">{{ t('export.window') }}</div>
          <div class="pill-row">
            <button
              v-for="h in hourChoices"
              :key="h"
              type="button"
              class="chip mono"
              :class="{ active: hours === h }"
              @click="hours = h"
            >
              {{ h === 168 ? t('export.7d') : `${h}h` }}
            </button>
          </div>
        </div>

        <div class="section">
          <div class="lbl">{{ t('export.format') }}</div>
          <div class="pill-row">
            <button
              type="button"
              class="chip mono"
              :class="{ active: format === 'json' }"
              @click="format = 'json'"
            >
              JSON (.json)
            </button>
            <button
              type="button"
              class="chip mono"
              :class="{ active: format === 'markdown' }"
              @click="format = 'markdown'"
            >
              Markdown (.md)
            </button>
          </div>
        </div>

        <div class="note">{{ t('export.privacyNote') }}</div>
        <div v-if="err" class="err-box">{{ err }}</div>

        <div class="m-foot">
          <button type="button" class="btn" @click="emit('close')">{{ t('export.cancel') }}</button>
          <button type="button" class="btn btn-primary" :disabled="downloading" @click="download">
            {{ downloading ? t('export.downloading') : t('export.download') }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.backdrop {
  position: fixed;
  inset: 0;
  z-index: 60;
  background: rgba(12, 13, 16, 0.45);
  backdrop-filter: blur(4px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
}
.modal {
  width: 100%;
  max-width: 500px;
  padding: 22px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.m-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
}
.m-head h3 {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
}
.m-head p {
  margin: 3px 0 0;
  font-size: 12.5px;
  color: var(--muted);
}
.close-btn {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  border: 1px solid var(--line);
  background: transparent;
  color: var(--muted);
  cursor: pointer;
}
.close-btn:hover {
  color: var(--text);
  border-color: var(--line-strong);
}
.section {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.lbl {
  font-size: 12px;
  font-weight: 600;
  color: var(--muted);
}
.scope-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 8px;
}
.choice {
  text-align: left;
  padding: 11px 13px;
  border-radius: 10px;
  border: 1px solid var(--line-strong);
  background: var(--bg);
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 2px;
  transition: border-color 0.15s, background 0.15s;
}
.choice:hover {
  border-color: var(--text-2);
}
.choice.active {
  border-color: var(--text);
  background: var(--bg-subtle);
  box-shadow: inset 0 0 0 1px var(--text);
}
.c-title {
  font-size: 13.5px;
  font-weight: 600;
}
.c-desc {
  font-size: 12px;
  color: var(--muted);
}
.pill-row {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.chip {
  padding: 7px 14px;
  border-radius: 9px;
  border: 1px solid var(--line-strong);
  background: var(--bg);
  font-size: 12.5px;
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}
.chip.active {
  background: var(--btn-bg);
  color: var(--btn-fg);
  border-color: var(--btn-bg);
}
.note {
  font-size: 12px;
  color: var(--muted);
  padding: 9px 12px;
  border-radius: 8px;
  background: var(--bg-subtle);
  border: 1px solid var(--line);
}
.err-box {
  font-size: 12.5px;
  color: var(--err);
  background: var(--err-soft);
  padding: 8px 12px;
  border-radius: 8px;
}
.m-foot {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 2px;
}
</style>
