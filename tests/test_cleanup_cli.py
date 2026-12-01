"""Cleanup through the public CLI, using disposable synthetic roots only."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

BASE = Path(__file__).resolve().parents[1]
TOOLS = BASE / 'templates/tools.py'


def sha(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()


def put(path, obj):
    path.write_text(json.dumps(obj), encoding='utf-8')
    return path


def cli(*args, code=0):
    result = subprocess.run([sys.executable, '-B', str(TOOLS), 'cleanup', *map(str, args)],
                            capture_output=True, text=True, encoding='utf-8', timeout=20,
                            stdin=subprocess.DEVNULL)
    assert result.returncode == code, result.stdout + result.stderr
    return json.loads(result.stdout or result.stderr)


@pytest.fixture
def batch(tmp_path):
    root = tmp_path/'scratch'; root.mkdir()
    (root/'log').write_bytes(b'old log')
    reg = {'schema_version': 1, 'root': str(root), 'complete': True, 'quiescent': True,
           'attested_by': 'Steward', 'checked_at': '2020-01-01T00:00:00Z', 'valid_until': '2099-01-01T00:00:00Z',
           'protected_paths': [], 'references': [], 'release_evidence': {}, 'objects': {
             'log': {'category': 'A', 'kind': 'expired_log', 'released': True,
                     'release_ref': 'round closed; no consumers', 'registered_at': '2020-01-01T00:00:00Z',
                     'eligible_at': '2020-01-02T00:00:00Z'}}}
    for name in ('summary', 'closure'):
        artifact=tmp_path/(name+'.md');artifact.write_text('synthetic closed round: '+name)
        reg['release_evidence'][name]={'path':str(artifact),'sha256':hashlib.sha256(artifact.read_bytes()).hexdigest()}
    reg['objects']['log']['release_evidence']=['summary','closure']
    put(tmp_path/'refs.json',reg)
    put(tmp_path/'candidates.json',{'schema_version':1,'paths':['log']})
    return tmp_path,root,reg


def plan(b, include='all'):
    p,root,_=b
    cli('plan','--root',root,'--references',p/'refs.json','--candidates',p/'candidates.json',
        '--output',p/'plan.json','--include',include)
    value=json.loads((p/'plan.json').read_text())
    put(p/'approval.json',{'schema_version':1,'plan_sha256':value['sha256'],
                         'approved_by':'user','approval_ref':'explicit test approval','at':'2020-01-01T00:00:00Z'})
    return value


def apply(b, code=0, output='result.json', policy=False, retry=None):
    p,root,_=b
    args=['retry' if retry else 'apply','--plan',p/'plan.json','--references',p/'refs.json',
          '--approval','policy:cache' if policy else 'human:'+str(p/'approval.json'), '--output',p/output]
    if policy:args+=['--policies',p/'policies.json']
    if retry:args+=['--result',p/retry]
    return cli(*args,code=code)


def policy(b):
    p,root,_=b
    spec={'id':'cache','version':1,'enabled':True,'revoked':False,'roots':[str(root)],
          'kinds':['expired_log'],'ttl_seconds':3600,'max_items':10,'max_bytes':1000,
          'protected_paths':[],'valid_from':'2020-01-01T00:00:00Z','valid_until':'2099-01-01T00:00:00Z'}
    value={'schema_version':1,'policies':{'cache':{'policy':spec,'approval':{
        'approved_by':'user','approval_ref':'preapproval test','at':'2020-01-01T00:00:00Z','policy_sha256':sha(spec)}}}}
    put(p/'policies.json',value)
    return value


def test_human_cleanup_status_and_next_plan(batch):
    p,root,reg=batch
    reg['objects']['log']['category']='B';put(p/'refs.json',reg)
    plan(batch)
    result=apply(batch)
    assert result['status']=='cleaned' and not (root/'log').exists()
    assert result['logical_bytes_deleted']==7
    assert result['results'][0]['absent_at_readback'] is True
    assert cli('status','--result',p/'result.json')['historical_only'] is True
    (root/'log').write_bytes(b'new round data')
    apply(batch,code=2,output='duplicate.json')
    apply(batch,output='retry.json',retry='result.json')
    assert (root/'log').read_bytes()==b'new round data'
    # Fresh plan is possible, old result cannot be reused as current batch retry.
    cli('plan','--root',root,'--references',p/'refs.json','--candidates',p/'candidates.json','--output',p/'next-plan.json')
    apply(batch,code=2,output='stale-retry.json',retry='result.json')


def test_policy_cleanup_is_explicit(batch):
    p,root,_=batch
    plan(batch,include='auto');policy(batch)
    assert apply(batch,policy=True)['status']=='cleaned'
    assert not (root/'log').exists()


@pytest.mark.parametrize('change',['disabled','revoked','changed','expired','root','limit','ttl','kind','protected','B'])
def test_policy_boundaries(batch,change):
    p,root,reg=batch
    if change=='B':reg['objects']['log']['category']='B';put(p/'refs.json',reg)
    plan(batch);v=policy(batch);s=v['policies']['cache']['policy']
    if change=='disabled':s['enabled']=False
    if change=='revoked':s['revoked']=True
    if change=='changed':s['ttl_seconds']=0
    if change=='expired':s['valid_until']='2021-01-01T00:00:00Z'
    if change=='root':s['roots']=[]
    if change=='limit':s['max_bytes']=1
    if change=='ttl':s['ttl_seconds']=10**12
    if change=='kind':s['kinds']=[]
    if change=='protected':s['protected_paths']=['log']
    if change!='changed':v['policies']['cache']['approval']['policy_sha256']=sha(s)
    put(p/'policies.json',v)
    apply(batch,policy=True,code=2)
    assert (root/'log').read_bytes()==b'old log'


@pytest.mark.parametrize('case',['C','unknown','unreleased','ttl','git','root_escape','parent_pin'])
def test_plan_rejects_ineligible_objects(batch,case):
    p,root,reg=batch
    if case=='C':reg['objects']['log']['category']='C'
    if case=='unknown':reg['objects']={}
    if case=='unreleased':reg['objects']['log']['released']=False
    if case=='ttl':reg['objects']['log']['eligible_at']='2099-01-01T00:00:00Z'
    if case=='git':
        (root/'.git').mkdir();(root/'.git/object').write_bytes(b'git')
        reg['objects']['.git/object']=reg['objects']['log']
        put(p/'candidates.json',{'schema_version':1,'paths':['.git/object']})
    if case=='root_escape':put(p/'candidates.json',{'schema_version':1,'paths':['../other']})
    if case=='parent_pin':
        (root/'log').unlink()
        (root/'log').mkdir()
        (root/'log/child').write_bytes(b'active consumer data')
        reg['objects']['log']['kind']='temporary'
        reg['protected_paths']=['log/child']
    put(p/'refs.json',reg)
    value=plan(batch)
    assert not value['rows'] and value['blocked']
    assert (root/'log').exists()
    if case=='parent_pin':
        assert 'intersects current reference' in value['blocked'][0]['reason']
        assert (root/'log/child').read_bytes()==b'active consumer data'


@pytest.mark.parametrize('case',['incomplete','unknown_ref','expired','active','mutation','lock','approval','plan','registration','control'])
def test_execution_refuses_unsafe_state(batch,case):
    p,root,reg=batch
    plan(batch)
    if case=='incomplete':reg['complete']=False
    if case=='unknown_ref':reg['references']=[{'path':'log','consumer':'test','active':None}]
    if case=='expired':reg['valid_until']='2021-01-01T00:00:00Z'
    if case=='active':reg['references']=[{'path':'log','consumer':'test','active':True}]
    if case=='mutation':(root/'log').write_bytes(b'new data')
    if case=='lock':(root/'.dual-agent-cleanup.lock').write_text('other')
    if case=='approval':put(p/'approval.json',{'schema_version':1,'plan_sha256':'bad'})
    if case=='plan':
        v=json.loads((p/'plan.json').read_text());v['rows'][0]['path']=str(p/'other');put(p/'plan.json',v)
    if case=='registration':reg['objects']['log']['category']='C'
    put(p/'refs.json',reg)
    if case=='control':
        cli('apply','--plan',p/'plan.json','--references',p/'refs.json','--approval','human:'+str(p/'approval.json'),
            '--output',root/'result.json',code=2)
    else:apply(batch,code=1 if case in ('active','mutation') else 2)
    assert (root/'log').exists()


def test_two_consumers_release_and_partial_retry(batch):
    p,root,reg=batch
    (root/'dir').mkdir();(root/'dir/new').write_bytes(b'do not sweep')
    reg['objects']['dir']={**reg['objects']['log'],'kind':'empty_directory'}
    put(p/'candidates.json',{'schema_version':1,'paths':['log','dir']});put(p/'refs.json',reg)
    plan(batch)
    reg['references']=[{'path':'log','consumer':'reviewer','active':False},
                       {'path':'log','consumer':'verifier','active':True}]
    put(p/'refs.json',reg)
    first=apply(batch,code=1)
    assert first['status']=='blocked' and len(first['remaining'])==2
    reg['references'][1]['active']=False;put(p/'refs.json',reg)
    second=apply(batch,code=1,output='second.json',retry='result.json')
    assert second['status']=='partial' and not (root/'log').exists()
    assert (root/'dir/new').read_bytes()==b'do not sweep'
    (root/'log').write_bytes(b'recreated')
    # Test-owned new child is removed explicitly, not by cleanup's recursion.
    (root/'dir/new').unlink()
    third=apply(batch,output='third.json',retry='second.json')
    assert third['status']=='cleaned' and not (root/'dir').exists()
    assert (root/'log').read_bytes()==b'recreated'


def test_result_tamper_and_interrupted_state(batch):
    p,root,_=batch
    plan(batch);apply(batch)
    result=json.loads((p/'result.json').read_text());result['remaining']=[{'path':'fake'}];put(p/'result.json',result)
    apply(batch,code=2,output='retry.json',retry='result.json')
    # Incomplete execution record cannot be resumed automatically.
    put(p/'plan.json.execution.json',{'schema_version':1,'active':True})
    apply(batch,code=2,output='again.json')


def test_linked_candidate_refused(batch):
    p,root,reg=batch
    (p/'outside').mkdir()
    link=root/'alias'
    if os.name=='nt':
        import _winapi
        _winapi.CreateJunction(str(p/'outside'),str(link))
    else:link.symlink_to(p/'outside',target_is_directory=True)
    reg['objects']['alias']=reg['objects']['log'];put(p/'refs.json',reg)
    put(p/'candidates.json',{'schema_version':1,'paths':['alias']})
    cli('plan','--root',root,'--references',p/'refs.json','--candidates',p/'candidates.json','--output',p/'plan.json',code=2)
    assert (p/'outside').is_dir()


@pytest.mark.parametrize('change',['summary','closure','binding'])
def test_release_evidence_tampering_blocks_retirement(batch,change):
    p,root,reg=batch
    reg['objects']['log']['category']='B';put(p/'refs.json',reg)
    plan(batch)
    if change=='binding':
        reg['release_evidence']['summary']=reg['release_evidence']['closure'];put(p/'refs.json',reg)
    else:(p/(change+'.md')).write_text('tampered')
    apply(batch,code=2)
    assert (root/'log').read_bytes()==b'old log'


def test_lightweight_closed_summary_cleanup_then_next_round(batch):
    p,root,reg=batch
    project=p/'project'
    result=subprocess.run([sys.executable,'-B',str(BASE/'init_project.py'),str(project),'--name','Demo'],
                          capture_output=True,stdin=subprocess.DEVNULL,timeout=20)
    assert result.returncode==0,result.stderr
    source=project/'app.py';source.write_bytes(b'value = 1\n')
    formal=project/'test_app.py';formal.write_bytes(b'from app import value\nassert value == 1\n')
    checked=subprocess.run([sys.executable,'-B',str(formal)],cwd=project,capture_output=True,
                           stdin=subprocess.DEVNULL,timeout=10)
    assert checked.returncode==0
    (root/'log').write_bytes(checked.stdout+checked.stderr)
    (p/'summary.md').write_text('Independent check passed: exit 0; source and formal test retained.')
    (p/'closure.md').write_text('Round closed after independent check; implementation grant closed; log consumer released.')
    for name in ('summary', 'closure'):
        reg['release_evidence'][name]['sha256']=hashlib.sha256((p/(name+'.md')).read_bytes()).hexdigest()
    reg['objects']['log']['category']='B';put(p/'refs.json',reg)
    plan(batch);apply(batch)
    # Next lightweight round reuses the documented worksheet without restoring old logs.
    worksheet=project/'轮次工作单.md'
    next_round=project/'round-002.md'
    next_round.write_bytes(worksheet.read_bytes())
    assert next_round.read_bytes()==worksheet.read_bytes()
    assert not (project/'.dual-agent/governance-events.jsonl').exists()
    assert source.read_bytes()==b'value = 1\n' and formal.read_bytes()==b'from app import value\nassert value == 1\n'



def test_competing_apply_processes_only_execute_once(batch):
    p,root,_=batch
    plan(batch)
    def command(name):
        return [sys.executable,'-B',str(TOOLS),'cleanup','apply','--plan',str(p/'plan.json'),
                '--references',str(p/'refs.json'),'--approval','human:'+str(p/'approval.json'),
                '--output',str(p/name)]
    processes=[subprocess.Popen(command(name),stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                               stdin=subprocess.DEVNULL) for name in ('one.json','two.json')]
    for proc in processes:proc.communicate(timeout=20)
    assert sorted(proc.returncode for proc in processes)==[0,2]
    assert not (root/'log').exists()


def test_actual_interruption_leaves_journal_and_blocks_reexecution(batch,monkeypatch):
    from governance import cleanup_cli
    p,root,_=batch
    plan(batch)
    def interrupt(*args,**kwargs):raise RuntimeError('synthetic interruption before deletion')
    monkeypatch.setattr(cleanup_cli,'apply_cleanup',interrupt)
    with pytest.raises(RuntimeError,match='synthetic interruption'):
        cleanup_cli.main(['apply','--plan',str(p/'plan.json'),'--references',str(p/'refs.json'),
                          '--approval','human:'+str(p/'approval.json'),'--output',str(p/'result.json')])
    assert (p/'result.json.journal').is_file()
    assert json.loads((p/'plan.json.execution.json').read_text())['active'] is True
    assert (root/'log').exists() and not (root/'.dual-agent-cleanup.lock').exists()
    apply(batch,code=2,output='again.json')


@pytest.mark.skipif(os.name != 'nt', reason='Windows root spelling')
def test_policy_root_case_and_slashes_are_equivalent(batch):
    p,root,_=batch
    plan(batch);v=policy(batch)
    spec=v['policies']['cache']['policy']
    spec['roots']=[str(root).upper().replace(chr(92),'/')]
    v['policies']['cache']['approval']['policy_sha256']=sha(spec)
    put(p/'policies.json',v)
    assert apply(batch,policy=True)['status']=='cleaned'


@pytest.mark.parametrize('variant',['parent','neighbor','link'])
def test_policy_root_aliases_do_not_expand_authorization(batch,variant):
    p,root,_=batch
    plan(batch);v=policy(batch);spec=v['policies']['cache']['policy']
    if variant=='parent':entry=str(root/'..'/root.name)
    elif variant=='neighbor':
        neighbor=p/(root.name+'-other');neighbor.mkdir();entry=str(neighbor)
    else:
        link=p/'linked-root'
        if os.name=='nt':
            import _winapi
            _winapi.CreateJunction(str(root),str(link))
        else:link.symlink_to(root,target_is_directory=True)
        entry=str(link)
    spec['roots']=[entry];v['policies']['cache']['approval']['policy_sha256']=sha(spec)
    put(p/'policies.json',v)
    apply(batch,policy=True,code=2)
    assert (root/'log').read_bytes()==b'old log'


@pytest.mark.parametrize('damage',['type','schema','bool_schema','rows','status','binding','observation','remaining'])
def test_status_validates_schema_and_structure_not_only_digest(batch,damage):
    p,root,_=batch
    plan(batch);apply(batch)
    v=json.loads((p/'result.json').read_text())
    if damage=='type':v['type']='cleanup_plan'
    if damage=='schema':v['schema_version']=2
    if damage=='bool_schema':v['schema_version']=True
    if damage=='rows':v['results']={}
    if damage=='status':v['status']='blocked'
    if damage=='binding':v['plan_sha256']='wrong'
    if damage=='observation':v['results'][0]['absent_at_readback']='yes'
    if damage=='remaining':v['remaining']=[{'path':str(root/'log')}]
    v.pop('sha256');v['sha256']=sha(v);put(p/'invalid-result.json',v)
    cli('status','--result',p/'invalid-result.json',code=2)
    assert not (root/'log').exists()


def test_one_command_policy_cleanup(batch):
    p, root, reg = batch
    policy(batch)
    # No candidates.json is needed. B and unregistered data are never selected.
    (root / 'unregistered').write_bytes(b'keep')
    (root / 'evidence').write_bytes(b'keep B')
    reg['objects']['evidence'] = {**reg['objects']['log'], 'category': 'B'}
    put(p / 'refs.json', reg)
    result = cli('run', '--root', root, '--references', p/'refs.json',
                 '--plan', p/'auto.json', '--approval', 'policy:cache',
                 '--policies', p/'policies.json', '--output', p/'result.json')
    assert result['status'] == 'cleaned'
    assert not (root/'log').exists()
    assert (root/'unregistered').read_bytes() == b'keep'
    assert (root/'evidence').read_bytes() == b'keep B'
    cli('run', '--root', root, '--references', p/'refs.json',
        '--plan', p/'auto.json', '--approval', 'policy:cache',
        '--policies', p/'policies.json', '--output', p/'result.json', code=2)


@pytest.mark.parametrize('reason', ['disabled', 'referenced', 'ttl'])
def test_one_command_preserves_policy_gates(batch, reason):
    p, root, reg = batch
    spec = policy(batch)
    if reason == 'disabled':
        spec['policies']['cache']['policy']['enabled'] = False
        spec['policies']['cache']['approval']['policy_sha256'] = sha(spec['policies']['cache']['policy'])
        put(p/'policies.json', spec)
    elif reason == 'referenced':
        reg['references'] = [{'path': 'log', 'consumer': 'active round', 'active': True}]
    else:
        reg['objects']['log']['eligible_at'] = '2099-01-01T00:00:00Z'
    put(p/'refs.json', reg)
    result = cli('run', '--root', root, '--references', p/'refs.json',
                 '--plan', p/'auto.json', '--approval', 'policy:cache',
                 '--policies', p/'policies.json', '--output', p/'result.json',
                 code=2 if reason == 'disabled' else 1)
    assert result['status'] == 'blocked'
    assert (root/'log').read_bytes() == b'old log'


def test_one_command_empty_and_no_implicit_approval(batch):
    p, root, reg = batch
    policy(batch)
    cli('run', '--root', root, '--references', p/'refs.json',
        '--plan', p/'unauthorized.json', '--approval', 'human:missing.json',
        '--policies', p/'policies.json', '--output', p/'result.json', code=2)
    assert not (p/'unauthorized.json').exists()
    reg['objects'] = {}
    put(p/'refs.json', reg)
    result = cli('run', '--root', root, '--references', p/'refs.json',
                 '--plan', p/'empty.json', '--approval', 'policy:cache',
                 '--policies', p/'policies.json', '--output', p/'result.json')
    assert result['status'] == 'no_candidates'
    assert (root/'log').read_bytes() == b'old log'
    assert not (p/'result.json').exists()
