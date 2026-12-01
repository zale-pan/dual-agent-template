# Classified cleanup CLI

Explicit execution only: no scheduler and no automatic cleanup of existing data. The CLI reuses workflow_cleanup.py. Lightweight users can call the template's `templates/tools.py cleanup`; installed structured projects use `.dual-agent/tools.py cleanup`.

## Commands

```
cleanup plan --root ROOT --candidates CANDIDATES --references REGISTRY --include auto --output PLAN
cleanup apply --plan PLAN --approval human:APPROVAL --references REGISTRY --output RESULT
cleanup apply --plan PLAN --approval policy:ID --policies POLICIES --references REGISTRY --output RESULT
cleanup retry --plan PLAN --result LATEST_RESULT --approval human:APPROVAL --references REGISTRY --output NEW_RESULT
cleanup status --result RESULT
```

Prefix commands with `python -B .dual-agent/tools.py` (or `python3`). Policy retries use the same policy ID and --policies file. All control files and release evidence must stay outside the dedicated cleanup root. Output parents must exist; files are never overwritten except the batch-owned execution state.

## Authorization and registration

A = explicitly registered disposable cache, temporary, build_intermediate, expired_log, or empty_directory. B = approvals, acceptance evidence, frozen packages, baselines and release assets, requiring per-plan human approval. C = source, formal tests, user data, credentials and Git objects, never handled by ordinary cleanup. Unclassified objects are blocked. Classify by actual use, not extension.

All JSON documents use schema_version 1. See the [complete field definitions and JSON examples](CLEANUP_CLI.zh-CN.md); field names and commands are identical in both languages.

The reference registry contains root, complete, quiescent, attested_by, checked_at, valid_until, protected_paths, references and objects. References name a path, consumer and boolean active flag; unknown state is rejected. Objects include category, kind, released, release_ref, registered_at; A additionally requires eligible_at. B requires two distinct release_evidence IDs pointing to the summary and closure evidence registered as absolute path/sha256 pairs. Those files must remain readable and unchanged outside the cleanup root. Steward verifies their meaning; the CLI verifies identities, not semantic approval authenticity.

A human approval binds plan_sha256 and includes approved_by, approval_ref and at. A policy registry maps IDs to policy/approval pairs. Policy fields: id, positive version, enabled, revoked, exact roots, kinds, protected_paths, nonnegative ttl_seconds, positive max_items/max_bytes, valid_from/valid_until. Approval binds policy_sha256 and the same identity/source/time fields. Compute canonical SHA-256 using UTF-8 json.dumps(..., sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False). A digest is not a signature or approval. No policy is enabled by default.

Automatic eligibility requires release, no active references, elapsed eligible_at and policy TTL, valid preapproval, unchanged object identity and no protected intersection. Closing a round alone does not authorize deletion. Mixed A/B plans cannot use policy authorization. Every file and empty directory needs an explicit row; new children are never swept.

## Results and recovery

cleaned exits 0; partial or blocked execution exits 1; invalid input/authorization/lock exits 2. A successful plan may contain blocked candidates: inspect them. status is historical_only, not a live filesystem check. Logical bytes deleted are not physical disk savings; occupancy is unknown at planning time.

Retry uses only remaining original rows and the latest completed result. Original plan limits are not reset. Repeated apply, changed identities, changed release bindings or tampered results are rejected. Same-name recreated files from completed rows are not retried.

Execution writes a flushed RESULT.journal and PLAN.execution.json. A root-local lock excludes cooperating cleanup processes, not editors or other agents. Interrupted batches with active state or stale locks require manual reconciliation, never automatic lock deletion. Routine partial failures support retry.

Roots must be quiescent. The engine uses filesystem metadata, not content hashes or OS isolation; it cannot defeat hostile concurrent replacement. Registry completeness and classifications are trusted Steward inputs, not discovered truth. Keep batch records while consumers need them, then consolidate into the existing short round summary and retire explicitly authorized records. Do not create a permanent parallel audit archive.

Tests cover real CLI positive/negative cases and the lightweight lifecycle. Legacy structured-ledger retirement remains outside the automatic workflow; the [LIFE coverage table](CLEANUP_CLI.zh-CN.md) records that limitation.

## Public paths and historical result validation

workflow_cleanup exports cleanup_root, cleanup_root_key, cleanup_target and check_cleanup_references. CLI and doctor use these public helpers. Raw parent traversal and symlink/junction ancestors are rejected before resolve/normcase root comparison. Windows case and slash variants match; neighboring roots, links and .. do not. Policy approval still hashes the original document, not a silently rewritten canonical policy. POSIX case is not folded.

status requires integer schema_version=1 and type=cleanup_result; it checks the digest, bindings, row observations, remaining rows and aggregate status. A correctly hashed plan is not a result. It reads the result file only, not former targets, which may no longer exist.

## Draft candidates from a round

From the template root (also works for lightweight projects):

```sh
python -B templates/tools.py cleanup plan --from-round "/project/.dual-agent/task_interactions/T-01/round-001" --output "/review/cleanup-draft.json"
```

Installed structured projects use `.dual-agent/tools.py`. `--from-round` takes one actual directory, not two task/round identifiers. External dedicated round directories are supported; the final name must be round-digits. The output parent must exist outside that round. Existing output is never overwritten.

Only dedicated disposable `tmp/`, `cache/`, and `build-intermediate/` locations under the round are inventoried, up to 10,000 entries. No directory creation, project-wide search, Markdown inference or link following. Other top-level entries are listed as excluded without descending. Nested package, baseline, reports, evidence, approvals, release, summaries, src, tests, credentials, secrets and .git locations are also excluded. Logs/screenshots are not classified A by extension. Without these temporary locations, the draft is empty; use the existing explicit registration interface for other paths.

One JSON draft contains task/round identity, root, exact paths, metadata identities, logical bytes and suggested A classifications. Only files and currently empty directories become candidates, never nonempty parents. Contents are not read. released remains false, release/TTL dates unset, complete and quiescent false. An empty references list is not evidence of no consumers. Classification is a location-based suggestion: manually exclude source, user data and evidence even if misplaced under temporary locations.

1. Preserve the draft and copy it to reviewed.json. Remove B/C/unknown objects; verify consumers and protected paths. Supply actual registration/eligibility dates, release basis, reference completeness, quiescence and validity. Change type to cleanup_registry and classification to reviewed. Closure alone proves neither release nor approval.
2. Use the same reviewed document as both candidate list and reference registry:

```sh
python -B .dual-agent/tools.py cleanup plan --root "/project/.dual-agent/task_interactions/T-01/round-001" --candidates "/review/reviewed.json" --references "/review/reviewed.json" --include auto --output "/review/plan.json"
```

3. Obtain explicit batch approval or reference an already approved valid A policy before apply. Draft generation creates no approval, policy, package, event or execution state. Direct plan/apply of the draft is rejected. B objects remain on the existing separate registration, release-evidence and per-batch human approval path.

Drafts are temporary preparation materials, not a permanent ledger. Retire them under the existing lifecycle after replacement and reference release. This entry point never deletes targets.

Both CLI output and saved draft include scan_locations (the three designated round locations), not_scanned/not_scanned_zh (other round locations, other rounds/project directories, external temporary/output roots) and excluded. Zero candidates explicitly does not mean no other cleanup data exists. It neither proves cleanup complete nor expands scanning or authorizes deletion.


## One-command registered A cleanup

```text
python -B .dual-agent/tools.py cleanup run --root ROUND_ROOT --references references.json --plan new-plan.json --approval policy:cache --policies policies.json --output new-result.json
```

Reuses the existing approved policy and current reference registry; selects registered A objects without a candidates file, writes a fresh plan, then uses the existing executor. B/C and unregistered paths are excluded. Any blocked A entry stops the batch before deletion. Empty selection is not a whole-project inventory. Plan and result must be new paths outside the cleanup root; retries use the existing retry command. Policy enablement, release, TTL and reference checks remain mandatory. Drafts cannot serve as registries.
