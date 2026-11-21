"""Guided Review reading/intent source components; no real image or history IO."""
from pathlib import Path
from types import SimpleNamespace
import json
import pytest
from PySide6.QtCore import QSignalBlocker,Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QMessageBox,QPushButton,QTreeWidgetItem
from shiboken6 import isValid
from qt_app import guided_review_dialog as owner
from test_learning_guided_review_completion_ui import actor,task_actor,guided_source_font
from test_learning_setup_export_review_ui import Reading
from test_learning_focused_help_ui import library,capture,wait_for
from test_learning_setup_export_review_ui import read,scroll


def memory_entry(o,monkeypatch):
    calls=[]
    entry=SimpleNamespace(image=Path('memory-guided-image'),topic_id='character',fingerprint='memory',
        candidates=(SimpleNamespace(value='Memory proposal'),))
    o.d.entries=[entry];o.d.position=0
    monkeypatch.setattr(o.d,'_show_current',lambda:calls.append('render'))
    choice=QTreeWidgetItem(('Memory Known Value','Synthetic only'))
    choice.setData(0,Qt.UserRole,('tag','memory-tag','Memory Known Value','Synthetic only'))
    o.d.choice_results.addTopLevelItem(choice);o.d.choice_results.setCurrentItem(choice)
    candidate=QTreeWidgetItem(('Memory proposal','Synthetic only','Not scored'))
    candidate.setData(0,Qt.UserRole,0);o.d.candidates.addTopLevelItem(candidate);o.d.candidates.setCurrentItem(candidate)
    o.state.dataset.images=[entry.image]
    o.d._history_target=((entry.image,),'memory-operation')
    o.d._history_opener=lambda *args:(calls.append('history') or object())
    o.d._history_operation_factory=lambda *args:(calls.append('reserve') or SimpleNamespace(operation_id='memory-operation'))
    o.service.preview_conflicts=lambda *args:(calls.append('preview') or ['Memory conflict'])
    o.d.edit_image_data.connect(lambda *args:calls.append('editor'))
    o.d.open_dataset_image.connect(lambda *args:calls.append('dataset'))
    return entry,calls


def invoke(d,route):
    if route=='topic':d.topic.setCurrentIndex(1)
    elif route=='scope':d.scope.setCurrentIndex(1)
    elif route=='deferred':d.include_deferred.setChecked(True)
    elif route=='next':d.move_current(1)
    elif route=='apply':d.apply_selected()
    elif route=='role':d.apply_character_role()
    elif route=='absence':d.confirm_absent()
    elif route=='reject-proposal':d.reject_proposed()
    elif route=='defer':d.defer_current()
    elif route=='queue':d.start_scan()
    elif route=='editor':d.open_editor()
    elif route=='dataset':d.open_dataset()
    elif route=='history':d.undo_last()
    elif route=='cancel':d.cancel_scan()
    else:d.request_close()


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('route',['topic','scope','deferred','next','apply','role','absence','reject-proposal','defer','queue','editor','dataset','history','cancel','close'])
def test_reading_refusal_precedes_every_intent(qt_test_scope,monkeypatch,marker,route):
    with actor(qt_test_scope,monkeypatch) as o:
        entry,calls=memory_entry(o,monkeypatch)
        monkeypatch.setattr(owner.QMessageBox,'question',lambda *a,**kw:pytest.fail('No confirmation before reading'))
        before=(o.d.topic.currentIndex(),o.d.scope.currentIndex(),o.d.include_deferred.isChecked(),o.d._history_target)
        if route in ['cancel','close']:o.d._scan_task=SimpleNamespace(cancel=lambda:calls.append('cancel'))
        r=Reading(o.d,marker);invoke(o.d,route)
        assert not calls and not o.calls and not o.results and not o.d._close_requested
        assert o.d.entries==[entry] and o.d.position==0
        assert (o.d.topic.currentIndex(),o.d.scope.currentIndex(),o.d.include_deferred.isChecked(),o.d._history_target)==before
        assert r.isVisible() and 'choose this action again' in o.d.status.text()


@pytest.mark.parametrize('change',['state','service','entry','history','task','choice','reentrant'])
def test_reading_return_rechecks_original_context_and_reentrance(qt_test_scope,monkeypatch,change):
    from qt_app import learning_help_search as helper
    with actor(qt_test_scope,monkeypatch) as o:
        entry,calls=memory_entry(o,monkeypatch);a=task_actor(o,kind='queue')
        o.service.build_queue=lambda *a,**kw:pytest.fail('No actual queue')
        def settle(_):
            if change=='state':o.d.state=object()
            elif change=='service':o.d.service=object()
            elif change=='entry':o.d.entries=[]
            elif change=='history':o.d._history_target=(('changed',),'changed')
            elif change=='task':o.d._scan_task=SimpleNamespace(cancel=lambda:None)
            elif change=='choice':o.d.choice_results.clear()
            else:o.d.confirm_absent();o.d.accept()
            return True
        with monkeypatch.context() as m:
            m.setattr(helper,'close_learning_libraries',settle);o.d.start_scan()
        assert not o.results and len(a.queued)==(change=='reentrant')
        assert not calls
        o.d.state=o.state;o.d.service=o.service


@pytest.mark.parametrize('phase',['confirmation-context','confirmation-reading','factory-reading'])
def test_late_reading_or_changed_confirmation_never_launches_decision(qt_test_scope,monkeypatch,phase):
    with actor(qt_test_scope,monkeypatch) as o:
        entry,calls=memory_entry(o,monkeypatch);a=task_actor(o)
        def question(*args,**kw):
            if phase=='confirmation-context':
                with QSignalBlocker(o.d.topic):o.d.topic.setCurrentIndex(1)
            elif phase=='confirmation-reading':Reading(o.d,'collectigenLearningLibraryOwner')
            return owner.QMessageBox.Yes
        monkeypatch.setattr(owner.QMessageBox,'question',question)
        operation=SimpleNamespace(operation_id='memory-operation')
        def reserve(*args):
            calls.append('reserve')
            if phase=='factory-reading':Reading(o.d,'collectigenLearningSearchOwner')
            return operation
        o.d._history_operation_factory=reserve
        o.d.confirm_absent()
        assert not a.queued and not o.results
        assert calls==(['reserve'] if phase=='factory-reading' else [])
        if phase=='factory-reading':assert o.d._guided_operation_returns[-1]==(entry,operation)


@pytest.mark.parametrize('kind',['topic','scope','deferred'])
def test_settled_queue_configuration_changes_only_deliberately(qt_test_scope,monkeypatch,kind):
    with actor(qt_test_scope,monkeypatch) as o:
        entry,calls=memory_entry(o,monkeypatch);r=Reading(o.d,'collectigenLearningLibraryOwner')
        invoke(o.d,kind);assert o.d.entries==[entry] and not calls
        r.refuse=False;r.close();qt_test_scope.settle()
        assert o.d.entries==[entry] and not calls
        invoke(o.d,kind);assert not o.d.entries and calls==['render']


def test_history_raw_return_survives_late_context_change(qt_test_scope,monkeypatch):
    with actor(qt_test_scope,monkeypatch) as o:
        entry,calls=memory_entry(o,monkeypatch);opened=object()
        def history(images,operation_id):o.d.service=object();return opened
        o.d._history_opener=history;o.d.undo_last()
        assert not o.results and o.d._guided_history_returns==[((entry.image,),'memory-operation',opened)]
        o.d.service=o.service


def test_visible_absence_confirmation_reserves_once_after_reading(qt_test_scope,monkeypatch):
    with actor(qt_test_scope,monkeypatch) as o:
        entry,calls=memory_entry(o,monkeypatch);a=task_actor(o)
        a.raw.image=entry.image;a.raw.status='projection_failed';a.raw.error='Memory TXT unverified.'
        r=Reading(o.d,'collectigenLearningLibraryOwner');effects=[];questions=[]
        o.service.confirm_absent=lambda e,**kw:(effects.append((e,kw['history_operation'])) or a.raw)
        monkeypatch.setattr(owner.QMessageBox,'question',lambda *args,**kw:(questions.append(args[1]) or owner.QMessageBox.Yes))
        o.d.no_value.setEnabled(True);QTest.mouseClick(o.d.no_value,Qt.LeftButton)
        assert not questions and not a.queued
        r.refuse=False;r.close();qt_test_scope.settle();assert not a.queued
        QTest.mouseClick(o.d.no_value,Qt.LeftButton);assert len(questions)==1 and calls==['reserve'] and len(a.queued)==1
        a.queued[0].run();o.d._poll_guided_task()
        assert len(effects)==1 and o.d._last_result is a.raw and entry.image in o.d._held_images


def test_exact_help_guide_and_source_identity():
    from qt_app.help_content import section_help,GUIDED_TAG_REVIEW_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    corpus=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    topic=next(t for t in corpus['topics'] if t['topic_id']=='learning:guided-tag-review')
    assert topic['body']==section_help('guided-tag-review')==GUIDED_TAG_REVIEW_HELP
    assert topic['contexts']==['guided-tag-review'] and LEARNING_CONTEXT_TOPICS['guided-tag-review']==topic['topic_id']
    assert topic['review_state']=='reviewed-source' and topic['kind']=='decision-guide'
    assert all(term in topic['body'] for term in ['No Applicable Value','Reject Proposed','Defer','Image history restores Image Knowledge, not previous TXT bytes','Save Note','No old click is queued'])
    current=json.loads(Path('tests/fixtures/learning_shipped_identity_snapshot_current.json').read_bytes())
    assert current['topic_count']==90 and current['context_count']==83 and topic['topic_id'] in current['topic_ids']


def test_queue_scope_changed_during_reading_requires_new_intent(qt_test_scope,monkeypatch):
    from qt_app import learning_help_search as helper
    with actor(qt_test_scope,monkeypatch) as o:
        a=task_actor(o,kind='queue');o.state.dataset.images=[Path('memory-before')]
        def settle(_):o.state.dataset.images[:]=[Path('memory-after')];return True
        monkeypatch.setattr(helper,'close_learning_libraries',settle)
        o.d.start_scan();assert not a.queued and 'included images changed' in o.d.status.text()


def test_unavailable_actions_leave_independent_reading_alone(qt_test_scope,monkeypatch):
    from qt_app import learning_help_search as helper
    with actor(qt_test_scope,monkeypatch) as o:
        r=Reading(o.d,'collectigenLearningLibraryOwner')
        with monkeypatch.context() as m:
            m.setattr(helper,'close_learning_libraries',lambda _:pytest.fail('Unavailable action must not settle reading'))
            o.d.apply_selected();o.d.confirm_absent();o.d.open_editor();o.d.open_dataset();o.d.move_current(1)
            o.d._apply(lambda *a:pytest.fail('No decision'));o.d.cancel_scan()
            assert r.isVisible() and not o.results and not o.calls


@pytest.mark.parametrize('warnings',[[],['Memory conflict']])
def test_conflict_preview_cannot_bypass_new_reading(qt_test_scope,monkeypatch,warnings):
    with actor(qt_test_scope,monkeypatch) as o:
        entry,calls=memory_entry(o,monkeypatch);a=task_actor(o)
        def preview(*args):Reading(o.d,'collectigenLearningLibraryOwner');return warnings
        monkeypatch.setattr(owner.QMessageBox,'question',lambda *a,**kw:pytest.fail('Late reading must precede confirmation'))
        o.service.preview_conflicts=preview;o.d.apply_selected()
        assert not calls and not a.queued and not o.results


def test_settled_conflict_review_applies_one_exact_memory_choice(qt_test_scope,monkeypatch):
    with actor(qt_test_scope,monkeypatch) as o:
        entry,calls=memory_entry(o,monkeypatch);a=task_actor(o)
        a.raw.image=entry.image;a.raw.status='projection_failed';a.raw.error='Memory projection unverified.'
        effects=[];questions=[]
        o.service.apply_choice=lambda e,choice,**kw:(effects.append((e,choice.stable_id)) or a.raw)
        monkeypatch.setattr(owner.QMessageBox,'question',lambda *a,**kw:(questions.append(a[1]) or owner.QMessageBox.Yes))
        o.d.apply_selected();assert calls==['preview','reserve'] and len(a.queued)==1 and questions==['Review Tag Conflict']
        a.queued[0].run();o.d._poll_guided_task()
        assert effects==[(entry,'memory-tag')] and o.d._last_result is a.raw


@pytest.mark.parametrize('late',['reading','service'])
def test_legacy_memory_return_is_retained_and_not_replayed(qt_test_scope,monkeypatch,late):
    with actor(qt_test_scope,monkeypatch) as o:
        entry,calls=memory_entry(o,monkeypatch);a=task_actor(o);effects=[]
        o.d._history_operation_factory=None
        def effect(e):
            effects.append(e)
            if late=='reading':Reading(o.d,'collectigenLearningLibraryOwner')
            else:o.d.service=object()
            return a.raw
        o.d._apply(effect)
        assert effects==[entry] and o.d._guided_sync_returns==[(entry,a.raw)]
        assert entry.image in o.d._held_images and 'retained' in o.d.status.text()
        o.d.service=o.service;o.d._apply(effect)
        assert effects==[entry] and not a.queued


@pytest.mark.parametrize('raw',[object(),SimpleNamespace(operation_id='')])
def test_unconfirmed_history_return_is_retained_without_decision(qt_test_scope,monkeypatch,raw):
    with actor(qt_test_scope,monkeypatch) as o:
        entry,calls=memory_entry(o,monkeypatch);a=task_actor(o)
        monkeypatch.setattr(owner.QMessageBox,'warning',lambda *a,**kw:None)
        o.d._history_operation_factory=lambda *args:raw
        o.d._apply(lambda *a,**kw:pytest.fail('No effect for unconfirmed operation'))
        assert not a.queued and o.d._guided_operation_returns[-1]==(entry,raw)


@pytest.mark.parametrize('handoff',['editor','history'])
@pytest.mark.parametrize('late_reading',[False,True])
def test_settled_handoff_closes_once_only_without_late_reading(qt_test_scope,monkeypatch,handoff,late_reading):
    with actor(qt_test_scope,monkeypatch) as o:
        entry,calls=memory_entry(o,monkeypatch);o.d._held_images.add(entry.image)
        opened=object()
        def reading():
            if late_reading:Reading(o.d,'collectigenLearningLibraryOwner')
        if handoff=='editor':o.d.edit_image_data.connect(lambda *args:reading())
        else:
            def history(*args):calls.append('history');reading();return opened
            o.d._history_opener=history
        invoke(o.d,handoff)
        assert calls==[handoff] and bool(o.results)==(not late_reading)
        if handoff=='history':assert o.d._guided_history_returns[-1][2] is opened


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_f1_full_guide_library_find_and_return(qt_test_scope,monkeypatch,library,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme)
    with actor(qt_test_scope,monkeypatch) as o:
        qt_test_scope.show(o.d,size=(1800,1000));group=theme+'-guided-review-guide'
        before=(o.d.topic.currentIndex(),o.d.scope.currentIndex(),o.d.include_deferred.isChecked())
        capture(o.d,group,'01_header_help')
        o.d.activateWindow();o.d.topic.setFocus();wait_for(o.d.topic.hasFocus)
        QTest.keyClick(o.d.topic,Qt.Key_F1)
        wait_for(lambda:o.d.help_button._help_dialog is not None)
        guide=o.d.help_button._help_dialog;assert guide.windowTitle()=='Guided Tag Review Help'
        scroll(guide.guide,guide,group,'02_help_article');guide.close()
        guide,lib=read(o.d,library);assert lib._context=='guided-tag-review'
        r=lib._reader;scroll(r.guide,r,group,'03_library_article')
        QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'previous TXT bytes')
        QTest.keyClick(r.find_text,Qt.Key_Return);assert r.guide.textCursor().hasSelection()
        capture(r,group,'04_find_exact_recovery')
        QTest.mouseClick(next(b for b in r.findChildren(QPushButton) if 'Return' in b.text()),Qt.LeftButton)
        assert not r.isVisible();capture(lib,group,'05_return_to_library')
        lib.close();guide.close()
        assert (o.d.topic.currentIndex(),o.d.scope.currentIndex(),o.d.include_deferred.isChecked())==before
        assert not o.results and not o.calls and o.d._scan_task is None
        capture(o.d,group,'06_review_preserved')


@pytest.mark.parametrize('theme',['dark','light'])
def test_isolated_reading_note_holds_queue_until_deliberate_retry(qt_test_scope,monkeypatch,library,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme)
    with actor(qt_test_scope,monkeypatch) as o:
        qt_test_scope.show(o.d,size=(1800,1000));group=theme+'-guided-review-note'
        a=task_actor(o,kind='queue');o.state.dataset.images=[Path('memory-image')]
        o.service.build_queue=lambda *args,**kw:a.raw
        guide,lib=read(o.d,library);lib._reader.close()
        QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic guided decision reading note')
        monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
        QTest.mouseClick(o.d.build_queue,Qt.LeftButton)
        assert not a.queued and lib.isVisible() and lib._note_dirty()
        capture(lib,group,'01_note_holds_queue')
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
        wait_for(lambda:lib._task is None and not lib._note_dirty())
        assert library[0].note('learning:guided-tag-review')=='Synthetic guided decision reading note'
        qt_test_scope.settle();assert not a.queued
        lib.close();guide.close();capture(o.d,group,'02_deliberate_retry_ready')
        QTest.mouseClick(o.d.build_queue,Qt.LeftButton);assert len(a.queued)==1
        a.queued[0].run();o.d._poll_guided_task()
        assert o.d._queue_built and o.d._scan_task is None
        capture(o.d,group,'03_memory_queue_complete')
