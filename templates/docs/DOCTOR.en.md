# Read-only doctor

`doctor` wraps the existing `check_setup()` validator for structured projects. The original `check-setup` command keeps its arguments, output and exit codes. There is no parallel P0 or policy rule engine. doctor adds layout, declared version, readability and bounded path observations; it never approves, activates, repairs or deletes.

## Run

From a structured project's root:

```sh
python -B .dual-agent/tools.py doctor
python -B .dual-agent/tools.py check-setup
```

Lightweight projects do not install tools. Use the template's launcher, also suitable for diagnosing older or damaged installations:

```sh
python -B /path/to/dual-agent-template/templates/tools.py doctor --root /path/to/project
```

Use python3 on macOS/Linux where appropriate. To observe additional project-relative paths:

```sh
python -B .dual-agent/tools.py doctor --inspect-path scratch --inspect-path .dual-agent/cleanup
```

Links and root escapes are rejected. Default observations cover the ledger lock, root cleanup lock, .dual-agent/tmp and .dual-agent/cleanup only. No recursive scan, external Temp inventory, file-content logging or stale-lock judgement occurs.

## Display format

The default is a Chinese summary. Use English for installation, mode, P0, unevaluated authorization and next steps:

```sh
python -B .dual-agent/tools.py doctor --lang en
python -B .dual-agent/tools.py doctor --json
```

`--json` emits the existing machine fields without prose. Combining it with `--lang en` leaves JSON unchanged. Scripts parsing doctor must now pass `--json`. Existing `check-setup` output, arguments and exit codes are unchanged. Paths, field names and underlying diagnostic messages are retained verbatim.

Wrong-entry and failure hints do not perform repairs. A stale view hint asks you to review authoritative facts and custom content before considering `--write`; read errors require checking root, configuration and readability first. `review_views --json` has no added prose.

## Interpret results

| Field | Meaning |
|---|---|
| mode | lightweight / structured / unknown; incomplete structured projects are not downgraded |
| installation | complete / incomplete for required readability/configuration, not source authentication |
| startup_status | Existing structured P0 state; unknown for free-form manual worksheets requiring Steward review |
| authorization_status | Always not_evaluated; approvals, packages and dispatch are not validated |
| tool_version / installed_tool_version | Diagnostic implementation / target declaration; null target version for lightweight projects |
| checks | Missing files and configuration errors, never automatic repairs |
| observations | Known or explicitly requested paths, marked unknown_do_not_delete |
| access_hint | OS read/write hint, not ACL or sandbox proof |
| write_probe / permission_enforcement | not_run / not_verified; no write capability test |

Structured checks reuse the original four-file project identity, P0 decision, policy, phase IDs and ledger validation. Existing enabled ledgers retain the original chain check. Lightweight checks only require role prompts, worksheet and engineering references, not governance JSON or a ledger. The initializer's Chinese layout and original English prompt filenames plus round-worksheet.en.md are recognized; renamed layouts require manual review.

Exit 0 means these installation/configuration checks passed, even when P0 is pending/unknown and authorization is not evaluated. Exit 1 reports missing or invalid inputs; argparse errors use 2. Read the separate fields: a green installation is not permission to implement. No project state is written.

## CI matrix and evidence

The configured matrix is Windows/Ubuntu/macOS × Python 3.10/3.11/3.12/3.13/3.14: 15 jobs, each running tests and templates/tests with -rs skip explanations.

Verify the Actions run for the exact commit before claiming the matrix passed. Local Python 3.14 results cannot establish all 15 jobs; earlier successes belong to their respective checkout.

Expected skips are platform-specific: macOS vnode and Linux queue tests on Windows; Windows-specific controls on other systems; file symlinks when the environment cannot create them. Inspect every job's actual -rs output and investigate additional skips. Do not disable flaky tests simply to obtain a green matrix.

## Version mismatch is not installation damage

warnings.version_review and compatibility=upgrade_review_needed indicate an older, different or undeclared version. This alone is a warning and does not cause a nonzero exit. Compatibility remains unverified. Missing core files, malformed declarations and invalid configuration still produce errors and exit 1.

Current declared versions require the current module set; older/undeclared versions check only the shared core, not newly added cleanup/doctor modules. installation=complete refers to that check scope, not full legacy integrity or cross-version compatibility. An older project's own check-setup remains usable. When doctor is absent, use the new template's external --root entry without changing the target. Matching version strings do not authenticate source bytes.

## Derived views

Structured doctor reuses the read-only review_views check and reports views=pass/stale/error with differences. Lightweight mode reports not_applicable. Stale views alone keep exit 0: they are outdated derived pages, not installation damage. The human summary suggests reviewing differences before review_views --write. Read/configuration errors exit 1. Doctor never rewrites views; check-setup output and exit codes remain unchanged.
