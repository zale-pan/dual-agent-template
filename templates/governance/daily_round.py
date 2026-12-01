"""Steward's shared-workspace dispatch and registration of an actual delivery."""
import argparse
import json
import os
import ast
import re
import sys
from pathlib import Path

from governance import event_append as events
from governance import round_package
from governance.event_append import META, LOG, STATUS
from governance.read_session import ReadSession
from governance.round_promote import promote, encode, replace
from governance.workflow_common import _utcnow
from governance.version import VERSION
from governance.workflow_cleanup import cleanup_root, cleanup_target


def save_record(root, ref, doc):
    path = round_package._file(root, ref, required=False)
    data = encode(doc)
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"existing record differs: {ref}")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        replace(path, data)


def record_event(root, status, doc, ref):
    session = ReadSession(root)
    kind, task, rnd = doc["event_type"], doc["task_id"], doc["round_id"]
    checked, fields = events.decision_fields(session, status, kind, task, rnd, ref)
    return events.prepare_append(session, status, checked, fields, ref)


def publish(root, data):
    if data is not None:
        events.publish_ledger(root / LOG, data)


def sync_dispatch_route(root, manifest, ref, receipt, event):
    """Publish a live pointer only after the immutable dispatch event exists."""
    session = ReadSession(root)
    verified = round_package.verify_package(root, manifest, check_route=True, require_dispatch=True)
    if (event.get("artifact_hashes", {}).get(ref) != session.sha256(ref)
            or receipt.get("manifest_sha256") != verified["manifest_sha256"]):
        raise ValueError("dispatch receipt/event binding differs")
    route = META + "tasks/CURRENT_TASK.md"
    package = manifest.rsplit("/", 1)[0]
    original = session.read_bytes(package + "/inputs/" + route)
    if receipt.get("route_sha256") != round_package._sha(original):
        raise ValueError("dispatch receipt does not bind the frozen route")
    updated, count = re.subn(rb"(?m)^dispatch: NONE(?=\r?$)", ("dispatch: " + ref).encode(), original)
    if count != 1:
        raise ValueError("frozen route must have exactly one dispatch: NONE")
    # Reuse is only permitted for this exact one-field projection, not arbitrary route edits.
    for item in session.read_json_object(manifest)["inputs"]:
        live = session.read_bytes(item["source_path"])
        frozen = session.read_bytes(item["snapshot_path"])
        if live != frozen and not (item["source_path"] == route and live == updated):
            raise ValueError("source differs during dispatch recovery: " + item["source_path"])
    if session.read_bytes(route) != updated:
        replace(root / route, updated)
    if (root / route).read_bytes() != updated:
        raise ValueError("dispatch route readback failed")


def dispatch(root, args, status):
    task, rnd = args.task, args.round
    if not (root / LOG).is_file() or not (root / LOG).stat().st_size:
        raise ValueError("initialize the enabled ledger after P0 before dispatch")
    history = [json.loads(line) for line in ReadSession(root).read_text(LOG).splitlines() if line.strip()]
    prior_agreed = any(e.get("task_id") == task and e.get("event_type") == "consultation_agreed"
                       and e.get("round_id") != rnd for e in history)
    preview = promote(root, task, rnd, args.phase, args.agent, None, None)
    if preview["review_sha256"] != args.approved_sha256:
        raise ValueError("approval differs from the reviewed preview")
    stem = f"{META}artifacts/records/{task}-{rnd}"
    agreement_ref = None if prior_agreed else stem + "-agreement.json"
    approval_ref = stem + "-approval.json"
    shared = dict(project=status["project"], task_id=task, round_id=rnd)
    agreement = None if prior_agreed else dict(
        shared, decision_id=f"{task}/{rnd}/agreement", role="user",
        event_type="consultation_agreed", decision="agreed", decided_by=args.by, basis=args.basis)
    approval = dict(shared, decision_id=f"{task}/{rnd}/approval", role="user",
                    event_type="task_approved", decision="approved", decided_by=args.by,
                    basis=args.basis, agrees_to_contract=True, review_sha256=args.approved_sha256,
                    approved_paths=preview["approved_paths"])
    events.nonempty(approval, "basis")
    events.nonempty(approval, "decided_by")
    manifest = f"{META}task_interactions/{task}/{rnd}/package/round-manifest.json"
    package_exists = os.path.lexists((root / manifest).parent)
    if package_exists:
        front = round_package._front(root)
        if front.get("round_manifest") != manifest or front.get("execution_status") != "approved":
            raise ValueError("cannot resume a different or closed round")
        frozen_task = ReadSession(root).read_json_object(
            manifest.rsplit("/", 1)[0] + "/inputs/" + front["task_manifest"])
        bound = frozen_task.get("bound_inputs_sha256", {})
        if bound.get(approval_ref) != round_package._sha(encode(approval)):
            raise ValueError("round already frozen with different approval arguments; use a new round if the grant changed")
        if agreement is not None and agreement_ref in bound and bound.get(agreement_ref) != round_package._sha(encode(agreement)):
            raise ValueError("round already frozen with different agreement arguments; use a new round if the grant changed")
    prior_dispatch = [e for e in history if e.get("event_type") == "task_dispatched"
                      and e.get("task_id") == task and e.get("round_id") == rnd]
    if prior_dispatch:
        if len(prior_dispatch) != 1 or not package_exists:
            raise ValueError("ambiguous dispatch history")
        ref = stem + "-dispatch.json"
        receipt = ReadSession(root).read_json_object(ref)
        if receipt.get("decided_by") != args.steward or receipt.get("declared_channel", "shared workspace") != args.channel:
            raise ValueError("dispatch retry identity or channel differs")
        sync_dispatch_route(root, manifest, ref, receipt, prior_dispatch[0])
        return dict(result="dispatched", manifest=manifest, receipt=ref, sequence=prior_dispatch[0]["sequence"])
    if agreement is not None:
        save_record(root, agreement_ref, agreement)
    save_record(root, approval_ref, approval)
    if not package_exists:
        promote(root, task, rnd, args.phase, args.agent, agreement_ref, approval_ref)
    session = ReadSession(root)
    status = events.enabled(session)
    if agreement is not None:
        agree_fields = events.decision_fields(session, status, "consultation_agreed", task, rnd, agreement_ref)[1]
        events.live_binding(session, status, agree_fields, agreement)
        _, agree_data = record_event(root, status, agreement, agreement_ref)
        publish(root, agree_data)
    fields = events.decision_fields(session, status, "task_approved", task, rnd, approval_ref)[1]
    events.live_binding(session, status, fields, approval)
    _, data = record_event(root, status, approval, approval_ref)
    publish(root, data)
    front = round_package._front(root)
    if not package_exists:
        task_doc = session.read_json_object(front["task_manifest"])
        round_package.build_package(root, task, rnd, task_doc["governed_input_paths"],
                                    [front[k] for k in round_package.READ_SET_KEYS],
                                    runtime=args.agent, prepared_at=_utcnow())
    verified = round_package.verify_package(root, manifest, check_route=True, check_sources=True)
    receipt = dict(shared, decision_id=f"{task}/{rnd}/dispatch", role="task_steward",
                   event_type="task_dispatched", decision="dispatched", decided_by=args.steward,
                   basis="Frozen package read back in the shared workspace",
                   release_channel="shared workspace", evidence=[manifest],
                   manifest_sha256=verified["manifest_sha256"],
                   route_sha256=session.sha256(META + "tasks/CURRENT_TASK.md"))
    if args.channel != "shared workspace":
        receipt["declared_channel"] = args.channel
        events.nonempty(receipt, "declared_channel")
    events.nonempty(receipt, "decided_by")
    ref = stem + "-dispatch.json"
    save_record(root, ref, receipt)
    event, data = record_event(root, status, receipt, ref)
    publish(root, data)
    sync_dispatch_route(root, manifest, ref, receipt, event)
    return dict(result="dispatched", manifest=manifest, receipt=ref, sequence=event["sequence"])


def submit(root, args, status):
    if not args.decided_by.strip() or any(ord(c) < 32 for c in args.decided_by):
        raise ValueError("identify the actual registering Steward with --decided-by")
    task, rnd = args.task, args.round
    manifest = f"{META}task_interactions/{task}/{rnd}/package/round-manifest.json"
    session = ReadSession(root)
    verified = round_package.verify_package(root, manifest, check_route=True, require_dispatch=True)
    task_doc = session.read_json_object(manifest.rsplit("/", 1)[0] +
                                        f"/inputs/{META}tasks/active/{task}.task.json")
    report = task_doc["completion_report_path"]
    if not session.read_text(report).strip():
        raise ValueError("delivery report is empty")
    rows = [r for phase in status["phases"] for r in phase.get("pending_items", [])
            if r.get("task_id", r.get("id")) == task]
    if len(rows) != 1 or rows[0].get("round_id") != rnd:
        raise ValueError("submission belongs to another task or round")
    row = rows[0]
    if (row.get("execution_status") not in ("approved", "implementation_in_progress", "implementation_submitted")
            or row.get("authorization_status") != "authorized" or row.get("round_manifest_path") != manifest
            or row.get("authorized_write_paths") != task_doc["allowed_write_paths"]):
        raise ValueError("submission requires the current frozen grant")
    submitted_files = events.scope.submitted_files(session, task_doc["allowed_write_paths"])
    ref = f"{META}artifacts/records/{task}-{rnd}-submission.json"
    doc = dict(project=status["project"], task_id=task, round_id=rnd, role="task_steward",
               decision_id=f"{task}/{rnd}/submission", event_type="implementation_submitted",
               decision="implementation_submitted", decided_by=args.decided_by,
               basis="Read back the implementation delivery at the frozen report path",
               evidence=[report, manifest], report_sha256=session.sha256(report),
               manifest_sha256=verified["manifest_sha256"], submitted_files=submitted_files)
    if args.cleanup_receipt:
        cleanup = events.scope.cleanup_binding(session, manifest, args.cleanup_receipt, task, rnd)
        doc["cleanup_receipt"] = args.cleanup_receipt
        doc["evidence"].extend([cleanup["receipt"], cleanup["approval"]])
    save_record(root, ref, doc)
    row["execution_status"] = "implementation_submitted"
    event, data = record_event(root, status, doc, ref)
    updated = encode(status)
    if session.read_bytes(STATUS) != updated:
        replace(root / STATUS, updated)
    publish(root, data)
    return dict(result="submitted", report=report, sequence=event["sequence"],
                scope_check=event.get("scope_check"))


def activate(root, args):
    check_setup(root)
    session = ReadSession(root)
    status = session.read_json_object(STATUS)
    startup = status.get("project_startup", {})
    if startup.get("status") != "ready" or startup.get("blockers"):
        raise ValueError("complete P0 and resolve its blockers first")
    if not args.basis.strip() or not args.by.strip():
        raise ValueError("identify the actual Steward and basis")
    config = status["governance_event_log"]
    if config.get("path") != LOG or config.get("status") not in ("unused", "enabled"):
        raise ValueError("unexpected ledger configuration")
    if args.ledger == "unused" and (config["status"] == "enabled" or
            ((root / LOG).exists() and (root / LOG).stat().st_size)):
        raise ValueError("activation cannot retire an existing ledger")
    policy_path = META + "COLLABORATION_POLICY.json"
    policy = session.read_json_object(policy_path)
    if policy.get("policy_status") not in ("configured", "active"):
        raise ValueError("unexpected policy state")
    config["status"] = args.ledger
    policy["policy_status"] = "active"
    ledger_data = None
    if args.ledger == "enabled":
        history = session.read_text(LOG) if (root / LOG).exists() else ""
        if history.strip():
            if not events._event_chain_valid(session, history):
                raise ValueError("existing ledger invalid")
        else:
            ref = META + "artifacts/records/project-initialized.json"
            doc = dict(project=status["project"], task_id=None, round_id=None, role="task_steward",
                       decided_by=args.by, basis=args.basis, decision_id="project/initialized",
                       event_type="project_initialized", decision="initialized")
            save_record(root, ref, doc)
            _, ledger_data = record_event(root, status, doc, ref)
    for path, data in ((STATUS, status), (policy_path, policy)):
        if json.loads(session.read_bytes(path)) != data:
            replace(root / path, encode(data))
    publish(root, ledger_data)
    return dict(result="active", ledger=args.ledger)


def check_setup(root):
    session = ReadSession(root)
    for required_text in ("AGENTS.md", META + "IMPLEMENTATION_AGENT_PROMPT.en.md"):
        if not session.read_text(required_text).strip():
            raise ValueError(f"empty required file: {required_text}")
    goals = session.read_json_object(META + "PROJECT_GOALS.json")
    status = session.read_json_object(STATUS)
    registry = session.read_json_object(META + "COMPONENT_REGISTRY.json")
    policy = session.read_json_object(META + "COLLABORATION_POLICY.json")
    projects = []
    for name, doc in (("PROJECT_GOALS.json", goals), ("DEVELOPMENT_STATUS.json", status),
                      ("COMPONENT_REGISTRY.json", registry), ("COLLABORATION_POLICY.json", policy)):
        project = doc.get("project")
        if not isinstance(project, str) or not project.strip() or project == "PROJECT_NAME":
            raise ValueError(f"{name}: missing or uninitialized project name")
        projects.append(project)
    if len(set(projects)) != 1:
        raise ValueError("project name differs across the four governance files")
    if not isinstance(goals.get("goals"), list):
        raise ValueError("PROJECT_GOALS.json.goals must be a list")
    if not isinstance(registry.get("components"), list):
        raise ValueError("COMPONENT_REGISTRY.json.components must be a list")
    if policy.get("policy_status") not in ("configured", "active"):
        raise ValueError("unexpected policy_status in COLLABORATION_POLICY.json")
    startup = status.get("project_startup")
    if not isinstance(startup, dict) or startup.get("status") not in ("pending", "ready", "blocked"):
        raise ValueError("invalid project_startup.status in DEVELOPMENT_STATUS.json")
    blockers = startup.get("blockers")
    if not isinstance(blockers, list):
        raise ValueError("project_startup.blockers must be a list")
    if startup["status"] == "ready":
        if blockers:
            raise ValueError("project_startup cannot be ready while blockers remain")
        basis = startup.get("decision_basis")
        if not isinstance(basis, str) or not basis.strip():
            raise ValueError("ready project_startup requires decision_basis")
    phases = status.get("phases")
    if not isinstance(phases, list):
        raise ValueError("DEVELOPMENT_STATUS.json.phases must be a list")
    phase_ids = []
    for phase in phases:
        if not isinstance(phase, dict) or not isinstance(phase.get("id"), str) or not phase["id"].strip():
            raise ValueError("every phase entry requires a non-empty string id")
        phase_ids.append(phase["id"])
    if len(set(phase_ids)) != len(phase_ids):
        raise ValueError("duplicate phase id in DEVELOPMENT_STATUS.json")
    config = status.get("governance_event_log")
    if not isinstance(config, dict) or config.get("path") != LOG or config.get("status") not in ("unused", "enabled"):
        raise ValueError("unexpected governance_event_log configuration")
    if config["status"] == "enabled" and (root / LOG).exists():
        history = session.read_text(LOG)
        if history.strip() and not events._event_chain_valid(session, history):
            raise ValueError("existing ledger invalid")
    return dict(result="ok", project=projects[0], startup_status=startup["status"],
                policy_status=policy["policy_status"], ledger_status=config["status"], phases=phase_ids)


def doctor(root, inspect_paths=()):
    """Read-only diagnostic wrapper; structured facts use check_setup unchanged."""
    root = Path(os.path.abspath(root))
    report = dict(result="ok", root=str(root), mode="unknown", installation="incomplete",
                  startup_status="unknown", authorization_status="not_evaluated",
                  python_version=sys.version.split()[0], tool_version=VERSION,
                  installed_tool_version=None, checks=[], warnings=[], compatibility="not_applicable", observations=[],
                  views="not_applicable", view_differences=[],
                  write_probe="not_run", permission_enforcement="not_verified")
    errors = report["checks"]
    if sys.version_info < (3, 10):
        errors.append(dict(result="error", message="Python 3.10+ required"))
    try:
        cleanup_root(root)
        session = ReadSession(root)
        # A partial structured layout must not be mistaken for a lightweight install.
        markers = [META + p for p in ("tools.py", "governance", "PROJECT_GOALS.json", "DEVELOPMENT_STATUS.json")]
        structured = any(os.path.lexists(root / p) for p in markers)
        report["mode"] = "structured" if structured else "lightweight"
        if structured:
            report["compatibility"] = "unverified"
            version_path = META + "governance/version.py"
            if os.path.lexists(root / version_path):
                tree = ast.parse(session.read_text(version_path))
                versions = [ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                            and any(isinstance(t, ast.Name) and t.id == "VERSION" for t in n.targets)]
                if len(versions) != 1 or not isinstance(versions[0], str):
                    raise ValueError("invalid installed tool version")
                report["installed_tool_version"] = versions[0]
            current = report["installed_tool_version"] == VERSION
            report["compatibility"] = "declared_version_matches" if current else "upgrade_review_needed"
            if not current:
                report["warnings"].append(dict(code="version_review", message="older, different or undeclared tool version; compare upgrade, not proof of installation damage"))
            required = [META + "tools.py", META + "tasks/CURRENT_TASK.md"]
            modules = ([p.name for p in Path(__file__).parent.glob("*.py")] if current else
                       ["daily_round.py", "round_package.py", "steward_workflow.py", "read_session.py", "workflow_common.py"])
            required += [META + "governance/" + name for name in modules]
        else:
            required = ["TASK_STEWARD_BOOTSTRAP_PROMPT.zh-CN.md",
                        "IMPLEMENTATION_AGENT_BOOTSTRAP_PROMPT.zh-CN.md", "轮次工作单.md"]
            english = ["TASK_STEWARD_BOOTSTRAP_PROMPT.en.md",
                       "IMPLEMENTATION_AGENT_BOOTSTRAP_PROMPT.en.md", "round-worksheet.en.md"]
            if not any(os.path.lexists(root / p) for p in required) and any(os.path.lexists(root / p) for p in english):
                required = english
            required.append("AGENTS.md")
        skill = META + "skills/engineering-principles/"
        required += [skill + "SKILL.md"] + [skill + "references/" + name + ".md"
                    for name in ("greenfield", "existing-projects", "implementation", "debugging", "review")]
        for rel in required:
            try:
                if not session.read_text(rel).strip():
                    raise ValueError("empty required file")
            except (OSError, ValueError) as exc:
                errors.append(dict(path=rel, result="error", message=str(exc)))
        if structured:
            try:
                report.update(check_setup(root))
            except (OSError, ValueError, KeyError, TypeError, SyntaxError) as exc:
                errors.append(dict(result="error", message=str(exc)))
        if structured:
            try:
                from governance.review_views import view_differences
                report["view_differences"] = view_differences(root / META)
                report["views"] = "stale" if report["view_differences"] else "pass"
            except (OSError, ValueError, KeyError, TypeError) as exc:
                report["views"] = "error"
                errors.append(dict(path=META + "review-views.json", result="error", message=str(exc)))
        # Bounded inventory only. No recursive scan of packages or historical data.
        known = [LOG + ".lock", META + "cleanup", META + "tmp", ".dual-agent-cleanup.lock"]
        for rel in dict.fromkeys([*known, *inspect_paths]):
            try:
                path = cleanup_target(root, rel)
                if os.path.lexists(path):
                    info = path.stat()
                    report["observations"].append(dict(path=rel, present=True,
                        kind="directory" if path.is_dir() else "file", modified_ns=info.st_mtime_ns,
                        state="unknown_do_not_delete"))
            except (OSError, ValueError) as exc:
                errors.append(dict(path=rel, result="error", message=str(exc)))
        report["access_hint"] = dict(read=os.access(root, os.R_OK), write=os.access(root, os.W_OK),
                                     meaning="OS access hint only; no ACL or write-isolation proof")
    except (OSError, ValueError, SyntaxError, TypeError) as exc:
        errors.append(dict(result="error", message=str(exc)))
    report["result"] = "error" if errors else "ok"
    report["installation"] = "incomplete" if errors else "complete"
    return report


def main(directory: Path, argv):
    command = argv[0]
    parser = argparse.ArgumentParser(prog="tools.py " + command)
    if command == "doctor":
        parser.add_argument("--root", type=Path)
        parser.add_argument("--inspect-path", action="append", default=[])
        parser.add_argument("--json", action="store_true", help="emit the unchanged machine-readable report")
        parser.add_argument("--lang", choices=("zh", "en"), default="zh", help="human output language (default: zh)")
    elif command == "check-setup":
        pass
    elif command == "activate-project":
        parser.add_argument("--ledger", choices=["enabled", "unused"], required=True)
        parser.add_argument("--by", required=True)
        parser.add_argument("--basis", required=True)
    else:
        parser.add_argument("task")
        parser.add_argument("round")
    if command == "submit-round":
        parser.add_argument("--cleanup-receipt")
        parser.add_argument("--decided-by", required=True, help="actual person/agent registering this delivery")
    if command == "dispatch-round":
        for option in ("phase", "agent", "approved-sha256", "by", "basis"):
            parser.add_argument("--" + option, required=True)
        parser.add_argument("--channel", default="shared workspace")
        parser.add_argument("--steward", default="Task Steward")
    args = parser.parse_args(argv[1:])
    try:
        root = directory.parent
        if command == "doctor":
            if args.root is None and directory.name != ".dual-agent":
                raise ValueError("template launcher requires doctor --root <project>")
            result = doctor(args.root or root, args.inspect_path)
            from governance.doctor_display import format_doctor
            print(json.dumps(result, ensure_ascii=False) if args.json else format_doctor(result, args.lang))
            return 0 if result["result"] == "ok" else 1
        if directory.name != ".dual-agent":
            raise ValueError("use the installed project launcher")
        if command == "check-setup":
            result = check_setup(root)
        else:
            with events.writer_lock(round_package._file(root, LOG + ".lock", required=False)):
                if command == "activate-project":
                    result = activate(root, args)
                else:
                    round_package._ids(args.task, args.round)
                    status = events.enabled(ReadSession(root))
                    result = dispatch(root, args, status) if command == "dispatch-round" else submit(root, args, status)
        print(json.dumps(result, ensure_ascii=False))
        return 1 if (result.get("scope_check") or {}).get("passed") is False else 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        error = dict(result="error", message=str(exc))
        if command == "doctor" and not args.json:
            from governance.doctor_display import format_doctor
            print(format_doctor(error, args.lang))
        else:
            print(json.dumps(error, ensure_ascii=False))
        return 1
