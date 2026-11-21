"""Readable import options with supplied metadata; no import/source/receipt IO."""
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
import copy
import pytest
from PySide6.QtCore import Qt,QRect
from PySide6.QtTest import QTest
from core.model_import_plan import ImportPlan,ImportStep,ImportReview,StepResult
from tests.test_learning_model_import_review_ui import actor
from test_learning_focused_help_ui import capture


@contextmanager
def review(scope,tmp,m,theme):
    with actor(scope,tmp,m,theme=theme) as o:
        d=o.d;m.setattr(d,'_organization_status',lambda:True)  # Layout only,no real readiness.
        d._inventory=SimpleNamespace(model_root='synthetic source');d._source_binding={'synthetic':'binding'}
        for i in range(3):
            d.add_import_choice(dict(kind='acquisition',role='checkpoint',family='synthetic',media_type='Images',
                plan=dict(destination=str(tmp/f'synthetic-{i}.safetensors'),sha256=str(i)*64,size=1)))
        d.prepare_fast.setChecked(True)
        steps=tuple(ImportStep('synthetic-'+str(i),'acquisition',(),{},dict(destination=str(tmp/f'synthetic-{i}.safetensors'),size=1)) for i in range(3))
        plan=ImportPlan(copy.deepcopy(d._source_binding),'synthetic-token',steps)
        supplied=ImportReview('synthetic-review',plan,tuple(StepResult(s.step_id,'ready',message='Supplied metadata;no file read') for s in steps),'synthetic-fingerprint')
        d._reviewed(supplied);d._update_actions();d.choices.setCurrentItem(d.choices.topLevelItem(2));d.steps.setCurrentItem(d.steps.topLevelItem(1));scope.settle(2)
        yield o


def draft(d):
    return (copy.deepcopy(d._choices),d._review,d._plan,d.choices.currentItem().data(0,Qt.UserRole),
        d.steps.currentItem().data(0,Qt.UserRole),d.prepare_fast.isChecked(),d.organize.isChecked(),d.share_fast.isChecked())


def readable(d):
    metrics={}
    for name,table in [('choices',d.choices),('steps',d.steps)]:
        row=table.sizeHintForRow(0);height=table.viewport().height();metrics[name]=(height,row)
        assert row>0 and height>=3*row,metrics
    assert d.height()<=1000 and d.help_button.isVisible() and d.close_button.isVisible()
    for widget in [d.help_button,d.close_button,d.apply_plan,d.status]:
        assert d.rect().contains(widget.geometry() if widget.parentWidget() is d else widget.rect().translated(widget.mapTo(d,widget.rect().topLeft())))
    return metrics


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_options_details_help_and_return_keep_readable_tables(qt_test_scope,tmp_path,monkeypatch,theme):
    with review(qt_test_scope,tmp_path,monkeypatch,theme) as o:
        d=o.d;before=draft(d);group=theme+'-import-viewport'
        QTest.mouseClick(d.optional_toggle,Qt.LeftButton);qt_test_scope.settle(2)
        assert d.optional_panel.isVisible();readable(d);capture(d,group,'01_expanded_options')
        QTest.mouseClick(d.show_exact_details,Qt.LeftButton);qt_test_scope.settle(2)
        assert d.exact_panel.isVisible();readable(d);capture(d,group,'02_exact_details')
        QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
        assert guide.windowTitle()==d.windowTitle()+' Help';guide.close();assert draft(d)==before
        QTest.mouseClick(d.show_exact_details,Qt.LeftButton);QTest.mouseClick(d.optional_toggle,Qt.LeftButton);qt_test_scope.settle(2)
        assert not d.exact_panel.isVisible() and not d.optional_panel.isVisible();readable(d);assert draft(d)==before
        capture(d,group,'03_collapsed_return')


@pytest.mark.parametrize('theme',['dark','light'])
def test_splitter_cannot_collapse_either_review_table(qt_test_scope,tmp_path,monkeypatch,theme):
    with review(qt_test_scope,tmp_path,monkeypatch,theme) as o:
        d=o.d;before=draft(d);QTest.mouseClick(d.optional_toggle,Qt.LeftButton)
        for sizes in [[0,10000],[10000,0]]:
            d.splitter.setSizes(sizes);qt_test_scope.settle(2);readable(d);assert draft(d)==before
        capture(d,theme+'-import-splitter','01_bounded_splitter')


def test_queued_position_adjustment_respects_close(qt_test_scope,tmp_path,monkeypatch):
    import sys
    errors=[];monkeypatch.setattr(sys,'excepthook',lambda kind,value,tb:errors.append((kind.__name__,str(value))))
    with review(qt_test_scope,tmp_path,monkeypatch,'dark') as o:
        d=o.d;d.optional_toggle.setChecked(True);d.reject();qt_test_scope.settle(3)
        assert not d.isVisible() and d._closed and not errors


def test_position_uses_complete_window_frame_when_widget_geometry_lags():
    from qt_app.model_import_plan_dialog import ModelImportPlanDialog
    moved=[]
    facade=SimpleNamespace(isVisible=lambda:True,layout=lambda:SimpleNamespace(activate=lambda:None),
        screen=lambda:SimpleNamespace(availableGeometry=lambda:QRect(0,0,1920,1032)),
        frameGeometry=lambda:QRect(340,281,1220,847),
        windowHandle=lambda:SimpleNamespace(frameGeometry=lambda:QRect(340,281,1220,873)),
        move=lambda x,y:moved.append((x,y)))
    ModelImportPlanDialog._keep_review_on_screen(facade)
    assert moved==[(340,159)]  # Complete decorated frame ends at work-area bottom.
