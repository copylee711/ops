<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import LangToggle from '../components/LangToggle.vue'
import ThemeToggle from '../components/ThemeToggle.vue'
import { apiFetch, formatTime, setCsrfToken } from '../lib/api'
import { useI18n } from '../lib/i18n'
import AlertsTab from './components/AlertsTab.vue'
import ExportModal from './components/ExportModal.vue'
import IncidentsTab from './components/IncidentsTab.vue'
import LoginView from './components/LoginView.vue'
import OverviewTab from './components/OverviewTab.vue'
import ServersTab from './components/ServersTab.vue'
import ServicesTab from './components/ServicesTab.vue'

const { t } = useI18n()

const checkingAuth = ref(true)
const authenticated = ref(false)
const username = ref('')
const authSource = ref('')
const homepageBridgeEnabled = ref(true)

const activeTab = ref<'overview' | 'services' | 'servers' | 'incidents' | 'alerts'>('overview')
const exportOpen = ref(false)
const data = ref<any>(null)
const loadError = ref('')
let timer: number | undefined

const tabs = [
  { id: 'overview', key: 'ops.nav.overview' },
  { id: 'services', key: 'ops.nav.services' },
  { id: 'servers', key: 'ops.nav.servers' },
  { id: 'incidents', key: 'ops.nav.incidents' },
  { id: 'alerts', key: 'ops.nav.alerts' },
] as const

async function loadOverview() {
  try {
    data.value = await apiFetch('/api/ops/overview')
    loadError.value = ''
  } catch (e: any) {
    if (String(e?.message || '').includes('401')) {
      authenticated.value = false
      return
    }
    loadError.value = e?.message || 'Failed to load overview'
  }
}

async function checkAuth() {
  try {
    const res = await apiFetch<any>('/api/ops/auth/me')
    homepageBridgeEnabled.value = Boolean(res.homepageBridgeEnabled)
    if (res.authenticated) {
      authenticated.value = true
      username.value = res.username || 'admin'
      authSource.value = res.authSource || 'local'
      setCsrfToken(res.csrfToken || '')
      await loadOverview()
    }
  } catch {
    authenticated.value = false
  } finally {
    checkingAuth.value = false
  }
}

async function onAuthenticated(payload: { username: string; authSource: string; csrfToken: string }) {
  authenticated.value = true
  username.value = payload.username
  authSource.value = payload.authSource
  setCsrfToken(payload.csrfToken)
  await loadOverview()
}

async function logout() {
  try {
    await apiFetch('/api/ops/auth/logout', { method: 'POST' })
  } finally {
    authenticated.value = false
    data.value = null
    setCsrfToken('')
  }
}

onMounted(() => {
  checkAuth()
  timer = window.setInterval(() => {
    if (authenticated.value) loadOverview()
  }, 15000)
})
onUnmounted(() => {
  if (timer) clearInterval(timer)
})
</script>

<template>
  <div v-if="checkingAuth" class="boot">{{ t('ops.boot') }}</div>

  <LoginView
    v-else-if="!authenticated"
    :homepage-bridge-enabled="homepageBridgeEnabled"
    @authenticated="onAuthenticated"
  />

  <div v-else class="ops-shell">
    <header class="ops-header">
      <div class="ops-header-inner">
        <div class="brand">
          <div class="mark">C</div>
          <span class="brand-name">CopyLee Ops</span>
          <span class="pill neutral">{{ t('common.private') }}</span>
        </div>

        <nav class="nav">
          <button
            v-for="tab in tabs"
            :key="tab.id"
            type="button"
            class="nav-btn"
            :class="{ active: activeTab === tab.id }"
            @click="activeTab = tab.id"
          >
            {{ t(tab.key) }}
          </button>
        </nav>

        <div class="header-right">
          <button class="btn btn-sm" @click="exportOpen = true">{{ t('export.button') }}</button>
          <a class="btn btn-sm" :href="data?.statusUrl || 'https://status.copylee.cn'" target="_blank" rel="noopener">
            {{ t('common.statusPage') }} ↗
          </a>
          <button class="btn btn-sm" @click="loadOverview">{{ t('common.refresh') }}</button>
          <LangToggle />
          <ThemeToggle />
          <button class="btn btn-sm" @click="logout">{{ t('common.signOut') }}</button>
        </div>
      </div>
    </header>

    <main class="ops-main">
      <div class="meta-bar mono">
        <span>
          {{ t('ops.operator') }}: {{ username }} ({{ t(`ops.authSource.${authSource}`) }})
        </span>
        <span v-if="data?.updatedAt">{{ t('ops.lastSync') }}: {{ formatTime(data.updatedAt) }}</span>
      </div>

      <div v-if="loadError" class="card err-banner">{{ loadError }}</div>

      <template v-if="data">
        <OverviewTab v-if="activeTab === 'overview'" :data="data" @navigate="(tab: any) => (activeTab = tab)" />
        <ServicesTab v-else-if="activeTab === 'services'" :data="data" @refresh="loadOverview" />
        <ServersTab v-else-if="activeTab === 'servers'" :data="data" />
        <IncidentsTab v-else-if="activeTab === 'incidents'" :data="data" @refresh="loadOverview" />
        <AlertsTab v-else-if="activeTab === 'alerts'" :data="data" @refresh="loadOverview" />
      </template>
    </main>

    <ExportModal :open="exportOpen" @close="exportOpen = false" />
  </div>
</template>

<style scoped>
.boot {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--muted);
  font-size: 14px;
}
.ops-header {
  position: sticky;
  top: 0;
  z-index: 20;
  background: var(--header-bg);
  backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--line);
}
.ops-header-inner {
  max-width: 1180px;
  margin: 0 auto;
  padding: 12px 20px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}
.brand {
  display: flex;
  align-items: center;
  gap: 10px;
}
.mark {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  background: var(--text);
  color: var(--bg);
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 15px;
}
.brand-name {
  font-weight: 600;
  font-size: 15.5px;
  letter-spacing: -0.02em;
}
.nav {
  display: flex;
  gap: 4px;
}
.nav-btn {
  padding: 6px 12px;
  border-radius: 9px;
  border: none;
  background: transparent;
  color: var(--muted);
  font-size: 13.5px;
  font-weight: 500;
  cursor: pointer;
  transition: background 0.15s, color 0.15s;
}
.nav-btn:hover {
  color: var(--text);
}
.nav-btn.active {
  background: var(--bg-subtle);
  color: var(--text);
  box-shadow: inset 0 0 0 1px var(--line);
}
.header-right {
  display: flex;
  align-items: center;
  gap: 8px;
}
.ops-main {
  max-width: 1180px;
  margin: 0 auto;
  padding: 20px 20px 56px;
}
.meta-bar {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  color: var(--faint);
  margin-bottom: 14px;
}
.err-banner {
  padding: 12px 16px;
  margin-bottom: 16px;
  color: var(--err);
  background: var(--err-soft);
  border-color: transparent;
  font-size: 13px;
}
</style>
