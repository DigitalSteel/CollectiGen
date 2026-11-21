"""Supplied relationship-plan consent only;no relationship transaction executes."""
from dataclasses import replace
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QWidget

from core.relationship_batch import RelationshipBatchPlan,RelationshipBatchRow,RelationshipBatchService
from test_learning_evaluation_completion_ui import Reading
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.fixture
def preview(qt_test_scope,monkeypatch):
    from qt_app.relationship_workbench import RelationshipBatchPreviewDialog
    def forbidden(*a,**k):pytest.fail('Actual relationship apply/Undo is forbidden')
    monkeypatch.setattr(RelationshipBatchService,'apply',forbidden)
    monkeypatch.setattr(RelationshipBatchService,'undo',forbidden)
    parent=QWidget();parent.knowledge=object();parent.categories=object();parent.characters=object();parent.batch=NS(apply=forbidden)
    rows=tuple(RelationshipBatchRow(f'tag-{n}',f'Synthetic Tag {n}','No broader Tag','Synthetic broader Tag') for n in range(420))
    plan=RelationshipBatchPlan('synthetic','Review a synthetic broader Tag batch',rows,{'nested':{'preserve':True}})
    d=RelationshipBatchPreviewDialog(plan,parent);finished=[];d.finished.connect(finished.append)
    qt_test_scope.show(d,size=(940,620));readers=[]
    o=NS(d=d,parent=parent,plan=plan,finished=finished,readers=readers,scope=qt_test_scope)
    yield o
    for r in readers:r.refuse=False;r.close()
    QDialog.done(d,QDialog.Rejected);parent.close()


def read(o,marker='collectigenLearningLibraryOwner'):
    r=Reading(o.d,marker);o.readers.append(r);return r


def request(o,route):
    d=o.d
    if route=='apply':QTest.mouseClick(d.apply_button,Qt.LeftButton)
    elif route=='cancel':QTest.mouseClick(d.cancel_button,Qt.LeftButton)
    elif route=='escape':QTest.keyClick(d,Qt.Key_Escape)
    elif route=='close':d.close()
    elif route=='other':d.done(72)
    else:getattr(d,route)()


@pytest.mark.parametrize('route',['apply','cancel','escape','close','other','accept','reject'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_all_result_routes_preserve_refused_reading_and_require_fresh_choice(preview,route,marker):
    o=preview;r=read(o,marker);before=o.d.model.loaded_count
    request(o,route);assert not o.finished and r.isVisible() and o.d.model.loaded_count==before
    assert 'will not replay' in o.d.reading_status.text()
    r.refuse=False;r.close();assert not o.finished
    request(o,route)
    expected=1 if route in ('apply','accept') else 72 if route=='other' else 0
    assert o.finished==[expected] and o.d.plan is o.plan and o.plan.payload=={'nested':{'preserve':True}}


def test_cancel_is_default_and_no_changed_plan_cannot_accept(preview):
    o=preview;d=o.d
    assert d.cancel_button.isDefault() and not d.apply_button.isDefault() and not d.apply_button.autoDefault()
    d.plan=replace(o.plan,rows=(replace(o.plan.rows[0],outcome='unchanged'),))
    d.accept();assert not o.finished and not d.apply_button.isEnabled()
    d.reject();assert o.finished==[0]


def test_default_return_cancels_only_after_reading_settles(preview):
    o=preview;r=read(o)
    QTest.keyClick(o.d,Qt.Key_Return);assert not o.finished and r.isVisible()
    r.refuse=False;r.close();assert not o.finished
    QTest.keyClick(o.d,Qt.Key_Return);assert o.finished==[0]


def test_original_plan_without_changed_rows_cannot_accept(preview):
    from qt_app.relationship_workbench import RelationshipBatchPreviewDialog
    o=preview;plan=replace(o.plan,rows=(replace(o.plan.rows[0],outcome='unchanged'),))
    d=RelationshipBatchPreviewDialog(plan,o.parent);finished=[];d.finished.connect(finished.append)
    o.scope.show(d,size=(940,620))
    try:
        assert not d.apply_button.isEnabled()
        d.accept();d.done(QDialog.Accepted);assert not finished
        d.reject();assert finished==[0]
    finally:QDialog.done(d,QDialog.Rejected)


@pytest.mark.parametrize('change',['plan','payload','knowledge','categories','characters','batch','apply','parent','model'])
def test_apply_cannot_accept_changed_original_plan_or_owner(preview,change):
    o=preview;d=o.d
    if change=='plan':d.plan=replace(o.plan,title='Other supplied plan')
    elif change=='payload':o.plan.payload['nested']['preserve']=False
    elif change=='apply':o.parent.batch.apply=lambda *a:pytest.fail('Rebound writer')
    elif change=='parent':
        o.replacement_parent=QWidget();d.setParent(o.replacement_parent)
    elif change=='model':d.model=NS(loaded_count=0,total_count=0)
    else:setattr(o.parent,change,object())
    d.accept();assert not o.finished and not d.apply_button.isEnabled()
    assert 'changed' in d.reading_status.text()
    # Cancel remains available after a stale original scope.
    d.reject();assert o.finished==[0]


@pytest.mark.parametrize('change',['plan','payload','source','new-reader','hidden-reader','counts'])
def test_change_during_reading_abandons_apply_without_rolling_back(preview,change):
    o=preview;r=read(o);r.refuse=False;original=r.closeEvent
    def close(event):
        if change=='plan':o.d.plan=replace(o.plan,title='Child changed plan')
        elif change=='payload':o.plan.payload['nested']['preserve']=False
        elif change=='source':o.parent.knowledge=object()
        elif change=='counts':o.d.model.fetch_more()
        else:
            new=read(o)
            if change=='hidden-reader':new.refuse=False;new.close()
        original(event)
    r.closeEvent=close;o.d.accept();assert not o.finished
    if change=='payload':assert not o.plan.payload['nested']['preserve']
    if change=='counts':assert o.d.model.loaded_count==400


def test_load_more_is_guarded_and_never_replays_after_reading(preview):
    o=preview;d=o.d;r=read(o)
    QTest.mouseClick(d.more_button,Qt.LeftButton);assert d.model.loaded_count==200 and r.isVisible()
    r.refuse=False;r.close();assert d.model.loaded_count==200
    QTest.mouseClick(d.more_button,Qt.LeftButton);assert d.model.loaded_count==400
    assert not d.reading_status.isVisible()
    QTest.mouseClick(d.more_button,Qt.LeftButton);assert d.model.loaded_count==420 and not d.more_button.isVisible()
    assert not o.finished and d.plan is o.plan


def test_reading_completion_cannot_reenter_result_or_load_more(preview):
    o=preview;r=read(o);r.refuse=False;original=r.closeEvent
    def close(event):
        o.d.accept();o.d.reject();o.d.done(72);o.d._load_more_preview();original(event)
    r.closeEvent=close;o.d.accept()
    assert o.finished==[1] and o.d.model.loaded_count==200


def test_reading_error_keeps_preview_and_retains_diagnostic(preview,monkeypatch):
    import qt_app.learning_help_search as helper
    def fail(*a):raise OSError('Synthetic reading settlement failure')
    monkeypatch.setattr(helper,'close_learning_libraries',fail)
    o=preview;o.d.accept();assert not o.finished and o.d._preview_errors==['Synthetic reading settlement failure']
    assert o.d.plan is o.plan and o.plan.payload['nested']['preserve']


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_preview_reading_hold_and_deliberate_accept(preview,guided_source_font,theme):
    from qt_app.theme import apply_theme
    o=preview;d=o.d;apply_theme(o.scope.app,theme);group=theme+'-relationship-preview'
    o.scope.settle();capture(d,group,'01_exact_preview')
    r=read(o);QTest.mouseClick(d.apply_button,Qt.LeftButton);o.scope.settle();capture(d,group,'02_reading_hold')
    assert not o.finished and r.isVisible()
    r.refuse=False;r.close();assert not o.finished
    QTest.mouseClick(d.more_button,Qt.LeftButton);o.scope.settle();capture(d,group,'03_more_original_outcomes')
    assert not d.reading_status.isVisible()
    QTest.mouseClick(d.apply_button,Qt.LeftButton);assert o.finished==[1] and d.plan is o.plan
