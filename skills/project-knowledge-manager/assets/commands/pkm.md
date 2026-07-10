---
description: 项目长期知识治理主入口，自动路由到 init、collect 或 audit。可注册为 /pkm。
---

# /pkm

使用 `project-knowledge-manager`，根据用户意图选择 `init`、`collect` 或 `audit`。没有其他上下文，或用户要求初始化、全面重建、空白信息架构、重建 README/AGENTS/docs、输入 `rebuild-plan` 时，都执行只读 `init` 深扫，并由 init 按 `DISCOVER -> ROUTE -> WRITE` 自动输出 `保守修补（preserve）`、`重建（rebuild）/计划阶段` 或证据不足时的 `待复核（只读停止）` 判断、路由摘要、候选池、业务优先审查面、`默认下一步`、`可选措施` 和 `继续的含义`。内部 `route_gate` 必须包含 `route`、`write_permission`、`preserve_passed`、`blocking_signals`、`business_surfaces_checked`、`protected_zones_status`，但默认不原样展示给用户。只有 `route=preserve`、`write_permission=allowed_low_risk_patch`、`preserve_passed=true` 且 `blocking_signals=[]` 时，才允许写 README、AGENTS、CLAUDE、模块 README 或 docs 的低风险小修；否则不得写入，不能先写再在最终回复补。审计或扫描已提示保护区漂移、维护闭环、主真源冲突、模块 README 与脚本/源码不一致、旧 workflow 被当前流程替代，或用户确认知识文件系统性过期时，先证明不影响拓扑可信；证明不足则待复核或重建计划。证据无法确定时可集中问用户 1-3 个关键确认问题，不多轮追问；用户确认事实可以作为路由证据，但必须标明来源，不能伪装成代码推断。重建默认只给计划，不写文件，执行阶段必须有明确目标文件和可写范围授权。用户要求机制深扫、会话沉淀、MR/review 或 SDD 产物同步时路由到 `collect`；用户要求检查现有知识是否过期、重复、冲突或缺少发现路径时路由到 `audit`。使用中文报告结论、待补证据、可落盘项和一个明确下一步；回复要面向人的确认和行动组织，不要用内部流程字段替代结论，也不要因用户回复 `继续` 自动提交或扩大写入。`DESIGN.md`、OpenSpec、`.agents/`、`.claude/`、仓库内 skill 等保护区材料默认只审计、报告和交接。
