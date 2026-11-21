"""Original controller/modal/workers with new synthetic flat stores only.

No catalog enrollment observation,Root,KnowledgePage or production store access.
"""
from pathlib import Path
from types import SimpleNamespace as NS
import json,os,traceback,tempfile,functools,pytest
from PySide6.QtCore import Qt,QTimer,QThreadPool,QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QPushButton,QMessageBox
from shiboken6 import isValid,delete
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_setup_export_review_ui import read
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.fixture
def connected(qt_test_scope,tmp_path,monkeypatch):
    from core.paths import USER_DATA_DIR
    from core.tag_database import TagDatabase
    from core.discovery_registry import DiscoveryRegistry
    from core.events import EventBus
    from core import catalog_admission
    from core import knowledge_curator as curator
    from qt_app import system_knowledge_maintenance_widget as ui
    assert tmp_path.resolve().is_relative_to(Path(__file__).resolve().parents[1])
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    enrollment=[]
    def forbidden(*a,**kw):enrollment.append(True);pytest.fail('Enrolled catalog observation is outside this synthetic source test')
    monkeypatch.setattr(catalog_admission,'_observed',forbidden)
    stores=tmp_path/'flat-stores';stores.mkdir();defaults=tmp_path/'synthetic-defaults';defaults.mkdir()
    staging=tmp_path/'temporary-staging';staging.mkdir()
    # Use the stock temporary-directory factory in this owned writable fixture.
    # The desktop sandbox's inherited OS temp location is not writable here.
    monkeypatch.setattr(curator,'TemporaryDirectory',functools.partial(tempfile.TemporaryDirectory,dir=staging))
    tags_path=stores/'tags.json';discovery_path=stores/'discovered.json'
    # These flat paths cannot match data/user/defaults catalog enrollment layout.
    assert tags_path.parent.name!='user' and tags_path.parent.parent.name!='data'
    tags=TagDatabase(tags_path);hat=tags.add_known_tag('hat',category='uncategorized');shirt=tags.add_known_tag('black shirt',category='uncategorized');tags.save()
    discovery=DiscoveryRegistry(discovery_path);discovery.observe('hat');discovery.observe('synthetic unreviewed discovery');discovery.save()
    rows=[{'id':key,'name':name} for key,name in [('uncategorized','Synthetic unreviewed'),('clothing_accessories','Synthetic accessories'),('clothing_tops','Synthetic tops')]]
    (defaults/'categories.json').write_text(json.dumps({'schema_version':1,'categories':rows}),encoding='utf-8')
    for name in ('foundation_tags.json','community_tags.json','promoted_tags.json'):
        (defaults/name).write_text('{"tags": []}\n',encoding='utf-8')
    category_path=stores/'categories.json';category_path.write_text('{"schema_version": 1, "categories": []}\n',encoding='utf-8')
    sentinel=tmp_path/'synthetic-image-facing-sentinel.json';sentinel.write_text('{"synthetic": "not an image library"}\n',encoding='utf-8')
    for name,value in [('DEFAULTS_DIR',defaults),('CATEGORIES_PATH',category_path),('DISCOVERED_TAGS_PATH',discovery_path)]:monkeypatch.setattr(ui,name,value)
    operations=[];active=[]
    def begin(owner,message):
        if active:return False,NS(message=active[0])
        active.append(message);operations.append(('begin',owner,message));return True,None
    def finish(owner):operations.append(('finish',owner));active.clear()
    state=NS(knowledge=tags,events=EventBus(),begin_long_operation=begin,finish_long_operation=finish)
    w=ui.SystemKnowledgeMaintenanceWidget(state);pool=QThreadPool(w);pool.setMaxThreadCount(1);w.pool=pool
    qt_test_scope.show(w,size=(1100,720));changed=[];w.knowledge_changed.connect(lambda:changed.append(True))
    failures=[];monkeypatch.setattr(ui.QMessageBox,'critical',lambda *a,**kw:failures.append(tuple(str(x) for x in a[1:])))
    paths=(tags_path,discovery_path,category_path,sentinel,*[defaults/n for n in ('categories.json','foundation_tags.json','community_tags.json','promoted_tags.json')])
    before={p:p.read_bytes() for p in paths}
    o=NS(w=w,pool=pool,state=state,hat=hat,shirt=shirt,tags_path=tags_path,discovery_path=discovery_path,defaults=defaults,paths=paths,before=before,failures=failures,changed=changed,operations=operations,scope=qt_test_scope,root=tmp_path)
    yield o
    # All worker handles are owned by this fixture;finish them before Qt teardown.
    assert pool.waitForDone(10000),'Owned synthetic maintenance worker did not drain'
    qt_test_scope.settle(3)
    assert w._task is None and not active and not enrollment
    for p in paths[2:]:
        if getattr(o,'changed_authority',None)!=p:assert p.read_bytes()==before[p]
    w.close();delete(w)


def scan(o):
    QTest.mouseClick(o.w.scan_button,Qt.LeftButton)
    wait_for(lambda:o.w._task is None)
    assert o.w._report is not None and 'Nothing has been applied' in o.w.status.text() and not o.failures,(o.operations,o.w.status.text(),o.failures)


def visible_status(o):
    footer=o.w._status_footer_bindings[0].footer
    assert footer is not None
    # The original QLabel is relocated into collapsed Details. Its text alone
    # does not prove the user can see the current status in the footer summary.
    wait_for(lambda:o.w.status.text() in footer.context_summary.completeText())
    assert footer.context_summary.isVisible()


def drive_review(o,action):
    """Use the visible Review button and original exec,then visible modal controls."""
    from qt_app.knowledge_maintenance import KnowledgeSafeFixReviewDialog
    seen=[];errors=[]
    def inside():
        dialogs=[d for d in o.w.findChildren(KnowledgeSafeFixReviewDialog) if d.isVisible()]
        try:
            assert len(dialogs)==1;d=dialogs[0];seen.append(True);action(d)
        except BaseException:
            errors.append(traceback.format_exc())
        finally:
            if dialogs and isValid(dialogs[0]) and dialogs[0].isVisible():
                d=dialogs[0]
                if errors:
                    # Cleanup only failed synthetic reading actors after their work.
                    for child in d.findChildren(QDialog):
                        if child.property('collectigenLearningLibraryOwner') or child.property('collectigenLearningSearchOwner'):
                            wait_for(lambda:not isValid(child) or getattr(child,'_task',None) is None)
                            if isValid(child):delete(child)
                d.reject()
    QTimer.singleShot(0,inside);QTest.mouseClick(o.w.review_button,Qt.LeftButton)
    assert seen and not errors,'\n'.join(errors)


def checkbox(d,kind,value):
    item=next(d.tree.topLevelItem(i) for i in range(d.tree.topLevelItemCount()) if d.tree.topLevelItem(i).data(0,Qt.UserRole)==(kind,value))
    d.tree.scrollToItem(item);rect=d.tree.visualItemRect(item)
    QTest.mouseClick(d.tree.viewport(),Qt.LeftButton,Qt.NoModifier,QPoint(rect.left()+10,rect.center().y()))


def manifests(o):
    return list((o.tags_path.parent/'backups'/'system-knowledge-curation').glob('*/recovery.json'))


def assert_saved_subset(o):
    from core.tag_database import TagDatabase
    from core.discovery_registry import DiscoveryRegistry
    wait_for(lambda:o.w._task is None)
    saved=TagDatabase(o.tags_path);discovery=DiscoveryRegistry(o.discovery_path)
    assert saved.tags[o.hat.id].category=='clothing_accessories'
    assert saved.tags[o.shirt.id].category=='uncategorized'
    assert 'hat' not in discovery.items and 'synthetic unreviewed discovery' in discovery.items
    assert o.changed==[True] and o.w.status.text().startswith('Saved 1 SDXL Tag record(s)')
    paths=manifests(o);assert len(paths)==1;payload=json.loads(paths[0].read_bytes());assert payload['status']=='complete' and len(payload['files'])==2
    assert str(paths[0].parent) in o.w.status.text() and 'Verified recovery' in o.w.status.text()
    for entry in payload['files']:
        target=Path(entry['target']);assert target.resolve().is_relative_to(o.root.resolve())
        assert (paths[0].parent/entry['backup']).read_bytes()==o.before[target]
    assert not o.failures and o.w._report is None
    assert o.w.report_tree.topLevelItemCount()==0,'Consumed report rows must not remain after Saved'
    visible_status(o)


def test_visible_scan_is_read_only_and_original_report_has_exact_synthetic_proposals(connected):
    o=connected;scan(o)
    visible_status(o)
    assert {c.tag_id for c in o.w._report.changes if c.tag_id}=={o.hat.id,o.shirt.id}
    assert o.w._report.discovery_names==['hat']
    assert all(p.read_bytes()==b for p,b in o.before.items()) and not manifests(o)
    assert len(o.operations)==2 and o.w.review_button.isEnabled()


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_checked_review_reaches_real_synthetic_saved_and_verified_backup(connected,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=connected;apply_theme(o.scope.app,theme);group=theme+'-safe-fix-connected'
    capture(o.w,group,'01_controller');scan(o);capture(o.w,group,'02_scanned')
    def choose(d):
        capture(d,group,'03_original_review');checkbox(d,'tag',o.shirt.id)
        assert d.selected_tag_ids()=={o.hat.id};capture(d,group,'04_checked_subset')
        QTest.mouseClick(d.apply_button,Qt.LeftButton)
    drive_review(o,choose);assert_saved_subset(o);capture(o.w,group,'05_saved_recovery')


def test_visible_cancel_does_not_request_apply_or_backup(connected):
    o=connected;scan(o)
    drive_review(o,lambda d:QTest.mouseClick(next(b for b in d.findChildren(QPushButton) if b.text()=='Cancel'),Qt.LeftButton))
    assert len(o.operations)==2 and not o.changed and not manifests(o)
    assert all(p.read_bytes()==b for p,b in o.before.items())


@pytest.mark.parametrize('source',['tags','discovery','guard'])
def test_connected_apply_refuses_changed_saved_authority_without_false_saved(connected,source,guided_source_font):
    from qt_app.theme import apply_theme
    o=connected;scan(o)
    target={'tags':o.tags_path,'discovery':o.discovery_path,'guard':o.defaults/'foundation_tags.json'}[source]
    target.write_bytes(target.read_bytes()+b' \n');o.changed_authority=target
    expected={p:p.read_bytes() for p in o.paths}
    drive_review(o,lambda d:QTest.mouseClick(d.apply_button,Qt.LeftButton))
    wait_for(lambda:o.w._task is None)
    assert 'no longer current' in o.w.status.text() and o.w._report is None
    assert not o.changed and not o.failures and not manifests(o)
    assert all(p.read_bytes()==b for p,b in expected.items())
    visible_status(o)
    if source=='tags':apply_theme(o.scope.app,'dark');capture(o.w,'dark-safe-fix-connected-error','stale_source')


@pytest.mark.parametrize('fault',['discovery','completion-record'])
def test_connected_failure_restores_exact_stores_and_never_claims_saved(connected,monkeypatch,fault,guided_source_font):
    from core import knowledge_curator as curator
    from qt_app.theme import apply_theme
    o=connected;scan(o);original=curator._atomic_json;injected=[]
    def fail(path,payload):
        path=Path(path);assert path.resolve().is_relative_to(o.root.resolve())
        matches=(path==o.discovery_path and 'discovered_tags' in payload) if fault=='discovery' else (path.name=='recovery.json' and payload.get('status')=='complete')
        if matches and not injected:injected.append(True);raise OSError('Synthetic connected '+fault+' failure')
        return original(path,payload)
    monkeypatch.setattr(curator,'_atomic_json',fail)
    drive_review(o,lambda d:QTest.mouseClick(d.apply_button,Qt.LeftButton));wait_for(lambda:o.w._task is None)
    assert injected and all(p.read_bytes()==b for p,b in o.before.items())
    receipts=manifests(o);assert len(receipts)==1 and json.loads(receipts[0].read_bytes())['status']=='restored'
    assert not o.changed and o.failures and 'maintenance stopped' in o.w.status.text() and not o.w.status.text().startswith('Saved')
    assert o.w._report is None and o.w.review_button.isEnabled()
    visible_status(o)
    apply_theme(o.scope.app,'dark');capture(o.w,'dark-safe-fix-connected-error',fault+'_restored')


def test_exact_guide_dirty_notes_hold_connected_apply_until_explicit_retry(connected,library,monkeypatch,guided_source_font):
    from qt_app.theme import apply_theme
    o=connected;apply_theme(o.scope.app,'dark');scan(o)
    def choose(d):
        checkbox(d,'tag',o.shirt.id);guide,lib=read(d,library)
        assert lib._current.topic.topic_id=='learning:safe-fix-review'
        lib._reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic connected safe-fix note')
        monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
        QTest.mouseClick(d.apply_button,Qt.LeftButton)
        assert d.isVisible() and lib._note_dirty() and not o.changed and len(o.operations)==2
        assert all(p.read_bytes()==b for p,b in o.before.items())
        capture(lib,'dark-safe-fix-connected-notes','01_independent_dirty_note')
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty());lib.close();guide.close()
        assert len(o.operations)==2 and not o.changed
        capture(d,'dark-safe-fix-connected-notes','02_retained_subset_after_reading')
        QTest.mouseClick(d.apply_button,Qt.LeftButton)
    drive_review(o,choose);assert_saved_subset(o);capture(o.w,'dark-safe-fix-connected-notes','03_explicit_saved')


def test_saved_recovery_details_and_followup_empty_scan_use_visible_controls(connected,guided_source_font):
    from qt_app.theme import apply_theme
    o=connected;apply_theme(o.scope.app,'dark');scan(o)
    drive_review(o,lambda d:QTest.mouseClick(d.apply_button,Qt.LeftButton))
    wait_for(lambda:o.w._task is None);visible_status(o)
    assert o.w.status.text().startswith('Saved 2 SDXL Tag record(s)') and o.changed==[True]
    assert o.w.report_tree.topLevelItemCount()==0
    receipts=manifests(o);assert len(receipts)==1 and json.loads(receipts[0].read_bytes())['status']=='complete'
    footer=o.w._status_footer_bindings[0].footer;assert footer.details_button.isVisible()
    QTest.mouseClick(footer.details_button,Qt.LeftButton);wait_for(o.w.status.isVisible)
    assert str(receipts[0].parent) in o.w.status.text() and 'Verified recovery' in o.w.status.text()
    capture(o.w,'dark-safe-fix-connected-followup','01_saved_details')
    QTest.mouseClick(footer.details_button,Qt.LeftButton)
    before={p:p.read_bytes() for p in o.paths};QTest.mouseClick(o.w.scan_button,Qt.LeftButton);wait_for(lambda:o.w._task is None)
    visible_status(o)
    assert 'no deterministic safe fixes' in o.w.status.text() and not o.w.review_button.isEnabled()
    assert o.w._report is not None and not o.w._report.changes and not o.w._report.discovery_names
    assert all(p.read_bytes()==b for p,b in before.items()) and manifests(o)==receipts
    capture(o.w,'dark-safe-fix-connected-followup','02_no_fixes_after_rescan')


@pytest.mark.parametrize('phase,theme',[('scan','dark'),('apply','light')])
def test_original_delayed_worker_publishes_phase_and_keeps_ui_responsive(connected,monkeypatch,phase,theme,guided_source_font):
    from threading import Event
    from core.knowledge_curator import KnowledgeCurator
    from qt_app.theme import apply_theme
    o=connected;apply_theme(o.scope.app,theme);entered,release=Event(),Event();ticks=[]
    method='preview' if phase=='scan' else 'apply_reviewed';original=getattr(KnowledgeCurator,method)
    def held(self,*a,**kw):
        entered.set();assert release.wait(15),'Owned controlled worker release timed out'
        return original(self,*a,**kw)
    if phase=='apply':scan(o)
    monkeypatch.setattr(KnowledgeCurator,method,held)
    try:
        if phase=='scan':QTest.mouseClick(o.w.scan_button,Qt.LeftButton)
        else:drive_review(o,lambda d:QTest.mouseClick(d.apply_button,Qt.LeftButton))
        wait_for(entered.is_set);visible_status(o)
        assert o.w._task is not None and o.pool.activeThreadCount()==1
        assert all(not b.isEnabled() for b in (o.w.scan_button,o.w.review_button,o.w.return_button))
        assert ('Scanning' if phase=='scan' else 'Applying checked fixes') in o.w.status.text()
        QTimer.singleShot(0,lambda:ticks.append(True));wait_for(lambda:bool(ticks))
        assert all(p.read_bytes()==b for p,b in o.before.items())
        capture(o.w,theme+'-safe-fix-connected-progress',phase+'_held')
    finally:
        release.set();wait_for(lambda:o.w._task is None)
    assert not o.failures
    if phase=='scan':assert o.w._report is not None and not manifests(o)
    else:assert o.w.status.text().startswith('Saved 2 SDXL Tag record(s)') and o.changed==[True]
