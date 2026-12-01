import json
import os
import subprocess
import sys

import pytest

from init_project import BASE, initialize
from governance import round_draft, round_promote


def snapshot(root):
    return {p.relative_to(root).as_posix(): (p.read_bytes(), p.stat().st_mtime_ns)
            for p in root.rglob('*') if p.is_file()}


def test_lightweight_restore_preserves_filled_documents(tmp_path):
    root = tmp_path/'project'
    initialize(root, 'Demo')
    assert '轮次工作单.md' in (root/'AGENTS.md').read_text(encoding='utf-8')
    (root/'AGENTS.md').write_bytes(b'custom instructions')
    (root/'轮次工作单.md').write_bytes(b'filled and approved')
    missing = root/'.dual-agent/skills/engineering-principles/references/review.md'
    expected = missing.read_bytes()
    missing.unlink()
    before = snapshot(root)
    assert initialize(root, 'Demo') == 1
    after = snapshot(root)
    assert all(after[p] == value for p, value in before.items())
    assert missing.read_bytes() == expected
    (root/'AGENTS.md').unlink()
    assert initialize(root, 'Demo') == 1
    assert (root/'轮次工作单.md').read_bytes() == b'filled and approved'
    assert initialize(root, 'Demo') == 0


def test_unicode_cli_output_independent_of_redirect_encoding(tmp_path):
    root = tmp_path/'中文项目'
    env = dict(os.environ, PYTHONIOENCODING='ascii', PYTHONUTF8='0')
    cmd = [sys.executable, '-B', str(BASE/'init_project.py'), str(root), '--name', '测试']
    success = subprocess.run(cmd, env=env, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
    assert success.returncode == 0, success.stderr
    assert '中文项目' in success.stdout.decode('utf-8')
    (root/'轮次工作单.md').unlink()
    (root/'轮次工作单.md').mkdir()
    failed = subprocess.run(cmd, env=env, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
    assert failed.returncode == 1
    assert '轮次工作单.md' in failed.stderr.decode('utf-8')
    assert b'UnicodeEncodeError' not in failed.stderr


@pytest.mark.parametrize('case', ['missing_phase', 'completed', 'failed_same', 'other_phase', 'active_route', 'frozen'])
def test_preview_rejects_invalid_state_without_writes(tmp_path, case):
    root = tmp_path/'project'
    initialize(root, 'Demo', False)
    meta = root/'.dual-agent'
    round_draft.create_round(meta, 'APP', 'round-001', structured=True)
    plan = meta/'task_interactions/APP/round-001/acceptance-plan.draft.json'
    value = json.loads(plan.read_bytes())
    value.update(authorized_write_paths=['app.txt'], required_commands=['python -B -c "print(1)"'])
    plan.write_text(json.dumps(value), encoding='utf-8')
    status = meta/'DEVELOPMENT_STATUS.json'
    value = json.loads(status.read_bytes())
    value['project_startup']['status'] = 'ready'
    row = {'id': 'APP', 'round_id': 'round-001', 'execution_status': 'draft'}
    value['phases'] = [{'id':'P1', 'pending_items': [row]}]
    if case == 'missing_phase': value['phases'] = []
    if case == 'completed':
        row['execution_status'] = 'verified'
        value['phases'] = [{'id':'P1', 'completed_details': [row]}]
    if case == 'failed_same': row['execution_status'] = 'verification_failed'
    if case == 'other_phase': value['phases'] += [{'id':'P2'}]
    status.write_text(json.dumps(value), encoding='utf-8')
    policy = meta/'COLLABORATION_POLICY.json'
    value = json.loads(policy.read_bytes()); value['policy_status'] = 'active'
    policy.write_text(json.dumps(value), encoding='utf-8')
    if case == 'active_route':
        route = meta/'tasks/CURRENT_TASK.md'
        route.write_text('---\ntask_id: OTHER\nround_id: round-001\nexecution_status: implementation_in_progress\n---\n')
    if case == 'frozen': (plan.parent/'package').mkdir()
    before = snapshot(root)
    args = ['promote-round', 'APP', 'round-001', '--phase', 'P2' if case=='other_phase' else 'P1', '--agent', 'Agent']
    proc = subprocess.run([sys.executable, '-B', str(meta/'tools.py'), *args], capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
    assert proc.returncode == 1, proc.stdout
    assert 'review_sha256' not in json.loads(proc.stdout)
    if case in ('completed', 'failed_same'):
        assert '本轮已关闭' in json.loads(proc.stdout)['message']
    assert snapshot(root) == before


def test_first_init_messages_and_bilingual_links(tmp_path):
    root = tmp_path/'project'
    cmd = [sys.executable, '-B', str(BASE/'init_project.py'), str(root), '--name', 'Demo']
    def run():
        return subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
    first = run()
    assert first.returncode == 0
    assert b'Existing regular files preserved' not in first.stdout
    assert (root/'round-worksheet.en.md').is_file()
    assert '[English](round-worksheet.en.md)' in (root/'轮次工作单.md').read_text(encoding='utf-8')
    assert '(轮次工作单.md)' in (root/'round-worksheet.en.md').read_text(encoding='utf-8')
    second = run()
    assert second.returncode == 0 and b'Existing regular files preserved' in second.stdout


def test_submit_requires_actual_registrant(tmp_path):
    root = tmp_path/'project'; initialize(root, 'Demo', False)
    before = snapshot(root)
    proc = subprocess.run([sys.executable, '-B', str(root/'.dual-agent/tools.py'), 'submit-round', 'APP', 'round-001'],
                          capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
    assert proc.returncode == 2 and b'--decided-by' in proc.stderr
    assert snapshot(root) == before
