# 分级清理 CLI

清理由使用者显式运行，没有后台任务，也不自动清理任何现有数据。复用 `workflow_cleanup.py`，不递归扫尾。轻量项目可直接调用模板根的 `templates/tools.py cleanup`；结构化项目使用 `.dual-agent/tools.py cleanup`，两者调用同一实现。

## 分类与准入

| 类别 | 登记与授权 |
|---|---|
| A | 可丢弃或可重建的 temporary/cache/build_intermediate/expired_log/empty_directory；人工批次批准或明确启用的预批准策略 |
| B | 审批、验收证据、冻结包、baseline、发布产物；每批人工批准，摘要与关闭依据的文件身份必须登记 |
| C | 源码、正式测试、用户数据、凭据、Git 对象；本 CLI 不处理，另走明确变更/删除授权 |
| 未分类 | 拒绝 |

分类由可信 Steward 根据用途登记，不能仅根据扩展名判断。日志正作为证据使用时属于 B；缓存被活跃消费者使用时也不能删除。CLI 不推断项目所有引用，登记不完整、过期、状态未知时拒绝。恶意修改登记、策略与批准的同一主体不在隔离能力内：本工具没有签名服务或 OS 沙箱，摘要证明绑定，不证明批准人的真实身份。

## 文件放置

使用已停写的专用暂存根，例如 `/work/scratch/task-01`。批次目录放在根外，例如 `/work/cleanup/batch-01`，先自行创建。目录中存放登记、候选、计划、批准和结果。工具不接受清理根自身，不跟随链接。每个文件及空目录单独列一项；含新文件的目录会保留，不自动枚举删除后代。

计划、引用登记、批准、策略、释放依据、结果必须保持在清理根之外。执行状态位于 `<plan>.execution.json`，逐项日志位于 `<result>.journal`。输出目录必须已存在，结果与日志拒绝覆盖。批次有消费者时保留，完成并复核后把结论汇入唯一轮次短总结，再按批准退役这些过程文件；不得把它们另建为永久审计库。

## JSON 格式 v1

以下为结构示例，需要填写真实登记时间、有效期、路径、释放条件与批准。示例不是授权。所有时间必须带时区，`checked_at <= 当前时间 < valid_until`；`quiescent` 是责任人的停写确认，不能凭工具自动判断。

`references.json`：

```json
{
  "schema_version": 1,
  "root": "/work/scratch/task-01",
  "complete": true,
  "quiescent": true,
  "attested_by": "Steward identity",
  "checked_at": "2026-12-01T00:00:00Z",
  "valid_until": "2026-12-02T00:00:00Z",
  "protected_paths": ["keep"],
  "references": [{"path": "cache", "consumer": "reviewer", "active": false}],
  "release_evidence": {},
  "objects": {
    "cache/log.txt": {
      "category": "A", "kind": "expired_log", "released": true,
      "release_ref": "actual release decision",
      "registered_at": "2026-11-30T00:00:00Z",
      "eligible_at": "2026-12-01T00:00:00Z"
    }
  }
}
```

所有候选必须精确登记。两个消费者分别保留 reference 行，任何 active=true 都阻止相交父/子路径删除。C 类登记同样成为保护项。A 类必须既到 `eligible_at` 又满足策略的 `registered_at + ttl_seconds`；不是“轮次关闭就立即删”。

B 类对象还须填写 `release_evidence: ["summary", "closure"]`，登记顶层 `release_evidence` 中相应两条：`{"path":"根外绝对路径","sha256":"实际文件字节 SHA-256"}`。工具验证身份和冻结绑定；Steward 负责确认摘要承接、关闭决定真实有效及消费者释放。缺少、篡改或重绑依据都须重新核对，不通过自动改摘要放行。

`candidates.json`：

```json
{"schema_version": 1, "paths": ["cache/log.txt", "cache"]}
```

目录也需在 objects 中登记。未登记条目会出现在 blocked，不会成为批准清单。plan 中 rows 是唯一可执行集合，blocked 只是提示。

```sh
python -B .dual-agent/tools.py cleanup plan --root /work/scratch/task-01 --candidates /work/cleanup/batch-01/candidates.json --references /work/cleanup/batch-01/references.json --include auto --output /work/cleanup/batch-01/plan.json
```

`--include auto` 仅筛选 A 类，不产生授权。省略则列 A/B。plan 只读目标并生成清单，列元数据身份、逻辑字节、保留原因，文件占用统一标 unknown。它不能证明有权限删除或物理磁盘将释放多少空间。

## 人工批准

用户批准计划后，由 Steward 写入真实批准记录：

```json
{"schema_version":1,"plan_sha256":"plan.json 的 sha256 字段","approved_by":"actual user","approval_ref":"actual approval source","at":"2026-12-01T01:00:00Z"}
```

```sh
python -B .dual-agent/tools.py cleanup apply --plan /work/cleanup/batch-01/plan.json --approval human:/work/cleanup/batch-01/approval.json --references /work/cleanup/batch-01/references.json --output /work/cleanup/batch-01/result-001.json
```

## A 类预批准策略（默认未启用）

只有用户明确批准并配置策略后才可传 `policy:<id>`。`policies.json` 不自动创建或启用：

```json
{
  "schema_version": 1,
  "policies": {
    "temp-cache": {
      "policy": {
        "id": "temp-cache", "version": 1, "enabled": true, "revoked": false,
        "roots": ["/work/scratch/task-01"],
        "kinds": ["cache", "expired_log"], "protected_paths": ["keep"],
        "ttl_seconds": 86400, "max_items": 100, "max_bytes": 104857600,
        "valid_from": "2026-12-01T00:00:00Z", "valid_until": "2026-12-02T00:00:00Z"
      },
      "approval": {
        "policy_sha256": "canonical policy SHA-256",
        "approved_by": "actual user", "approval_ref": "actual policy approval", "at": "2026-12-01T00:00:00Z"
      }
    }
  }
}
```

摘要规范：仅对 policy 对象调用 `json.dumps(policy, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")` 后计算 SHA-256。它不是签名；复制摘要不产生批准。改变策略内容需重新批准；撤销或禁用立即阻止后续对象。整个计划按原批次数量/逻辑字节限额校验，retry 不重置配额。

```sh
python -B .dual-agent/tools.py cleanup apply --plan /work/cleanup/batch-01/plan.json --approval policy:temp-cache --policies /work/cleanup/batch-01/policies.json --references /work/cleanup/batch-01/references.json --output /work/cleanup/batch-01/result-001.json
```

含 B 类的计划不能使用策略执行；C 和未分类从 plan 阶段拒绝。策略与登记保护路径双向检查。

## 结果与恢复

- `cleaned`：全部目标删除或原已不存在，并读回不存在；exit 0。
- `partial`：已有进展但仍有未完成对象；exit 1。
- `blocked`：没有安全进展，或准入失败；执行结果 exit 1，输入/锁/授权错误 exit 2。
- `plan` exit 0 表示清单成功生成，不代表所有候选可删，必须看 blocked。
- `logical_bytes_deleted` 只计本次 deleted 且读回不存在的文件逻辑大小；不是物理空间统计。

```sh
python -B .dual-agent/tools.py cleanup status --result /work/cleanup/batch-01/result-001.json
python -B .dual-agent/tools.py cleanup retry --plan /work/cleanup/batch-01/plan.json --result /work/cleanup/batch-01/result-001.json --approval human:/work/cleanup/batch-01/approval.json --references /work/cleanup/batch-01/references.json --output /work/cleanup/batch-01/result-002.json
```

status 明确标 `historical_only`，不探测当前磁盘。retry 验证原计划、批准及最新结果，只处理原剩余行；身份变化需新计划，不把同名新文件接着删。引用可更新，但对象分类/释放登记和依据绑定改变须重新计划。重复 apply 拒绝。

执行持有根内 `.dual-agent-cleanup.lock`，只约束遵守本协议的清理进程。已有锁不自动移除。每项执行前重读登记及授权，正常收尾释放自己的锁。进程中断可能留下锁、日志和 active 状态；本版不自动恢复这种不确定现场，先人工核对已有删除和新对象，再决定新的批准范围。普通部分失败可以 retry。

执行器使用文件系统元数据，不是内容哈希证明；不防止其他程序在检查和删除之间替换文件。必须由责任人停止外部写入；需要敌对并发防护时不得依赖本工具。

## LIFE 覆盖与边界

正式断言在 `tests/test_cleanup_cli.py`，复用 `templates/tests/governance/test_steward_workflow.py` 已有执行器测试。

| 场景 | 对应新测试 / 当前边界 |
|---|---|
| LIFE-01 | test_lightweight_closed_summary_cleanup_then_next_round：真实 Python 检查、摘要依据、清理、源码/正式测试保留 |
| LIFE-02 | test_two_consumers_release_and_partial_retry：第二消费者未释放保留，释放后才删除 |
| LIFE-03 | test_execution_refuses_unsafe_state、test_plan_rejects_ineligible_objects：活跃输入、未释放材料、TTL/保护项 |
| LIFE-04 | test_release_evidence_tampering_blocks_retirement、test_result_tamper_and_interrupted_state：计划、批准、摘要和关闭依据身份；不认证批准主体 |
| LIFE-05 | test_linked_candidate_refused、test_competing_apply_processes_only_execute_once、test_actual_interruption_leaves_journal_and_blocks_reexecution，以及部分重试测试 |
| LIFE-06 | 轻量路线无事件账本：检查→摘要→释放→CLI 清理→下一轮工作单；旧结构化事件账本退出/迁移尚未自动实现，不声称完整旧账本退役已验证 |

真实部署须独立核对引用登记来源、项目消费者与平台行为；不能由合成测试推断全项目可删。

## 公开路径接口与历史结果校验

workflow_cleanup 公开 cleanup_root、cleanup_root_key、cleanup_target、check_cleanup_references；CLI 和 doctor 不再导入其私有路径函数。先检查原始路径：拒绝 ..、symlink/junction 和非普通根，再 resolve 和平台 normcase 比较根身份。Windows 根的大小写及正反斜杠等价；邻近前缀、链接和父路径绕行不等价。策略 roots 仍绑定批准时的原文，比较时规范化不改写批准摘要。POSIX 不擅自折叠大小写。

status 要求 schema_version 为整数 1、type=cleanup_result，校验摘要、批准/计划绑定、逐项状态、剩余项及总体状态一致性；不能把一个摘要正确的 plan 当作 result。只读取结果文件，不探测历史目标；历史路径可以已经不存在。

## 从轮次生成候选草稿

在模板根运行（轻量项目也可使用）：

```sh
python -B templates/tools.py cleanup plan --from-round "/project/.dual-agent/task_interactions/T-01/round-001" --output "/review/cleanup-draft.json"
```

结构化项目在项目根使用 `.dual-agent/tools.py`。`--from-round` 是一个实际轮次目录路径，不是任务/轮次两个参数；支持仓库外的独立轮次目录，最后一级须为 `round-数字`。输出父目录须已存在且位于该轮次目录外。重复调用同一输出拒绝覆盖。

只盘点轮次根下专门用于可丢弃数据的 `tmp/`、`cache/`、`build-intermediate/`，最多 10,000 个条目。不创建这些目录，不全仓扫描、不解析 Markdown 猜路径、不追随链接。其他顶层对象列入 excluded，不深入；这些临时目录内的 package、baseline、reports、evidence、approvals、release、summaries、src、tests、credentials、secrets、.git 也排除。常规日志和截图可能属于验收证据，不能凭扩展名归 A。没有约定临时目录时生成空草稿，现有正式登记入口仍可处理其他准确路径。

单份草稿自动填任务/轮次、根、逐对象路径、元数据身份、逻辑字节数和建议分类。仅文件和当前空目录进入候选，非空父目录不进入；不把目录中的未知子项递归授权。不会读取文件正文。对象的 released=false、TTL 与释放依据未填，引用 complete=false、quiescent=false；空引用列表不代表没有消费者。A 分类仅是位置建议，Steward 仍须核对实际用途，源码、用户数据或验收材料即使误放临时目录也应排除。

使用顺序：

1. 保留原草稿，复制为 `reviewed.json`。删去 B/C/未知用途对象，核对所有消费者和保护路径；填写真实注册时间、到期时间、释放依据、引用完整性、静止状态和有效期。将 type 改成 `cleanup_registry`，classification 改为 `reviewed`。不凭轮次结束推定释放。
2. 复用这一份已核对登记生成正式计划：

```sh
python -B .dual-agent/tools.py cleanup plan --root "/project/.dual-agent/task_interactions/T-01/round-001" --candidates "/review/reviewed.json" --references "/review/reviewed.json" --include auto --output "/review/plan.json"
```

3. 另行获取精确人工批准或引用已明确批准的有效 A 类策略，再调用已有 apply。草稿不创建批准、策略、冻结包、事件或执行状态；直接 plan/apply 草稿被拒绝。B 类不由本入口生成，继续单独登记、释放证据和每批人工批准，原规则不变。

草稿只是可丢弃的准备材料，不是额外永久账本；被最终计划替代且引用释放后按现行生命周期申请退役。此入口本身从不删除任何目标。

草稿终端输出和 JSON 都列出 scan_locations（本轮三个约定位置）、not_scanned/not_scanned_zh（本轮其他位置、其他轮次及项目目录、外部临时/输出根）及 excluded。0 项明确提示“不代表项目没有其他可清理数据”；这不是清理完成或全盘无残留的结论，也不会触发扩大扫描或删除。


## 已登记 A 类的一条命令清理

```text
python -B .dual-agent/tools.py cleanup run --root ROUND_ROOT --references references.json --plan new-plan.json --approval policy:cache --policies policies.json --output new-result.json
```

复用已批准策略与当前引用登记，无需另写 candidates 文件；选择已登记 A 类，保存新计划后调用原执行器。B/C 和未登记路径不纳入。任一 A 项被阻断时整批不删除。空候选不代表已盘点全项目。计划与结果必须使用清理根外的新路径；失败剩余项使用原 retry 命令。策略启用、释放、TTL 和引用检查仍必需，草稿不能充当正式登记。
