"""Bounded round-local inventory; classification suggestions are not release evidence."""
import os
import stat

from governance.cleanup_cli import require, safe_file, save
from governance.workflow_cleanup import cleanup_root, cleanup_target, cleanup_plan


# Opt-in locations, not extension-based classification of arbitrary round artifacts.
LOCATIONS = {"tmp": "temporary", "cache": "cache", "build-intermediate": "build_intermediate"}
PROTECTED = {".git", "src", "tests", "credentials", "secrets", "package", "baseline",
             "reports", "evidence", "approvals", "release", "summaries"}


def from_round(args):
    root = cleanup_root(args.from_round)
    output = safe_file(args.output)
    require(not output.is_relative_to(root), "draft must remain outside the round root")
    require(not output.exists(), "draft already exists; preserve edits and choose a new output")
    require(root.name.startswith("round-") and root.name[6:].isdigit(), "expected round-NNN directory")
    paths, objects, observations, excluded = [], {}, [], []
    visited = 0

    def walk(rel, kind):
        nonlocal visited
        visited += 1
        require(visited <= 10000, "round inventory exceeds 10000 entries; use an explicit smaller inventory")
        try:
            target = cleanup_target(root, rel)
            if any(p.lower() in PROTECTED for p in target.relative_to(root).parts):
                raise ValueError("protected role; no A suggestion")
            info = target.lstat()
            require(stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode), "unsupported object")
            if stat.S_ISDIR(info.st_mode):
                # Enumerate once, never follow a link; nonempty parents are not candidates.
                with os.scandir(target) as entries:
                    names = sorted(entry.name for entry in entries)
                require(len(names) + visited <= 10000, "round inventory exceeds 10000 entries")
                if names:
                    for name in names:
                        walk(rel + "/" + name, kind)
                    return
            preview = cleanup_plan(root, candidates=[rel], referenced_paths=[])
            require(bool(preview["suggestions"]), str(preview["protected"]))
            paths.append(rel)
            objects[rel] = {"category": "A", "kind": kind if target.is_file() else "empty_directory",
                            "released": False, "release_ref": None,
                            "registered_at": None, "eligible_at": None}
            observations.append({"path": rel, "identity": preview["suggestions"][0]["identity"],
                                 "logical_bytes": info.st_size if stat.S_ISREG(info.st_mode) else 0})
        except (ValueError, OSError) as exc:
            excluded.append({"path": rel, "reason": str(exc)})

    for name in sorted(os.listdir(root)):
        if name in LOCATIONS:
            walk(name, LOCATIONS[name])
        else:
            excluded.append({"path": name, "reason": "outside declared temporary locations; not scanned"})
    require(visited <= 10000, "round inventory exceeds 10000 entries")
    scope_notice = {
        "scan_locations": [str(root / name) for name in LOCATIONS],
        "not_scanned": ["Other round locations (see excluded)", "Other rounds and project directories", "External temporary/output roots"],
        "message_zh": ("约定临时目录内发现 0 项候选，不代表项目没有其他可清理数据。" if not paths else
                       "候选仅来自本轮约定临时目录，不是全项目清理盘点。"),
        "message_en": ("0 candidates in the designated temporary locations does not mean there is no other cleanup data." if not paths else
                       "Candidates cover designated round-local temporary locations only, not the whole project."),
        "not_scanned_zh": ["本轮其他位置（见 excluded）", "其他轮次及项目目录", "外部临时及输出根目录"],
    }
    draft = {"schema_version": 1, "type": "cleanup_draft", "task_id": root.parent.name,
             "round_id": root.name, "root": str(root), "paths": paths, "objects": objects,
             "complete": False, "quiescent": False, "attested_by": None,
             "checked_at": None, "valid_until": None, "protected_paths": [],
             "references": [], "release_evidence": {}, "observations": observations,
             "excluded": excluded, "classification": "suggested_only", **scope_notice,
             "next": "Review actual roles, references, release and TTL; copy to a reviewed registry, "
                     "change type to cleanup_registry, then plan. No approval or deletion occurred."}
    save(output, draft)
    return {"status": "draft", "candidates": len(paths), "excluded": excluded, **scope_notice,
            "logical_bytes": sum(row["logical_bytes"] for row in observations), "output": str(output)}
