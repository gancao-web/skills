# /pkm 命令路由

`/pkm` 是推荐自然语言主入口。斜杠形式是高识别度文本触发词或可选命令模板，不承诺所有工具会注册为原生命令；识别失败时显式指定 `project-knowledge-manager`。

## 能力映射

| 触发词 | 路由 | 默认权限 |
|---|---|---|
| `/pkm` | 根据上下文选择 `init`、`collect` 或 `audit`；无其他上下文时执行只读 `init` 分析 | 只读 |
| `/pkm:init` | 统一入口；深扫后自动进入 `保守修补（preserve）` 或 `重建（rebuild）/计划阶段` | 明确初始化或执行时可写；高风险改写需确认；保护区材料默认只审不改；重建执行需目标文件和范围授权 |
| `/pkm:rebuild` | 兼容或高级快捷入口，等同于 `init` 自动路由后的 `重建（rebuild）/计划阶段` | 默认只读计划；执行阶段需明确目标文件和可写范围 |
| `/pkm:collect` | 从机制深扫、会话材料、MR/review、已完成变更或 SDD 产物中收拢、提炼并归位长期知识 | 先给准入和归位判断；授权后可写 |
| `/pkm:audit` | 审计现有知识体系的新鲜度、重复、冲突、主真源和发现路径 | 只读 |

兼容入口：

- `/pkm:baseline`、`/pkm-baseline` → init 的内部基线分析阶段
- `/pkm:init rebuild-plan`、`/pkm:rebuild`、`/pkm:rebuild-plan`、`/pkm-rebuild-plan` → `init` 自动路由后的 `重建（rebuild）/计划阶段`
- `/pkm:docs <topic>`、`/pkm-docs <topic>` → collect 的专题深扫模式
- `/pkm:distill`、`/pkm-distill` → collect 的会话或材料提炼模式
- `/pkm:sync`、`/pkm-sync` → collect 的已确认来源同步模式
- `/pkm:check`、`/pkm-check` → audit 的结构检查模式
- `/pkm:verify`、`/pkm-verify` → audit 的语义核验模式

## 自动路由

- 初始化、存量项目扫描、入口或文档体系规整、全面重建、空白信息架构、`rebuild-plan`、用户明确要求重建 README/AGENTS/docs → init；由 init 深扫后自动进入 preserve 或 rebuild 计划阶段
- 深扫请求、认证、路由权限、灰度、回调、支付、发布等指定机制并判断是否落盘 → collect；但影响当前基线的链路先由 init 首轮给出沉淀判定
- 沉淀对话、diff、MR、issue、计划或规格产物 → collect
- 需求完成、规格归档、MR 合并、按确认计划更新 → collect
- 检查事实过期、重复主真源、文档漂移、结构问题或发现路径 → audit

命令模板只负责指定能力、写入权限和必要输入，具体准入、归位、输出和写入闭环以主 Skill 与 references 为准。init 必须加载 `knowledge-rules.md` 与 `directory-model-v1.1.md`，按 `DISCOVER -> ROUTE -> WRITE` 执行，输出 `保守修补（preserve）`、`重建（rebuild）` 或证据不足时的 `待复核（只读停止）` 判断、路由摘要、候选池、首轮沉淀判定、业务优先审查面、`默认下一步`、`可选措施` 和 `继续的含义`；候选池五组为空可以写“无”。内部 `route_gate` 必须包含 `route`、`write_permission`、`preserve_passed`、`blocking_signals`、`business_surfaces_checked`、`protected_zones_status`，但默认不原样展示给用户。只有 `route=preserve`、`write_permission=allowed_low_risk_patch`、`preserve_passed=true` 且 `blocking_signals=[]` 时，才允许写 README、AGENTS、CLAUDE、模块 README 或 docs 的低风险小修；否则不得写入，不能先写再在最终回复补。审计或扫描已提示保护区漂移、维护闭环、主真源冲突、模块 README 与脚本/源码不一致、旧 workflow 被当前流程替代、用户确认知识文件系统性过期时，先证明不影响拓扑可信；证明不足则待复核或重建计划。证据无法确定时可集中问用户 1-3 个关键确认问题，不多轮追问。用户确认事实可以作为路由证据，但必须标明来源，不能伪装成代码推断。重建默认是计划阶段，不写文件；执行阶段必须有明确目标文件和可写范围授权。collect 必须围绕输入材料或指定专题读取证据、比较当前承载并输出落盘判断；命令模板不复制第二套候选分类或完成门槛。

任何命令实际写入后都必须执行主 Skill 的统一自检闭环。audit 不因发现问题自动修改文件；需要修复时取得用户授权并按写入流程执行。

## Hook 边界

hook 可以提醒运行 PKM、生成候选或执行 audit，但不默认自动修改长期文档。输入优先使用近期摘要、改动文件和用户明确标记的材料，避免每轮全量扫描历史。

PKM 可以消费 OpenSpec、lite-spec 或其他 SDD 产物，只提炼长期知识，不推进其 propose、apply、validate 或 archive 生命周期。`DESIGN.md`、设计系统、架构决策、技术规范、历史归档、验收记录、执行记录、计划类文档、OpenSpec、`.agents/`、`.claude/`、仓库内 skill 等保护区材料默认只审计、报告和交接；只有用户明确授权具体范围并说明对应维护流程后才写入。
