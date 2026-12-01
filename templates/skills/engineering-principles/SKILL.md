---
name: engineering-principles
description: Apply baseline engineering principles to scoped code changes in new or inherited projects when project conventions or specialized skills leave decisions unspecified. Route to focused references for design, implementation, debugging, and review; do not replace project authorization or acceptance procedures.
---

# 编码与设计原则

准备、实施和审查代码修改时读取本入口；纯文档修改只采用相关约定。本 Skill 提供通用兜底指导，不授予写权限、不另设审批流程，也不证明质量已经通过。

## 基本规则

- 先确认行为目标、事实、假设和不变量，再选择实现；第一性原理不等于从零重造依赖。
- 选择最简单的完整方案，保留必要校验、资源释放和兼容性，不预造功能或扩展层。
- 沿用项目已有约定和授权边界；重要冲突须说明，不暗改合同或顺手重构邻近代码。
- 用相关证据验证行为；格式通过不等于功能验收，个人审美不自动构成缺陷。

## 规则优先级与冲突处理

在遵守宿主上位指令、用户明确要求、当前授权和冻结合同的前提下，按以下顺序处理工程细节：

1. **项目明确约定**：适用的 AGENTS.md、conventions.md、已选定的格式/检查配置和项目专项规范。
2. **本任务适用的专项 Skill**：例如测试策略、缺陷修复或特定语言指南，只在其专项范围内补充项目未规定的细节。
3. **本 Skill 及 references**：作为通用兜底，不覆盖前两者，不重复启动专项流程。

conventions.md 是示例名称，不要求每个项目创建该文件。项目已指定专项 Skill 为规范来源时，遵循该项目的指定。项目规范与专项 Skill 冲突时以项目明确约定为准；项目规则内部互相冲突，或规则与当前授权、冻结合同冲突时，列明具体条款及影响，澄清受影响事项后再实施，不自行扩大权限或改变验收集合。一般风格选择沿用项目约定，不额外申请批准。

## 按需读取

| 场景 | 细则 |
| --- | --- |
| 从零开发或新增子系统 | [从零开发](references/greenfield.md) |
| 接手或维护已有项目 | [接手已有项目](references/existing-projects.md) |
| 实现、依赖、错误和语言约定 | [实现与风格](references/implementation.md) |
| 故障、回归或原因不明 | [根因调试](references/debugging.md) |
| 独立审查与影响验证 | [独立审查](references/review.md) |

按受影响组件选择从零或接手路线，不按仓库年龄判断。只读取本任务尚需补充的细则；已有专项 Skill 足够覆盖时不重复加载同类 reference。不要求每轮全部加载或分别写报告，重要决定写入现有工作单或总结。

## 参考来源

本文为独立整理的通用规则，没有整包引入上游 Skill，也不宣称自动强制执行。使用本 Skill 不自动安装插件或 hook。

- [Karpathy 社区指南](https://github.com/multica-ai/andrej-karpathy-skills)：简洁与聚焦修改，非 Karpathy 官方标准。
- [Addy Osmani Agent Skills](https://github.com/addyosmani/agent-skills)：基于证据的质量审查。
- [Superpowers](https://github.com/obra/superpowers)：基于假设的调试方法，不引入其整套流程。
- [Google 风格指南](https://github.com/google/styleguide)：可选语言参考，服从项目已选定约定。
