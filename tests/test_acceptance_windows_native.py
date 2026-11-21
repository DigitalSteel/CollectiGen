"""Opt-in native integration: disposable fixture or explicitly bound synthetic package."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

import pytest

from tools.acceptance.runner import WindowsDriver, run
from tools.acceptance.runner import HarnessHold


pytestmark = pytest.mark.skipif(os.name != 'nt' or os.environ.get('COLLECTIGEN_ACCEPTANCE_NATIVE') != '1',
    reason='Opt in to the disposable native accessibility fixture')


def test_native_no_input_save_cancel_ambiguity_and_close(tmp_path):
    root=tmp_path/'fixture'; (root/'Data').mkdir(parents=True)
    sentinel=root/'Data/qualification-sentinel.json';sentinel.write_text('{"synthetic":true}')
    protected=root/'Data/protected.bin';protected.write_bytes(b'untouched')
    executable=root/'AcceptanceFixture.exe'
    system=Path(os.environ['SystemRoot'])
    compiler=system/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    source=Path(__file__).parent/'fixtures/acceptance_window.cs'
    subprocess.run([str(compiler),'/nologo','/target:winexe','/reference:System.Windows.Forms.dll',
        '/reference:System.Drawing.dll','/out:'+str(executable),str(source)],check=True,capture_output=True,timeout=30)
    child=subprocess.Popen([str(executable),str(root)],cwd=root)
    shell=system/'System32/WindowsPowerShell/v1.0/powershell.exe'
    born=subprocess.run([str(shell),'-NoProfile','-NonInteractive','-Command',
        '(Get-Process -Id '+str(child.pid)+').StartTime.ToUniversalTime().ToFileTimeUtc()'],
        check=True,capture_output=True,text=True,timeout=10)
    binding={'root':str(root),'pid':child.pid,'executable':str(executable),
        'created_filetime':int(born.stdout.strip()),'sentinel_sha256':hashlib.sha256(sentinel.read_bytes()).hexdigest()}
    plan={'schema_version':1,'binding':binding,'preserve':['Data/protected.bin'],'steps':[
        {'id':'ready','operation':'wait','selector':{'name':'Ready','role':41},'timeout':15},
        {'id':'draft','operation':'set_value','selector':{'name':'Draft value','role':42},'value':'alpha'},
        {'id':'draft-readback','operation':'wait','selector':{'name':'Draft value','role':42},'value':'alpha'},
        {'id':'save','operation':'invoke','selector':{'name':'Save fixture','role':43}},
        {'id':'saved','operation':'wait','selector':{'name':'Saved alpha','role':41}},
        {'id':'edit','operation':'set_value','selector':{'name':'Draft value','role':42},'value':'beta'},
        {'id':'edited','operation':'wait','selector':{'name':'Draft value','role':42},'value':'beta'},
        {'id':'cancel','operation':'invoke','selector':{'name':'Cancel draft','role':43}},
        {'id':'cancelled','operation':'wait','selector':{'name':'Draft value','role':42},'value':'alpha'},
        {'id':'protected','operation':'assert_preserved'}]}
    result=run(plan,tmp_path/'save-cancel')
    # No teardown kill: even a failed native action retains the child and exact identity.
    # Write the identity before assertions so an interrupted run remains reviewable.
    (tmp_path/'fixture-binding.json').write_text(json.dumps(binding,indent=2))
    assert result['status']=='passed',result
    assert (root/'Data/saved.txt').read_text()=='alpha'
    wrong_birth=dict(binding,created_filetime=binding['created_filetime']+1)
    with pytest.raises(HarnessHold,match='process_identity_changed'):
        WindowsDriver(wrong_birth)('snapshot')
    with pytest.raises(HarnessHold,match='process_identity_changed'):
        WindowsDriver(wrong_birth)('capture',window='CollectiGen Acceptance Fixture')
    with pytest.raises(HarnessHold,match='capture_window_count_0'):
        WindowsDriver(binding)('capture',window='Foreign window')
    # Another owned, synthetic process deliberately covers the complete target.
    # PrintWindow must still return the target's green surface, never its magenta
    # occluder or any foreground application. No activation/desktop input is sent.
    occluder=subprocess.Popen([str(executable),str(root),'occluder'],cwd=root)
    born2=subprocess.run([str(shell),'-NoProfile','-NonInteractive','-Command',
        '(Get-Process -Id '+str(occluder.pid)+').StartTime.ToUniversalTime().ToFileTimeUtc()'],
        check=True,capture_output=True,text=True,timeout=10)
    other=dict(binding,pid=occluder.pid,created_filetime=int(born2.stdout.strip()))
    (tmp_path/'occluder-binding.json').write_text(json.dumps(other,indent=2))
    try:
        stage={'schema_version':1,'binding':other,'preserve':[],'steps':[
            {'id':'ready','operation':'wait','selector':{'name':'Synthetic occluder','role':41},'timeout':15},
            {'id':'occluder','operation':'capture','window':'Synthetic Capture Occluder'}]}
        covered=run(stage,tmp_path/'occluder-capture');assert covered['status']=='passed',covered
        with pytest.raises(HarnessHold,match='capture_window_count_0'):
            WindowsDriver(binding)('capture',window='Synthetic Capture Occluder')
        stage['binding']=binding;stage['steps']=[{'id':'covered-target','operation':'capture','window':'CollectiGen Acceptance Fixture'}]
        isolated=run(stage,tmp_path/'isolated-capture');assert isolated['status']=='passed',isolated
        from PIL import Image
        with Image.open(tmp_path/'isolated-capture/capture-001.png') as picture:
            assert picture.convert('RGB').getpixel((int(picture.width*.9),int(picture.height*.8)))==(32,160,80)
            colors=picture.convert('RGB').getcolors(picture.width*picture.height)
            assert colors is not None and all(color!=(255,0,255) for _count,color in colors)
        with Image.open(tmp_path/'occluder-capture/capture-002.png') as picture:
            assert picture.convert('RGB').getpixel((int(picture.width*.9),int(picture.height*.8)))==(255,0,255)
        assert isolated['steps'][0]['capture']['x']==covered['steps'][1]['capture']['x']>0
        assert isolated['steps'][0]['capture']['y']==covered['steps'][1]['capture']['y']>0
        assert isolated['steps'][0]['capture']['pixel_space']=='window_dpi_context'
        assert isolated['steps'][0]['capture']['width']<=covered['steps'][1]['capture']['width']
    finally:
        WindowsDriver(other)('close',name='Synthetic Capture Occluder',role=10)
        assert occluder.wait(timeout=10)==0
    plan['steps']=[{'id':'duplicate','operation':'invoke','selector':{'name':'Duplicate','role':43}},
        {'id':'after','operation':'assert_preserved'}]
    duplicate=run(plan,tmp_path/'duplicate')
    assert duplicate['status']=='held' and 'selector_count_2' in duplicate['error']
    assert not (root/'Data/unexpected.txt').exists()
    plan['steps']=[{'id':'native-picker','operation':'invoke','selector':{'name':'Native picker','role':43}},
        {'id':'native-open','operation':'wait','selector':{'name':'Acceptance native picker','role':10},'timeout':15}]
    opening=run(plan,tmp_path/'native-picker')
    # A modal action may report an uncertain COM outcome after opening. Never
    # repeat it: the next stage only observes the exact expected dialog.
    assert opening['status'] in ('passed','held')
    plan['steps']=[{'id':'native-dialog','operation':'wait','selector':{'name':'Acceptance native picker','role':10},'timeout':15}]
    observed=run(plan,tmp_path/'native-observed')
    assert observed['status']=='passed',observed
    controls=observed['steps'][0]['observation']
    assert {x['name'] for x in controls}<={'Acceptance native picker','File name:','Folder:','Select Folder','Cancel','Open','OK'}
    assert all(x['value'] is None for x in controls)
    with pytest.raises(HarnessHold,match='capture_native_dialog_refused'):
        WindowsDriver(binding)('capture',window='CollectiGen Acceptance Fixture')
    with pytest.raises(HarnessHold,match='native_dialog_title_required'):
        WindowsDriver(binding)('invoke',name='Cancel',role=43)
    with pytest.raises(HarnessHold,match='native_selection_outside_fixture'):
        WindowsDriver(binding)('set_value',name='File name:',role=42,window='Acceptance native picker',value=str(tmp_path/'outside.txt'))
    plan['steps']=[{'id':'cancel-native','operation':'invoke','selector':{'name':'Cancel','role':43,'window':'Acceptance native picker'}},
        {'id':'fixture-return','operation':'wait','selector':{'name':'Draft value','role':42},'value':'alpha'}]
    cancelled=run(plan,tmp_path/'native-cancelled')
    assert cancelled['status']=='passed',cancelled
    plan['steps']=[{'id':'close','operation':'close','selector':{'name':'CollectiGen Acceptance Fixture','role':10}},
        {'id':'after-close','operation':'assert_preserved'}]
    closed=run(plan,tmp_path/'close')
    assert closed['status']=='passed',closed
    assert child.wait(timeout=10)==0
    (tmp_path/'native-result.json').write_text(json.dumps({'status':'passed','saved_value':'alpha',
        'cancel_preserved_saved_value':True,'ambiguous_action_refused':True,'ordinary_exit':0,
        'native_picker_scope_and_cancel':True,'native_namespace_content_not_returned':True,
        'desktop_input_sent':False,'production_or_SUITE02_qualified':False},indent=2))


def test_packaged_reader_return_geometry_and_feedback():
    """Actual original-bound package route, not an inert peer or injected handler."""
    from tools.acceptance.binding import from_supervisor
    from tools.acceptance.runner import guarded
    profile_name=os.environ.get('COLLECTIGEN_ACCEPTANCE_RETURN_PROFILE')
    if not profile_name:pytest.skip('Explicit generated original-scope return profile required')
    repo=Path(__file__).resolve().parents[1]
    def explicit(path):
        path=Path(path)
        assert path.is_absolute() and path.is_relative_to(repo/'.tmp')
        return guarded(repo,path.relative_to(repo).as_posix())
    profile_file=explicit(profile_name);assert profile_file.stat().st_size<16384
    profile=json.loads(profile_file.read_bytes())
    required={'status_path','scope','manifest_path','manifest_sha256','version','output'}
    assert set(profile) in (required,required|{'continue_from'})
    status_path=explicit(profile['status_path']);manifest_path=explicit(profile['manifest_path'])
    assert hashlib.sha256(manifest_path.read_bytes()).hexdigest()==profile['manifest_sha256']
    manifest=json.loads(manifest_path.read_bytes());version=profile['version']
    assert version in ('0.2.2-alpha.1','0.3.1-alpha.1') and version in manifest['reader_programs']
    manager_relative='Apps/Manager/current/CollectiGenManager.exe'
    reader_relative='Apps/collectigen.tag-encyclopedia/'+version+'/TagEncyclopedia/TagEncyclopedia.exe'
    def scope():
        assert status_path.stat().st_size<1000000
        rows=[s for s in json.loads(status_path.read_bytes())['scopes'] if s['name']==profile['scope']]
        assert len(rows)==1
        return rows[0]
    def binding(relative,timeout=90):
        end=time.monotonic()+timeout
        while True:
            try:return from_supervisor(status_path,profile['scope'],relative)
            except HarnessHold:
                assert time.monotonic()<end,'Original transition unconfirmed; do not relaunch/adopt'
                time.sleep(.3)
    reused={};initial=None
    if 'continue_from' in profile:
        prior=explicit(profile['continue_from'])
        def retained(name):
            p=guarded(prior,name);assert p.stat().st_size<2000000
            reused[p.as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
            return json.loads(p.read_bytes())
        initial=retained('before/receipt.json');committed=retained('commit/receipt.json');held=retained('reader/receipt.json')
        assert initial['status']==committed['status']=='passed'
        assert held['status']=='held' and held['error']=='driver_held:capture_window_count_0'
        assert not any(x['operation'] in ('invoke','close','set_value') for x in held['steps'])
        before=initial['binding'];assert scope()['latest']['scope']==before['supervisor']['scope_token']
        assert committed['binding']['supervisor']==before['supervisor']==held['binding']['supervisor']
    else:before=binding(manager_relative)
    root=Path(before['root'])
    assert root==Path(manifest['roots']['upgrade'])
    assert hashlib.sha256((root/reader_relative).read_bytes()).hexdigest()==manifest['reader_programs'][version]
    output=explicit(profile['output']);assert not output.exists() and not output.is_relative_to(root)
    output.mkdir()
    def retain(name,value):
        (output/name).write_text(json.dumps(value,indent=2),encoding='utf-8')
    def stage(name,bound,steps,read_transition=False):
        plan={'schema_version':1,'binding':bound,'preserve':['Data/qualification-sentinel.json'],'steps':steps}
        retain(name+'-plan.json',plan)
        result=run(plan,output/name)
        if not read_transition:assert result['status']=='passed',result
        return result
    def observed(name):return {'id':name,'operation':'snapshot'}
    def captured(window):return {'id':'surface','operation':'capture','window':window}
    def invoked(name,window='CollectiGen Suite Manager'):
        return {'id':'invoke-'+name,'operation':'invoke','selector':{'name':name,'role':43,'window':window}}
    def waited(name,window,timeout=60):
        return {'id':'wait-'+name,'operation':'wait','selector':{'name':name,'role':43,'window':window},'timeout':timeout}
    def saved():
        return {'id':'selected-version','operation':'assert_json','path':'Data/Encyclopedia/settings.json',
                'expected':{'manager_encyclopedia_connection':{'version':version}}}
    if initial is None:
        initial=stage('before',before,[waited('Launch','CollectiGen Suite Manager'),observed('before-state'),captured('CollectiGen Suite Manager'),saved()])
        stage('open-review',before,[invoked('Launch'),waited('Prepare Reader','Open Reader',15)])
        stage('prepare',before,[invoked('Prepare Reader','Open Reader'),saved()])
        stage('preparation-visible',before,[observed('preparation-state'),captured('Open Reader')])
        stage('commit',before,[waited('Close Manager and open Reader','Open Reader'),captured('Open Reader'),
            invoked('Close Manager and open Reader','Open Reader'),saved()])
    reader=binding(reader_relative);reader_title='Tag Encyclopedia a.'+version.split('-')[0]
    stage('reader',reader,[waited('Open Tag Database',reader_title),observed('reader-state'),captured(reader_title),
        {'id':'normal-reader-close','operation':'close','selector':{'name':reader_title,'role':9,'window':reader_title}},saved()])
    # Observe all remaining original members during one stable custody interval.
    # No desktop inventory, foreign titles, screenshots or replacement owner.
    sample=None;attempts=[];end=time.monotonic()+90
    while time.monotonic()<end:
        slot=scope();live=slot['latest'];members=set(live['job_members'])
        witnesses=dict(live.get('member_witnesses',{}));original=live['root_identity']
        manager_live=any(Path(w['program'])==root/manager_relative for w in witnesses.values())
        reader_live=any(Path(w['program'])==root/reader_relative for w in witnesses.values())
        if manager_live:break
        if live['verified'] and not reader_live and len(members)>1:
            witnesses[str(original['pid'])]={'program':original['program'],'creation_filetime':original['created_100ns']}
            row={'before':live,'windows':{},'transition_errors':[]}
            for pid in [original['pid'],*sorted(members-{original['pid']})]:
                w=witnesses[str(pid)]
                bound=dict(before,pid=pid,executable=w['program'],created_filetime=w['creation_filetime'])
                try:
                    row['windows'][str(pid)]=WindowsDriver(bound)('snapshot')
                    # Positive original feedback can be captured immediately;
                    # do not miss it while inspecting windowless custodians.
                    visible=[x for x in row['windows'][str(pid)] if x.get('depth')==0]
                    if pid==original['pid'] and visible:
                        row['feedback_capture']=stage('custody-feedback',bound,[captured(visible[0]['window'])],read_transition=True)
                except HarnessHold as error:row['transition_errors'].append(str(error))
            after=scope()['latest'];row['after']=after
            row['stable']=after['verified'] and not row['transition_errors'] and (
                set(after['job_members'])==members or row.get('feedback_capture',{}).get('status')=='passed')
            row['visible_windows']=sum(sum(x.get('depth')==0 for x in values) for values in row['windows'].values())
            attempts.append(row);retain('custody-observations.json',attempts)
            if row['stable']:sample=row;break
        time.sleep(.3)
    returned=binding(manager_relative)
    assert (returned['pid'],returned['created_filetime'])!=(before['pid'],before['created_filetime'])
    final=stage('returned',returned,[waited('Launch','CollectiGen Suite Manager'),observed('returned-state'),captured('CollectiGen Suite Manager'),saved(),
        {'id':'normal-manager-close','operation':'close','selector':{'name':'CollectiGen Suite Manager','role':9,'window':'CollectiGen Suite Manager'}},
        {'id':'preserved','operation':'assert_preserved'}])
    end=time.monotonic()+40
    while not scope()['retired']:
        assert time.monotonic()<end,'Original retirement unconfirmed; retain owner and stop dependent work'
        time.sleep(.3)
    terminal=scope()['terminal'];retain('original-retired.json',scope())
    assert terminal['evidence_complete'] and terminal['root_exit']==0 and terminal['original_job_active']==0
    assert terminal['output_eof'] and terminal['output_drained'] and not terminal['output_worker_alive']
    for name,digest in manifest['protected']['upgrade']['catalog_files'].items():
        assert hashlib.sha256(guarded(root,name).read_bytes()).hexdigest()==digest
    first=next(s['capture'] for s in initial['steps'] if 'capture' in s)
    last=next(s['capture'] for s in final['steps'] if 'capture' in s)
    geometry=all(first[k]==last[k] for k in ('x','y','width','height','dpi','pixel_space'))
    pages=all(any(x.get('name')=='Applications' and x.get('role')==41 for x in r['steps'][0]['observation']) for r in (initial,final))
    retain('RESULT.json',{'execution_kind':'packaged_application','version':version,'scope':profile['scope'],
        'geometry_preserved':geometry,'applications_page_preserved':pages,'stable_custody_sample':sample is not None,
        'custody_visible_window_count':None if sample is None else sample['visible_windows'],
        'custody_frame_captured':sample is not None and sample.get('feedback_capture',{}).get('status')=='passed',
        'original_retired':True,'catalog_files_preserved':len(manifest['protected']['upgrade']['catalog_files']),
        'captures_are_target_surfaces':True,'input_calls':0,'full_journey_review':'not inferred from pytest'})
    retain('reused-stage-pins.json',reused)
    assert geometry and pages,'Current Reader-return geometry/page differs'
    assert sample is not None,'Custody feedback interval unobserved; keep acceptance incomplete'
    assert sample['visible_windows']>0,'No visible original-owned feedback window while Reader is gone and custody still pending'
    assert sample.get('feedback_capture',{}).get('status')=='passed','Pending feedback pixels not captured; keep visual review incomplete'
