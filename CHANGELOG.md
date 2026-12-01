# Changelog / 版本说明

## 0.2.0 — Unreleased / 未发布

This is one unreleased version covering the three implementation phases. Both pyproject.toml and governance/version.py declare 0.2.0. This is not a tagged release.

三个实施阶段合并为同一个未发布版本；pyproject.toml 与 governance/version.py 均为 0.2.0。本版尚未打发布标签。

### Included / 已实现

- Lightweight initialization is now the default; use --structured for governance tools. --manual and explicit Python API booleans remain compatible. Existing structured projects retain their layout and reviewed upgrades.
- 默认轻量，结构化需 --structured；保留 --manual、显式 Python API 参数和已有结构化项目升级。
- --with-governance-tests requires structured mode; update scripts that relied on the previous implicit default.
- --with-governance-tests 不再为新项目隐式选择结构化，调用脚本需调整。
- View diagnostics report paths, hashes, lengths and first differing byte, without file contents. Exit codes remain 0=pass, 1=stale, 2=read/validation error.
- 视图诊断报告文件身份及差异位置，不回显正文；0/1/2 退出码语义不变。
- Cleanup plan/apply/retry/status reuse the executor, support human approval and explicitly enabled A-class policies, and check references, TTL, protected paths and latest-result retry bindings. C/unclassified objects are blocked; no scheduler is installed.
- 清理 CLI 复用执行器，支持人工及显式 A 类策略授权，核对引用、TTL、保护路径及最新重试结果；C/未分类拒绝，无后台调度。
- Public cleanup path helpers validate raw paths before root normalization. Status validates result type, schema, bindings and observations; historical_only remains true.
- 清理路径使用公开接口，先检查原始路径再规范化；status 检查结果类型、版本、绑定和结构，仍只展示历史。
- Doctor wraps check_setup, preserves its original interface, and distinguishes layout/configuration errors from version-review warnings. It does not grant permissions, repair or clean.
- doctor 复用 check_setup，保留旧接口；安装/配置错误与版本评审警告分开，不授予权限或自动修复清理。
- Short bilingual READMEs link to detailed references. CI is configured for Windows/Linux/macOS × Python 3.10–3.14 (15 jobs).
- 中英文 README 精简，细则移至 reference；CI 配置为三平台、五个 Python 版本，共 15 组。

- Doctor now defaults to a Chinese human summary; --lang en selects English and --json preserves machine output. Parsing scripts must add --json; check-setup remains unchanged. Entry and view errors include non-mutating next steps.
- doctor 默认中文摘要，--lang en 切换英文，--json 保留机器输出；解析脚本须加 --json，旧 check-setup 不变。入口和视图错误增加不会自动修改文件的下一步提示。

- cleanup plan --from-round inventories round-local disposable locations into a non-executable A-candidate draft. Release, references, TTL and approval still require review; B remains human-approved.
- cleanup plan --from-round 从轮次约定临时目录生成不可执行的 A 类候选草稿；引用、TTL、释放及批准仍需核对，B 类仍须人工批准。

- Preview checks round state before returning a digest. Executor activation is documented before preview. Lightweight initialization adds AGENTS.md and restores only missing files. Initializer output is explicitly UTF-8.
- 预览先校验状态；执行器激活移至预览前。轻量初始化加入 AGENTS.md，重跑只补缺失文件；初始化器输出明确使用 UTF-8。

- Lightweight worksheets now include the English link target; first-install output no longer claims restoration. Closed-round errors identify closure explicitly. Doctor reports derived view freshness read-only. Dispatch projects its bound receipt into the live route without rewriting frozen history. submit-round now requires --decided-by; update calling scripts.
- 轻量工作单补齐英文链接目标，首次安装不再宣称恢复。关闭轮次报错直述原因；doctor 只读显示派生页状态；下发同步回执到当前路由而不改冻结历史；submit-round 必填 --decided-by，调用脚本需同步。

- Closure automatically refreshes and checks derived views; refresh failures provide recovery guidance without restoring authorization. Empty cleanup drafts describe unscanned scope; recovery previews grant no new approval or dispatch rights.
- 收尾自动刷新并核对派生视图，失败时给出恢复提示且不恢复权限；空清理草稿说明未扫描范围，恢复预览不产生新授权。

### Known limits / 已知限制

- The original intermittent stale failure has not been reproduced; its cause is unknown. Old default initialization + plain check and new structured initialization + plain/JSON checks were compared across 50 hash seeds. Success does not prove the original defect fixed.
- 原偶发 stale 未复现、原因未知；已对照旧版原命令与新版场景，50 个种子均通过，不宣称根因已修复。
- Use commit-bound Actions results to assess the 15-job remote matrix; local results do not establish all-platform support.
- 远程 15 组矩阵以对应提交的 Actions 结果为准，不能以本地结果代替跨平台验证。
- No automatic legacy-ledger retirement, retention profiles, pip/pipx distribution or automatic release/authorization inference from rounds. These remain deferred.
- 旧账本自动退役、保留 profile、pip/pipx 分发及按轮次自动推断释放或批准仍延后。

### Unreleased follow-up
- Added policy-bound one-command registered A cleanup; existing release/reference/TTL checks remain mandatory.
- Closure refreshes derived views and reports recoverable refresh failures after revoking permissions.
- Clarified the 11-file lightweight layout and real-host role-independence acceptance; OS isolation remains outside this template.
- Submission scope results explain CURRENT_TASK field projections and their receipt binding without broadening scope exemptions. / 提交范围结果显式说明 CURRENT_TASK 字段投影及凭据绑定，不扩大豁免。
