<script setup lang="ts">
import { ref } from 'vue'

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
}>()

const hovered = ref<DayBar | null>(null)
</script>

<template>
  <div class="uptime-wrap">
    <div class="bars" :style="{ height: `${height ?? 28}px` }" @mouseleave="hovered = null">
      <div
        v-for="d in days"
        :key="d.day"
        class="bar"
        :class="d.status"
        @mouseenter="hovered = d"
      />
    </div>
    <div v-if="hovered" class="tooltip mono">
      <span>{{ hovered.day }}</span>
      <span v-if="hovered.uptime !== null">{{ hovered.uptime.toFixed(2) }}% ({{ hovered.total }} checks)</span>
      <span v-else>No data</span>
      <span v-if="hovered.avgLatencyMs !== null">{{ hovered.avgLatencyMs }} ms</span>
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
  border-radius: 2px;
  background: var(--nodata);
  transition: transform 0.1s, opacity 0.1s;
}
.bar:hover {
  transform: scaleY(1.12);
  opacity: 0.9;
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
.tooltip {
  margin-top: 6px;
  display: inline-flex;
  gap: 12px;
  font-size: 11.5px;
  color: var(--muted);
}
</style>
