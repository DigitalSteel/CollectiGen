"""Native cache-choice input and read-intent gates; no real cache effects."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace as NS
import gc
import weakref

import pytest
from PySide6.QtCore import QCoreApplication,QEvent,QPoint,QPointF,QSignalBlocker,Qt
from PySide6.QtGui import QContextMenuEvent,QFocusEvent,QInputMethodEvent,QKeyEvent,QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QStyle,QStyleOptionViewItem
from shiboken6 import isValid

from test_learning_model_cache_completion_ui import cache,read
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


def snapshot(operations=0):
    value={'resources':{'synthetic-model':{'user':{'display_name':'Synthetic model'},
        'locations':[{'path':'D:/Synthetic/archive-a.safetensors'},
                     {'path':'D:/Synthetic/archive-b.safetensors'}],
        'declarations':[{'role':'lora','family':'SDXL'},{'role':'lora','family':'SD1'}]}}}
    if operations:
        value['model_cache']={'schema_version':1,'entries':{},'leases':{},'root_generations':{},
            'operations':{f'op-{i:04d}':{'kind':'prepare','phase':'held','members':[]} for i in range(operations)}}
    return value


def populate(o):
    d=o.d;d.resource_ids=('synthetic-model',);d._loaded((snapshot(),'synthetic-token'))
    item,source,declaration,media=d._sources['synthetic-model']
    item.setCheckState(0,Qt.Checked)
    for widget in (source,declaration,media):widget.setCurrentIndex(1)
    with QSignalBlocker(d.entries):
        entry=d._item(d.entries,('Synthetic Fast','Synthetic Archive','Synthetic held entry','1 B'),'entry-a',checked=True)
        entry.setCheckState(0,Qt.Checked)
    d.pins.addItem('Synthetic pin A','pin-a');d.pins.addItem('Synthetic pin B','pin-b')
    d.operations.addItem('Synthetic operation A','op-a');d.operations.addItem('Synthetic operation B','op-b')
    d._pin_preview=NS(pin_id='synthetic-pin',entry_ids=())
    d._update_actions();o.calls.clear()
    return NS(item=item,entry=entry,source=source,declaration=declaration,media=media)


def values(d,c):
    return (c.item.checkState(0),c.entry.checkState(0),c.source.currentIndex(),c.declaration.currentIndex(),
            c.media.currentIndex(),d.pins.currentIndex(),d.operations.currentIndex(),d.reclaim_target.value(),
            d.external_finished.isChecked(),d.tabs.currentIndex())


def wheel(widget):
    pos=QPointF(widget.rect().center())
    event=QWheelEvent(pos,pos,QPoint(),QPoint(0,120),Qt.NoButton,Qt.NoModifier,Qt.ScrollUpdate,False)
    QApplication.sendEvent(widget,event)


def check_position(tree,item):
    option=QStyleOptionViewItem();option.initFrom(tree)
    option.rect=tree.visualRect(tree.indexFromItem(item,0));option.features|=QStyleOptionViewItem.HasCheckIndicator
    option.checkState=item.checkState(0)
    return tree.style().subElementRect(QStyle.SE_ItemViewItemCheckIndicator,option,tree).center()


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('control',['file-key','file-mouse','entry-key','source','declaration','media','pin','operation',
                                   'source-wheel','popup-refuse','target-key','target-wheel','target-step','consent','tab-click','tab-ctrl'])
def test_mutable_input_refuses_before_choice_changes(cache,control,marker):
    o=cache;d=o.d;c=populate(o)
    if control=='entry-key':d.customize_cleanup.setChecked(True);d.tabs.setCurrentIndex(3);d.entries.setCurrentItem(c.entry)
    elif control.startswith('target'):d.tabs.setCurrentIndex(3)
    elif control in ('pin','consent'):d.tabs.setCurrentIndex(2)
    elif control=='operation':d.tabs.setCurrentIndex(4)
    else:d.tabs.setCurrentIndex(0);d.files.setCurrentItem(c.item)
    o.scope.settle(2);before=values(d,c);read(o,marker)
    if control=='file-key':QTest.keyClick(d.files,Qt.Key_Space)
    elif control=='file-mouse':QTest.mouseClick(d.files.viewport(),Qt.LeftButton,pos=check_position(d.files,c.item))
    elif control=='entry-key':QTest.keyClick(d.entries,Qt.Key_Space)
    elif control in ('source','declaration','media'):QTest.keyClick(getattr(c,control),Qt.Key_Down)
    elif control=='source-wheel':wheel(c.source)
    elif control=='popup-refuse':
        c.source.showPopup();view=c.source.view();o.scope.settle(2)
        QTest.mouseClick(view.viewport(),Qt.LeftButton,pos=view.visualRect(view.model().index(2,0)).center())
    elif control=='pin':QTest.keyClick(d.pins,Qt.Key_Down)
    elif control=='operation':QTest.keyClick(d.operations,Qt.Key_Down)
    elif control=='target-key':QTest.keyClicks(d.reclaim_target.lineEdit(),'2048')
    elif control=='target-wheel':wheel(d.reclaim_target)
    elif control=='target-step':QTest.mouseClick(d.reclaim_target,Qt.LeftButton,pos=QPoint(d.reclaim_target.width()-8,5))
    elif control=='consent':QTest.mouseClick(d.external_finished,Qt.LeftButton)
    elif control=='tab-click':QTest.mouseClick(d.tabs.tabBar(),Qt.LeftButton,pos=d.tabs.tabBar().tabRect(2).center())
    else:QTest.keyClick(d.tabs,Qt.Key_Tab,Qt.ControlModifier)
    assert values(d,c)==before and not o.calls


@pytest.mark.parametrize('gesture',['mouse','space','double','autorepeat','popup','combo-wheel'])
def test_successful_reading_consumes_whole_gesture_then_fresh_input_works(cache,gesture):
    o=cache;d=o.d;c=populate(o);d.tabs.setCurrentIndex(2)
    if gesture=='combo-wheel':d.pins.setCurrentIndex(1)
    r=read(o);r.refuse=False
    if gesture in ('mouse','double'):
        QTest.mouseClick(d.external_finished,Qt.LeftButton);assert not d.external_finished.isChecked()
        if gesture=='double':QTest.mouseDClick(d.external_finished,Qt.LeftButton);assert not d.external_finished.isChecked()
        QTest.mouseClick(d.external_finished,Qt.LeftButton);assert d.external_finished.isChecked()
    elif gesture=='space':
        QTest.keyClick(d.external_finished,Qt.Key_Space);assert not d.external_finished.isChecked()
        QTest.keyClick(d.external_finished,Qt.Key_Space);assert d.external_finished.isChecked()
    elif gesture=='autorepeat':
        before=d.pins.currentIndex();QTest.keyPress(d.pins,Qt.Key_Down)
        QApplication.sendEvent(d.pins,QKeyEvent(QEvent.KeyPress,Qt.Key_Down,Qt.NoModifier,'',True,1))
        assert d.pins.currentIndex()==before
        QTest.keyRelease(d.pins,Qt.Key_Down);QTest.keyClick(d.pins,Qt.Key_Down)
        assert d.pins.currentIndex()!=before
    elif gesture=='combo-wheel':
        before=d.pins.currentIndex();wheel(d.pins);assert d.pins.currentIndex()==before
        wheel(d.pins);assert d.pins.currentIndex()!=before
    else:
        before=d.pins.currentIndex();d.pins.showPopup();view=d.pins.view();o.scope.settle(2)
        pos=view.visualRect(view.model().index(1,0)).center()
        QTest.mousePress(view.viewport(),Qt.LeftButton,pos=pos)
        QTest.mouseRelease(view,Qt.LeftButton,pos=pos)
        assert d.pins.currentIndex()==before
        QTest.keyClick(d.pins,Qt.Key_Down);assert d.pins.currentIndex()!=before
    assert not r.isVisible() and not o.calls


@pytest.mark.parametrize('route',['paste','ime','context','pending-focus'])
def test_number_editor_mutation_routes_refuse(cache,route):
    o=cache;d=o.d;populate(o);d.tabs.setCurrentIndex(3);editor=d.reclaim_target.lineEdit()
    d.activateWindow();editor.setFocus();o.scope.settle(2);before=d.reclaim_target.value()
    if route=='pending-focus':QTest.keyClick(editor,Qt.Key_A,Qt.ControlModifier);QTest.keyClick(editor,Qt.Key_Backspace)
    read(o)
    if route=='paste':
        assert QApplication.platformName()=='offscreen'  # Clipboard is process-local, never the user's clipboard.
        QApplication.clipboard().setText('2048');QTest.keyClick(editor,Qt.Key_V,Qt.ControlModifier)
    elif route=='ime':
        event=QInputMethodEvent();event.setCommitString('2048');QApplication.sendEvent(editor,event)
    elif route=='context':QApplication.sendEvent(editor,QContextMenuEvent(QContextMenuEvent.Keyboard,QPoint(5,5),QPoint(5,5)))
    else:QApplication.sendEvent(editor,QFocusEvent(QEvent.FocusOut,Qt.OtherFocusReason))
    assert d.reclaim_target.value()==before and not o.calls


def test_programmatic_projection_passive_disclosures_and_scroll_stay_available(cache):
    o=cache;d=o.d;c=populate(o);r=read(o)
    c.source.setCurrentIndex(2);assert c.source.currentIndex()==2  # Original programmatic projection.
    d.customize_cleanup.setChecked(True);assert d.cleanup_advanced.isVisible() is (d.tabs.currentIndex()==3)
    d.tabs.setCurrentIndex(3);assert d.cleanup_advanced.isVisible()
    d.cleanup_exact_toggle.show();o.scope.settle(2)
    QTest.mouseClick(d.cleanup_exact_toggle,Qt.LeftButton,pos=QPoint(8,d.cleanup_exact_toggle.height()//2))
    assert d.cleanup_details.isVisible() and r.isVisible()
    for i in range(70):d._item(d.entries,(f'Synthetic {i}','Synthetic Archive','Held','1 B'),f'entry-{i}')
    o.scope.settle(2);bar=d.entries.verticalScrollBar();bar.setValue(bar.maximum());before=bar.value()
    assert before>0;wheel(d.entries.viewport())
    assert bar.value()<before and r.isVisible() and not o.calls


@pytest.mark.parametrize('which',['files','entries'])
def test_tree_checkbox_press_and_release_need_a_fresh_gesture(cache,which):
    o=cache;d=o.d;c=populate(o)
    if which=='entries':d.customize_cleanup.setChecked(True);d.tabs.setCurrentIndex(3)
    tree=getattr(d,which);item=c.item if which=='files' else c.entry;o.scope.settle(2)
    before=item.checkState(0);r=read(o);r.refuse=False
    QTest.mouseClick(tree.viewport(),Qt.LeftButton,pos=check_position(tree,item))
    assert item.checkState(0)==before and not r.isVisible()
    QTest.mouseClick(tree.viewport(),Qt.LeftButton,pos=check_position(tree,item))
    assert item.checkState(0)!=before and not o.calls


def test_result_projection_during_settlement_survives_without_replaying_old_input(cache,monkeypatch):
    from qt_app import learning_help_search as helper
    o=cache;d=o.d;c=populate(o);r=read(o);calls=[]
    def settle(owner):
        calls.append(True);updated=snapshot();updated['resources']['synthetic-model']['user']['display_name']='Updated synthetic model'
        d._loaded((updated,'updated-synthetic-token'));d.tabs.setCurrentIndex(1)
        r.refuse=False;r.close();return True
    monkeypatch.setattr(helper,'close_learning_libraries',settle)
    QTest.mouseClick(d.files.viewport(),Qt.LeftButton,pos=check_position(d.files,c.item))
    assert calls==[True] and d.tabs.currentIndex()==1 and d._token=='updated-synthetic-token'
    assert d._sources['synthetic-model'][0].checkState(0)==Qt.Checked and not o.calls


def test_rebuilt_editors_remain_guarded_without_retained_widget_growth(cache):
    o=cache;d=o.d;c=populate(o);old=weakref.ref(c.source);before=len(d._cache_choice_controls)
    del c
    for _ in range(3):
        d._loaded((snapshot(),'synthetic-token'));d._update_actions()
        QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete);gc.collect();o.scope.settle(2)
    assert old() is None or not isValid(old())
    assert len(d._cache_choice_controls)<=before+12
    source=d._sources['synthetic-model'][1];before=source.currentIndex();read(o)
    QTest.keyClick(source,Qt.Key_Down);assert source.currentIndex()==before


def test_reentrant_input_does_not_settle_recursively(cache,monkeypatch):
    from qt_app import learning_help_search as helper
    o=cache;d=o.d;populate(o);d.tabs.setCurrentIndex(2);r=read(o);count=[]
    def settle(owner):
        count.append(True);QTest.mouseClick(d.external_finished,Qt.LeftButton)
        r.refuse=False;r.close();return True
    monkeypatch.setattr(helper,'close_learning_libraries',settle)
    QTest.mouseClick(d.external_finished,Qt.LeftButton)
    assert count==[True] and not d.external_finished.isChecked() and not o.calls


@pytest.mark.parametrize('route',['load','check','prepare-preview','supplied-preview','pin-preview','recommended',
                                   'cleanup-preview','recovery-preview','result-recovery','page'])
def test_read_commands_refuse_then_explicit_retry_once(cache,monkeypatch,route):
    from core.model_cache import RECOVERY_SUMMARY_PAGE_SIZE
    o=cache;d=o.d;c=populate(o);policies=[];original=d._policy_current
    def policy():policies.append(True);return original()
    monkeypatch.setattr(d,'_policy_current',policy)
    if route=='check':c.item.setCheckState(0,Qt.Unchecked)
    if route=='page':d._loaded((snapshot(RECOVERY_SUMMARY_PAGE_SIZE+2),'synthetic-token'))
    if route in ('recovery-preview','result-recovery'):d.operations.setCurrentIndex(1)
    if route=='result-recovery':d.outcomes=(NS(operation_id=d.operations.currentData(),status='held'),)
    actions={'load':d._load,'check':d._check_files,'prepare-preview':d._preview_files,
        'supplied-preview':lambda:d.preview_requirements(NS(resources=())),
        'pin-preview':d._preview_pin,'recommended':d._preview_recommended_cleanup,
        'cleanup-preview':d._preview_cleanup,'recovery-preview':d._preview_recovery,
        'result-recovery':d._result_recovery,'page':lambda:d._change_operation_page(1)}
    if route=='pin-preview':d.pins.setCurrentIndex(1)
    d._update_actions();o.calls.clear();policies.clear();before=d._operation_offset;r=read(o)
    actions[route]();assert not o.calls and not policies and d._operation_offset==before
    r.refuse=False;r.close();o.scope.settle(2);assert not o.calls
    actions[route]()
    if route=='check':assert c.item.checkState(0)==Qt.Checked and not o.calls
    else:assert len(o.calls)==1,(route,d.status.text(),policies,d._checked_entries(),d.operations.currentData(),d._token)


def test_initial_caller_requirements_survive_reading_without_auto_resume(cache):
    o=cache;d=o.d;request=NS(resources=());d._initial_requirements=request;r=read(o)
    o.calls.clear();d._loaded(({'resources':{}},'synthetic-token'))
    assert d._initial_requirements is request and not o.calls
    r.refuse=False;r.close();o.scope.settle(2);assert not o.calls
    d._load();assert o.calls==['Reading recorded cache state']
    d._loaded(({'resources':{}},'next-synthetic-token'))
    assert d._initial_requirements is None and o.calls[-1]=='Reviewing Fast copy preparation'


@pytest.mark.parametrize('changed',['source','checked','target','page','outcome'])
def test_read_command_rejects_choices_changed_during_reading(cache,monkeypatch,changed):
    from qt_app import learning_help_search as helper
    o=cache;d=o.d;c=populate(o);r=read(o)
    def settle(owner):
        if changed=='source':c.source.setCurrentIndex(2)
        elif changed=='checked':c.item.setCheckState(0,Qt.Unchecked)
        elif changed=='target':d.reclaim_target.setValue(2048)
        elif changed=='page':d._operation_offset=1
        else:d.outcomes=(NS(operation_id='new-synthetic-operation',status='held'),)
        r.refuse=False;r.close();return True
    monkeypatch.setattr(helper,'close_learning_libraries',settle)
    d._preview_files()
    assert not o.calls and 'changed during reading' in d.status.text()


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_choice_refusal_passive_disclosure_and_explicit_retry(cache,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=cache;d=o.d;c=populate(o);apply_theme(o.scope.app,theme);group=theme+'-cache-choices'
    r=read(o);QTest.mouseClick(d.files.viewport(),Qt.LeftButton,pos=check_position(d.files,c.item))
    assert c.item.checkState(0)==Qt.Checked and not o.calls
    capture(d,group,'01_choice_held')
    d.tabs.setCurrentIndex(3)  # Controlled programmatic projection; user Ctrl+Tab is separately guarded.
    QTest.mouseClick(d.customize_cleanup,Qt.LeftButton,pos=QPoint(8,d.customize_cleanup.height()//2))
    assert d.cleanup_advanced.isVisible() and r.isVisible()
    capture(d,group,'02_passive_disclosure')
    r.refuse=False;r.close();d.tabs.setCurrentIndex(0);o.scope.settle(2)
    QTest.mouseClick(d.files.viewport(),Qt.LeftButton,pos=check_position(d.files,c.item))
    assert c.item.checkState(0)==Qt.Unchecked and not o.calls
    capture(d,group,'03_explicit_retry')


@pytest.mark.parametrize('width',[1000,1080])
def test_populated_archive_editors_fit_and_keep_exact_labels(cache,width,guided_source_font):
    o=cache;d=o.d;d.resource_ids=('synthetic-model',);data=snapshot()
    path='D:/Synthetic/'+'long-archive-name-'*12+'model.safetensors'
    family='Synthetic family with a deliberately long recorded declaration'
    data['resources']['synthetic-model']['locations'][0]['path']=path
    data['resources']['synthetic-model']['declarations'][0]['family']=family
    d._loaded((data,'synthetic-token'));d.resize(width,900);o.scope.settle(2)
    _,source,declaration,media=d._sources['synthetic-model']
    for editor in (source,declaration,media):
        assert d.files.viewport().rect().contains(editor.geometry())
        for index in range(editor.count()):
            assert editor.itemData(index,Qt.ToolTipRole)==editor.itemText(index)
        editor.setCurrentIndex(1)
        assert editor.toolTip()==editor.currentText()
    assert source.currentData()==path and declaration.currentData()==('lora',family)
    assert media.currentData()=='Images' and not o.calls
