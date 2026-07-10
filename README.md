# gancao-web Skills

本仓库发布经过审查的团队公共 Agent Skills，可通过兼容 Agent Skills 规范的工具发现和安装。

## 使用

列出当前可安装的 Skill：

```bash
npx skills add https://github.com/gancao-web/skills.git --list
```

安装指定 Skill：

```bash
npx skills add https://github.com/gancao-web/skills.git --skill <skill-name>
```

## 当前 Skills

<!-- PUBLIC_SKILLS_TABLE_START -->
| Skill | License |
| --- | --- |
| [lite-spec](skills/lite-spec/) | `Apache-2.0` |
| [project-knowledge-manager](skills/project-knowledge-manager/) | `Apache-2.0` |
<!-- PUBLIC_SKILLS_TABLE_END -->

## 来源与贡献

本仓库内容由受控发布链路生成，`.source-revision` 记录最近一次改变公共内容的来源版本。请勿把生成分支作为独立开发真源；贡献方式见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 许可证

许可证按 Skill 单独声明，以各 `skills/<skill-name>/` 目录中的许可证文件为准；仓库根目录不使用统一许可证覆盖全部 Skill。
