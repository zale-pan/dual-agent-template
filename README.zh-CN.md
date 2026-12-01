# 双代理开发模板

[English](README.md) | 简体中文

![Steward 准备任务，用户批准范围，实施 Agent 修改代码，Steward 独立验收。](assets/dual-agent-workflow.png)

Steward 准备任务并独立验收，Implementation Agent 按批准范围修改，你决定范围与是否继续。默认只用两份提示词、一份工作单和按需读取的工程规范，不要求安装治理工具或维护事件账本。

## 让 Agent 帮你使用

1. **拉取**：告诉 Agent「请克隆 https://github.com/zale-pan/dual-agent-template，读取 README.zh-CN.md」。
2. **用于当前项目**：告诉它「用该模板接入 `<项目路径>`，你担任 Steward。先核对已有规则和启动条件，再把 `<目标>` 的修改范围、验收方式整理给我确认」。
3. **开始实施**：批准后，将 Steward 给出的下发指令交给另一个 Agent；完成后回到 Steward 说「请核对实际差异并独立验收」。其他项目重复第二步，记录相互独立。

首次启动只核对项目、保护对象、角色和必要检查能力；会依赖的自动控制用正反例实测。小改动不要求全量项目规划。每轮结束关闭权限并保留一份短总结，删除过程数据仍需明确授权。

## 本地入口

需要 Python 3.10+，核心工具仅使用标准库。从模板目录运行：

```sh
python -B init_project.py "<项目绝对路径>" --name "MyProject"
```

macOS/Linux 可使用 `python3`。默认复制 AGENTS.md、中文角色提示词、双语工作单和工程规范 Skill，不安装治理工具。重跑只补缺失文件，保留自定义内容；结构化初始化仍在冲突时停止。保持目标目录没有并发写入。

仅在需要冻结包、结构化状态或机器检查时显式加 `--structured`；`--manual` 仍可用。已有结构化项目会保持原布局，升级须先预览并确认摘要。初始化不代表批准或下发。

## 按需查阅

- [只读 doctor 与 CI 支持范围](templates/docs/DOCTOR.zh-CN.md)

- [分级清理 CLI](templates/docs/CLEANUP_CLI.zh-CN.md)：精确计划、人工或 A 类策略批准，不后台自动删除。

- [详细使用与结构化升级](docs/reference/usage.zh-CN.md)
- [工程规范 Skill](templates/skills/engineering-principles/SKILL.md)：从零开发、接手、实现、调试、审查，按需读取。
- [0.2.0 兼容变化](CHANGELOG.md)
- [英文角色提示词](TASK_STEWARD_BOOTSTRAP_PROMPT.en.md)与[英文工作单](templates/docs/lifecycle/round-worksheet.en.md)：可手工复制；初始化器默认交付中文材料。

CI 已配置 Windows、Linux、macOS × Python 3.10–3.14，共 15 组；通过与跳过项以[对应提交的 Actions 记录](https://github.com/zale-pan/dual-agent-template/actions)为准，矩阵配置本身不代表通过。仓库检查不是 OS 沙箱。

本项目源自 ForeContract 的双代理开发实践。Copyright 2026 Zale Pan，采用 [Apache-2.0](LICENSE)。

轻量初始化生成 AGENTS.md 项目入口；重跑只补缺失文件，保留已填工作单及自定义规则。结构化执行器需先完成 P0 和 activate-project，再预览与下发。
