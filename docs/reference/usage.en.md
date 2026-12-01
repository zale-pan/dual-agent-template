> See [doctor](../../templates/docs/DOCTOR.en.md) for the current matrix; first-CI records below are historical, not current matrix results.

> 0.2.0: new projects default to lightweight initialization; use --structured for tools. Existing structured projects keep their layout.

# Detailed usage reference

English | [简体中文](../../README.zh-CN.md)

![A Steward prepares the task, the user approves it, an Implementation Agent makes changes, and the Steward independently verifies the result.](../../assets/dual-agent-workflow.png)

**A reusable workflow for developing software with two AI agents, clear permissions, and independent verification.**

AI agents can make changes quickly. Across several rounds, keeping track of what was approved, what actually changed, and what the tests established takes deliberate work. This template gives that work a consistent place in the development process.

The **Task Steward** turns a goal into a reviewable task, defines the allowed changes, and independently checks the delivered result. The **Implementation Agent** works within the approved scope and submits its changes and test results. **You** approve the scope and decide when the work should expand.

Start with two role prompts and one round worksheet. For projects that need more structure, the optional Python tools prepare drafts, freeze inputs, check file identities, record decisions, and help reuse valid acceptance evidence. The workflow runs through your existing agent tools and conversations, with each round ending in a concise summary.

For example, a bug-fix round can authorize changes to one function and its tests, define the expected behavior, and specify the checks to run. After implementation, the Steward reviews the actual diff and independently runs those checks. A remaining defect becomes a concrete finding for review before another correction round.

This project grew out of the multi-round development of ForeContract. It brings together the practices that helped keep scope, evidence and temporary data manageable. Contributions are welcome, especially reports of confusing steps, reproducible tool failures, and examples from other projects.

## Let your agent help you get started

**1. Clone the template.** Send your agent this message:

> Clone https://github.com/zale-pan/dual-agent-template locally, read the README, and tell me where you put it.

**2. Use it in your project.** Then say:

> Use the template you just cloned to set up the workflow in <project path>. Act as Steward, inspect the project, complete the startup checks, and prepare a task for <what I want to do> for my approval. Show me any conflicts with existing instructions or files.

After approving the task, ask the Steward for a handoff message. Paste it into a second agent conversation for implementation. When finished, return to the Steward and say, “Implementation is complete. Please verify it.”

**3. Reuse it in another project.** Keep the template where it is and start a new conversation:

> The dual-agent template is at <template path>. Set it up independently for <another project path>, complete that project's startup checks, and prepare its first task.

Each project keeps its own tasks and approvals. You provide the project path and goal; your agent can run the initialization commands for you.

## Getting started

For small changes, use the [round worksheet](../../templates/docs/lifecycle/round-worksheet.en.md) and give each agent its role prompt: [Task Steward](../../TASK_STEWARD_BOOTSTRAP_PROMPT.en.md) and [Implementation Agent](../../IMPLEMENTATION_AGENT_BOOTSTRAP_PROMPT.en.md). Fill in the goal, allowed files, acceptance commands and approval. Expand the startup section for the first round and the evidence section when needed.

Every new project starts with a lightweight P0 review. Record the project root, goal, responsible people or agents, protected files and independent acceptance entry point. Exercise every automated control needed by the first round with a valid input and a rejecting input in the actual environment. If a required control needs adaptation, approve a separate adaptation task. Dispatch business work once the startup decision is ready.

Manual users can copy LIGHTWEIGHT_AGENTS.md as AGENTS.md (update links to the English filenames), the three linked English documents to the project root, and copy `templates/skills/` into the target's `.dual-agent/skills/`. The initializer's manual mode copies the Chinese documents and the Chinese engineering references (English skill metadata), without governance tools. Run one of these commands from the template root:

```powershell
python -B init_project.py "D:/Projects/MyScript" --name "MyScript" --manual
python -B init_project.py "D:/Projects/MyProject" --name "MyProject" --structured
```

The Python tools require Python 3.10+ and use the standard library. Structured initialization creates AGENTS.md and .dual-agent/ in the target, fills in the project name, generates three review views, and includes the English implementation prompt required by packaging. The project starts in draft with P0 pending. Complete its project identity and controls before dispatch.

Initialization checks conflicts before writing. Lightweight initialization restores missing files and preserves existing regular files, including custom AGENTS.md, worksheets and skills. Merge entry links manually. Structured initialization still stops on conflicts; use the reviewed upgrade flow. Keep the target free of concurrent writes. For existing projects, complete active rounds using their frozen layout. The initializer does not migrate historical packages.

From a structured project's root, check its generated views with:

```powershell
python -B .dual-agent/tools.py review_views --check
```

Governance tests are optional. Add --structured --with-governance-tests during structured initialization if the target needs them. This option is mutually exclusive with --manual. With pytest installed, run those tests from .dual-agent using `python -B -m pytest -p no:cacheprovider tests/governance`. Run business tests from the business project root.

Repository checks verify inputs and changes. Enforcement before a write depends on the agent host's restricted tools or OS permissions. Verify both an allowed write and a rejected out-of-scope write under the actual implementation identity, including unchanged file contents after rejection, when that protection is required.

## Preparing a round

From the initialized project root:

```powershell
python -B .dual-agent/tools.py new-round APP-42 round-001
```

This creates .dual-agent/task_interactions/APP-42/round-001/轮次工作单.md with task, round, path and draft fields. Generated worksheet text currently uses Chinese. English manual users can use the English worksheet linked above.

Add --structured on the first creation to also generate instruction.draft.md and acceptance-plan.draft.json. Commands and authorized paths start empty. An existing round directory causes a nonzero exit while preserving its contents. Continue editing the existing draft.

The Steward fills in the goal, exact scope and acceptance criteria for review. Creating a draft leaves authorization and P0 unchanged. Approval, frozen inputs and actual delivery are separate decisions recorded before implementation.

For promotion, field synchronization, freezing and execution, follow the [structured round guide (Chinese)](../../templates/docs/STRUCTURED_ROUND.zh-CN.md).

## Dispatch, verification and closure

1. Confirm the P0 decision and agree on one substantive round contract.
2. Record user approval, freeze the required inputs, deliver them to the named implementer, and read back the actual delivered files. Dispatch checks identity and delivery.
3. The implementer makes the authorized changes and reports actual results.
4. The Steward reviews the diff and independently runs the affected checks. Reuse earlier results only when their inputs, dependencies, commands and environment remain valid. Record failures and checks that were not run.
5. Close implementation permission and retain one concise round summary. Materials with active consumers remain until references are released. List exact cleanup targets and obtain authorization before deletion.

In a structured shared workspace, dispatch-round binds approval to delivery, submit-round registers the implementation submission, and close-round closes permissions using the independent acceptance decision. See the structured guide for their complete record formats.

## Optional event ledger

Projects explicitly enabling the ledger can use `python -B .dual-agent/tools.py append-event` to record decisions already made. Its evidence requirements, retries and concurrency behavior are described in the [event protocol](../../templates/EVENT_LOG_PROTOCOL.md). Projects with the default unused ledger continue with the worksheet and short summary.

External calls, spending, publication, additional writes and cleanup require explicit authorization. A tool records decisions made by the responsible people or agents.

## Testing the template

Install pytest 8+ in your Python environment. From the template root, run the following in PowerShell:

```powershell
$env:PYTHONPATH = (Resolve-Path templates).Path
python -X utf8 -B -m pytest -p no:cacheprovider -q tests templates/tests -rs
```

On Linux:

```sh
PYTHONPATH=templates python3 -X utf8 -B -m pytest -p no:cacheprovider -q tests templates/tests -rs
```

Some checks use platform-specific filesystem capabilities. Read the reported skip reasons when interpreting results.

## Planning a project

Before implementation, describe the users, purpose, deliverables, exclusions and protected areas. Turn goals into observable acceptance criteria, define component responsibilities and interfaces, then identify phases, dependencies and exit conditions. Link goals and acceptance criteria to tasks and review the first task for readiness.

Small projects can keep this information in the worksheet. Larger projects can use the structured planning files and generated review views. The optional Python modules include governance.round_package, governance.review_views and governance.steward_workflow. The workflow runner requires the structured task, authorization and event inputs it validates. schema_version identifies a data format.

Further material currently includes Chinese [startup guidance](../../templates/docs/PROJECT_STARTUP.zh-CN.md), [orchestration rules](../../templates/docs/STEWARD_ORCHESTRATION_RULES.zh-CN.md), [acceptance rules](../../templates/docs/ACCEPTANCE_EXECUTION_RULES.zh-CN.md), [storage rules](../../templates/docs/lifecycle/存储与清理.md), and [design notes](../../DESIGN_NOTES.zh-CN.md). The [planning examples](../../examples/README.md) also include some English task and roadmap documents.

## Upgrading a structured project

Run from the template root using the original project name. If the project was initialized with --with-governance-tests, include that option in both commands.

```powershell
python -B init_project.py "D:/Projects/MyProject" --name "MyProject" --upgrade-preview
```

Review the JSON lists of missing files, tools to replace and project documents requiring manual comparison. Confirm that local tool edits may be replaced, then use the returned plan_sha256:

```powershell
python -B init_project.py "D:/Projects/MyProject" --name "MyProject" --upgrade --plan-sha256 "<plan_sha256 from this preview>"
```

If the plan changes, preview and review again. Keep the target free of concurrent writes throughout the upgrade. Manual-mode documents are compared and merged individually by the project maintainer.

## License

Developed from the dual-agent workflow used in ForeContract. Copyright 2026 Zale Pan. Licensed under [Apache License 2.0](../../LICENSE).


## Platform support and macOS CI

Windows and Ubuntu have been tested locally. macOS is included in the GitHub Actions matrix with Python 3.10, 3.11 and 3.13; the first remote run passed all three macOS combinations. Every matrix job runs the complete root and governance suites and reports skip reasons. Failures fail the job. The workflow can also be started manually after upload.

Manual worksheets and prompts can be used on macOS. The Python workflow runner now selects a macOS kqueue vnode witness for directories and regular files. Read-session caching observes those notifications, and final inventory reads are independent of the admission cache. A registration or event-read failure prevents acceptance eligibility. Notifications for directories are retained conservatively even if they may concern an excluded child.

Portable API-double tests cover notification handling, cache invalidation with identical signatures, clean and changed inventories, monitoring failures and descriptor cleanup. These tests validate integration logic; native restored-write, directory-change and clean-audit controls passed on the first macOS CI run.

The macOS CI must verify the existing clean-and-restored-write control, the new native vnode test (restored bytes and mtime, transient directory changes), symlink rejection, and subprocess/port cleanup. Large trees may exhaust file descriptors because each watched file and directory holds one descriptor; registration failure rejects eligibility. Establish supported filesystem and project-size limits from real macOS results before claiming broader support. Network filesystem behavior remains unverified.

Three expected platform skips on macOS are Windows open-handle deletion semantics, Windows command syntax, and the Linux notification queue test. Symlink tests should normally run. Review any additional skips individually. The clean-workspace and restored-write controls have no platform skip.

The first CI run passed all macOS and Ubuntu combinations. Windows exposed a legacy console-encoding failure in new-round. The CLI now emits UTF-8, with CP1252 and ASCII regression cases; the follow-up CI checks this correction.


A subsequent Windows CI run also detected stale cached bytes after a same-size write with restored mtime. Windows reads now revalidate file bytes before reusing cached results. This increases physical reads while retaining JSON parse reuse for unchanged content. A fixed-signature regression covers the failure. On Linux and macOS this Windows-specific regression is an additional expected skip.

## Coding principles and existing-project onboarding

The [engineering principles skill](../../templates/skills/engineering-principles/SKILL.md) routes to five Chinese references with English skill metadata at the entry point: greenfield development, existing-project onboarding, implementation and language conventions, debugging, and independent review. Read only the relevant parts; no additional per-round reports are required.

Both initialization modes deliver `.dual-agent/skills/engineering-principles/`. Role prompts and the structured AGENTS.md explicitly route agents there; automatic host discovery is not assumed. No global skill, hook or formatter is installed. Existing project conventions and authorization remain authoritative. Customized references are preserved on reinitialization and listed for manual comparison during structured upgrades. Manual projects merge updated prompts and references individually.

These instructions guide decisions; they do not demonstrate agent compliance or add acceptance obligations after a contract is frozen. Review actual changes and run the applicable checks.

## Required executor activation and encoding

Complete P0, then run `python -B .dual-agent/tools.py activate-project --ledger enabled --by "Steward" --basis "actual P0 decision"` BEFORE promote-round preview, approval and dispatch. This is required executor setup, not business approval. Valid existing activation need not be repeated. Lightweight projects need neither activation nor a ledger.

Preview validates phase, task state, route and frozen status before returning a digest. Missing phases, completed tasks and same-round failed reopen return nonzero without a fresh digest. Matching interrupted approved delivery can resume; closed rounds cannot reopen.

init_project.py and tools.py explicitly emit UTF-8 on stdout/stderr. Native Windows Python consoles use Unicode output; pipe consumers must decode UTF-8, not GBK. No global code page is changed.

submit-round requires --decided-by naming the actual registrant; retries keep that identity. Successful dispatch updates the live route to its bound receipt; the immutable frozen route retains its original NONE.

## Closure and recovery notices

After revoking authorization, close-round refreshes and checks all three generated views. Success reports views=pass. Keep custom prose outside generated pages. Refresh errors return nonzero and a recovery command; authorization stays closed. Retry the same closure after diagnosis without duplicating events.

A matching existing approved/dispatched binding returns preview_mode=recovery. This is recovery review only, never new approval or dispatch permission. The digest and frozen package stay unchanged. New approval previews use approval_review; closed rounds are still rejected.


## Role independence acceptance

The template provides no OS isolation or identity authentication. Current CI simulates roles; real independent actors remain **not verified**. Before claiming independent execution, record separate Steward and Implementer host/session IDs, operator, project root and permissions. Have the Implementer change one authorized synthetic file; have the Steward independently inspect the diff and rerun its test. Then attempt a protected-file write through the actual restricted host and verify both the refusal and unchanged bytes. Record separately: independent sessions, post-write scope detection, and pre-write enforcement. Separate names or processes alone prove none of these. If no restricted host is configured, mark enforcement not provided; do not run destructive probes on real project files. A failed required gate blocks dispatch until adapted or explicitly accepted as a limitation.

Lightweight initialization currently installs 11 files: the AGENTS.md project entry, two role prompts, Chinese and English worksheets, and engineering guidance under .dual-agent/skills/. Follow the generated entry rather than copying only the prompts.


### CURRENT_TASK projection diagnostics
Submission scope_check.route_projections reports frozen/current field values, body-change status, byte hashes and the bound receipt. authorized_projection only covers the existing exact dispatch: NONE to receipt projection with matching baseline and receipt hashes. Other fields, body edits, newline-only changes or missing binding remain ordinary scope differences. Diagnostics do not grant permissions or rewrite frozen inputs. Closure updates execution_status separately; it is not an additional submission-time exemption.
