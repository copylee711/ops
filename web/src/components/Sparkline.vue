<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  values: (number | null | undefined)[]
  color?: string
  height?: number
  max?: number
}>()

const h = computed(() => props.height ?? 34)
const points = computed(() => {
  const clean = props.values.map((v) => (typeof v === 'number' && Number.isFinite(v) ? v : null))
  const nums = clean.filter((v): v is number => v !== null)
  if (nums.length < 2) return ''
  const maxVal = props.max ?? Math.max(...nums, 1)
  const w = 160
  const step = w / Math.max(1, clean.length - 1)
  const pts: string[] = []
  clean.forEach((v, i) => {
    if (v === null) return
    const x = +(i * step).toFixed(1)
    const y = +(h.value - 3 - (Math.min(v, maxVal) / maxVal) * (h.value - 6)).toFixed(1)
    pts.push(`${x},${y}`)
  })
  return pts.join(' ')
})
</script>

<template>
  <svg :viewBox="`0 0 160 ${h}`" :height="h" class="spark" preserveAspectRatio="none">
    <polyline
      v-if="points"
      fill="none"
      :stroke="color || 'var(--accent)'"
      stroke-width="1.8"
      stroke-linecap="round"
      stroke-linejoin="round"
      :points="points"
    />
    <line v-else x1="0" :y1="h / 2" x2="160" :y2="h / 2" stroke="var(--line-strong)" stroke-dasharray="3 3" />
  </svg>
</template>

<style scoped>
.spark {
  width: 100%;
  display: block;
}
</style>
