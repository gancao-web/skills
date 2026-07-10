---
description: 兼容入口，转入 /pkm:init 的基线分析阶段。可注册为 /pkm-baseline。
---

# /pkm:baseline

使用 `project-knowledge-manager` 的 init 基线分析阶段，并加载 `references/knowledge-rules.md` 与 `references/directory-model-v1.1.md`。全面覆盖知识面，闭合所有影响基线准确性的关键候选，再统一给出 `保守修补（preserve）`、`重建（rebuild）/计划阶段` 或证据不足时的 `待复核（只读停止）` 判断；`rebuild-plan` 输入只作为兼容项进入同一套 init 自动路由。输出面向人的路由摘要、候选池、业务优先审查面、入口与长期文档写入计划，以及 `默认下一步`、`可选措施` 和 `继续的含义`，候选池五组为空可写“无”。内部 `route_gate` 至少包含 `route`、`write_permission`、`preserve_passed`、`blocking_signals`、`business_surfaces_checked`、`protected_zones_status`，但默认不原样展示。默认只读；`DESIGN.md`、OpenSpec、`.agents/`、`.claude/`、仓库内 skill 等保护区材料也默认只审不改。需要写入时请用户明确执行范围或改用 `/pkm:init`。
