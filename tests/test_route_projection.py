"""Explain CURRENT_TASK differences without broadening the existing exemption."""
import json

import pytest

from governance.implementation_scope import META, STATUS, baseline_path, comparable, compare
from governance.read_session import ReadSession
from governance.workflow_common import _sha


@pytest.mark.parametrize("change", ["dispatch", "body", "identity", "status", "unbound", "newline"])
def test_route_projection_explains_exact_boundary(tmp_path, change):
    task, rnd = "T1", "round-001"
    route = META + "tasks/CURRENT_TASK.md"
    ref = META + f"artifacts/records/{task}-{rnd}-dispatch.json"
    manifest = META + f"task_interactions/{task}/{rnd}/package/round-manifest.json"
    original = b"---\ntask_id: T1\nround_id: round-001\nexecution_status: approved\ndispatch: NONE\n---\nProtected body\n"
    current = original.replace(b"dispatch: NONE", ("dispatch: " + ref).encode())
    if change == "body":
        current += b"extra body\n"
    elif change == "identity":
        current = current.replace(b"task_id: T1", b"task_id: OTHER")
    elif change == "status":
        current = current.replace(b"execution_status: approved", b"execution_status: verified")
    elif change == "newline":
        current = current.replace(b"\n", b"\r\n")
    def put(rel, data):
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    put(STATUS, json.dumps({"phases": [{"pending_items": [{"task_id": task, "round_id": rnd,
                                                         "execution_status": "approved"}]}]}).encode())
    put(route, current)
    put(manifest.rsplit("/", 1)[0] + "/inputs/" + route, original)
    receipt = json.dumps({"route_sha256": _sha(original)}).encode()
    put(ref, receipt)
    entries = {route: _sha(original)}
    baseline = json.dumps({"entries": comparable(ReadSession(tmp_path), task, rnd, entries)}).encode()
    put(baseline_path(task, rnd), baseline)
    event = {"task_id": task, "round_id": rnd, "scope_baseline_sha256": _sha(baseline),
             "artifact_hashes": {} if change == "unbound" else {ref: _sha(receipt)}}
    result = compare(ReadSession(tmp_path), event, [], {route: _sha(current)}, [])
    note, = result["route_projections"]
    assert result["passed"] is (change == "dispatch")
    assert note["classification"] == ("authorized_projection" if change == "dispatch" else "unapproved_drift")
    assert note["frozen_sha256"] == _sha(original) and note["current_sha256"] == _sha(current)
    assert {"field": "dispatch", "frozen": "NONE", "current": ref} in note["fields"]
    assert note["body_changed"] is (change == "body")
    if change == "dispatch":
        assert note["binding"] == {"receipt": ref, "receipt_sha256": _sha(receipt)}
        assert route not in result["changes"]["modified"]
    else:
        assert note["binding"] is None
        assert route in result["outside_grant"]["modified"]
    assert (tmp_path / baseline_path(task, rnd)).read_bytes() == baseline
    assert (tmp_path / route).read_bytes() == current
