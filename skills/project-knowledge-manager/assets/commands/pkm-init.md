---
description: 项目知识基线统一入口，自动判断保守修补或重建计划。可注册为 /pkm-init。
---

# /pkm:init

使用 `project-knowledge-manager` 的 init，加载两个必需 reference 并按 `DISCOVER -> ROUTE -> WRITE` 执行：先全局浅扫、关键事实深扫、候选池和业务优先审查面，再内部形成机器可读 `route_gate`，最后只在 gate 允许时写入。用户不需要预先判断现有知识是否可信；根据深扫结果自动输出 `保守修补（preserve）`、`重建（rebuild）/计划阶段`，或在证据不足时先输出 `待复核（只读停止）`。用户输入 `rebuild-plan`、要求全面重建或需要空白信息架构时，也走同一套 init 深扫和门禁。重建默认只给计划，不写文件；执行阶段必须有明确目标文件和可写范围授权。任何 init 写入前必须先形成内部机器可读路由门禁和候选池，候选池五组为空可写“无”；`route_gate` 必须包含 `route`、`write_permission`、`preserve_passed`、`blocking_signals`、`business_surfaces_checked`、`protected_zones_status`，但默认不原样展示给用户。业务优先审查面要覆盖处方/医嘱/医保、订单/收费/退款、支付、权限/登录/路由、公共基建和项目组件库，未发现明确证据也要说明。只有 `route=preserve`、`write_permission=allowed_low_risk_patch`、`preserve_passed=true` 且 `blocking_signals=[]` 时，才允许写 README、AGENTS、CLAUDE、模块 README 或 docs 的低风险小修；否则不得写入，不能先写再在最终回复补。对外回复优先给面向人的路由摘要、证据、能否写和下一步，不用流程字段替代结论。`DESIGN.md`、OpenSpec、`.agents/`、`.claude/`、仓库内 skill 等保护区材料默认只审计、报告和交接，不直接修改正文。审计已提示保护区漂移、维护闭环、主真源冲突、模块 README 与脚本/源码不一致、旧 workflow 被当前流程替代，或用户确认知识文件系统性过期时，先读代表性证据证明不影响拓扑可信；证明不足则待复核或进入重建计划，不因存在低风险小修就 preserve 写入。若仓库证据无法确定，可集中问用户 1-3 个关键确认问题；确认后仍不足则停止写入。用户确认事实可以作为路由证据，但必须标明来源，不能伪装成代码推断。证据充分且范围安全时，可以创建或更新必要基础入口；缺少 `CLAUDE.md` 时默认写入单行 `@AGENTS.md`。新增机制文档、改变主真源、大幅改写已有内容或写入保护区材料前仍先确认范围。写入后执行统一自检闭环，并稳定输出候选池摘要、`默认下一步`、`可选措施` 和 `继续的含义`。
