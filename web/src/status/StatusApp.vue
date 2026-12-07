<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import LangToggle from '../components/LangToggle.vue'
import ThemeToggle from '../components/ThemeToggle.vue'
import UptimeBar from '../components/UptimeBar.vue'
import { apiFetch, formatTime, statusClass } from '../lib/api'
import { useI18n } from '../lib/i18n'

const { t, tStatus, tGroup, tServiceDesc, tIncStatus } = useI18n()

const loading = ref(true)
const fetchError = ref('')
const data = ref<any>(null)
let timer: number | undefined

async function load() {
  try {
    data.value = await apiFetch('/api/status/summary')
    fetchError.value = ''
  } catch (e: any) {
    fetchError.value = e?.message || 'Monitoring backend unreachable'
  } finally {
    loading.value = false
  }
}

const banner = computed(() => {
  if (fetchError.value) {
    return {
      cls: 'warn',
      title: t('statusPage.banner.unavailable.title'),
      desc: t('statusPage.banner.unavailable.desc'),
    }
  }
  const ov = data.value?.overall || 'unknown'
  if (ov === 'operational') {
    return {
      cls: 'ok',
      title: t('statusPage.banner.operational.title'),
      desc: t('statusPage.banner.operational.desc'),
    }
  }
  if (ov === 'degraded') {
    return {
      cls: 'warn',
      title: t('statusPage.banner.degraded.title'),
      desc: t('statusPage.banner.degraded.desc'),
    }
  }
  if (ov === 'outage') {
    return {
      cls: 'err',
      title: t('statusPage.banner.outage.title'),
      desc: t('statusPage.banner.outage.desc'),
    }
  }
  if (ov === 'maintenance') {
    return {
      cls: 'maint',
      title: t('statusPage.banner.maintenance.title'),
      desc: t('statusPage.banner.maintenance.desc'),
    }
  }
  return {
    cls: 'neutral',
    title: t('statusPage.banner.unknown.title'),
    desc: t('statusPage.banner.unknown.desc'),
  }
})

const groupedServices = computed(() => {
  const list = data.value?.services || []
  const map = new Map<string, any[]>()
  for (const s of list) {
    const g = s.group || 'Services'
    if (!map.has(g)) map.set(g, [])
    map.get(g)!.push(s)
  }
  return Array.from(map.entries())
})

onMounted(() => {
  load()
  timer = window.setInterval(load, 30000)
})
onUnmounted(() => {
  if (timer) clearInterval(timer)
})
</script>

<template>
  <div class="status-page">
    <header class="st-header">
      <div class="st-brand">
        <div class="logo-mark">C</div>
        <div>
          <div class="st-title">{{ t('statusPage.title') }}</div>
          <div class="st-sub mono">status.copylee.cn</div>
        </div>
      </div>
      <div class="st-actions">
        <span v-if="data?.updatedAt" class="updated mono">
          {{ t('common.updated', { time: formatTime(data.updatedAt) }) }}
        </span>
        <button class="btn btn-sm" @click="load">{{ t('common.refresh') }}</button>
        <LangToggle />
        <ThemeToggle />
      </div>
    </header>

    <main class="st-main">
      <section class="banner card" :class="banner.cls">
        <div class="banner-row">
          <span class="banner-dot" :class="banner.cls" />
          <div>
            <h1>{{ banner.title }}</h1>
            <p>{{ banner.desc }}</p>
          </div>
        </div>
      </section>

      <div v-if="loading && !data" class="empty">{{ t('common.loading') }}</div>

      <section v-for="[groupName, services] in groupedServices" :key="groupName" class="group-section">
        <div class="group-head">
          <h2>{{ tGroup(groupName) }}</h2>
          <span class="group-hint">{{ t('statusPage.uptime90Hint') }}</span>
        </div>

        <div class="card svc-list">
          <div v-for="svc in services" :key="svc.id" class="svc-row">
            <div class="svc-top">
              <div class="svc-meta">
                <a v-if="svc.url" :href="svc.url" target="_blank" rel="noopener" class="svc-name">
                  {{ svc.name }}
                </a>
                <span v-else class="svc-name">{{ svc.name }}</span>
                <span class="svc-desc">{{ tServiceDesc(svc.id, svc.description) }}</span>
              </div>
              <div class="svc-right">
                <span v-if="svc.avgLatencyMs != null" class="mono lat">{{ svc.avgLatencyMs }} ms</span>
                <span class="pill" :class="statusClass(svc.status)">
                  <span class="dot" :class="statusClass(svc.status)" />
                  {{ tStatus(svc.status) }}
                </span>
              </div>
            </div>

            <div class="svc-bar">
              <UptimeBar :days="svc.days" :height="26" />
              <div class="bar-legend mono">
                <span>{{ t('common.daysAgo90') }}</span>
                <span>
                  {{ svc.uptime90d != null ? t('common.uptimePct', { pct: svc.uptime90d.toFixed(2) }) : t('common.collecting') }}
                </span>
                <span>{{ t('common.today') }}</span>
              </div>
            </div>

            <div v-if="svc.maintenanceNote" class="maint-note">
              {{ t('statusPage.maintenancePrefix') }}{{ svc.maintenanceNote }}
            </div>
          </div>
        </div>
      </section>

      <section class="group-section">
        <div class="group-head">
          <h2>{{ t('statusPage.pastIncidents') }}</h2>
        </div>
        <div v-if="!data?.incidents?.length" class="card empty-inc">
          {{ t('statusPage.noIncidents') }}
        </div>
        <div v-else class="inc-list">
          <article v-for="inc in data.incidents" :key="inc.id" class="card inc-card">
            <div class="inc-top">
              <span class="inc-title">{{ inc.title }}</span>
              <span class="pill" :class="inc.status === 'resolved' ? 'ok' : statusClass(inc.severity)">
                {{ tIncStatus(inc.status) }}
              </span>
            </div>
            <p v-if="inc.message" class="inc-msg">{{ inc.message }}</p>
            <div class="inc-time mono">
              <span>{{ t('statusPage.started') }}: {{ formatTime(inc.startedAt) }}</span>
              <span v-if="inc.resolvedAt">{{ t('statusPage.resolved') }}: {{ formatTime(inc.resolvedAt) }}</span>
            </div>
          </article>
        </div>
      </section>
    </main>

    <footer class="st-footer">
      <span>{{ t('statusPage.footer') }}</span>
      <a href="https://copylee.cn" target="_blank" rel="noopener">copylee.cn</a>
    </footer>
  </div>
</template>

<style scoped>
.status-page {
  max-width: 860px;
  margin: 0 auto;
  padding: 28px 20px 56px;
}
.st-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 28px;
}
.st-brand {
  display: flex;
  align-items: center;
  gap: 12px;
}
.logo-mark {
  width: 38px;
  height: 38px;
  border-radius: 11px;
  background: var(--text);
  color: var(--bg);
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 18px;
}
.st-title {
  font-size: 18px;
  font-weight: 600;
  letter-spacing: -0.02em;
}
.st-sub {
  font-size: 12px;
  color: var(--muted);
}
.st-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}
.updated {
  font-size: 12px;
  color: var(--muted);
}
@media (max-width: 600px) {
  .updated { display: none; }
}
.banner {
  padding: 22px 24px;
  margin-bottom: 30px;
}
.banner.ok { border-left: 4px solid var(--ok); }
.banner.warn { border-left: 4px solid var(--warn); }
.banner.err { border-left: 4px solid var(--err); }
.banner.maint { border-left: 4px solid var(--maint); }
.banner-row {
  display: flex;
  align-items: center;
  gap: 16px;
}
.banner-dot {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  flex-shrink: 0;
}
.banner-dot.ok { background: var(--ok); box-shadow: 0 0 0 5px var(--ok-soft); }
.banner-dot.warn { background: var(--warn); box-shadow: 0 0 0 5px var(--warn-soft); }
.banner-dot.err { background: var(--err); box-shadow: 0 0 0 5px var(--err-soft); }
.banner-dot.maint { background: var(--maint); box-shadow: 0 0 0 5px var(--maint-soft); }
.banner-dot.neutral { background: var(--faint); }
.banner h1 {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
  letter-spacing: -0.02em;
}
.banner p {
  margin: 4px 0 0;
  font-size: 13.5px;
  color: var(--text-2);
}
.group-section {
  margin-bottom: 28px;
}
.group-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: 10px;
  padding: 0 2px;
}
.group-head h2 {
  margin: 0;
  font-size: 13.5px;
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--muted);
}
.group-hint {
  font-size: 12px;
  color: var(--faint);
}
.svc-list {
  overflow: hidden;
}
.svc-row {
  padding: 18px 20px;
  border-bottom: 1px solid var(--line);
}
.svc-row:last-child {
  border-bottom: none;
}
.svc-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}
.svc-meta {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.svc-name {
  font-size: 15px;
  font-weight: 600;
}
a.svc-name:hover {
  text-decoration: underline;
}
.svc-desc {
  font-size: 12.5px;
  color: var(--muted);
}
.svc-right {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}
.lat {
  font-size: 12px;
  color: var(--muted);
}
.bar-legend {
  display: flex;
  justify-content: space-between;
  margin-top: 4px;
  font-size: 11px;
  color: var(--faint);
}
.maint-note {
  margin-top: 10px;
  padding: 8px 12px;
  border-radius: 8px;
  background: var(--maint-soft);
  color: var(--maint);
  font-size: 12.5px;
}
.empty,
.empty-inc {
  padding: 24px;
  text-align: center;
  font-size: 13.5px;
  color: var(--muted);
}
.inc-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.inc-card {
  padding: 16px 20px;
}
.inc-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.inc-title {
  font-weight: 600;
  font-size: 14.5px;
}
.inc-msg {
  margin: 8px 0 0;
  font-size: 13px;
  color: var(--text-2);
  white-space: pre-line;
}
.inc-time {
  margin-top: 10px;
  display: flex;
  gap: 16px;
  font-size: 11.5px;
  color: var(--faint);
}
.st-footer {
  margin-top: 44px;
  padding-top: 20px;
  border-top: 1px solid var(--line);
  display: flex;
  justify-content: space-between;
  font-size: 12.5px;
  color: var(--muted);
}
.st-footer a:hover {
  color: var(--text);
}
</style>
