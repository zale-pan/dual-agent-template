# 只读自检 doctor

`doctor` 是现有 `check-setup` 的诊断包装，结构化配置直接调用同一 `check_setup()`。保留旧命令的参数、输出字段和退出码，不维护第二套 P0/策略规则。doctor 增加布局、版本、文件可读性与有限路径观察；不批准、不激活、不修复、不清理。

## 调用

结构化项目在项目根运行：

```sh
python -B .dual-agent/tools.py doctor
python -B .dual-agent/tools.py check-setup
```

轻量项目没有安装治理工具，用模板目录里的入口：

```sh
python -B /path/to/dual-agent-template/templates/tools.py doctor --root /path/to/project
```

macOS/Linux 可用 python3。旧版本项目缺少入口或安装损坏时，也用完整模板的上述外部入口诊断，不需要先修改目标项目。读取到链接/重解析路径会报错。

额外观察指定路径：

```sh
python -B .dual-agent/tools.py doctor --inspect-path scratch --inspect-path .dual-agent/cleanup
```

参数只能是项目内相对路径，不跟随链接、不递归扫描。默认只观察账本锁、根清理锁、.dual-agent/tmp 和 .dual-agent/cleanup。没有列出的全盘 Temp、外部根或历史包未检查。只报告存在、类型和修改时间；不会把锁称为过期，也不读临时文件正文。

## 显示格式

默认输出中文摘要，逐项展示安装、模式、P0、未评估的实施授权和下一步。诊断中的文件名、字段名及原始校验消息保持原样，便于定位。

```sh
python -B .dual-agent/tools.py doctor
python -B .dual-agent/tools.py doctor --lang en
python -B .dual-agent/tools.py doctor --json
```

`--json` 输出原有机器字段，不附加文本；可与 `--lang en` 同用，JSON 不变。解析 doctor 输出的脚本必须显式加 `--json`。旧 `check-setup` 仍按原样输出 JSON，参数和退出码不变。

入口用错或自检失败时提示下一步，但不会代为修改。视图 stale 提示先核对事实和自定义内容，再考虑 `--write`；读取错误则先检查根目录、配置和可读性，不建议盲目重生成。`review_views --json` 不附加这些文本提示。

## 输出与含义

| 字段 | 含义 |
|---|---|
| mode | lightweight / structured / unknown；不完整结构化布局不降级为轻量 |
| installation | complete / incomplete，表示本次要求的文件可读、配置检查通过，不代表代码身份认证 |
| startup_status | 结构化读取现有 P0 状态；手工工作单不解析自然语言，返回 unknown，由 Steward 核对 |
| authorization_status | 始终 not_evaluated：doctor 不验证当前批准、冻结包和实际下发，不授予实施权限 |
| tool_version / installed_tool_version | 当前诊断器版本 / 目标工具声明版本；轻量目标没有安装工具，后者为 null |
| checks | 具体缺文件、冲突或校验错误，不自动修复 |
| observations | 有界路径盘点，unknown_do_not_delete，不证明锁或目录可删 |
| access_hint | OS 可读/可写提示，不证明 ACL 完整性或 Agent 写入隔离 |
| write_probe / permission_enforcement | not_run / not_verified；本命令不做写入正反例探针 |

完整结构化安装复用原有 check-setup：四个事实文件项目名、P0 状态及依据、策略、阶段 ID 和账本配置；账本 enabled 且已存在时保留原来的验链行为。轻量安装只核对角色提示词、工作单和工程规范，缺少治理 JSON/账本是正常状态。支持初始化器的中文布局，以及保留原文件名的英文提示词+round-worksheet.en.md 布局；自行改名需要人工核对，不能推断已安装。

退出码 0 表示本次安装/配置检查通过；P0 pending/unknown、授权未评估时也可能为 0。配置或必需文件有问题返回 1，参数错误返回 2。请分别读取字段，不能把 exit 0 当成 ready 或已授权。旧 check-setup 输出保持兼容；doctor 的补充诊断不回写状态。

## Python 与平台

CI 配置扩展到 Windows、Ubuntu、macOS × Python 3.10、3.11、3.12、3.13、3.14，共 15 组。每组运行完整 tests 和 templates/tests，保留 -rs 跳过原因。

矩阵是否通过须核对精确提交的 Actions 记录。本地 Python 3.14 结果不能替代全部 15 组；旧提交的成功记录只适用于对应版本。

平台专用测试可按条件跳过：Windows 上 macOS vnode 和 Linux 队列不执行；文件符号链接受本机权限影响。macOS/Linux 上 Windows 专用行为会跳过。具体以每组 -rs 输出为准；额外跳过要核对原因。不得为通过而统一关闭不稳定测试。

## 版本差异不等于损坏

`warnings` 中的 version_review 与 `compatibility=upgrade_review_needed` 表示旧版、不同版本或没有版本声明，需要人工比较升级，**本身不导致非零退出码**。不把未知兼容性写成兼容通过。只有缺少基础文件、声明语法损坏或配置校验失败等才产生 checks 错误及 exit 1。

匹配当前声明时检查当前模块集合；旧版/未声明版本只检查共有核心，不要求凭空存在新版 cleanup/doctor 模块。installation=complete 仅表示本次检查范围通过，并非所有旧模块完整或跨版本兼容的证明。旧版项目的原 check-setup 仍可使用；目标没有 doctor 时用新模板的外部入口 --root，不向目标写文件。工具版本号相同也不证明源码字节相同。

## 派生视图

结构化 doctor 复用 review_views 的只读检查，显示 views=pass/stale/error 和具体差异；轻量档为 not_applicable。stale 是派生页落后，不等于安装损坏：单独 stale 仍 exit 0，但明确提示先核对差异再执行 review_views --write。读取或配置错误则 exit 1。doctor 不自动写视图；旧 check-setup 输出和退出码仍不变。
