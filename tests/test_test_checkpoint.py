from __future__ import annotations
import json
import sys
from pathlib import Path
import pytest
from tools import test_checkpoint as checkpoint


@pytest.fixture
def controlled(monkeypatch, tmp_path):
    example=tmp_path/'tests/test_example.py'
    example.parent.mkdir(); example.write_text('def test_example(): assert True\n',encoding='utf-8')
    monkeypatch.setattr(checkpoint, 'git', lambda *a: 'a'*40)
    monkeypatch.setattr(checkpoint, 'changed_paths', lambda *a: ('tests/test_example.py',))
    state={'head':'a'*40,'source_sha256':'one','files':{'tests/test_example.py':'one','core/example.py':'one'},'file_count':2}
    monkeypatch.setattr(checkpoint, 'snapshot', lambda *a: dict(state))
    monkeypatch.setattr(checkpoint.test_suites, 'validate_suite_manifest', lambda *a: ())
    plan={'test_modules':['tests/test_example.py'],'unknown_paths':[], 'documentation_paths':[], 'visual_scopes':['smoke']}
    monkeypatch.setattr(checkpoint.test_suites, 'plan_for_paths', lambda *a: dict(plan))
    calls=[]
    def execute(command, root, log, timeout):
        calls.append(command)
        log.write_text('synthetic pass',encoding='utf-8')
        return {'command':command,'status':'passed','exit_code':0,'log':log.name}
    monkeypatch.setattr(checkpoint, 'execute', execute)
    return tmp_path,state,plan,calls


def test_checkpoint_reuses_unchanged_passes_without_claiming_release(controlled):
    root,state,plan,calls=controlled
    first_code,first=checkpoint.run(root=root)
    second_code,second=checkpoint.run(root=root)
    assert first_code==second_code==0 and first!=second
    assert sum('pytest' in c for c in calls)==1
    report=json.loads(second.read_text())
    assert report['status']=='affected_checks_passed'
    assert report['release_qualified'] is False
    assert report['checks'][1]['reused_from']==str(first)
    assert report['remaining_gates']['visual_scopes']==['smoke']


def test_unknown_changes_and_stale_manifest_block_before_tests(controlled,monkeypatch):
    root,state,plan,calls=controlled
    plan['unknown_paths']=['new_boundary.py']
    code,path=checkpoint.run(root=root)
    assert code==2 and not calls
    plan['unknown_paths']=[]
    monkeypatch.setattr(checkpoint.test_suites,'validate_suite_manifest',lambda *a: ('unmapped new test',))
    code,path=checkpoint.run(root=root)
    assert code==2 and not calls


def test_mutation_during_checks_invalidates_evidence(controlled,monkeypatch):
    root,state,plan,calls=controlled
    def execute(command,root,log,timeout):
        state['source_sha256']='changed'
        return {'command':command,'status':'passed','exit_code':0,'log':log.name}
    monkeypatch.setattr(checkpoint,'execute',execute)
    code,path=checkpoint.run(root=root)
    assert code==1 and json.loads(path.read_text())['status']=='stale'
    assert not checkpoint.reusable_checks(root)


def test_latest_failure_prevents_reusing_older_pass(controlled):
    root,state,plan,calls=controlled
    _,path=checkpoint.run(root=root)
    report=json.loads(path.read_text())
    report['checks'][1]['status']='failed'
    report['status']='failed'
    path.write_text(json.dumps(report))
    checkpoint.run(root=root)
    assert sum('pytest' in c for c in calls)==2


def test_non_reusable_failure_still_requires_review_after_fresh_pass(controlled,monkeypatch):
    root,state,plan,calls=controlled
    (root/'tests/test_example.py').write_text(
        'import core.untracked\ndef test_example(): assert True\n',
        encoding='utf-8')
    dependency=root/'core/untracked.py'
    dependency.parent.mkdir(); dependency.write_text('VALUE=1\n',encoding='utf-8')
    attempts=[]
    def execute(command,root,log,timeout):
        status='failed' if 'pytest' in command and not attempts else 'passed'
        if 'pytest' in command: attempts.append(status)
        return {'command':command,'status':status,'exit_code':1 if status=='failed' else 0,
                'log':log.name}
    monkeypatch.setattr(checkpoint,'execute',execute)
    first_code,first=checkpoint.run(root=root)
    second_code,second=checkpoint.run(root=root)
    report=json.loads(second.read_text())
    assert first_code==second_code==1
    assert attempts==['failed','passed']
    assert report['status']=='needs_failure_review'
    assert report['checks'][1]['fingerprint'] is None
    assert report['checks'][1]['prior_failure_same_tracked_inputs']==str(first)


def test_fingerprints_invalidate_code_runtime_and_owned_test_not_unrelated_tests():
    command=[sys.executable,'-m','pytest','-q','tests/test_example.py']
    hashes={'core/x.py':'a','tests/test_example.py':'a','tests/test_other.py':'a','docs/x.md':'a'}
    original=checkpoint.check_fingerprint(command,hashes,{'python':'one'})
    hashes.update({'tests/test_other.py':'b','docs/x.md':'b'})
    assert checkpoint.check_fingerprint(command,hashes,{'python':'one'})==original
    assert checkpoint.check_fingerprint(command,hashes,{'python':'two'})!=original
    hashes['core/x.py']='b'
    assert checkpoint.check_fingerprint(command,hashes,{'python':'one'})!=original


def test_owned_checkpoint_records_omissions_and_limits_whitespace_scope(controlled,monkeypatch):
    root,state,plan,calls=controlled
    monkeypatch.setattr(checkpoint,'changed_paths',lambda *a: (
        'tests/test_example.py','core/unrelated.py','docs/other.md','data/user/private.json'))
    code,path=checkpoint.run(('tests/test_example.py',),root=root,owned_only=True)
    report=json.loads(path.read_text())
    assert code==0
    assert report['plan']['test_modules']==['tests/test_example.py']
    assert report['checks'][1]['dependency_mode']=='static_local_imports'
    assert report['checks'][1]['dependency_reasons']==['resolved_local_import_closure']
    assert report['scope']=={
        'mode':'owned_only','requested_paths':['tests/test_example.py'],
        'omitted_tracked_source_paths':['core/unrelated.py','docs/other.md'],
        'omitted_protected_path_count':1}
    assert 'data/user/private.json' not in path.read_text()
    assert calls[0]==['git','diff','--check','a'*40,'--','tests/test_example.py']


def test_owned_checkpoint_requires_explicit_safe_source_path(controlled):
    root,state,plan,calls=controlled
    with pytest.raises(ValueError,match='at least one explicit'):
        checkpoint.run(root=root,owned_only=True)
    with pytest.raises(ValueError,match='protected or unsupported'):
        checkpoint.run(('data/user/private.json',),root=root,owned_only=True)
    assert not calls


def test_owned_checkpoint_stales_when_omitted_source_changes(controlled,monkeypatch):
    root,state,plan,calls=controlled
    monkeypatch.setattr(checkpoint,'changed_paths',lambda *a: (
        'tests/test_example.py','core/unrelated.py'))
    def changed_during_check(command,root,log,timeout):
        state['files']={**state['files'],'core/unrelated.py':'new'}
        return {'command':command,'status':'passed','exit_code':0,'log':log.name}
    monkeypatch.setattr(checkpoint,'execute',changed_during_check)
    code,path=checkpoint.run(('tests/test_example.py',),root=root,owned_only=True)
    assert code==1 and json.loads(path.read_text())['status']=='stale'


def test_static_dependencies_reuse_unrelated_code_but_invalidate_transitive_and_config(tmp_path):
    sources={
        'tests/test_sample.py':'import core.used\ndef test_example(): assert core.used.VALUE == 1\n',
        'core/__init__.py':'',
        'core/used.py':'from core.transitive import VALUE\n',
        'core/transitive.py':'VALUE = 1\n',
        'core/unrelated.py':'VALUE = 2\n',
        'data/defaults/catalog.json':'{}',
        'pytest.ini':'[pytest]\n',
    }
    for relative,body in sources.items():
        target=tmp_path/relative; target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(body,encoding='utf-8')
    hashes={name:'one' for name in sources}
    command=[sys.executable,'-m','pytest','-q','tests/test_sample.py']
    detail=checkpoint.check_dependencies(command,hashes,tmp_path)
    assert detail['mode']=='static_local_imports'
    assert {'tests/test_sample.py','core/__init__.py','core/used.py','core/transitive.py',
            'data/defaults/catalog.json','pytest.ini'} <= set(detail['inputs'])
    assert 'core/unrelated.py' not in detail['inputs']
    original=checkpoint.check_fingerprint(command,hashes,{'python':'one'},tmp_path)
    hashes['core/unrelated.py']='two'
    assert checkpoint.check_fingerprint(command,hashes,{'python':'one'},tmp_path)==original
    for relevant in ('core/transitive.py','data/defaults/catalog.json','pytest.ini'):
        changed={**hashes,relevant:'two'}
        assert checkpoint.check_fingerprint(command,changed,{'python':'one'},tmp_path)!=original
    assert checkpoint.check_fingerprint(command,hashes,{'python':'two'},tmp_path)!=original


@pytest.mark.parametrize('body,reason,cacheable',[
    ('from pathlib import Path\nPath("source.txt").read_text()\n','dynamic_source_access',True),
    ('import core.missing\n','unresolved_local_import',False),
    ('from core import export\n','ambiguous_package_export',False),
    ('import importlib\n','unreviewed_external_import',True),
    ('pytest_plugins = ["tools.plugin"]\n','pytest_plugins',True),
    ('from io import open as read_source\nread_source("source.txt")\n',
     'unreviewed_external_import',True),
    ('from pathlib import Path\nloader = Path.read_text\nloader(Path("source.txt"))\n',
     'dynamic_source_attribute',True),
    ('import pandas as pd\nreader = pd.read_table\nreader("source.csv")\n',
     'unreviewed_external_import',True),
    ('loader = open\nloader("source.txt")\n','dynamic_builtin_reference',True),
    ('loader = globals()["open"]\nloader("source.txt")\n','dynamic_source_access',True),
])
def test_uncertain_dependencies_fall_back_to_full_source_snapshot(tmp_path,body,reason,cacheable):
    for relative,content in {'tests/test_sample.py':body,'core/__init__.py':'export = 1\n',
                             'core/unrelated.py':'VALUE=2\n'}.items():
        target=tmp_path/relative; target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(content,encoding='utf-8')
    hashes={'tests/test_sample.py':'one','core/__init__.py':'one','core/unrelated.py':'one'}
    detail=checkpoint.check_dependencies([sys.executable,'-m','pytest','-q','tests/test_sample.py'],
                                         hashes,tmp_path)
    assert detail['mode']==('broad_fallback' if cacheable else 'non_reusable_fallback')
    assert any(item.startswith(reason) for item in detail['reasons'])
    assert detail['inputs']==hashes
    assert detail['cacheable']==cacheable
    command=[sys.executable,'-m','pytest','-q','tests/test_sample.py']
    original=checkpoint.check_fingerprint(command,hashes,{'python':'one'},tmp_path)
    if cacheable:
        assert original is not None
        changed={**hashes,'core/unrelated.py':'changed'}
        assert checkpoint.check_fingerprint(command,changed,{'python':'one'},tmp_path)!=original
    else:
        assert original is None


@pytest.mark.parametrize('untracked',[
    'core/untracked.py','core/__init__.py','conftest.py',
])
def test_untracked_local_dependency_cannot_reuse_old_evidence(tmp_path,untracked):
    sources={'tests/test_sample.py':
             'import core.untracked\n' if untracked.endswith('untracked.py')
             else ('import core.used\n' if untracked.endswith('__init__.py')
                   else 'def test_example(): assert True\n'),
             'core/used.py':'VALUE=1\n'}
    if untracked!='core/__init__.py':
        sources['core/__init__.py']=''
    for relative,body in sources.items():
        target=tmp_path/relative; target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(body,encoding='utf-8')
    target=tmp_path/untracked; target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text('VALUE=1\n',encoding='utf-8')
    hashes={name:'one' for name in sources}
    command=[sys.executable,'-m','pytest','-q','tests/test_sample.py']
    first=checkpoint.check_dependencies(command,hashes,tmp_path)
    target.write_text('VALUE=2\n',encoding='utf-8')
    second=checkpoint.check_dependencies(command,hashes,tmp_path)
    assert first['mode']==second['mode']=='non_reusable_fallback'
    assert checkpoint.check_fingerprint(command,hashes,{'python':'one'},tmp_path) is None


def test_repository_audit_rejects_untracked_direct_inputs_before_broad_fallback(tmp_path):
    module='tests/test_test_checkpoint.py'
    target=tmp_path/module; target.parent.mkdir(parents=True)
    target.write_text('def test_example(): assert True\n',encoding='utf-8')
    command=[sys.executable,'-m','pytest','-q',module]
    missing=checkpoint.check_dependencies(command,{'core/unrelated.py':'one'},tmp_path)
    assert missing['mode']=='non_reusable_fallback'
    assert missing['reasons']==[f'untracked_or_absent_dependency:{module}']
    tracked=checkpoint.check_dependencies(command,{module:'one','core/unrelated.py':'one'},tmp_path)
    assert tracked['mode']=='broad_fallback'
    assert 'static_imports_not_analyzed' in tracked['reasons']


def test_conftest_imports_participate_in_static_dependency_closure(tmp_path):
    sources={'tests/test_sample.py':'def test_example(): assert True\n',
             'conftest.py':'import core.fixture_helper\n',
             'core/__init__.py':'','core/fixture_helper.py':'VALUE=1\n'}
    for relative,body in sources.items():
        target=tmp_path/relative; target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(body,encoding='utf-8')
    hashes={name:'one' for name in sources}
    detail=checkpoint.check_dependencies([sys.executable,'-m','pytest','-q','tests/test_sample.py'],
                                         hashes,tmp_path)
    assert detail['mode']=='static_local_imports'
    assert 'core/fixture_helper.py' in detail['inputs']


def test_only_named_agent_skill_files_are_checkpoint_sources(tmp_path,monkeypatch):
    for relative in checkpoint.AGENT_SKILL_FILES:
        assert checkpoint.source_path(tmp_path,relative)==tmp_path/relative
    for relative in ('.agents/skills/other/SKILL.md',
                     '.agents/skills/collectigen-verify/agents/openai.yaml',
                     '.agents/private.txt'):
        with pytest.raises(ValueError): checkpoint.source_path(tmp_path,relative)
    skill=checkpoint.AGENT_SKILL_FILES[0]
    target=tmp_path/skill; target.parent.mkdir(parents=True)
    target.write_text('# Synthetic skill\n',encoding='utf-8')
    def tracked(command,**kwargs):
        assert all(name in command for name in checkpoint.AGENT_SKILL_FILES)
        assert ':(top,glob)*' not in command
        return (skill+'\0').encode()
    monkeypatch.setattr(checkpoint.subprocess,'check_output',tracked)
    monkeypatch.setattr(checkpoint,'git',lambda *args:'a'*40)
    assert skill in checkpoint.snapshot(tmp_path,())['files']


def test_versioned_model_catalog_is_admitted_and_fingerprinted(tmp_path, monkeypatch):
    relative = 'data/model_workflow_baseline.json'
    path = tmp_path / relative
    path.parent.mkdir(); path.write_text('{"version":1}', encoding='utf-8')
    assert checkpoint.source_path(tmp_path, relative) == path
    def tracked(command, **kwargs):
        assert relative in command
        return (relative + '\0').encode()
    monkeypatch.setattr(checkpoint.subprocess, 'check_output', tracked)
    monkeypatch.setattr(checkpoint, 'git', lambda *args: 'a' * 40)
    first = checkpoint.snapshot(tmp_path, ())
    path.write_text('{"version":2}', encoding='utf-8')
    assert first['files'][relative] != checkpoint.snapshot(tmp_path, ())['files'][relative]


@pytest.mark.parametrize('path',['private.json','../private.json','data/user/tags.json','data/model_workflow_knowledge.json','Training/model.json','.tmp/secret.json','data/defaults/promotion_exclusions.json'])
def test_protected_paths_refused_before_file_access(tmp_path,path):
    with pytest.raises(ValueError): checkpoint.source_path(tmp_path,path)


def test_timeout_is_recorded_and_not_retried(tmp_path):
    log=tmp_path/'timeout.log'
    result=checkpoint.execute([sys.executable,'-c','import time;time.sleep(60)'],tmp_path,log,0.2)
    assert result['status']=='timed_out'
    assert result['exit_code']!=0 and log.exists()


@pytest.mark.parametrize('cleanup', ['denied', 'wait_timeout'])
def test_timeout_cleanup_failure_is_retained_not_retried(tmp_path,monkeypatch,cleanup):
    from types import SimpleNamespace
    import subprocess
    calls=[]
    def wait(timeout):
        calls.append(('wait',timeout))
        raise subprocess.TimeoutExpired(['synthetic-check'],timeout)
    process=SimpleNamespace(pid=12345,wait=wait,poll=lambda:None)
    monkeypatch.setattr(checkpoint.subprocess,'Popen',lambda *a,**kw:process)
    def stop(*a,**kw):
        calls.append(('stop',))
        if cleanup=='denied':raise PermissionError('private diagnostic omitted')
    if checkpoint.os.name=='nt':monkeypatch.setattr(checkpoint.subprocess,'run',stop)
    else:monkeypatch.setattr(checkpoint.os,'killpg',stop)
    result=checkpoint.execute(['synthetic-check'],tmp_path,tmp_path/'cleanup.log',.1)
    assert result['status']=='cleanup_unconfirmed' and result['cleanup_confirmed'] is False
    assert result['exit_code'] is None and result['original_check_pid']==12345
    assert result['automatic_retry'] is False
    assert sum(c[0]=='stop' for c in calls)==1
    assert result['cleanup_error_type'] in {'PermissionError','TimeoutExpired'}
    assert 'private diagnostic' not in json.dumps(result)


def test_unconfirmed_cleanup_stops_checkpoint_without_next_check(controlled,monkeypatch):
    root,state,plan,calls=controlled
    invoked=[]
    def execute(*a,**kw):
        invoked.append(a)
        return {'status':'cleanup_unconfirmed','exit_code':None,'cleanup_confirmed':False}
    monkeypatch.setattr(checkpoint,'execute',execute)
    code,path=checkpoint.run(root=root)
    report=json.loads(path.read_bytes())
    assert code==1 and report['status']=='cleanup_unconfirmed'
    assert len(invoked)==1 and len(report['checks'])==1
    assert len(report['unrun_commands']) == 1
    assert report['unrun_commands'][0][5:8] == ['pytest', '-q', 'tests/test_example.py']



def test_runtime_reuse_identity_tracks_inherited_pytest_and_qt_options(monkeypatch):
    before=checkpoint.runtime_identity()
    monkeypatch.setenv('PYTEST_ADDOPTS','-k selection_changes')
    assert checkpoint.runtime_identity()==before
    assert checkpoint.test_environment()['PYTEST_ADDOPTS']==''
    assert checkpoint.test_environment()['PYTEST_DISABLE_PLUGIN_AUTOLOAD']=='1'
    before=checkpoint.runtime_identity()
    monkeypatch.setenv('QT_SCALE_FACTOR','2')
    assert checkpoint.runtime_identity()!=before


def test_knowledge_review_reuses_unchanged_inputs_and_rechecks_changed_defaults(controlled,monkeypatch):
    from tools import checkpoint_knowledge
    root,state,plan,calls=controlled
    reviewed=[]
    monkeypatch.setattr(checkpoint_knowledge,'review_changes',lambda *a: (reviewed.append(a) or {
        'changed':[],'affected':[],'reused':[],'pending':[],'issues':[],'new_issues':[]}))
    code,first=checkpoint.run(root=root,knowledge_only=True)
    code,second=checkpoint.run(root=root,knowledge_only=True)
    assert code==0 and len(reviewed)==1
    assert json.loads(second.read_text())['knowledge_review']['reused_from']
    state['files']={**state['files'],'data/defaults/characters.json':'new'}
    checkpoint.run(root=root,knowledge_only=True)
    assert len(reviewed)==2


def test_pending_knowledge_blocks_ready_result_even_when_tests_pass(controlled,monkeypatch):
    from tools import checkpoint_knowledge
    root,state,plan,calls=controlled
    monkeypatch.setattr(checkpoint_knowledge,'review_changes',lambda *a: {
        'changed':[{}],'affected':[],'reused':[],'pending':[{}],'issues':[],'new_issues':[]})
    code,path=checkpoint.run(root=root,knowledge_only=True)
    assert code==1 and json.loads(path.read_text())['status']=='knowledge_review_required'


def test_custom_review_receipt_content_invalidates_knowledge_reuse():
    first=checkpoint.knowledge_fingerprint('base',{'docs/receipts.json':'one'},'docs/receipts.json')
    second=checkpoint.knowledge_fingerprint('base',{'docs/receipts.json':'two'},'docs/receipts.json')
    assert first!=second


def test_new_file_whitespace_check_accepts_difference_but_rejects_bad_whitespace(tmp_path):
    clean=tmp_path/'clean.py'; clean.write_bytes(b'x=1\n')
    dirty=tmp_path/'dirty.py'; dirty.write_bytes(b'x=1 \n')
    empty=tmp_path/'empty'; empty.write_bytes(b'')
    for path,expected in [(clean,'passed'),(dirty,'failed')]:
        command=['git','diff','--text','--no-index','--check','--',str(empty),str(path)]
        result=checkpoint.execute(command,tmp_path,tmp_path/(path.stem+'.log'),10)
        assert result['status']==expected
    command=['git','diff','--text','--no-index','--check','--',str(tmp_path/'missing'),str(clean)]
    assert checkpoint.execute(command,tmp_path,tmp_path/'missing.log',10)['status']=='failed'


def test_existing_structural_knowledge_issue_remains_not_ready(controlled,monkeypatch):
    from tools import checkpoint_knowledge
    root,state,plan,calls=controlled
    monkeypatch.setattr(checkpoint_knowledge,'review_changes',lambda *a: {
        'changed':[],'affected':[],'reused':[],'pending':[],
        'issues':[{'code':'dangling_reference'}],'new_issues':[]})
    code,path=checkpoint.run(root=root,knowledge_only=True)
    assert code==1 and json.loads(path.read_text())['status']=='knowledge_review_required'
