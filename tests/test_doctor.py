"""Read-only doctor exercises the real launcher and existing setup validation."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from init_project import BASE, initialize


def snapshot(root):
    return {p.relative_to(root).as_posix(): (hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mtime_ns)
            for p in root.rglob('*') if p.is_file()}


def invoke(root, *, installed=False, extra=(), code=0):
    launcher = root/'.dual-agent/tools.py' if installed else BASE/'templates/tools.py'
    cmd=[sys.executable,'-B',str(launcher),'doctor','--json']
    if not installed:cmd += ['--root',str(root)]
    result=subprocess.run([*cmd,*extra],cwd=root.parent,stdin=subprocess.DEVNULL,
                          capture_output=True,text=True,encoding='utf-8',timeout=30)
    assert result.returncode==code,result.stdout+result.stderr
    return json.loads(result.stdout)


@pytest.mark.parametrize('manual',[True,False])
def test_doctor_identifies_layout_without_mutation(tmp_path,manual):
    root=tmp_path/'project';initialize(root,'Demo',manual)
    before=snapshot(root)
    result=invoke(root)
    assert result['mode']==('lightweight' if manual else 'structured')
    assert result['installation']=='complete'
    assert result['startup_status']==('unknown' if manual else 'pending')
    assert result['authorization_status']=='not_evaluated'
    assert result['write_probe']=='not_run'
    assert result['permission_enforcement']=='not_verified'
    assert snapshot(root)==before
    if not manual:
        installed=invoke(root,installed=True)
        assert installed==result
        assert result['installed_tool_version']=='0.2.0'


def test_ready_p0_does_not_grant_authorization(tmp_path):
    root=tmp_path/'project';initialize(root,'Demo',False)
    p=root/'.dual-agent/DEVELOPMENT_STATUS.json'
    d=json.loads(p.read_text());d['project_startup'].update(status='ready',decision_basis='explicit review')
    p.write_text(json.dumps(d));before=snapshot(root)
    result=invoke(root)
    assert result['startup_status']=='ready' and result['authorization_status']=='not_evaluated'
    assert snapshot(root)==before


@pytest.mark.parametrize('case',['project','p0','policy','ledger','missing_tool','skill'])
def test_structured_errors_reported_without_repair(tmp_path,case):
    root=tmp_path/'project';initialize(root,'Demo',False)
    meta=root/'.dual-agent'
    if case=='missing_tool':(meta/'governance/cleanup_cli.py').unlink()
    elif case=='version':(meta/'governance/version.py').write_text('VERSION = "0.0.1"\n')
    elif case=='skill':(meta/'skills/engineering-principles/references/review.md').unlink()
    else:
        path=meta/('COLLABORATION_POLICY.json' if case in ('project','policy') else 'DEVELOPMENT_STATUS.json')
        d=json.loads(path.read_text())
        if case=='project':d['project']='wrong'
        if case=='policy':d['policy_status']='unknown'
        if case=='p0':d['project_startup']['status']='ready'
        if case=='ledger':d['governance_event_log']['status']='bad'
        path.write_text(json.dumps(d))
    before=snapshot(root)
    result=invoke(root,code=1)
    assert result['mode']=='structured' and result['checks']
    assert result['installation']=='incomplete'
    assert snapshot(root)==before


def test_observations_are_bounded_and_never_deleted(tmp_path):
    root=tmp_path/'project';initialize(root,'Demo',True)
    lock=root/'.dual-agent-cleanup.lock';lock.write_text('not necessarily stale')
    temp=root/'.dual-agent/tmp';temp.mkdir();(temp/'retained').write_bytes(b'keep')
    custom=root/'scratch';custom.mkdir();(custom/'secret').write_bytes(b'DO_NOT_ECHO')
    before=snapshot(root)
    result=invoke(root,extra=['--inspect-path','scratch'])
    assert {x['path'] for x in result['observations']}=={'.dual-agent-cleanup.lock','.dual-agent/tmp','scratch'}
    assert all(x['state']=='unknown_do_not_delete' for x in result['observations'])
    assert 'DO_NOT_ECHO' not in json.dumps(result)
    assert snapshot(root)==before
    assert invoke(root,extra=['--inspect-path','../outside'],code=1)['checks']


def test_empty_and_partial_projects_are_not_reported_complete(tmp_path):
    root=tmp_path/'empty';root.mkdir()
    assert invoke(root,code=1)['installation']=='incomplete'
    meta=root/'.dual-agent';meta.mkdir();(meta/'tools.py').write_text('# partial')
    assert invoke(root,code=1)['mode']=='structured'


def test_original_check_setup_contract_is_unchanged(tmp_path):
    root=tmp_path/'project';initialize(root,'Demo',False)
    r=subprocess.run([sys.executable,'-B',str(root/'.dual-agent/tools.py'),'check-setup'],
                     stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=30)
    assert r.returncode==0,r.stderr
    original=json.loads(r.stdout);report=invoke(root)
    assert all(report[k]==v for k,v in original.items())
    assert set(original)=={'result','project','startup_status','policy_status','ledger_status','phases'}


def test_linked_root_refused(tmp_path):
    real=tmp_path/'real';initialize(real,'Demo',True)
    link=tmp_path/'alias'
    if os.name=='nt':
        import _winapi
        _winapi.CreateJunction(str(real),str(link))
    else:link.symlink_to(real,target_is_directory=True)
    assert invoke(link,code=1)['installation']=='incomplete'


def test_english_lightweight_layout(tmp_path):
    root=tmp_path/'project';initialize(root,'Demo',True)
    for name in ('TASK_STEWARD_BOOTSTRAP_PROMPT','IMPLEMENTATION_AGENT_BOOTSTRAP_PROMPT'):
        (root/(name+'.zh-CN.md')).unlink()
        (root/(name+'.en.md')).write_bytes((BASE/(name+'.en.md')).read_bytes())
    (root/'轮次工作单.md').unlink()
    (root/'round-worksheet.en.md').write_bytes((BASE/'templates/docs/lifecycle/round-worksheet.en.md').read_bytes())
    assert invoke(root)['mode']=='lightweight'


@pytest.mark.parametrize('declared', ['0.1.0', None])
def test_old_version_is_warning_and_check_setup_remains_usable(tmp_path,declared):
    root=tmp_path/'project';initialize(root,'Demo',False)
    version=root/'.dual-agent/governance/version.py'
    if declared is None:
        version.unlink()
    else:version.write_text('VERSION = '+repr(declared)+'\n')
    before=snapshot(root)
    result=invoke(root)
    assert result['installation']=='complete'
    assert result['compatibility']=='upgrade_review_needed'
    assert result['warnings'] and not result['checks']
    assert result['authorization_status']=='not_evaluated'
    if declared:
        proc=subprocess.run([sys.executable,'-B',str(root/'.dual-agent/tools.py'),'check-setup'],
                            capture_output=True,stdin=subprocess.DEVNULL,timeout=30)
        assert proc.returncode==0,proc.stderr
    assert snapshot(root)==before


@pytest.mark.parametrize('language,phrase', [('zh','实施授权：本命令未验证'),('en','Implementation authorization: NOT evaluated')])
def test_human_output_and_json_use_same_readonly_decision(tmp_path,language,phrase):
    root=tmp_path/'project';initialize(root,'Demo',True)
    before=snapshot(root)
    cmd=[sys.executable,'-B',str(BASE/'templates/tools.py'),'doctor','--root',str(root)]
    default=subprocess.run(cmd if language=='zh' else [*cmd,'--lang','en'],capture_output=True,
                           text=True,encoding='utf-8',stdin=subprocess.DEVNULL,timeout=30)
    assert default.returncode==0 and phrase in default.stdout
    assert ('取得批准' if language=='zh' else 'obtain approval') in default.stdout
    assert not default.stdout.startswith('{')
    report=invoke(root,extra=['--lang',language])
    assert report==invoke(root)
    assert snapshot(root)==before


def test_human_error_shows_next_step_and_keeps_json_error(tmp_path):
    root=tmp_path/'project';root.mkdir()
    result=invoke(root,code=1)
    assert result['checks']
    cmd=[sys.executable,'-B',str(BASE/'templates/tools.py'),'doctor']
    human=subprocess.run(cmd,capture_output=True,text=True,encoding='utf-8',stdin=subprocess.DEVNULL,timeout=30)
    machine=subprocess.run([*cmd,'--json'],capture_output=True,text=True,encoding='utf-8',stdin=subprocess.DEVNULL,timeout=30)
    assert human.returncode==machine.returncode==1
    assert '--root' in human.stdout and '下一步' in human.stdout
    assert set(json.loads(machine.stdout))=={'result','message'}
    before=snapshot(root)
    failed=subprocess.run([*cmd,'--root',str(root),'--lang','en'],capture_output=True,text=True,
                          encoding='utf-8',stdin=subprocess.DEVNULL,timeout=30)
    assert failed.returncode==1 and 'Next:' in failed.stdout
    assert snapshot(root)==before


def test_doctor_views_follow_facts_without_regeneration(tmp_path):
    from governance.review_views import write_views
    root=tmp_path/'project';initialize(root,'Demo',False)
    assert invoke(root)['views']=='pass'
    status=root/'.dual-agent/DEVELOPMENT_STATUS.json'
    data=json.loads(status.read_bytes()); data['test_note']='changed fact'
    status.write_text(json.dumps(data),encoding='utf-8')
    before=snapshot(root)
    report=invoke(root)
    assert report['views']=='stale' and len(report['view_differences'])==3
    assert report['result']=='ok' and report['installation']=='complete'
    assert snapshot(root)==before
    cmd=[sys.executable,'-B',str(root/'.dual-agent/tools.py'),'doctor']
    text=subprocess.run(cmd,capture_output=True,stdin=subprocess.DEVNULL,timeout=30).stdout.decode('utf-8')
    assert '派生视图：stale' in text and 'review_views --write' in text
    write_views(root/'.dual-agent')
    assert invoke(root)['views']=='pass'
    (root/'.dual-agent/review-views.json').write_text('{}',encoding='utf-8')
    assert invoke(root,code=1)['views']=='error'
    light=tmp_path/'light'; initialize(light,'Light')
    assert invoke(light)['views']=='not_applicable'
