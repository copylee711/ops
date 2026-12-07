<script setup lang="ts">
import { computed, ref } from 'vue'
import { statusClass } from '../lib/api'
import { useI18n } from '../lib/i18n'

const props = defineProps<{
  hosts: any[]
  monitors: any[]
}>()

const { t, tStatus } = useI18n()

interface GraphNode {
  id: string
  kind: 'host' | 'monitor'
  label: string
  sub: string
  status: string
  latencyMs?: number | null
  col: number
  x: number
  y: number
}

interface GraphEdge {
  id: string
  from: string
  to: string
  kind: 'host' | 'depends'
  status: string
  path: string
}

const NODE_W = 196
const NODE_H = 58
const COL_X = [24, 300, 576]
const ROW_GAP = 16
const TOP_PAD = 42

const hoveredId = ref<string | null>(null)

const graph = computed(() => {
  const hosts = props.hosts || []
  const monitors = props.monitors || []
  const monMap = new Map<string, any>(monitors.map((m) => [m.id, m]))

  // Compute topological depth for monitors (0 = no dependsOn, 1+ = depends on others)
  const depthMemo = new Map<string, number>()
  function getDepth(id: string, trail = new Set<string>()): number {
    if (depthMemo.has(id)) return depthMemo.get(id)!
    if (trail.has(id)) return 1
    trail.add(id)
    const m = monMap.get(id)
    const deps: string[] = m?.dependsOn || []
    if (!deps.length) {
      depthMemo.set(id, 0)
      return 0
    }
    const d = 1 + Math.max(...deps.map((dep) => getDepth(dep, new Set(trail))))
    depthMemo.set(id, d)
    return d
  }

  const col0: Omit<GraphNode, 'x' | 'y'>[] = hosts.map((h) => ({
    id: `host:${h.id}`,
    kind: 'host',
    label: h.id === 'gz' ? 'gz · Gateway' : h.id === 'xa' ? "xa · Xi'an" : h.id,
    sub: h.specs || h.role,
    status: h.online ? 'operational' : 'outage',
    col: 0,
  }))

  const col1: Omit<GraphNode, 'x' | 'y'>[] = []
  const col2: Omit<GraphNode, 'x' | 'y'>[] = []

  // Place tunnel monitors first in col1 so edges stay clean and untangled
  const sortedMons = [...monitors].sort((a, b) => {
    if (a.hostId !== b.hostId) return a.hostId === 'gz' ? -1 : 1
    if (a.isTunnel !== b.isTunnel) return a.isTunnel ? 1 : -1
    return a.id.localeCompare(b.id)
  })

  for (const m of sortedMons) {
    const depth = getDepth(m.id)
    const item: Omit<GraphNode, 'x' | 'y'> = {
      id: `mon:${m.id}`,
      kind: 'monitor',
      label: m.name,
      sub: m.isTunnel ? 'SSH Tunnel' : m.type.toUpperCase(),
      status: m.status,
      latencyMs: m.lastLatencyMs,
      col: depth === 0 ? 1 : 2,
    }
    if (depth === 0) col1.push(item)
    else col2.push(item)
  }

  const maxRows = Math.max(col0.length, col1.length, col2.length, 1)
  const contentH = maxRows * NODE_H + (maxRows - 1) * ROW_GAP
  const svgH = TOP_PAD + contentH + 24

  function placeColumn(items: Omit<GraphNode, 'x' | 'y'>[], colIdx: number): GraphNode[] {
    const colH = items.length * NODE_H + Math.max(0, items.length - 1) * ROW_GAP
    const startY = TOP_PAD + (contentH - colH) / 2
    return items.map((item, idx) => ({
      ...item,
      x: COL_X[colIdx],
      y: startY + idx * (NODE_H + ROW_GAP),
    }))
  }

  const nodes: GraphNode[] = [
    ...placeColumn(col0, 0),
    ...placeColumn(col1, 1),
    ...placeColumn(col2, 2),
  ]
  const nodeById = new Map(nodes.map((n) => [n.id, n]))

  function makeCurve(a: GraphNode, b: GraphNode): string {
    const x1 = a.x + NODE_W
    const y1 = a.y + NODE_H / 2
    const x2 = b.x
    const y2 = b.y + NODE_H / 2
    const dx = Math.max(40, (x2 - x1) * 0.5)
    return `M ${x1} ${y1} C ${x1 + dx} ${y1}, ${x2 - dx} ${y2}, ${x2} ${y2}`
  }

  const edges: GraphEdge[] = []

  // Host -> direct monitors (depth 0)
  for (const m of monitors) {
    const hostNode = nodeById.get(`host:${m.hostId}`)
    const monNode = nodeById.get(`mon:${m.id}`)
    const deps: string[] = m.dependsOn || []
    if (hostNode && monNode && deps.length === 0) {
      edges.push({
        id: `${hostNode.id}->${monNode.id}`,
        from: hostNode.id,
        to: monNode.id,
        kind: 'host',
        status: hostNode.status === 'outage' ? 'outage' : monNode.status,
        path: makeCurve(hostNode, monNode),
      })
    }
    // Upstream monitor -> dependent monitor
    for (const depId of deps) {
      const upNode = nodeById.get(`mon:${depId}`)
      if (upNode && monNode) {
        edges.push({
          id: `${upNode.id}->${monNode.id}`,
          from: upNode.id,
          to: monNode.id,
          kind: 'depends',
          status: upNode.status === 'outage' ? 'outage' : monNode.status,
          path: makeCurve(upNode, monNode),
        })
      }
    }
  }

  return { nodes, edges, nodeById, width: 796, height: svgH }
})

// Compute upstream & downstream reachability for hovered node
const highlighted = computed(() => {
  const target = hoveredId.value
  if (!target) return null

  const up = new Set<string>()
  const down = new Set<string>()
  const activeEdges = new Set<string>()

  const edges = graph.value.edges

  // BFS upstream
  const qUp = [target]
  while (qUp.length) {
    const cur = qUp.shift()!
    for (const e of edges) {
      if (e.to === cur) {
        activeEdges.add(e.id)
        if (!up.has(e.from)) {
          up.add(e.from)
          qUp.push(e.from)
        }
      }
    }
  }

  // BFS downstream
  const qDown = [target]
  while (qDown.length) {
    const cur = qDown.shift()!
    for (const e of edges) {
      if (e.from === cur) {
        activeEdges.add(e.id)
        if (!down.has(e.to)) {
          down.add(e.to)
          qDown.push(e.to)
        }
      }
    }
  }

  const allNodes = new Set<string>([target, ...up, ...down])
  return { target, up, down, allNodes, activeEdges }
})

const hoverSummary = computed(() => {
  const h = highlighted.value
  if (!h) return null
  const node = graph.value.nodeById.get(h.target)
  if (!node) return null
  const upNames = [...h.up].map((id) => graph.value.nodeById.get(id)?.label).filter(Boolean)
  const downNames = [...h.down].map((id) => graph.value.nodeById.get(id)?.label).filter(Boolean)
  return {
    name: node.label,
    status: tStatus(node.status),
    upstream: upNames,
    downstream: downNames,
  }
})

function strokeColor(status: string, kind: 'host' | 'depends'): string {
  if (status === 'outage') return 'var(--err)'
  if (status === 'degraded' || status === 'suspected') return 'var(--warn)'
  if (kind === 'depends') return 'var(--ok)'
  return 'var(--line-strong)'
}
</script>

<template>
  <div class="card dep-card">
    <div class="dep-head">
      <div>
        <div class="dep-title">{{ t('depGraph.title') }}</div>
        <div class="dep-sub">{{ t('depGraph.sub') }}</div>
      </div>
      <div class="legend mono">
        <span class="leg-item"><i class="leg-line dashed" />{{ t('depGraph.legendHost') }}</span>
        <span class="leg-item"><i class="leg-line solid" />{{ t('depGraph.legendDepends') }}</span>
      </div>
    </div>

    <div class="svg-scroll">
      <svg
        :viewBox="`0 0 ${graph.width} ${graph.height}`"
        class="dep-svg"
        @mouseleave="hoveredId = null"
      >
        <defs>
          <marker id="arrow-ok" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="var(--ok)" />
          </marker>
          <marker id="arrow-err" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="var(--err)" />
          </marker>
          <marker id="arrow-muted" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
            <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="var(--faint)" />
          </marker>
        </defs>

        <!-- Column Headers -->
        <text :x="COL_X[0]" y="20" class="col-hdr">{{ t('depGraph.colNodes') }}</text>
        <text :x="COL_X[1]" y="20" class="col-hdr">{{ t('depGraph.colCore') }}</text>
        <text :x="COL_X[2]" y="20" class="col-hdr">{{ t('depGraph.colDownstream') }}</text>

        <!-- Edges -->
        <g>
          <path
            v-for="e in graph.edges"
            :key="e.id"
            :d="e.path"
            fill="none"
            :stroke="strokeColor(e.status, e.kind)"
            :stroke-width="e.kind === 'depends' ? 2.2 : 1.4"
            :stroke-dasharray="e.kind === 'host' ? '4 4' : undefined"
            :marker-end="e.kind === 'depends' ? (e.status === 'outage' ? 'url(#arrow-err)' : 'url(#arrow-ok)') : 'url(#arrow-muted)'"
            class="edge"
            :class="{
              dim: highlighted && !highlighted.activeEdges.has(e.id),
              hi: highlighted && highlighted.activeEdges.has(e.id),
            }"
          />
        </g>

        <!-- Nodes -->
        <g>
          <g
            v-for="n in graph.nodes"
            :key="n.id"
            :transform="`translate(${n.x}, ${n.y})`"
            class="g-node"
            :class="[
              statusClass(n.status),
              {
                dim: highlighted && !highlighted.allNodes.has(n.id),
                active: hoveredId === n.id,
              },
            ]"
            @mouseenter="hoveredId = n.id"
          >
            <rect :width="NODE_W" :height="NODE_H" rx="10" class="node-rect" />
            <circle cx="16" cy="21" r="4" class="node-dot" :class="statusClass(n.status)" />
            <text x="28" y="25" class="node-lbl">{{ n.label }}</text>
            <text x="16" y="44" class="node-sub mono">
              {{ n.sub }}<tspan v-if="n.latencyMs != null"> · {{ n.latencyMs }}ms</tspan>
            </text>
          </g>
        </g>
      </svg>
    </div>

    <!-- Reserved fixed-height impact detail bar (zero jitter) -->
    <div class="impact-bar mono" :class="{ idle: !hoverSummary }">
      <template v-if="hoverSummary">
        <span class="imp-name">{{ hoverSummary.name }}</span>
        <span class="imp-sep">·</span>
        <span>{{ hoverSummary.status }}</span>
        <template v-if="hoverSummary.upstream.length">
          <span class="imp-sep">|</span>
          <span>{{ t('depGraph.dependsOn') }}: {{ hoverSummary.upstream.join(' ← ') }}</span>
        </template>
        <template v-if="hoverSummary.downstream.length">
          <span class="imp-sep">|</span>
          <span>{{ t('depGraph.impacts') }}: {{ hoverSummary.downstream.join(', ') }}</span>
        </template>
      </template>
      <span v-else class="imp-hint">{{ t('depGraph.hoverHint') }}</span>
    </div>
  </div>
</template>

<style scoped>
.dep-card {
  padding: 20px;
}
.dep-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}
.dep-title {
  font-size: 15px;
  font-weight: 600;
}
.dep-sub {
  font-size: 12.5px;
  color: var(--muted);
}
.legend {
  display: flex;
  align-items: center;
  gap: 14px;
  font-size: 11.5px;
  color: var(--muted);
}
.leg-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.leg-line {
  display: inline-block;
  width: 20px;
  height: 0;
}
.leg-line.dashed {
  border-top: 1.5px dashed var(--faint);
}
.leg-line.solid {
  border-top: 2px solid var(--ok);
}
.svg-scroll {
  overflow-x: auto;
  border-radius: 12px;
  background: var(--bg-subtle);
  border: 1px solid var(--line);
}
.dep-svg {
  width: 100%;
  min-width: 680px;
  height: auto;
  display: block;
}
.col-hdr {
  font-size: 11px;
  font-weight: 600;
  fill: var(--muted);
  letter-spacing: 0.04em;
}
.edge {
  transition: opacity 0.15s;
}
.edge.dim {
  opacity: 0.16;
}
.edge.hi {
  opacity: 1;
}
.g-node {
  cursor: pointer;
  transition: opacity 0.15s;
}
.g-node.dim {
  opacity: 0.28;
}
.node-rect {
  fill: var(--surface);
  stroke: var(--line-strong);
  stroke-width: 1;
  transition: stroke 0.15s, stroke-width 0.15s;
}
.g-node.active .node-rect,
.g-node:hover .node-rect {
  stroke: var(--text);
  stroke-width: 1.6;
}
.g-node.err .node-rect {
  stroke: var(--err);
}
.node-dot.ok { fill: var(--ok); }
.node-dot.warn { fill: var(--warn); }
.node-dot.err { fill: var(--err); }
.node-dot.maint { fill: var(--maint); }
.node-dot.unknown { fill: var(--faint); }
.node-lbl {
  font-size: 13px;
  font-weight: 600;
  fill: var(--text);
}
.node-sub {
  font-size: 11px;
  fill: var(--muted);
}
.impact-bar {
  margin-top: 10px;
  height: 24px;
  line-height: 24px;
  font-size: 12px;
  color: var(--text-2);
  display: flex;
  align-items: center;
  gap: 8px;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.impact-bar.idle {
  color: var(--faint);
}
.imp-name {
  font-weight: 600;
  color: var(--text);
}
.imp-sep {
  color: var(--faint);
}
.imp-hint {
  font-family: var(--font);
  font-size: 12px;
}
</style>
