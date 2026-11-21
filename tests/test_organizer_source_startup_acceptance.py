"""Opt-in actual source startup under two explicit generated profile roots."""
import ast
import hashlib
import json
import os
from pathlib import Path
import sys
import time

import pytest


def test_actual_organizer_source_startup_close(monkeypatch, tmp_path):
    destination = os.environ.get('COLLECTIGEN_ORGANIZER_STARTUP_OUTPUT')
    if not destination:
        pytest.skip('Explicit generated source-startup evidence output required')
    repo = Path(__file__).resolve().parents[1]
    output = Path(destination).resolve()
    assert output.is_relative_to(repo / '.tmp') and not output.exists()
    assert tmp_path.resolve().is_relative_to(repo / '.tmp')
    assert 'core.paths' not in sys.modules, 'Run this acceptance alone in a fresh interpreter'
    output.mkdir(parents=True)
    # Reuse the same stock schema builders as organizer_synthetic_shell without
    # importing its test module (which would bind storage before CLI admission).
    fixture_source = (repo/'tests/test_default_overrides.py').read_bytes()
    tree = ast.parse(fixture_source)
    helpers = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ('_root','_write')]
    assert len(helpers) == 2
    namespace = {'Path':Path, 'json':json}
    exec(compile(ast.Module(body=helpers,type_ignores=[]),'stock-synthetic-default-schema','exec'),namespace)
    program = namespace['_root'](tmp_path/'program')
    for name, value in {
        'relationships.json':{'schema_version':1,'relationships':[]},
        'modifiers.json':{'schema_version':1,'modifiers':[]},
        'concepts.json':{'schema_version':1,'concepts':[]},
        'conflicts.json':{'schema_version':1,'relationships':[]},
        'automation_rules.json':{'schema_version':1,'rules':[]},
    }.items(): namespace['_write'](program/'data/defaults'/name,value)
    state_root = tmp_path/'state'
    user, cache = state_root/'data/user', state_root/'data/cache'
    user.mkdir(parents=True); cache.mkdir()
    for variable,value in {
        'TAG_MANAGER_TEST_OWNED_ROOT':user.parent,
        'TAG_MANAGER_PYTEST_USER_DATA_DIR':user,
        'TAG_MANAGER_UI_TEST_USER_DATA_DIR':user,
        'TAG_MANAGER_PYTEST_CACHE_DIR':cache,
        'TAG_MANAGER_UI_TEST_CACHE_DIR':cache,
    }.items(): monkeypatch.setenv(variable,str(value))
    from core.application_profile import bind_profile_root
    bind_profile_root(program,program_root=repo)
    from core.settings import AppSettings
    settings_path=user/'settings.json'
    AppSettings(ai_models_directory=str(state_root/'models'),ui_theme='dark').save(settings_path)
    sentinel=user/'qualification-sentinel.json'; sentinel.write_bytes(b'{"future":true}\n')
    from core.startup_profile import startup_write_root
    assert startup_write_root(program)==state_root

    # Never allow repair, external helpers or network access in this source proof.
    guard={'active':True}
    def audit(event,args):
        if not guard['active']:return
        if event in ('socket.connect','subprocess.Popen','os.system'):
            raise RuntimeError('External action outside source startup acceptance')
        if event in ('open','os.listdir','os.scandir') and args and isinstance(args[0],(str,bytes)):
            name=os.fsdecode(args[0]); absolute=os.path.normcase(os.path.abspath(name))
            private=os.path.normcase(str(repo/'data'))
            if absolute==private or absolute.startswith(private+os.sep):
                raise RuntimeError('Unadmitted application data access')
            if any(part.casefold() in ('local only','local_only') for part in Path(name).parts):
                raise RuntimeError('Unadmitted private zone')
    sys.addaudithook(audit)
    from PySide6 import QtWidgets
    from PySide6.QtCore import QTimer,QThreadPool
    from shiboken6 import isValid
    base_application=QtWidgets.QApplication
    record={'level':'source_component','entry':'suite_core.media_organizer.__main__.main',
            'real_native_loader':True,'frames':[],'errors':[],'ready':False}
    main=[None];native_state=[None];closed=[False];clock=time.monotonic();closed_at=[None]
    def retain():
        (output/'RESULT.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
    def capture(widget,name):
        path=output/(name+'.png');assert widget.grab().save(str(path))
        record['frames'].append({'state':name,'path':path.relative_to(repo).as_posix(),
                                 'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
    def observe(app):
        try:
            window=getattr(app,'_collectigen_main_window',None)
            if window is not None and main[0] is None:
                main[0]=window;native_state[0]=window.state
                assert window.isVisible() and window.organizer.context.state is window.state
                record['ready']=True;record['window_title']=window.windowTitle()
                record['state_type']=type(window.state).__module__+'.'+type(window.state).__name__
                window.resize(1920,1080)
                retain()  # Allow the real event loop to finish the 1080p layout.
            elif main[0] is not None:
                if not record.get('close_requested') and isValid(main[0]):
                    capture(main[0],'ready')
                    main[0].close()  # Public ordinary Close with original veto/drain.
                    record['close_requested']=True;closed_at[0]=time.monotonic();retain()
                if not isValid(main[0]) or not main[0].isVisible():
                    if closed_at[0] is not None and time.monotonic()-closed_at[0]>.5:
                        closed[0]=True;app.observer.stop();app.quit()
            elif not record['frames']:
                pending=[w for w in app.topLevelWidgets() if w.isVisible() and w.windowTitle().startswith('Opening ')]
                if len(pending)==1:capture(pending[0],'opening');retain()
            if time.monotonic()-clock>90 and not record.get('held'):
                record['held']='startup_or_close_not_settled';retain()
                # Leave the original event loop/worker alive; no forced exit.
        except Exception as error:
            record['errors'].append(type(error).__name__+': '+str(error));retain()
            if main[0] is not None and isValid(main[0]) and not record.get('close_requested'):
                main[0].close();record['close_requested']=True;closed_at[0]=time.monotonic()
            # Retain an unresolved startup worker instead of force-quitting it.
    class ObservedApplication(base_application):
        def __init__(self,*args,**kwargs):
            super().__init__(*args,**kwargs)
            if os.name=='nt':
                from PySide6.QtGui import QFont,QFontDatabase
                font=QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf')
                assert font>=0
                self.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0],10))
            self.setQuitOnLastWindowClosed(False)
            self.observer=QTimer(self);self.observer.setInterval(50)
            self.observer.timeout.connect(lambda:observe(self));self.observer.start()
    monkeypatch.setattr(QtWidgets,'QApplication',ObservedApplication)
    import qt_app
    absent=object(); before=vars(qt_app).get('TagManagerWindow',absent)
    path_before=list(sys.path)
    from suite_core.media_organizer.__main__ import main as source_main
    try:
        result=source_main()  # No native_loader/startup/window substitution.
    finally:
        guard['active']=False  # Pytest/JUnit host metadata is outside app execution.
    app=base_application.instance()
    if app is not None:app.observer.stop()
    if main[0] is not None and record.get('close_requested'):
        closed[0]=closed[0] or not isValid(main[0]) or not main[0].isVisible()
    record['exit_code']=result;record['ordinary_close_observed']=closed[0]
    record['window_export_restored']=vars(qt_app).get('TagManagerWindow',absent) is before
    # The existing entry contract preserves legitimate dependency activation;
    # only its own identity-tagged source marker must be removed.
    record['remaining_source_markers']=sum(type(value).__name__=='_OwnedSourcePath' for value in sys.path)
    record['original_paths_retained']=all(value in sys.path for value in path_before)
    record['dependency_paths_added']=sum(value not in path_before for value in sys.path)
    record['source_path_restored']=record['remaining_source_markers']==0 and record['original_paths_retained']
    record['pool_drained']=QThreadPool.globalInstance().waitForDone(5000)
    record['pool_active']=QThreadPool.globalInstance().activeThreadCount()
    if native_state[0] is not None:
        record['jobs_drained']=native_state[0].jobs.shutdown(wait=True,timeout=5)
        record['jobs_active']=len(native_state[0].jobs.active())
    record['sentinel_preserved']=sentinel.read_bytes()==b'{"future":true}\n'
    record['settings_reopened']=AppSettings.load(settings_path).ui_theme=='dark'
    record['source_hashes']={name:hashlib.sha256((repo/name).read_bytes()).hexdigest() for name in
        ('core/__init__.py','qt_main.py','suite_core/media_organizer/entry.py','suite_core/media_organizer/__main__.py')}
    # Finite code observation for the existing source preparer. This does not
    # claim an exhaustive dependency graph or admit private runtime leaves.
    observed={}
    for module_name,module in tuple(sys.modules.items()):
        filename=vars(module).get('__file__') if module is not None else None
        if not isinstance(filename,str):continue
        path=Path(filename).absolute()
        if not path.is_relative_to(repo) or path.suffix!='.py':continue
        relative=path.relative_to(repo).as_posix()
        if not relative.startswith(('core/','qt_app/','suite_core/','tools/')) and relative not in (
                'qt_main.py','version.py','runtime_contract.py','release_contract.py'):continue
        observed[relative]={'path':relative,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
    (output/'OBSERVED_SOURCE_ROWS.json').write_text(json.dumps({'schema_version':1,
        'scope':'Loaded repository code at selected synthetic startup/Close only; not all features',
        'rows':[observed[name] for name in sorted(observed)]},indent=2),encoding='utf-8')
    record['observed_source_rows']=len(observed)
    retain()
    assert result==0 and record['ready'] and closed[0] and not record['errors'] and not record.get('held'),record
    assert record['window_export_restored'] and record['source_path_restored'],record
    assert record['pool_drained'] and record['pool_active']==0,record
    assert record.get('jobs_drained') and record.get('jobs_active')==0,record
    assert record['sentinel_preserved'] and record['settings_reopened'],record
