部署服务时原则上不得影响现有服务，若确实无法避免，将影响控制在5分钟内，更长时间的影响除非我特别同意。git提交和推送以及服务部署自行决定时机，不必询问。git不署AI名。

## 运维协同

- 本仓库（`copylee711/ops`）统一维护 CopyLee 生态的监控配置（`backend/config/monitors.yaml`）、公网状态页（`status.copylee.cn`）、私有运维台（`ops.copylee.cn`）、邮件告警及 `xa` 外部守护（`copylee-ops-watchdog`）。
- 任何关联项目上线新服务、变更域名/健康检查路径/依赖拓扑、或下线关闭服务时，需同步更新本仓库的 `backend/config/monitors.yaml` 并部署生效；计划内维护前可先在运维台开启维护窗口避免误报。
- 离线排查或 AI 辅助诊断时，可在 `gz` 上直接执行 `copylee-ops-snapshot`（支持 `--scope current|recent|anomalies`、`--incident <id>`、`--format md|json`、`--summary-only`）获取自动脱敏的诊断快照。
