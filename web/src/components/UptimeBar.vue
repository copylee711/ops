<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from '../lib/i18n'

export interface DayBar {
  day: string
  status: string
  uptime: number | null
  total: number
  avgLatencyMs: number | null
}

defineProps<{
  days: DayBar[]
  height?: number
  showHint?: boolean
}>()

const { t } = useI18n()
const hovered = ref<DayBar | null>(null)
</script>

<template>
  <div class="uptime-wrap">
    <div class="bars" :style="{ height: `${height ?? 28}px` }" @mouseleave="hovered = null">
      <div
        v-for="d in days"
        :key="d.day"
        class="bar"
        :class="[d.status, { active: hovered?.day === d.day }]"
        @mouseenter="hovered = d"
      />
    </div>
    <!-- Fixed-height reserved detail slot: zero layout shift on hover -->
    <div class="detail-slot mono" :class="{ idle: !hovered }">
      <template v-if="hovered">
        <span class="d-date">{{ hovered.day }}</span>
        <span v-if="hovered.uptime !== null" class="d-pct">
          {{ hovered.uptime.toFixed(2) }}% ({{ t('common.checks', { n: hovered.total }) }})
        </span>
        <span v-else class="d-empty">{{ t('common.noData') }}</span>
        <span v-if="hovered.avgLatencyMs !== null" class="d-lat">{{ hovered.avgLatencyMs }} ms</span>
      </template>
      <span v-else-if="showHint !== false" class="d-hint">{{ t('common.hoverHint') }}</span>
    </div>
  </div>
</template>

<style scoped>
.uptime-wrap {
  position: relative;
}
.bars {
  display: flex;
  align-items: stretch;
  gap: 2px;
  width: 100%;
}
.bar {
  flex: 1;
  min-width: 2px;
  border-radius: 3px;
  background: var(--nodata);
  cursor: pointer;
  transition: opacity 0.12s, filter 0.12s;
}
.bar:hover,
.bar.active {
  filter: brightness(0.86);
  box-shadow: inset 0 0 0 1px rgba(0, 0, 0, 0.14);
}
.bar.operational {
  background: var(--ok);
}
.bar.degraded {
  background: var(--warn);
}
.bar.outage {
  background: var(--err);
}
.detail-slot {
  height: 22px;
  line-height: 22px;
  margin-top: 6px;
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 11.5px;
  color: var(--text-2);
  overflow: hidden;
  white-space: nowrap;
}
.detail-slot.idle {
  color: var(--faint);
}
.d-date {
  font-weight: 600;
  color: var(--text);
}
.d-lat {
  color: var(--muted);
}
.d-hint {
  font-family: var(--font);
  font-size: 11.5px;
}
</style>
