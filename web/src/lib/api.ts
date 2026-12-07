let csrfToken = ''

export function setCsrfToken(token: string) {
  csrfToken = token
}

export async function apiFetch<T>(url: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string> | undefined),
  }
  if (options.body && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json'
  }
  if (csrfToken && options.method && options.method !== 'GET') {
    headers['X-CSRF-Token'] = csrfToken
  }
  const resp = await fetch(url, {
    credentials: 'include',
    ...options,
    headers,
  })
  if (!resp.ok) {
    let msg = `HTTP ${resp.status}`
    try {
      const data = await resp.json()
      if (data?.detail) msg = String(data.detail)
    } catch {
      // ignore
    }
    throw new Error(msg)
  }
  return resp.json() as Promise<T>
}

export function formatTime(ts: number | null | undefined): string {
  if (!ts) return '—'
  const d = new Date(ts * 1000)
  return d.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  })
}

export function formatUptimeSec(sec: number | null | undefined): string {
  if (!sec || sec <= 0) return '—'
  const days = Math.floor(sec / 86400)
  const hours = Math.floor((sec % 86400) / 3600)
  const mins = Math.floor((sec % 3600) / 60)
  if (days > 0) return `${days}d ${hours}h`
  if (hours > 0) return `${hours}h ${mins}m`
  return `${mins}m`
}

export function statusLabel(status: string): string {
  const map: Record<string, string> = {
    operational: 'Operational',
    degraded: 'Degraded',
    suspected: 'Degraded',
    outage: 'Outage',
    maintenance: 'Maintenance',
    unknown: 'Pending',
  }
  return map[status] || status
}

export function statusClass(status: string): string {
  if (status === 'operational') return 'ok'
  if (status === 'degraded' || status === 'suspected') return 'warn'
  if (status === 'outage') return 'err'
  if (status === 'maintenance') return 'maint'
  return 'unknown'
}
