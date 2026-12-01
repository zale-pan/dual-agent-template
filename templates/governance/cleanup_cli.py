"""Exact cleanup CLI. Authorization documents are supplied by a trusted Steward."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys

from governance.workflow_cleanup import (
    cleanup_root, cleanup_root_key, cleanup_target, check_cleanup_references, cleanup_plan, apply_cleanup,
)

AUTO_KINDS = {"cache", "temporary", "build_intermediate", "expired_log", "empty_directory"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def stamp(value):
    require(isinstance(value, str), "expected UTC timestamp")
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(dt.tzinfo is not None, "timestamp requires timezone")
    return dt


def now():
    return datetime.now(timezone.utc)


def safe_file(path):
    require(".." not in Path(path).parts, "parent traversal is forbidden before normalization")
    path = Path(os.path.abspath(path))
    cleanup_root(path.parent)
    return cleanup_target(path.parent, path.name)


def load(path):
    value = json.loads(safe_file(path).read_text(encoding="utf-8"))
    require(isinstance(value, dict) and type(value.get("schema_version")) is int and value["schema_version"] == 1, "unsupported document schema")
    return value


def sealed(value):
    return {**value, "sha256": digest(value)}


def verify(value):
    body = {k: v for k, v in value.items() if k != "sha256"}
    require(value.get("sha256") == digest(body), "document digest mismatch")
    return value


def validate_result(value):
    """Validate a historical result without inspecting its former target root."""
    verify(value)
    require(value.get("type") == "cleanup_result", "expected cleanup_result")
    require(value.get("status") in ("cleaned", "partial", "blocked"), "invalid result status")
    for key in ("plan_sha256", "approval_sha256"):
        h = value.get(key)
        require(isinstance(h, str) and len(h) == 64 and all(c in "0123456789abcdef" for c in h), "invalid result binding")
    require(type(value.get("logical_bytes_deleted")) is int and value["logical_bytes_deleted"] >= 0, "invalid byte count")
    require(isinstance(value.get("results"), list) and isinstance(value.get("remaining"), list), "invalid result collections")
    paths, skipped = set(), set()
    progressed = False
    for row in value["results"]:
        require(isinstance(row, dict) and isinstance(row.get("path"), str) and Path(row["path"]).is_absolute(), "invalid result path")
        require(row["path"] not in paths and row.get("status") in ("deleted", "already_absent", "skipped"), "invalid or duplicate result row")
        require(isinstance(row.get("reason"), str) and type(row.get("absent_at_readback")) is bool, "invalid result observation")
        paths.add(row["path"])
        if row["status"] == "skipped":
            skipped.add(row["path"])
        else:
            progressed = True
    remaining = set()
    for row in value["remaining"]:
        require(isinstance(row, dict) and isinstance(row.get("path"), str), "invalid remaining row")
        require(row["path"] in skipped and row["path"] not in remaining, "invalid remaining scope")
        require(isinstance(row.get("identity"), list) and row["identity"]
                and all(type(n) is int for n in row["identity"]), "invalid remaining identity")
        require(isinstance(row.get("relative_path"), str) and isinstance(row.get("registration"), dict), "invalid remaining registration")
        remaining.add(row["path"])
    require(remaining == skipped, "missing skipped result in remaining")
    complete = not remaining and all(r["absent_at_readback"] for r in value["results"])
    expected = "cleaned" if complete else "partial" if progressed else "blocked"
    require(value["status"] == expected, "result status contradicts observations")
    return value


def save(path, value):
    with safe_file(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.flush()
        os.fsync(stream.fileno())


def registry(path, root):
    data = load(path)
    require(data.get("type") != "cleanup_draft", "review the draft before planning; no release or authorization inferred")
    require(Path(data["root"]).is_absolute() and cleanup_root_key(Path(data["root"])) == cleanup_root_key(root), "registry root mismatch")
    require(data.get("complete") is True and data.get("quiescent") is True,
            "complete references and quiescent workspace attestation required")
    require(isinstance(data.get("attested_by"), str) and data["attested_by"].strip(), "missing registry owner")
    require(stamp(data["checked_at"]) <= now() < stamp(data["valid_until"]), "registry expired or future-dated")
    require(isinstance(data.get("objects"), dict) and isinstance(data.get("references"), list)
            and isinstance(data.get("protected_paths"), list), "invalid registry collections")
    evidence = data.get("release_evidence", {})
    require(isinstance(evidence, dict), "invalid release evidence")
    for item in evidence.values():
        source = safe_file(item["path"])
        require(not source.is_relative_to(root), "release evidence must remain outside cleanup root")
        require(hashlib.sha256(source.read_bytes()).hexdigest() == item["sha256"], "release evidence changed")
    protected = list(data["protected_paths"])
    for rel, obj in data["objects"].items():
        cleanup_target(root, rel)
        require(isinstance(obj, dict), "invalid object registration")
        if obj.get("category") == "B":
            require(all(key in evidence for key in obj.get("release_evidence", []))
                    and len(set(obj.get("release_evidence", []))) >= 2,
                    "B objects require registered summary and closure evidence")
        if obj.get("category") == "C":
            protected.append(rel)
    for ref in data["references"]:
        require(isinstance(ref.get("consumer"), str) and ref["consumer"].strip()
                and type(ref.get("active")) is bool, "unknown reference state")
        cleanup_target(root, ref["path"])
        if ref["active"]:
            protected.append(ref["path"])
    for rel in protected:
        cleanup_target(root, rel)
    return data, protected


def object_check(root, rel, obj, protected):
    path = cleanup_target(root, rel)
    require(not any(p.lower() == ".git" for p in path.relative_to(root).parts), "Git objects are never cleanup candidates")
    check_cleanup_references(path, [cleanup_target(root, p) for p in protected])
    require(obj.get("category") in ("A", "B"), "unclassified or protected object")
    require(obj.get("released") is True and obj.get("release_ref"), "object release not established")
    require(stamp(obj["registered_at"]) <= now(), "registration is future-dated")
    if obj["category"] == "A":
        require(obj.get("kind") in AUTO_KINDS, "kind is not eligible for automatic cleanup")
        require(now() >= stamp(obj["eligible_at"]), "TTL not reached")
    return path


def make_plan(args):
    root = cleanup_root(Path(args.root))
    data, protected = registry(args.references, root)
    candidate_doc = (load(args.candidates) if args.candidates else
                     {"paths": [rel for rel, obj in data["objects"].items() if obj.get("category") == "A"]})
    require(candidate_doc.get("type") != "cleanup_draft", "candidate draft requires explicit review")
    candidates = candidate_doc["paths"]
    require(isinstance(candidates, list) and all(isinstance(x, str) for x in candidates), "invalid candidates")
    rows, blocked, seen = [], [], set()
    for rel in candidates:
        try:
            obj = data["objects"].get(rel, {})
            path = object_check(root, rel, obj, protected)
            require(args.include != "auto" or obj["category"] == "A", "not an A candidate")
            if path in seen:
                continue
            seen.add(path)
            preview = cleanup_plan(root, candidates=[rel], referenced_paths=protected)
            require(bool(preview["suggestions"]), str(preview["protected"]))
            row = preview["suggestions"][0]
            rows.append({**row, "relative_path": rel, "registration": obj,
                         "logical_bytes": path.stat().st_size if path.is_file() else 0,
                         "occupancy": "unknown"})
        except (ValueError, OSError, KeyError, TypeError) as exc:
            blocked.append({"path": rel, "reason": str(exc)})
    plan = sealed({"schema_version": 1, "type": "cleanup_plan", "root": str(root),
                   "created_at": now().isoformat(), "references_sha256": digest(data),
                   "release_evidence": data.get("release_evidence", {}),
                   "rows": rows, "blocked": blocked})
    output = safe_file(args.output)
    require(not output.is_relative_to(root), "plan must be outside cleanup root")
    save(output, plan)
    return {"status": "planned", "plan_sha256": plan["sha256"], "eligible": len(rows), "blocked": blocked}


def approval_fields(record):
    require(all(isinstance(record.get(k), str) and record[k].strip()
                for k in ("approved_by", "approval_ref", "at")), "missing approval source")
    require(stamp(record["at"]) <= now(), "approval is future-dated")


def authorize(args, plan):
    mode, ref = args.approval.split(":", 1)
    if mode == "human":
        record = load(ref)
        approval_fields(record)
        require(record.get("plan_sha256") == plan["sha256"], "approval does not bind plan")
        return digest(record), [safe_file(ref)]
    require(mode == "policy" and args.policies, "policy ID requires --policies registry")
    entry = load(args.policies)["policies"][ref]
    policy, record = entry["policy"], entry["approval"]
    approval_fields(record)
    require(record.get("policy_sha256") == digest(policy), "policy changed since approval")
    require(policy.get("id") == ref and type(policy.get("version")) is int and policy["version"] > 0,
            "invalid policy identity")
    require(policy.get("enabled") is True and policy.get("revoked") is False, "policy not enabled or revoked")
    require(stamp(policy["valid_from"]) <= now() < stamp(policy["valid_until"]), "policy not valid now")
    require(isinstance(policy.get("roots"), list) and all(isinstance(p, str) and Path(p).is_absolute() for p in policy["roots"]), "policy roots must be absolute paths")
    allowed_roots = [cleanup_root_key(Path(p)) for p in policy["roots"]]
    require(cleanup_root_key(Path(plan["root"])) in allowed_roots, "policy root not allowed")
    require(type(policy["ttl_seconds"]) is int and policy["ttl_seconds"] >= 0, "invalid policy TTL")
    require(all(type(policy[k]) is int and policy[k] > 0 for k in ("max_items", "max_bytes")), "invalid batch limits")
    require(len(plan["rows"]) <= policy["max_items"] and
            sum(r["logical_bytes"] for r in plan["rows"]) <= policy["max_bytes"], "policy batch limit exceeded")
    root = Path(plan["root"])
    for row in plan["rows"]:
        obj = row["registration"]
        require(obj["category"] == "A" and obj["kind"] in policy["kinds"], "policy only permits registered A kinds")
        require((now() - stamp(obj["registered_at"])).total_seconds() >= policy["ttl_seconds"], "policy TTL not reached")
        check_cleanup_references(Path(row["path"]), [cleanup_target(root, p) for p in policy["protected_paths"]])
    return digest(entry), [safe_file(args.policies)]


def execute(args):
    plan = verify(load(args.plan))
    require(plan.get("type") == "cleanup_plan", "not a cleanup plan")
    root = cleanup_root(Path(plan["root"]))
    rows = plan["rows"]
    require(rows and len({r["path"] for r in rows}) == len(rows), "empty or duplicate plan")
    auth_hash, control_files = authorize(args, plan)
    controls = [safe_file(args.plan), safe_file(args.references), *control_files]
    if args.command == "retry":
        old = validate_result(load(args.result))
        require(old.get("type") == "cleanup_result" and old.get("plan_sha256") == plan["sha256"]
                and old.get("approval_sha256") == auth_hash, "retry binding mismatch")
        original = {r["path"]: r for r in rows}
        require(all(r == original.get(r["path"]) for r in old["remaining"]), "retry scope mismatch")
        require(len({r["path"] for r in old["remaining"]}) == len(old["remaining"]), "duplicate retry rows")
        rows = old["remaining"]
        controls.append(safe_file(args.result))
    output = safe_file(args.output)
    require(all(not p.is_relative_to(root) for p in [output, *controls]), "control files must be outside cleanup root")
    require(not output.exists(), "result already exists")
    lock = root / ".dual-agent-cleanup.lock"
    with lock.open("x", encoding="utf-8") as stream:
        stream.write(str(os.getpid()))
    try:
        state_path = safe_file(str(args.plan) + ".execution.json")
        if args.command == "retry":
            state = load(state_path)
            require(state.get("active") is False and state.get("result_sha256") == old["sha256"]
                    and state.get("plan_sha256") == plan["sha256"],
                    "retry requires latest completed result; interrupted execution needs manual reconciliation")
        else:
            require(not state_path.exists(), "plan already executed; use retry with latest result")
        data, protected = registry(args.references, root)
        require(data.get("release_evidence", {}) == plan["release_evidence"], "release binding changed; replan")
        protected.append(lock.name)
        for row in rows:
            require(row["path"] == str(cleanup_target(root, row["relative_path"])), "plan path mismatch")
            require(data["objects"].get(row["relative_path"]) == row["registration"], "registration changed; replan")
        # Exclusive journal is flushed before deletion. An incomplete journal never auto-resumes.
        journal = safe_file(str(output) + ".journal")
        with journal.open("x", encoding="utf-8") as stream:
            state = {"schema_version": 1, "active": True, "plan_sha256": plan["sha256"]}
            if args.command == "apply":
                save(state_path, state)
            else:
                # Replacement is confined to this batch's owned state, never target data.
                temporary = safe_file(str(state_path) + ".next")
                save(temporary, state)
                os.replace(temporary, state_path)
            stream.write(json.dumps({"plan_sha256": plan["sha256"], "approval_sha256": auth_hash}) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
            results, remaining = [], []
            for row in sorted(rows, key=lambda r: len(Path(r["path"]).parts), reverse=True):
                try:
                    # Re-read registry before each object, rather than treating an old empty list as proof.
                    data, current = registry(args.references, root)
                    require(data.get("release_evidence", {}) == plan["release_evidence"], "release binding changed; replan")
                    require(data["objects"].get(row["relative_path"]) == row["registration"], "registration changed; replan")
                    object_check(root, row["relative_path"], row["registration"], current + [lock.name])
                    require(authorize(args, plan)[0] == auth_hash, "approval changed during execution")
                    batch = apply_cleanup(root, approved=[row], referenced_paths=current + [lock.name])
                    result = batch["results"][0]
                    remaining.extend(batch["remaining"])
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    result = {"path": row["path"], "status": "skipped", "reason": str(exc)}
                    remaining.append(row)
                results.append(result)
                stream.write(json.dumps(result) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
        # A recreation after deletion is not a retry candidate.
        for result in results:
            result["absent_at_readback"] = not os.path.lexists(result["path"])
        complete = not remaining and all(r["absent_at_readback"] for r in results)
        progressed = any(r["status"] in ("deleted", "already_absent") for r in results)
        status = "cleaned" if complete else "partial" if progressed else "blocked"
        value = sealed({"schema_version": 1, "type": "cleanup_result", "status": status,
                        "plan_sha256": plan["sha256"], "approval_sha256": auth_hash,
                        "results": results, "remaining": remaining,
                        "logical_bytes_deleted": sum(r["logical_bytes"] for r in rows
                            if any(x["path"] == r["path"] and x["status"] == "deleted" and x["absent_at_readback"] for x in results))})
        save(output, value)
        temporary = safe_file(str(state_path) + ".next")
        save(temporary, {"schema_version": 1, "active": False, "plan_sha256": plan["sha256"],
                         "result_sha256": value["sha256"]})
        os.replace(temporary, state_path)
        return value
    finally:
        lock.unlink()


def run_auto(args):
    """Compose existing planning and execution; never infer release or approval."""
    require(args.approval.startswith("policy:"), "run requires an existing A-only policy approval")
    require(not safe_file(args.output).exists(), "result already exists")
    plan_args = argparse.Namespace(root=args.root, references=args.references,
                                  candidates=None, include="auto", output=args.plan)
    planned = make_plan(plan_args)
    if planned["blocked"]:
        return {"status": "blocked", "plan": args.plan, "blocked": planned["blocked"],
                "message": "No deletion: resolve blocked registrations and create a new plan."}
    if not planned["eligible"]:
        return {"status": "no_candidates", "plan": args.plan,
                "message": "No registered A candidates; unregistered paths and B/C objects were not scanned or deleted."}
    args.command = "apply"
    return execute(args)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="tools.py cleanup")
    commands = parser.add_subparsers(dest="command", required=True)
    plan = commands.add_parser("plan")
    for flag in ("root", "candidates", "references"):
        plan.add_argument("--" + flag)
    plan.add_argument("--output", required=True)
    plan.add_argument("--from-round", help="round directory; generate a non-executable candidate draft only")
    plan.add_argument("--include", choices=("all", "auto"), default="all")
    for name in ("apply", "retry"):
        cmd = commands.add_parser(name)
        for flag in ("plan", "approval", "references", "output"):
            cmd.add_argument("--" + flag, required=True)
        cmd.add_argument("--policies")
        if name == "retry":
            cmd.add_argument("--result", required=True)
    run = commands.add_parser("run", help="plan and execute registered A objects under an existing policy")
    for flag in ("root", "references", "plan", "approval", "policies", "output"):
        run.add_argument("--" + flag, required=True)
    status = commands.add_parser("status")
    status.add_argument("--result", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "plan":
            if args.from_round:
                require(not any((args.root, args.candidates, args.references)) and args.include == "all",
                        "--from-round cannot be combined with normal plan inputs or --include")
                from governance.cleanup_draft import from_round
                result = from_round(args)
            else:
                require(all((args.root, args.candidates, args.references)), "plan requires root, candidates and references")
                result = make_plan(args)
        elif args.command == "run":
            result = run_auto(args)
        elif args.command == "status":
            result = {"historical_only": True, "record": validate_result(load(args.result))}
        else:
            result = execute(args)
        print(json.dumps(result, ensure_ascii=False))
        return 1 if result.get("status") in ("partial", "blocked") else 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(json.dumps({"status": "blocked", "reason": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
