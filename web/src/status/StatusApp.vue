<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import ThemeToggle from '../components/ThemeToggle.vue'
import UptimeBar from '../components/UptimeBar.vue'
import { apiFetch, formatTime, statusClass, statusLabel } from '../lib/api'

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
    return { cls: 'warn', title: 'Monitoring Unavailable', desc: 'Unable to reach status backend. Displayed data may be stale.' }
  }
  const ov = data.value?.overall || 'unknown'
  if (ov === 'operational') {
    return { cls: 'ok', title: 'All Systems Operational', desc: 'All monitored services are running normally.' }
  }
  if (ov === 'degraded') {
    return { cls: 'warn', title: 'Partial System Degradation', desc: 'Some services are experiencing elevated latency or intermittent errors.' }
  }
  if (ov === 'outage') {
    return { cls: 'err', title: 'Service Outage Detected', desc: 'One or more services are currently unavailable.' }
  }
  if (ov === 'maintenance') {
    return { cls: 'maint', title: 'Scheduled Maintenance', desc: 'Planned maintenance is currently in progress.' }
  }
  return { cls: 'neutral', title: 'Initializing Checks', desc: 'Collecting initial health metrics.' }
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
          <div class="st-title">CopyLee Status</div>
          <div class="st-sub mono">status.copylee.cn</div>
        </div>
      </div>
      <div class="st-actions">
        <span v-if="data?.updatedAt" class="updated mono">Updated {{ formatTime(data.updatedAt) }}</span>
        <button class="btn btn-sm" @click="load">Refresh</button>
        <ThemeToggle />
      </div>
    </header>

    <main class="st-main">
      <!-- Overall Banner -->
      <section class="banner card" :class="banner.cls">
        <div class="banner-row">
          <span class="banner-dot" :class="banner.cls" />
          <div>
            <h1>{{ banner.title }}</h1>
            <p>{{ banner.desc }}</p>
          </div>
        </div>
      </section>

      <div v-if="loading && !data" class="empty">Loading service status...</div>

      <!-- Service Groups -->
      <section v-for="[groupName, services] in groupedServices" :key="groupName" class="group-section">
        <div class="group-head">
          <h2>{{ groupName }}</h2>
          <span class="group-hint">Uptime over the past 90 days</span>
        </div>

        <div class="card svc-list">
          <div v-for="svc in services" :key="svc.id" class="svc-row">
            <div class="svc-top">
              <div class="svc-meta">
                <a v-if="svc.url" :href="svc.url" target="_blank" rel="noopener" class="svc-name">
                  {{ svc.name }}
                </a>
                <span v-else class="svc-name">{{ svc.name }}</span>
                <span class="svc-desc">{{ svc.description }}</span>
              </div>
              <div class="svc-right">
                <span v-if="svc.avgLatencyMs != null" class="mono lat">{{ svc.avgLatencyMs }} ms</span>
                <span class="pill" :class="statusClass(svc.status)">
                  <span class="dot" :class="statusClass(svc.status)" />
                  {{ statusLabel(svc.status) }}
                </span>
              </div>
            </div>

            <div class="svc-bar">
              <UptimeBar :days="svc.days" :height="26" />
              <div class="bar-legend mono">
                <span>90 days ago</span>
                <span>{{ svc.uptime90d != null ? `${svc.uptime90d.toFixed(2)}% uptime` : 'Collecting data' }}</span>
                <span>Today</span>
              </div>
            </div>

            <div v-if="svc.maintenanceNote" class="maint-note">
              Maintenance: {{ svc.maintenanceNote }}
            </div>
          </div>
        </div>
      </section>

      <!-- Past Incidents -->
      <section class="group-section">
        <div class="group-head">
          <h2>Past Incidents</h2>
        </div>
        <div v-if="!data?.incidents?.length" class="card empty-inc">
          No incidents reported.
        </div>
        <div v-else class="inc-list">
          <article v-for="inc in data.incidents" :key="inc.id" class="card inc-card">
            <div class="inc-top">
              <span class="inc-title">{{ inc.title }}</span>
              <span class="pill" :class="inc.status === 'resolved' ? 'ok' : statusClass(inc.severity)">
                {{ inc.status }}
              </span>
            </div>
            <p v-if="inc.message" class="inc-msg">{{ inc.message }}</p>
            <div class="inc-time mono">
              <span>Started: {{ formatTime(inc.startedAt) }}</span>
              <span v-if="inc.resolvedAt">Resolved: {{ formatTime(inc.resolvedAt) }}</span>
            </div>
          </article>
        </div>
      </section>
    </main>

    <footer class="st-footer">
      <span>© 2026 CopyLee · Powered by CopyLee Infrastructure</span>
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
  gap: 10px;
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
  font-size: 14px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.06em;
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
  margin-top: 6px;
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
