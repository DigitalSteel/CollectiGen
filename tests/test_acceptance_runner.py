import copy
import hashlib
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

import pytest

from tools.acceptance.runner import HarnessHold, run, validate_plan
from tools.acceptance.binding import from_supervisor


def capture_response():
    import base64, io
    from PIL import Image
    stream=io.BytesIO();Image.new('RGB',(2,2),(32,160,80)).save(stream,format='PNG')
    return [{'method':'PrintWindow_target_surface_no_desktop_fallback','window':'Synthetic target',
        'width':2,'height':2,'x':80,'y':80,'hwnd':123,'dpi':96,'pixel_space':'window_dpi_context','png_base64':base64.b64encode(stream.getvalue()).decode()}]


def test_target_capture_retains_png_and_geometry_without_inline_pixels(plan,tmp_path):
    plan['steps']=[{'id':'capture','operation':'capture','window':'Synthetic target'}]
    result=run(plan,tmp_path/'capture',lambda *a,**k:capture_response())
    assert result['status']=='passed',result
    image=tmp_path/'capture/capture-001.png'
    assert image.is_file() and result['steps'][0]['capture']['sha256']==hashlib.sha256(image.read_bytes()).hexdigest()
    assert result['steps'][0]['capture']['visual_qualified'] is False
    assert 'png_base64' not in json.dumps(result)


@pytest.mark.parametrize('field,value,error',[
    ('method','desktop_blit','capture_method_refused'),
    ('window','foreign window','capture_window_mismatch'),
    ('width',4097,'capture_dimensions_bound'),
    ('pixel_space','logical','capture_pixel_space_required'),
    ('png_base64','not-base64','invalid_capture_png'),
    ('width',3,'capture_png_dimensions_mismatch'),
])
def test_capture_refuses_unqualified_or_malformed_results_without_output(plan,tmp_path,field,value,error):
    plan['steps']=[{'id':'capture','operation':'capture','window':'Synthetic target'}]
    response=capture_response();response[0][field]=value
    result=run(plan,tmp_path/'capture',lambda *a,**k:response)
    assert result['status']=='held' and result['error']==error
    assert not list((tmp_path/'capture').glob('*.png'))


def test_capture_requires_exact_window_and_has_no_caller_output_path(plan):
    plan['steps']=[{'id':'capture','operation':'capture','window':''}]
    with pytest.raises(HarnessHold,match='exact_capture_window_required'):validate_plan(plan)
    plan['steps'][0].update(window='Synthetic target',path='../escape.png')
    with pytest.raises(HarnessHold,match='unknown_step_field'):validate_plan(plan)


@pytest.fixture
def plan(tmp_path):
    root = tmp_path / 'fixture'
    (root / 'Data').mkdir(parents=True)
    sentinel = root / 'Data/qualification-sentinel.json'
    sentinel.write_text('{"synthetic":true}')
    (root / 'app.exe').write_bytes(b'synthetic test executable')
    (root / 'Data/protected.bin').write_bytes(b'original evidence')
    return {'schema_version':1,'binding':{'root':str(root),'pid':42,
        'executable':str(root/'app.exe'),'created_filetime':123,
        'sentinel_sha256':hashlib.sha256(sentinel.read_bytes()).hexdigest()},
        'steps':[{'id':'observe','operation':'snapshot'}],
        'preserve':['Data/protected.bin']}


def test_changed_identity_marker_stops_before_driver_or_evidence(plan,tmp_path):
    Path(plan['binding']['root'],'Data/qualification-sentinel.json').write_text('{"synthetic":true,"changed":true}')
    with pytest.raises(HarnessHold,match='sentinel_changed'):
        run(plan,tmp_path/'evidence',lambda *a,**k:pytest.fail('driver invoked'))
    assert not (tmp_path/'evidence').exists()


def test_wait_observes_completion_and_dispatches_once(plan,tmp_path):
    plan['steps']=[{'id':'submit','operation':'invoke','selector':{'name':'Save','role':43}},
        {'id':'complete','operation':'wait','selector':{'name':'Saved','role':41},'timeout':1}]
    calls=[]
    def driver(op,**fields):
        calls.append(op)
        if op=='invoke':
            saved=json.loads((tmp_path/'evidence/receipt.json').read_text())
            assert saved['steps'][-1]['status']=='attempt_recorded'
            return [{'dispatched':True}]
        return [] if calls.count('snapshot')==1 else [{'name':'Saved','role':41}]
    result=run(plan,tmp_path/'evidence',driver)
    assert result['status']=='passed' and calls==['invoke','snapshot','snapshot']
    assert result['visual_layout_qualified'] is False


def test_ambiguous_or_timed_out_action_never_retries_or_recovers(plan,tmp_path):
    plan['steps']=[{'id':'apply','operation':'invoke','selector':{'name':'Apply','role':43}},
        {'id':'result','operation':'wait','selector':{'name':'Saved','role':41}}]
    calls=[]
    def driver(op,**fields):
        calls.append(op)
        raise HarnessHold('action_outcome_unknown')
    result=run(plan,tmp_path/'evidence',driver)
    assert calls==['invoke'] and result['status']=='held'
    assert result['steps'][0]['status']=='held_no_retry'
    assert result['protected_bytes_unchanged'] is True
    with pytest.raises(HarnessHold,match='fresh_evidence'):
        run(plan,tmp_path/'evidence',driver)


def test_saved_result_and_protection_are_independent(plan,tmp_path):
    root=Path(plan['binding']['root'])
    (root/'Data/settings.json').write_text('{"connection":{"access":false},"future":98}')
    plan['steps']=[{'id':'saved','operation':'assert_json','path':'Data/settings.json',
        'expected':{'connection':{'access':False}}}]
    assert run(plan,tmp_path/'good')['status']=='passed'
    plan['steps'][0]['expected']['connection']['access']=True
    assert run(plan,tmp_path/'bad')['error']=='saved_state_mismatch'


def test_protected_changes_hold_without_rollback(plan,tmp_path):
    path=Path(plan['binding']['root'])/'Data/protected.bin'
    def driver(*a,**k):
        path.write_bytes(b'changed')
        return []
    result=run(plan,tmp_path/'evidence',driver)
    assert result['status']=='held' and result['error']=='protected_bytes_changed'
    assert path.read_bytes()==b'changed'


@pytest.mark.parametrize('change',[
    lambda p:p['preserve'].append('../private.json'),
    lambda p:p['steps'].append(copy.deepcopy(p['steps'][0])),
    lambda p:p['steps'].append({'id':'blind','operation':'click','x':1,'y':1}),
    lambda p:p['steps'].append({'id':'unverified','operation':'invoke','selector':{'name':'Apply','role':43}}),
    lambda p:p['steps'].append({'id':'wait','operation':'wait','selector':{'name':'Done','role':41},'timeout':61}),
])
def test_invalid_plans_refuse_before_execution(plan,change):
    change(plan)
    with pytest.raises(HarnessHold): validate_plan(plan)


def test_duplicate_wait_selection_holds(plan,tmp_path):
    plan['steps']=[{'id':'wait','operation':'wait','selector':{'name':'Save','role':43}}]
    r=run(plan,tmp_path/'evidence',lambda *a,**k:[{'name':'Save','role':43}]*2)
    assert r['status']=='held' and r['error']=='ambiguous_wait_selector'


def test_wait_timeout_is_finite(plan,tmp_path):
    clock=[0]
    plan['steps']=[{'id':'wait','operation':'wait','selector':{'name':'Done','role':41},'timeout':.5}]
    r=run(plan,tmp_path/'evidence',lambda *a,**k:[],monotonic=lambda:clock[0],sleep=lambda n:clock.__setitem__(0,clock[0]+n))
    assert r['error']=='state_wait_timeout' and clock[0]<=.5


def test_fixture_executable_must_not_escape(plan,tmp_path):
    outside=tmp_path/'other.exe';outside.write_bytes(b'outside')
    plan['binding']['executable']=str(outside)
    with pytest.raises(HarnessHold,match='outside_fixture'): validate_plan(plan)


def test_original_supervisor_binding_rechecks_membership_freshness_and_token(plan,tmp_path):
    b=plan['binding'];path=tmp_path/'status.json'
    identity={'pid':1,'created_100ns':100,'program':str(Path(b['root'])/'Root.exe')}
    live={'scope':'original-token','root_identity':identity,'verified':True,'original_handles_retained':True,
        'utc':datetime.now(timezone.utc).isoformat(),'job_members':[1,42],
        'member_witnesses':{'42':{'program':b['executable'],'creation_filetime':123}}}
    status={'scopes':[{'name':'original','root':b['root'],'retired':False,'latest':live}]}
    def save():path.write_text(json.dumps(status))
    save();plan['binding']=from_supervisor(path,'original','app.exe');validate_plan(plan)
    live['job_members']=[1];save()
    with pytest.raises(HarnessHold,match='outside_original_job'):validate_plan(plan)
    live['job_members']=[1,42];live['scope']='foreign';save()
    with pytest.raises(HarnessHold,match='scope_binding_changed'):validate_plan(plan)
    live['scope']='original-token';live['utc']=(datetime.now(timezone.utc)-timedelta(seconds=20)).isoformat();save()
    with pytest.raises(HarnessHold,match='observation_stale'):validate_plan(plan)


def test_binding_rejects_two_live_same_program_witnesses(plan,tmp_path):
    b=plan['binding'];p=tmp_path/'status.json'
    witness={'program':b['executable'],'creation_filetime':123}
    p.write_text(json.dumps({'scopes':[{'name':'one','root':b['root'],'latest':{
        'job_members':[42,43],'member_witnesses':{'42':witness,'43':witness},
        'root_identity':{'pid':1,'program':'Root.exe','created_100ns':100}}}]}))
    with pytest.raises(HarnessHold,match='one_live_original'):from_supervisor(p,'one','app.exe')


def test_normal_close_file_postcondition_survives_original_retirement(plan,tmp_path):
    b=plan['binding'];path=tmp_path/'status.json'
    live={'scope':'token','root_identity':{'pid':1,'created_100ns':100,'program':str(Path(b['root'])/'Root.exe')},
        'verified':True,'original_handles_retained':True,'utc':datetime.now(timezone.utc).isoformat(),
        'job_members':[42],'member_witnesses':{'42':{'program':b['executable'],'creation_filetime':123}}}
    status={'scopes':[{'name':'original','root':b['root'],'retired':False,'latest':live}]}
    path.write_text(json.dumps(status));plan['binding']=from_supervisor(path,'original','app.exe')
    plan['steps']=[{'id':'close','operation':'close','selector':{'name':'Window','role':9}},
        {'id':'saved','operation':'assert_preserved'}]
    def driver(*a,**k):
        status['scopes'][0]['retired']=True
        path.write_text(json.dumps(status))
        return [{'dispatched':True}]
    assert run(plan,tmp_path/'evidence',driver)['status']=='passed'
