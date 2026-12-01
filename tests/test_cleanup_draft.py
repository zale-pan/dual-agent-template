"""Round drafts never establish release or authorization."""
import json
import os
from pathlib import Path

import pytest

from test_cleanup_cli import cli, put


def fixture(tmp_path):
    root = tmp_path/'TASK'/'round-001'
    root.mkdir(parents=True)
    (root/'tmp').mkdir()
    (root/'tmp'/'scratch.txt').write_bytes(b'temporary')
    (root/'cache').mkdir()
    (root/'reports').mkdir()
    (root/'reports'/'test.log').write_bytes(b'evidence')
    (root/'package').mkdir()
    (root/'package'/'source.py').write_bytes(b'source')
    (root/'tmp'/'credentials').mkdir()
    (root/'tmp'/'credentials'/'secret').write_bytes(b'not read')
    (root/'summary.md').write_bytes(b'keep')
    return root


def test_round_draft_review_and_existing_plan_flow(tmp_path):
    root = fixture(tmp_path)
    output = tmp_path/'draft.json'
    before = {str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}
    result = cli('plan','--from-round',root,'--output',output)
    assert result['status']=='draft' and result['logical_bytes']==9
    draft=json.loads(output.read_text(encoding='utf-8'))
    assert draft['paths']==['cache','tmp/scratch.txt']
    assert draft['task_id']=='TASK' and draft['round_id']=='round-001'
    assert not draft['complete'] and not draft['quiescent']
    assert all(not o['released'] and o['eligible_at'] is None for o in draft['objects'].values())
    assert {'reports','package','summary.md','tmp/credentials'} <= {r['path'] for r in draft['excluded']}
    original=output.read_bytes()
    cli('plan','--from-round',root,'--output',output,code=2)
    assert output.read_bytes()==original
    cli('plan','--root',root,'--references',output,'--candidates',output,'--output',tmp_path/'plan.json',code=2)
    cli('apply','--plan',output,'--references',output,'--approval','policy:none','--output',tmp_path/'result.json',code=2)
    assert not (tmp_path/'plan.json').exists() and not (tmp_path/'result.json').exists()
    assert before=={str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}
    # Separate explicit review, not something the draft generator performs.
    draft.update(type='cleanup_registry', complete=True, quiescent=True, attested_by='Steward',
                 checked_at='2020-01-01T00:00:00Z',valid_until='2099-01-01T00:00:00Z')
    for o in draft['objects'].values():
        o.update(released=True,release_ref='synthetic explicit release',registered_at='2020-01-01T00:00:00Z',eligible_at='2020-01-01T00:00:00Z')
    reviewed=put(tmp_path/'reviewed.json',draft)
    result=cli('plan','--root',root,'--references',reviewed,'--candidates',reviewed,'--output',tmp_path/'plan.json')
    assert result['eligible']==2
    assert before=={str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}


@pytest.mark.parametrize('case',['parent','inside','mix','wrong_round'])
def test_invalid_draft_invocation(tmp_path,case):
    root=fixture(tmp_path)
    output=tmp_path/'draft.json'
    args=[]
    if case=='parent': root=root/'..'/'round-001'
    if case=='inside': output=root/'draft.json'
    if case=='mix': args=['--references',tmp_path/'x.json']
    if case=='wrong_round': root=root.parent
    cli('plan','--from-round',root,'--output',output,*args,code=2)
    assert not output.exists()


def test_links_and_references_are_not_assumed_safe(tmp_path):
    root=fixture(tmp_path)
    external=tmp_path/'external';external.mkdir();(external/'x').write_bytes(b'keep')
    link=root/'tmp'/'linked'
    if os.name=='nt':
        import _winapi
        _winapi.CreateJunction(str(external),str(link))
    else: link.symlink_to(external,target_is_directory=True)
    output=tmp_path/'draft.json'
    cli('plan','--from-round',root,'--output',output)
    draft=json.loads(output.read_text(encoding='utf-8'))
    assert 'tmp/linked' in {r['path'] for r in draft['excluded']}
    assert not any('linked' in p for p in draft['paths'])
    assert draft['references']==[] and draft['complete'] is False
    assert (external/'x').read_bytes()==b'keep'


def test_empty_round_no_invented_candidates(tmp_path):
    root=tmp_path/'TASK'/'round-002';root.mkdir(parents=True)
    output=tmp_path/'draft.json'
    result=cli('plan','--from-round',root,'--output',output)
    assert result['candidates']==0
    assert '不代表项目没有其他可清理数据' in result['message_zh']
    assert 'does not mean' in result['message_en']
    assert result['not_scanned'] and result['not_scanned_zh']
    assert set(result['scan_locations']) == {str(root/name) for name in ('tmp','cache','build-intermediate')}
    draft=json.loads(output.read_text(encoding='utf-8'))
    for key in ('message_zh','message_en','not_scanned','scan_locations'):
        assert draft[key]==result[key]
    assert list(root.iterdir())==[]
