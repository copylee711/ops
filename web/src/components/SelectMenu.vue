<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'

export interface SelectOption {
  value: string
  label: string
}

const props = defineProps<{
  modelValue: string
  options: SelectOption[]
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
}>()

const open = ref(false)
const rootEl = ref<HTMLElement | null>(null)

function currentLabel() {
  return props.options.find((o) => o.value === props.modelValue)?.label ?? props.modelValue
}

function choose(val: string) {
  emit('update:modelValue', val)
  open.value = false
}

function onDocClick(e: MouseEvent) {
  if (open.value && rootEl.value && !rootEl.value.contains(e.target as Node)) {
    open.value = false
  }
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape') open.value = false
}

onMounted(() => {
  document.addEventListener('click', onDocClick)
  document.addEventListener('keydown', onKeydown)
})
onUnmounted(() => {
  document.removeEventListener('click', onDocClick)
  document.removeEventListener('keydown', onKeydown)
})
</script>

<template>
  <div ref="rootEl" class="sel-wrap">
    <button type="button" class="sel-trigger" :class="{ open }" @click="open = !open">
      <span>{{ currentLabel() }}</span>
      <svg class="chev" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <path d="M6 9l6 6 6-6" />
      </svg>
    </button>

    <div v-if="open" class="sel-menu">
      <button
        v-for="opt in options"
        :key="opt.value"
        type="button"
        class="sel-opt"
        :class="{ active: opt.value === modelValue }"
        @click="choose(opt.value)"
      >
        <span>{{ opt.label }}</span>
        <svg v-if="opt.value === modelValue" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2">
          <path d="M20 6L9 17l-5-5" />
        </svg>
      </button>
    </div>
  </div>
</template>

<style scoped>
.sel-wrap {
  position: relative;
  width: 100%;
}
.sel-trigger {
  width: 100%;
  height: 39px;
  padding: 0 12px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--line-strong);
  background: var(--bg);
  color: var(--text);
  font-size: 13.5px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  cursor: pointer;
  transition: border-color 0.15s, box-shadow 0.15s;
}
.sel-trigger:hover {
  border-color: var(--text-2);
}
.sel-trigger.open {
  border-color: var(--field-focus-border);
  box-shadow: var(--field-focus-shadow);
}
.chev {
  color: var(--muted);
  transition: transform 0.15s;
  flex-shrink: 0;
}
.sel-trigger.open .chev {
  transform: rotate(180deg);
}
.sel-menu {
  position: absolute;
  top: calc(100% + 6px);
  left: 0;
  right: 0;
  z-index: 40;
  padding: 5px;
  border-radius: 12px;
  border: 1px solid var(--line-strong);
  background: var(--surface);
  box-shadow: 0 12px 32px -12px rgba(17, 24, 39, 0.22);
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.sel-opt {
  width: 100%;
  padding: 8px 10px;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: var(--text-2);
  font-size: 13px;
  text-align: left;
  display: flex;
  align-items: center;
  justify-content: space-between;
  cursor: pointer;
  transition: background 0.12s, color 0.12s;
}
.sel-opt:hover {
  background: var(--bg-subtle);
  color: var(--text);
}
.sel-opt.active {
  background: var(--bg-subtle);
  color: var(--text);
  font-weight: 600;
}
</style>
