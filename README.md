# Dual-Agent Development Template

English | [简体中文](README.zh-CN.md)

![A Steward prepares the task, the user approves it, an Implementation Agent makes changes, and the Steward independently verifies the result.](assets/dual-agent-workflow.png)

A Steward prepares tasks and independently verifies changes. An Implementation Agent edits within the approved scope. You approve the scope and decide whether to continue. The default uses two role prompts, one worksheet and engineering references as needed; governance tools and event ledgers are optional.

## Let your agent help

1. **Clone**: “Clone https://github.com/zale-pan/dual-agent-template and read README.md.”
2. **Use in a project**: “Apply the template to `<project path>` as Steward. Check existing rules and startup requirements, then prepare the scope and acceptance checks for `<goal>` for my approval.”
3. **Implement**: After approval, give the handoff to another agent. Return to the Steward for an actual diff review and independent verification. Repeat step two independently for another project.

Startup checks cover the project, protected files, roles and required checking capabilities. Exercise automated controls needed by the first round with positive and negative cases. Small changes do not require a full project roadmap. Close permissions and retain a short summary after each round; deleting temporary data still requires authorization.

## Local entry

Python 3.10+; runtime tools use the standard library. From the template directory:

```sh
python -B init_project.py "<absolute project path>" --name "MyProject"
```

Use `python3` on macOS/Linux where appropriate. The default copies AGENTS.md, Chinese role prompts, bilingual worksheets and engineering references without governance tools. Rerunning restores missing files and preserves existing custom content; structured initialization still stops on conflicts. Keep the target free of concurrent writes.

Explicitly add `--structured` when you need frozen packages, structured state or machine checks. `--manual` remains supported. Existing structured projects keep their layout; upgrades require a preview and approved digest. Initialization does not approve or dispatch work.

## References

- [Read-only doctor and CI support](templates/docs/DOCTOR.en.md)

- [Classified cleanup CLI](templates/docs/CLEANUP_CLI.en.md): explicit plans, human or preapproved A-class policy; no background deletion.

- [Detailed usage and structured upgrades](docs/reference/usage.en.md)
- [Engineering principles](templates/skills/engineering-principles/SKILL.md): focused references for design, inherited projects, implementation, debugging and review; reference text is Chinese.
- [0.2.0 compatibility changes](CHANGELOG.md)
- [English role prompt](TASK_STEWARD_BOOTSTRAP_PROMPT.en.md) and [English worksheet](templates/docs/lifecycle/round-worksheet.en.md) for manual copying; the initializer delivers Chinese materials by default.

CI is configured for Windows, Linux and macOS with Python 3.10–3.14 (15 jobs). Check the [Actions run for the relevant commit](https://github.com/zale-pan/dual-agent-template/actions) for results and platform skips; matrix configuration alone is not proof of passing. Repository checks are not an OS sandbox.

Developed from ForeContract's dual-agent workflow. Copyright 2026 Zale Pan. [Apache-2.0](LICENSE).

Lightweight initialization creates AGENTS.md; rerunning restores missing files and preserves custom instructions and filled worksheets. Complete P0 and activate-project before structured executor preview and dispatch.
