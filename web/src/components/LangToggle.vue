<script setup lang="ts">
import { useI18n } from '../lib/i18n'

const { locale, t, toggleLocale } = useI18n()
</script>

<template>
  <button
    class="lang-btn mono"
    type="button"
    @click="toggleLocale"
    :title="t('common.switchLang')"
  >
    {{ locale === 'zh-CN' ? 'EN' : '中' }}
  </button>
</template>

<style scoped>
.lang-btn {
  height: 34px;
  min-width: 34px;
  padding: 0 9px;
  border-radius: 10px;
  border: 1px solid var(--line);
  background: var(--surface);
  color: var(--text-2);
  font-size: 12px;
  font-weight: 600;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: border-color 0.15s, color 0.15s, background 0.15s;
}
.lang-btn:hover {
  border-color: var(--line-strong);
  color: var(--text);
}
</style>
