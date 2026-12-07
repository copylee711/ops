<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from '../lib/i18n'

const { t } = useI18n()
const theme = ref<'light' | 'dark'>('light')

function apply(next: 'light' | 'dark') {
  theme.value = next
  document.documentElement.setAttribute('data-theme', next)
  localStorage.setItem('copylee-ops-theme', next)
}

function toggle() {
  apply(theme.value === 'dark' ? 'light' : 'dark')
}

onMounted(() => {
  const saved = localStorage.getItem('copylee-ops-theme') as 'light' | 'dark' | null
  if (saved === 'light' || saved === 'dark') {
    apply(saved)
  } else if (window.matchMedia('(prefers-color-scheme: dark)').matches) {
    apply('dark')
  }
})
</script>

<template>
  <button
    class="theme-btn"
    type="button"
    @click="toggle"
    :title="theme === 'dark' ? t('common.switchLight') : t('common.switchDark')"
  >
    <svg v-if="theme === 'dark'" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" />
    </svg>
    <svg v-else width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
      <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
    </svg>
  </button>
</template>

<style scoped>
.theme-btn {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  border: 1px solid var(--line);
  background: var(--surface);
  color: var(--text-2);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: border-color 0.15s, color 0.15s;
}
.theme-btn:hover {
  border-color: var(--line-strong);
  color: var(--text);
}
</style>
