"""Synthetic planning boundary; real tab builders, no relationship transactions."""
from types import MethodType
import pytest
from PySide6.QtWidgets import QWidget, QComboBox, QLineEdit, QDialog
from qt_app.relationship_workbench import _NamesMeaningTab, _ReusableDetailsTab, _CompatibilityTab
from test_learning_relationship_workbench_custody_ui import workbench, read

CASES=[(_NamesMeaningTab,'broader'),(_NamesMeaningTab,'meaning'),(_NamesMeaningTab,'remove_meaning'),
       (_ReusableDetailsTab,'reset'),(_ReusableDetailsTab,'remove'),(_ReusableDetailsTab,'set'),(_CompatibilityTab,'contrary')]

def actor(o, cls, action):
    tab=QWidget(o.d);tab.workbench=o.d;tab.plans=[];tab.targets=[]
    def combo(value):
        widget=QComboBox(tab);widget.addItem(value,value);return widget
    tab.action=combo(action);tab.target=combo('parent');tab.family=combo('family')
    tab.mode=combo('all');tab.context=combo('same_character');tab.label=QLineEdit('Synthetic set',tab)
    tab.choices=type('Choices',(),{'values':lambda self:()})()
    def targets():tab.targets.append(True);return ('one',)
    tab.target_ids=targets
    tab._build_plan_after_reading=MethodType(cls._build_plan_after_reading,tab)
    def planner(*args,**kwargs):
        tab.plans.append((args,kwargs));return o.plan
    for name in ('plan_set_broader_tag','plan_also_means','plan_reset_reusable_policy','plan_reusable_collection','plan_contrary_set'):
        setattr(o.service,name,planner)
    return tab

@pytest.mark.parametrize('cls,action',CASES)
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_refused_reading_precedes_real_builder_and_explicit_retry(workbench,cls,action,marker):
    o=workbench;tab=actor(o,cls,action);r=read(o,marker)
    cls._preview(tab)
    assert not tab.targets and not tab.plans and not o.cfg.dialogs and not o.cfg.calls
    r.refuse=False;r.close()
    assert not tab.plans and not o.cfg.calls
    cls._preview(tab)
    assert tab.targets==[True] and len(tab.plans)==1 and len(o.cfg.dialogs)==1
    assert o.cfg.calls==[('apply',o.plan)] and o.d.last_result is o.result

@pytest.mark.parametrize('change',['draft','planner','source','reader'])
def test_plan_builder_changes_abandon_before_consent(workbench,change):
    o=workbench;tab=actor(o,_NamesMeaningTab,'broader')
    def changed(*a,**k):
        tab.plans.append(True)
        if change=='draft':tab.label.setText('New choice')
        elif change=='planner':o.service.plan_also_means=lambda *a:None
        elif change=='source':o.parent.state=object()
        else:read(o)
        return o.plan
    o.service.plan_set_broader_tag=changed
    _NamesMeaningTab._preview(tab)
    assert tab.plans==[True] and not o.cfg.dialogs and not o.cfg.calls
    assert not o.d.changed and not o.d._workbench_busy

@pytest.mark.parametrize('change',['draft','planner'])
def test_consent_cannot_apply_stale_draft_or_planner(workbench,change):
    o=workbench;tab=actor(o,_NamesMeaningTab,'broader')
    def consent(dialog):
        if change=='draft':tab.target.addItem('New parent','new');tab.target.setCurrentIndex(1)
        else:o.service.plan_set_broader_tag=lambda *a:None
        return QDialog.Accepted
    o.cfg.on_consent=consent;_NamesMeaningTab._preview(tab)
    assert len(tab.plans)==1 and len(o.cfg.dialogs)==1 and not o.cfg.calls
    assert not o.d.changed and not o.d._workbench_returns


def test_reentrant_planner_and_close_cannot_replay_or_finish(workbench):
    o=workbench;tab=actor(o,_NamesMeaningTab,'broader')
    def build(*a,**k):
        tab.plans.append(True);_NamesMeaningTab._preview(tab);o.d.accept();return o.plan
    o.service.plan_set_broader_tag=build;_NamesMeaningTab._preview(tab)
    assert tab.plans==[True] and o.cfg.calls==[('apply',o.plan)] and not o.finished


def test_plan_failure_keeps_draft_and_never_creates_receipt(workbench):
    o=workbench;tab=actor(o,_NamesMeaningTab,'broader')
    def fail(*a,**k):raise ValueError('Synthetic invalid target')
    o.service.plan_set_broader_tag=fail;_NamesMeaningTab._preview(tab)
    assert tab.target.currentData()=='parent' and not o.cfg.calls and not o.cfg.dialogs
    assert o.d._workbench_errors[-1]=='Synthetic invalid target' and not o.d._workbench_busy

@pytest.mark.parametrize('change',['draft','planner','source','hidden_reader'])
def test_reading_close_changes_abandon_before_any_builder(workbench,monkeypatch,change):
    o=workbench;tab=actor(o,_NamesMeaningTab,'broader')
    import qt_app.learning_help_search as h
    original=h.close_learning_libraries
    def close(owner):
        result=original(owner)
        if change=='draft':tab.label.setText('Changed during Note return')
        elif change=='planner':o.service.plan_set_broader_tag=lambda *a:None
        elif change=='source':o.parent.state=object()
        else:read(o).hide()
        return result
    monkeypatch.setattr(h,'close_learning_libraries',close)
    _NamesMeaningTab._preview(tab)
    assert not tab.targets and not tab.plans and not o.cfg.dialogs and not o.cfg.calls


def test_detached_original_tab_cannot_prepare_a_plan(workbench):
    o=workbench;tab=actor(o,_NamesMeaningTab,'broader');tab.setParent(None)
    try:
        _NamesMeaningTab._preview(tab)
        assert not tab.targets and not o.cfg.calls and not o.cfg.dialogs
        assert 'no longer available' in o.d._workbench_errors[-1]
    finally:tab.close();tab.deleteLater()


def test_cancel_keeps_original_choices_and_never_creates_a_receipt(workbench):
    o=workbench;tab=actor(o,_NamesMeaningTab,'broader');o.cfg.on_consent=lambda dialog:QDialog.Rejected
    _NamesMeaningTab._preview(tab)
    assert len(tab.plans)==1 and len(o.cfg.dialogs)==1 and not o.cfg.calls
    assert tab.target.currentData()=='parent' and not o.d.changed and not o.d._workbench_returns


def test_new_reading_during_preview_construction_abandons_before_exec(workbench,monkeypatch):
    o=workbench;tab=actor(o,_NamesMeaningTab,'broader');executed=[]
    class Preview:
        def __init__(self,plan,parent):self.plan=plan;read(o).hide()
        def exec(self):executed.append(True);return QDialog.Accepted
    monkeypatch.setattr(o.module,'RelationshipBatchPreviewDialog',Preview)
    _NamesMeaningTab._preview(tab)
    assert len(tab.plans)==1 and not executed and not o.cfg.calls


def test_new_reading_during_plan_copy_abandons_without_closing_it(workbench):
    o=workbench;tab=actor(o,_NamesMeaningTab,'broader')
    from dataclasses import replace
    class Payload:
        def __deepcopy__(self,memo):read(o);return self
    o.service.plan_set_broader_tag=lambda *a:replace(o.plan,payload=Payload())
    _NamesMeaningTab._preview(tab)
    assert o.cfg.readers[-1].isVisible() and not o.cfg.dialogs and not o.cfg.calls
