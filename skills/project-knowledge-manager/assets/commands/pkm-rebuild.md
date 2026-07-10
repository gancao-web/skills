---
description: 兼容入口，进入 init 自动路由后的重建计划阶段。可注册为 /pkm-rebuild。
---

# /pkm:rebuild

使用 `project-knowledge-manager` 的 init 统一入口，并带入重建意图；加载 `references/knowledge-rules.md` 与 `references/directory-model-v1.1.md`。默认进入 `重建（rebuild）/计划阶段`，只读输出面向人的路由摘要、空白信息架构、候选池、业务优先审查面、保护区、写入边界、风险和确认项，不写文件。内部 `route_gate` 通常应为 `route: rebuild_plan`、`write_permission: none`、`preserve_passed: false`，并列出 `blocking_signals`、`business_surfaces_checked` 和 `protected_zones_status`，但默认不原样展示。旧 README、AGENTS、CLAUDE、docs、OpenSpec、模块 README、`.agents/`、`.claude/` 和仓库内 skill 只作为待核验证据和问题线索，不沿用旧章节骨架。

执行阶段必须有明确目标文件和可写范围授权；计划按入口层、业务高风险层、公共基建层、组件与模块层、规格与保护区等知识单元组织，执行只写文件级或批次级授权集合。保护区材料默认只审计、报告和交接。写入后执行统一自检闭环，并稳定输出候选池摘要、`默认下一步`、`可选措施` 和 `继续的含义`。用户只回复 `继续` 时，不得把计划阶段自动升级为写入，除非上一轮默认下一步已经明确为按已授权范围执行写入。
