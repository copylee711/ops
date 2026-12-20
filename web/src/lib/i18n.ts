import { computed, ref } from 'vue'

export type Locale = 'zh-CN' | 'en'

const STORAGE_KEY = 'copylee-ops-lang'

function detectSystemLocale(): Locale {
  if (typeof window === 'undefined') return 'en'
  const saved = localStorage.getItem(STORAGE_KEY)
  if (saved === 'zh-CN' || saved === 'en') return saved
  const langs = navigator.languages?.length ? navigator.languages : [navigator.language || 'en']
  for (const lang of langs) {
    if (String(lang).toLowerCase().startsWith('zh')) return 'zh-CN'
  }
  return 'en'
}

const currentLocale = ref<Locale>(detectSystemLocale())

function syncHtmlLang(loc: Locale) {
  if (typeof document !== 'undefined') {
    document.documentElement.lang = loc
  }
}
syncHtmlLang(currentLocale.value)

export function setLocale(next: Locale) {
  currentLocale.value = next
  if (typeof window !== 'undefined') {
    localStorage.setItem(STORAGE_KEY, next)
  }
  syncHtmlLang(next)
}

export function toggleLocale() {
  setLocale(currentLocale.value === 'zh-CN' ? 'en' : 'zh-CN')
}

const messages: Record<Locale, Record<string, string>> = {
  'zh-CN': {
    // Common
    'common.refresh': '刷新',
    'common.signOut': '退出登录',
    'common.statusPage': '公开状态页',
    'common.private': '私有',
    'common.public': '公开',
    'common.internal': '内部',
    'common.auto': '自动',
    'common.online': '在线',
    'common.offline': '离线',
    'common.waitingAgent': '等待探针',
    'common.noData': '暂无数据',
    'common.hoverHint': '悬浮柱条查看每日可用率与延迟',
    'common.checks': '{n} 次探测',
    'common.today': '今天',
    'common.daysAgo90': '90 天前',
    'common.uptimePct': '可用率 {pct}%',
    'common.collecting': '数据采集中',
    'common.updated': '更新于 {time}',
    'common.loading': '正在加载...',
    'common.switchLight': '切换到浅色模式',
    'common.switchDark': '切换到深色模式',
    'common.switchLang': 'Switch to English',

    // Status labels
    'status.operational': '运行正常',
    'status.degraded': '性能波动',
    'status.suspected': '疑似异常',
    'status.outage': '服务中断',
    'status.maintenance': '计划维护',
    'status.unknown': '待检测',

    // Public Status Page
    'statusPage.title': 'CopyLee 服务状态',
    'statusPage.banner.unavailable.title': '监控服务暂不可达',
    'statusPage.banner.unavailable.desc': '暂时无法连接状态后端，当前展示数据可能不是最新状态。',
    'statusPage.banner.operational.title': '所有服务运行正常',
    'statusPage.banner.operational.desc': '全部受监控服务当前均处于健康在线状态。',
    'statusPage.banner.degraded.title': '部分服务存在波动',
    'statusPage.banner.degraded.desc': '部分服务响应变慢或出现间歇性错误，正在持续观测。',
    'statusPage.banner.outage.title': '检测到服务异常',
    'statusPage.banner.outage.desc': '当前有一项或多项服务不可用，请查看下方事件详情。',
    'statusPage.banner.maintenance.title': '计划维护进行中',
    'statusPage.banner.maintenance.desc': '部分服务正在执行计划内维护。',
    'statusPage.banner.unknown.title': '正在初始化检测',
    'statusPage.banner.unknown.desc': '正在采集初始健康检查数据。',
    'statusPage.uptime90Hint': '过去 90 天服务可用率',
    'statusPage.maintenancePrefix': '维护说明：',
    'statusPage.pastIncidents': '历史事件与公告',
    'statusPage.noIncidents': '暂无异常事件报告。',
    'statusPage.started': '开始时间',
    'statusPage.resolved': '恢复时间',
    'statusPage.footer': '© 2026 CopyLee · 由 CopyLee Infrastructure 驱动',

    // Groups & default service descriptions
    'group.Core Services': '核心服务',
    'group.Projects': '独立项目',
    'group.Infrastructure': '基础设施',
    'svcDesc.homepage': '个人门户、文章、笔记与主站 API',
    'svcDesc.cloud': '私有云盘与实时协作文档',
    'svcDesc.image': '静态图床与图片上传服务',
    'svcDesc.dav': 'WebDAV 文件同步网关',
    'svcDesc.parallax': '黑客松项目（西安计算节点提供算力）',
    'svcDesc.sftp': '2022 端口 SFTP 文件传输监听',
    'svcDesc.xa-ssh-tunnel': 'SSH 反向隧道 gz:17891 → xa:7890（Caddy 证书续期代理）',
    'hostRole.gz': '公网入口网关与核心业务',
    'hostRole.xa': 'NAT 计算节点与 Parallax 宿主',

    // Ops Header & Nav
    'ops.boot': '正在加载 CopyLee Ops...',
    'ops.nav.overview': '总览',
    'ops.nav.services': '服务',
    'ops.nav.servers': '服务器',
    'ops.nav.incidents': '事件',
    'ops.nav.alerts': '告警',
    'ops.operator': '当前运维员',
    'ops.lastSync': '最近同步',
    'ops.authSource.homepage': '主站联动',
    'ops.authSource.local': '独立凭据',

    // Login
    'login.subtitle': '私有基础设施运维控制台',
    'login.username': '管理员账号',
    'login.password': '密码',
    'login.submit': '登录运维控制台',
    'login.submitting': '正在验证...',
    'login.failed': '登录失败',
    'login.bridgeNote': '已启用主站管理员会话联动：若已在 copylee.cn 登录管理员账号，刷新页面将自动免密进入；主站异常时仍可使用上方独立凭据登录。',

    // Overview
    'overview.kpi.services': '健康服务',
    'overview.kpi.servicesSub': 'HTTP · TCP · SSH 隧道',
    'overview.kpi.nodes': '在线节点',
    'overview.kpi.nodesSub': 'gz 公网网关 · xa 计算节点',
    'overview.kpi.incidents': '活跃事件',
    'overview.kpi.incidentsClear': '一切正常',
    'overview.kpi.incidentsAttn': '需要关注',
    'overview.kpi.ssl': 'SSL 证书最短剩余',
    'overview.kpi.sslSub': '自动巡检 HTTPS 证书',
    'overview.nodesTitle': '基础设施节点',
    'overview.viewAll': '查看全部 →',
    'overview.recentAlerts': '近期告警记录',
    'overview.alertSettings': '告警配置 →',
    'overview.noAlerts': '暂未触发过告警。',
    'overview.waitingHeartbeat': '等待节点上报心跳...',
    'overview.disk': '磁盘',
    'overview.ram': '内存',

    // Topology
    'topo.title': '基础设施网络拓扑',
    'topo.sub': '公网入口网关 → SSH 反向隧道 → 西安计算节点',
    'topo.tunnelTitle': 'SSH 反向隧道',
    'topo.restarts': '重连 {n} 次',
    'topo.watchdogOk': '外部守护 (xa→gz) 正常',
    'topo.watchdogWarn': '外部守护 (xa→gz) 异常',

    // Dependency Graph
    'depGraph.title': '服务依赖拓扑（根因与影响面）',
    'depGraph.sub': '按节点承载与 depends_on 关系自动绘制；上游中断时自动抑制下游重复告警',
    'depGraph.legendHost': '节点承载',
    'depGraph.legendDepends': '服务依赖 (depends_on)',
    'depGraph.legendGateway': 'NAT 入口依赖',
    'depGraph.natEgress': 'NAT 公网出口依赖',
    'depGraph.colNodes': '计算节点',
    'depGraph.colCore': '基础与核心服务',
    'depGraph.colDownstream': '下游依赖服务',
    'depGraph.dependsOn': '上游依赖',
    'depGraph.impacts': '下游影响面',
    'depGraph.hoverHint': '悬浮任意节点或服务，高亮查看上游根因链路与下游影响范围',

    // Services Tab
    'services.title': '受监控服务与探针',
    'services.sub': '每 30 秒巡检（连续 3 次失败触发中断告警，连续 2 次恢复自动解除）',
    'services.probeNow': '立即探测',
    'services.maintStart': '维护 1 小时',
    'services.maintEnd': '结束维护',
    'services.uptime30': '近 30 天可用率',
    'services.latency': '延迟',
    'services.lastError': '最近错误',
    'services.probedOk': '探测 {id}：正常（{lat} ms）',
    'services.probedFail': '探测 {id}：异常（{lat} ms）',
    'services.certsTitle': 'HTTPS 证书有效期',
    'services.certsSub': '自动巡检 TLS 证书过期时间（剩余不足 14 天发邮件提醒）',
    'services.col.service': '服务',
    'services.col.subject': '证书域名',
    'services.col.issuer': '签发机构',
    'services.col.expires': '到期时间',
    'services.col.daysLeft': '剩余天数',

    // Servers Tab
    'servers.uptime': '运行时长',
    'servers.load': '负载',
    'servers.net': '网络',
    'servers.heartbeat': '心跳',
    'servers.ago': '{s} 秒前',
    'servers.cpu': 'CPU',
    'servers.memory': '内存',
    'servers.diskRoot': '根磁盘 (/)',
    'servers.systemdTunnel': '隧道服务',
    'servers.containers': 'Docker 容器',
    'servers.empty': '尚未收到节点 {id} 的监控数据。',

    // Incidents Tab
    'incidents.createTitle': '发布故障事件 / 维护公告',
    'incidents.titlePlaceholder': '输入事件标题或维护主题...',
    'incidents.msgPlaceholder': '填写影响范围、排查进展或计划维护窗口...',
    'incidents.showPublic': '同步公示到公开状态页',
    'incidents.publish': '发布公告',
    'incidents.historyTitle': '历史事件记录',
    'incidents.empty': '暂无事件记录。',
    'incidents.markResolved': '标记已恢复',
    'severity.minor': '轻微 (Minor)',
    'severity.major': '严重 (Major)',
    'severity.critical': '紧急 (Critical)',
    'severity.maintenance': '计划维护',
    'incStatus.investigating': '排查中',
    'incStatus.identified': '已定位',
    'incStatus.monitoring': '观测中',
    'incStatus.scheduled': '计划中',
    'incStatus.resolved': '已恢复',

    // Alerts Tab
    'alerts.title': '邮件告警通道（独立 SMTP）',
    'alerts.sub': 'Ops 直接通过 SMTP 发送告警邮件，不依赖主站接口，主站宕机时仍可正常触达。',
    'alerts.sendTest': '发送测试邮件',
    'alerts.sending': '发送中...',
    'alerts.testOk': '测试邮件已发送：{subject}',
    'alerts.testFail': '发送失败',
    'alerts.status': '通道状态',
    'alerts.configured': '已就绪',
    'alerts.notConfigured': '未配置',
    'alerts.smtpServer': 'SMTP 服务器',
    'alerts.from': '发件人',
    'alerts.recipients': '收件邮箱',
    'alerts.recipientsHint': '支持添加多个收件邮箱（回车或逗号分隔），修改保存后立即生效',
    'alerts.recipientPlaceholder': '输入邮箱地址，例如 backup@example.com',
    'alerts.addEmail': '添加',
    'alerts.saveRecipients': '保存收件人',
    'alerts.saving': '保存中...',
    'alerts.savedRecipients': '收件邮箱已更新（共 {n} 个）',
    'alerts.invalidEmail': '邮箱格式无效：{email}',
    'alerts.needOneEmail': '请至少保留一个收件邮箱',
    'alerts.thresholds': '主机告警阈值',
    'alerts.sslWarn': 'SSL 证书预警',
    'alerts.sslWarnVal': '到期前不足 {d} 天提醒',
    'alerts.historyTitle': '告警投递记录',
    'alerts.empty': '暂无告警投递记录。',
    'alerts.col.time': '时间',
    'alerts.col.severity': '级别',
    'alerts.col.target': '目标',
    'alerts.col.subject': '邮件主题',
    'alerts.col.delivery': '投递状态',
    'delivery.sent': '已发送',
    'delivery.failed': '失败',
    'delivery.skipped': '已跳过',
    'delivery.suppressed': '已抑制(上游根因)',

    // Export Snapshot
    'export.button': '导出快照',
    'export.title': '导出运维状态快照',
    'export.sub': '生成离线诊断文件，便于本地复盘、归档或交由工具分析。',
    'export.scope': '导出范围',
    'export.scope.current': '当前实时快照',
    'export.scope.currentDesc': '所有服务状态、HTTPS 证书、节点当前指标、Docker 容器与近期告警',
    'export.scope.recent': '最近时段完整时序',
    'export.scope.recentDesc': '包含探测延迟统计（均值 / P95 / 峰值）、主机时序曲线与期间事件',
    'export.scope.anomalies': '异常时刻诊断包',
    'export.scope.anomaliesDesc': '聚焦失败/高延迟探测、主机高负载峰值、故障事件与告警记录',
    'export.window': '时间窗口',
    'export.7d': '7 天',
    'export.format': '导出格式',
    'export.privacyNote': '已自动脱敏：导出文件不包含任何管理员密码、SMTP 授权码、会话或 Agent 密钥。',
    'export.cancel': '取消',
    'export.download': '下载文件',
    'export.downloading': '正在生成...',
    'export.failed': '导出失败',
    'export.incidentBtn': '导出快照',
  },
  en: {
    // Common
    'common.refresh': 'Refresh',
    'common.signOut': 'Sign out',
    'common.statusPage': 'Status Page',
    'common.private': 'Private',
    'common.public': 'Public',
    'common.internal': 'Internal',
    'common.auto': 'Auto',
    'common.online': 'Online',
    'common.offline': 'Offline',
    'common.waitingAgent': 'Waiting Agent',
    'common.noData': 'No data',
    'common.hoverHint': 'Hover a bar to inspect daily uptime & latency',
    'common.checks': '{n} checks',
    'common.today': 'Today',
    'common.daysAgo90': '90 days ago',
    'common.uptimePct': '{pct}% uptime',
    'common.collecting': 'Collecting data',
    'common.updated': 'Updated {time}',
    'common.loading': 'Loading...',
    'common.switchLight': 'Switch to light mode',
    'common.switchDark': 'Switch to dark mode',
    'common.switchLang': '切换到简体中文',

    // Status labels
    'status.operational': 'Operational',
    'status.degraded': 'Degraded',
    'status.suspected': 'Degraded',
    'status.outage': 'Outage',
    'status.maintenance': 'Maintenance',
    'status.unknown': 'Pending',

    // Public Status Page
    'statusPage.title': 'CopyLee Status',
    'statusPage.banner.unavailable.title': 'Monitoring Unavailable',
    'statusPage.banner.unavailable.desc': 'Unable to reach status backend. Displayed data may be stale.',
    'statusPage.banner.operational.title': 'All Systems Operational',
    'statusPage.banner.operational.desc': 'All monitored services are running normally.',
    'statusPage.banner.degraded.title': 'Partial System Degradation',
    'statusPage.banner.degraded.desc': 'Some services are experiencing elevated latency or intermittent errors.',
    'statusPage.banner.outage.title': 'Service Outage Detected',
    'statusPage.banner.outage.desc': 'One or more services are currently unavailable.',
    'statusPage.banner.maintenance.title': 'Scheduled Maintenance',
    'statusPage.banner.maintenance.desc': 'Planned maintenance is currently in progress.',
    'statusPage.banner.unknown.title': 'Initializing Checks',
    'statusPage.banner.unknown.desc': 'Collecting initial health metrics.',
    'statusPage.uptime90Hint': 'Uptime over the past 90 days',
    'statusPage.maintenancePrefix': 'Maintenance: ',
    'statusPage.pastIncidents': 'Past Incidents',
    'statusPage.noIncidents': 'No incidents reported.',
    'statusPage.started': 'Started',
    'statusPage.resolved': 'Resolved',
    'statusPage.footer': '© 2026 CopyLee · Powered by CopyLee Infrastructure',

    // Groups & default service descriptions
    'group.Core Services': 'Core Services',
    'group.Projects': 'Projects',
    'group.Infrastructure': 'Infrastructure',
    'svcDesc.homepage': 'Personal portal, articles, notes, and API',
    'svcDesc.cloud': 'Private cloud storage and collaborative docs',
    'svcDesc.image': 'Static image hosting and upload endpoint',
    'svcDesc.dav': 'WebDAV file sync gateway',
    'svcDesc.parallax': "Hackathon project served via Xi'an compute node",
    'svcDesc.sftp': 'SFTP storage protocol listener on port 2022',
    'svcDesc.xa-ssh-tunnel': 'Reverse SSH tunnel gz:17891 → xa:7890 (Caddy ACME proxy)',
    'hostRole.gz': 'Public Gateway & Core Services',
    'hostRole.xa': 'NAT Compute & Parallax Host',

    // Ops Header & Nav
    'ops.boot': 'Loading CopyLee Ops...',
    'ops.nav.overview': 'Overview',
    'ops.nav.services': 'Services',
    'ops.nav.servers': 'Servers',
    'ops.nav.incidents': 'Incidents',
    'ops.nav.alerts': 'Alerts',
    'ops.operator': 'Operator',
    'ops.lastSync': 'Last sync',
    'ops.authSource.homepage': 'homepage',
    'ops.authSource.local': 'local',

    // Login
    'login.subtitle': 'Private Infrastructure Console',
    'login.username': 'Admin Username',
    'login.password': 'Password',
    'login.submit': 'Sign in to Ops Console',
    'login.submitting': 'Signing in...',
    'login.failed': 'Sign in failed',
    'login.bridgeNote': 'Homepage admin session bridge is enabled: if you are signed in as admin on copylee.cn, refreshing signs you in automatically. Local credentials above always work even if Homepage is down.',

    // Overview
    'overview.kpi.services': 'Services Healthy',
    'overview.kpi.servicesSub': 'HTTP · TCP · SSH Tunnel',
    'overview.kpi.nodes': 'Nodes Online',
    'overview.kpi.nodesSub': 'gz Gateway · xa Compute',
    'overview.kpi.incidents': 'Active Incidents',
    'overview.kpi.incidentsClear': 'All clear',
    'overview.kpi.incidentsAttn': 'Attention required',
    'overview.kpi.ssl': 'SSL Cert Min Expiry',
    'overview.kpi.sslSub': 'Auto-checked TLS certs',
    'overview.nodesTitle': 'Infrastructure Nodes',
    'overview.viewAll': 'View all →',
    'overview.recentAlerts': 'Recent Alerts',
    'overview.alertSettings': 'Alert settings →',
    'overview.noAlerts': 'No alerts triggered yet.',
    'overview.waitingHeartbeat': 'Waiting for agent heartbeat...',
    'overview.disk': 'Disk',
    'overview.ram': 'RAM',

    // Topology
    'topo.title': 'Infrastructure Topology',
    'topo.sub': "Public Gateway → SSH Reverse Tunnel → Xi'an Compute Node",
    'topo.tunnelTitle': 'SSH Reverse Tunnel',
    'topo.restarts': '{n} restarts',
    'topo.watchdogOk': 'External Watchdog (xa→gz) OK',
    'topo.watchdogWarn': 'External Watchdog (xa→gz) Alert',

    // Dependency Graph
    'depGraph.title': 'Service Dependency Graph',
    'depGraph.sub': 'Live hosting & depends_on topology — downstream alerts are suppressed when an upstream root cause is down',
    'depGraph.legendHost': 'Hosted on',
    'depGraph.legendDepends': 'Depends on',
    'depGraph.legendGateway': 'NAT Gateway Egress',
    'depGraph.natEgress': 'Public Gateway Egress',
    'depGraph.colNodes': 'Compute Nodes',
    'depGraph.colCore': 'Core & Transport',
    'depGraph.colDownstream': 'Dependent Services',
    'depGraph.dependsOn': 'Upstream',
    'depGraph.impacts': 'Impacts',
    'depGraph.hoverHint': 'Hover any node or service to highlight its upstream root-cause chain and downstream blast radius',

    // Services Tab
    'services.title': 'Monitored Services & Probes',
    'services.sub': '30s interval · 3 consecutive failures trigger outage / 2 passes recover',
    'services.probeNow': 'Probe Now',
    'services.maintStart': 'Maint 1h',
    'services.maintEnd': 'End Maint',
    'services.uptime30': '30-Day Uptime',
    'services.latency': 'Latency',
    'services.lastError': 'Last error',
    'services.probedOk': 'Probed {id}: OK ({lat} ms)',
    'services.probedFail': 'Probed {id}: FAIL ({lat} ms)',
    'services.certsTitle': 'HTTPS Certificates',
    'services.certsSub': 'Automatic TLS expiration monitoring (warning alert < 14 days)',
    'services.col.service': 'Service',
    'services.col.subject': 'Subject',
    'services.col.issuer': 'Issuer',
    'services.col.expires': 'Expires',
    'services.col.daysLeft': 'Days Left',

    // Servers Tab
    'servers.uptime': 'Uptime',
    'servers.load': 'Load',
    'servers.net': 'Net',
    'servers.heartbeat': 'Heartbeat',
    'servers.ago': '{s}s ago',
    'servers.cpu': 'CPU',
    'servers.memory': 'Memory',
    'servers.diskRoot': 'Disk (/)',
    'servers.systemdTunnel': 'Systemd Tunnel',
    'servers.containers': 'Docker Containers',
    'servers.empty': 'No metrics received yet for node {id}.',

    // Incidents Tab
    'incidents.createTitle': 'Create Incident / Maintenance Notice',
    'incidents.titlePlaceholder': 'Incident or maintenance title...',
    'incidents.msgPlaceholder': 'Public impact details or maintenance window...',
    'incidents.showPublic': 'Show on public',
    'incidents.publish': 'Publish',
    'incidents.historyTitle': 'Incident History',
    'incidents.empty': 'No incidents recorded.',
    'incidents.markResolved': 'Mark Resolved',
    'severity.minor': 'Minor',
    'severity.major': 'Major',
    'severity.critical': 'Critical',
    'severity.maintenance': 'Maintenance',
    'incStatus.investigating': 'Investigating',
    'incStatus.identified': 'Identified',
    'incStatus.monitoring': 'Monitoring',
    'incStatus.scheduled': 'Scheduled',
    'incStatus.resolved': 'Resolved',

    // Alerts Tab
    'alerts.title': 'Email Alerting Channel (Independent SMTP)',
    'alerts.sub': 'Ops sends alerts directly through SMTP — never dependent on Homepage API availability.',
    'alerts.sendTest': 'Send Test Email',
    'alerts.sending': 'Sending...',
    'alerts.testOk': 'Test email sent: {subject}',
    'alerts.testFail': 'Failed to send',
    'alerts.status': 'Status',
    'alerts.configured': 'Configured',
    'alerts.notConfigured': 'Not Configured',
    'alerts.smtpServer': 'SMTP Server',
    'alerts.from': 'From',
    'alerts.recipients': 'Recipients',
    'alerts.recipientsHint': 'Add multiple alert recipient emails (press Enter or separate with commas). Changes take effect immediately.',
    'alerts.recipientPlaceholder': 'Enter email address, e.g. backup@example.com',
    'alerts.addEmail': 'Add',
    'alerts.saveRecipients': 'Save Recipients',
    'alerts.saving': 'Saving...',
    'alerts.savedRecipients': 'Recipients saved ({n} total)',
    'alerts.invalidEmail': 'Invalid email address: {email}',
    'alerts.needOneEmail': 'At least one recipient email is required',
    'alerts.thresholds': 'Host Thresholds',
    'alerts.sslWarn': 'SSL Warning',
    'alerts.sslWarnVal': '< {d} days before expiry',
    'alerts.historyTitle': 'Alert Delivery History',
    'alerts.empty': 'No alert events recorded yet.',
    'alerts.col.time': 'Time',
    'alerts.col.severity': 'Severity',
    'alerts.col.target': 'Target',
    'alerts.col.subject': 'Subject',
    'alerts.col.delivery': 'Delivery',
    'delivery.sent': 'sent',
    'delivery.failed': 'failed',
    'delivery.skipped': 'skipped',
    'delivery.suppressed': 'suppressed (upstream)',

    // Export Snapshot
    'export.button': 'Export',
    'export.title': 'Export Ops Snapshot',
    'export.sub': 'Download an offline diagnostic bundle for analysis or postmortems.',
    'export.scope': 'Export Scope',
    'export.scope.current': 'Current Snapshot',
    'export.scope.currentDesc': 'Latest status of all monitors, SSL certs, host metrics, Docker containers & recent alerts',
    'export.scope.recent': 'Recent Time Window',
    'export.scope.recentDesc': 'Full probe series (avg / P95 / max latency), host history & events in window',
    'export.scope.anomalies': 'Anomalies & Outages',
    'export.scope.anomaliesDesc': 'Failed or slow probes, host resource spikes, incidents & alert delivery logs',
    'export.window': 'Time Window',
    'export.7d': '7 days',
    'export.format': 'Format',
    'export.privacyNote': 'Sanitized automatically: excludes passwords, SMTP credentials, sessions, and agent tokens.',
    'export.cancel': 'Cancel',
    'export.download': 'Download',
    'export.downloading': 'Generating...',
    'export.failed': 'Export failed',
    'export.incidentBtn': 'Export Snapshot',
  },
}

export function useI18n() {
  const locale = computed(() => currentLocale.value)

  function t(key: string, params?: Record<string, string | number>): string {
    const dict = messages[currentLocale.value]
    let out = dict[key] ?? messages.en[key] ?? key
    if (params) {
      for (const [k, v] of Object.entries(params)) {
        out = out.replaceAll(`{${k}}`, String(v))
      }
    }
    return out
  }

  function tStatus(status: string): string {
    return t(`status.${status}`)
  }

  function tGroup(group: string): string {
    const key = `group.${group}`
    return messages[currentLocale.value][key] ?? group
  }

  function tServiceDesc(id: string, fallback: string): string {
    const key = `svcDesc.${id}`
    return messages[currentLocale.value][key] ?? fallback
  }

  function tHostRole(id: string, fallback: string): string {
    const key = `hostRole.${id}`
    return messages[currentLocale.value][key] ?? fallback
  }

  function tIncStatus(status: string): string {
    const key = `incStatus.${status}`
    return messages[currentLocale.value][key] ?? status
  }

  function tSeverity(sev: string): string {
    const key = `severity.${sev}`
    return messages[currentLocale.value][key] ?? sev
  }

  function tDelivery(st: string): string {
    const key = `delivery.${st}`
    return messages[currentLocale.value][key] ?? st
  }

  return {
    locale,
    t,
    tStatus,
    tGroup,
    tServiceDesc,
    tHostRole,
    tIncStatus,
    tSeverity,
    tDelivery,
    setLocale,
    toggleLocale,
  }
}
