---
description: 兼容入口，转入 /pkm:collect 的专题深扫模式。可注册为 /pkm-docs。
---

# /pkm:docs

使用 `project-knowledge-manager` 的 collect 专题深扫模式。先明确专题、范围、授权和 git 状态；围绕该机制深读入口、调用方、配置和状态来源、跨模块或外部关系、失败与恢复路径、修改影响和验证方式。比较当前代码、注释、README、AGENTS、模块 README、docs 和规格系统是否已经足够，输出 `建议落盘` 或 `本轮不建议新增落盘`。只有用户已授权写入且目标位置清楚时才生成或更新文档，并执行统一自检闭环。
