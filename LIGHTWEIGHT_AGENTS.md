# 项目双代理入口 / Project agent entry

本项目使用轻量双代理流程。新会话先读本文件和 `轮次工作单.md`，确认当前目标、角色、P0 状态及实际批准；不要从历史叙述推断新授权。

- Steward：读 `TASK_STEWARD_BOOTSTRAP_PROMPT.zh-CN.md`，准备范围、取得批准、下发，再独立验收。
- Implementation Agent：读 `IMPLEMENTATION_AGENT_BOOTSTRAP_PROMPT.zh-CN.md`；草稿或未实际下发时不得实施，只修改当前明确授权的文件。
- 编码规范：按需读 `.dual-agent/skills/engineering-principles/SKILL.md`，现有项目规则与本轮明确授权优先，冲突先说明。
- 首轮先完成工作单中的轻量 P0。每轮最终保留一份短总结；清理、发布和外部付费操作另需授权。此入口不安装治理工具、不自动激活或授予权限。

Start each new session with this file and `轮次工作单.md`. The Steward prepares and independently verifies; the Implementation Agent acts only within an approved, actually dispatched scope. Complete lightweight P0 first. Read the role prompts and engineering references above as needed. This entry grants no implementation, deletion or publication permission.

已有 AGENTS.md 时初始化器保留原文。由 Steward 将本入口的必要链接与项目规则人工合并，不覆盖原规则。若更名提示词或工作单，同步更新这里的路径。
