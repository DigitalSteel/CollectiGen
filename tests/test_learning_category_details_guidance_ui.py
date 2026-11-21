"""Actual field builder/Help over memory metadata;no real Category operations."""
from contextlib import contextmanager
from types import MethodType,SimpleNamespace
import pytest
from PySide6.QtCore import QObject,Signal,Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel,QPushButton,QDialog,QDialogButtonBox,QMessageBox,QScrollArea,QMenu,QComboBox
from qt_app import category_workspace as owner
from test_learning_category_details_draft_ui import host
from test_learning_category_creation_ui import source_app
from test_learning_model_selector_guards_ui import Reading
from test_learning_focused_help_ui import library,capture,wait_for
from test_learning_model_file_review_ui import open_library


class Signals(QObject):
    focus=Signal();edit=Signal(str);appearance=Signal(str);force=Signal(object)


@contextmanager
def actor(scope,monkeypatch,theme='dark',*,protected=False):
    from qt_app.theme import apply_theme
    apply_theme(scope.app,theme,False)
    with host(scope,editor=False) as o:
        h=o.h
        def forbidden(*a,**k):pytest.fail('Actual Category/Tag/model/image operation forbidden')
        for name in ['_color_policy_changed','_category_policy_changed','_category_base_tag_changed','_reusable_value_toggled',
                '_reset_member_broader_tag_overrides','_choose_color','edit_image_data','_open_gallery_in_dataset',
                '_membership_filter_changed','_edit_membership_tag','_change_membership_categories','_arrange_membership_tag',
                '_remove_membership_tags','_always_ignore_membership_tags','_merge_membership_tags','_request_add_tag',
                '_edit_selected_membership_tag','_change_selected_membership_categories','_arrange_selected_caption_order','_membership_context_menu']:
            setattr(h,name,forbidden)
        h._membership_selection_changed=lambda *_:None;h.gallery_status=None
        h.actions_menu=QMenu(h)
        sig=Signals(h);h.focus_global_search_requested=sig.focus;h.edit_tag_requested=sig.edit
        h.edit_category_appearance_requested=sig.appearance;h.force_ai_requested=sig.force
        h.tags=SimpleNamespace(tags={},identity_names=lambda _:());h.categories=SimpleNamespace(path_label=lambda _:'Synthetic Category')
        h.session.effective_color=lambda _:('','','','')
        h._update_category_color_preview=MethodType(owner.CategoryWorkspace._update_category_color_preview,h)
        page=owner.CategoryWorkspace._build_structure(h)
        h.category_base_tag._picker_factory=forbidden
        h._category_base_summary=lambda _:'No inherited Base SDXL Tag.'
        h._category_sensitivity_summary=lambda _:'Members are not classified by this Category.'
        h._update_category_policy_controls=MethodType(owner.CategoryWorkspace._update_category_policy_controls,h)
        h._update_color_controls=MethodType(owner.CategoryWorkspace._update_color_controls,h)
        h.matching_images_button=QPushButton(h);h.context_status=QLabel(h);h.status=QLabel(h)
        def status(text,**kw):o.state.statuses.append(text);owner.CategoryWorkspace._set_status(h,text,**kw)
        h._set_status=status
        h._set_context_status=lambda text,**kw:owner.CategoryWorkspace._set_context_status(h,text,**kw)
        h._loading_details=True
        h.category_parent.addItem('Top level','');h.category_name.setText(o.record.name)
        h.category_description.setPlainText(o.record.description);h.category_base_tag.set_values(())
        for name in ['color_policy','base_tag_policy','sensitivity_policy']:
            box=getattr(h,name);box.setCurrentIndex(box.findData('none'))
        h._loading_details=False;h._details_timer.stop();h._update_color_controls();h._update_category_policy_controls()
        h.session.is_protected_category=lambda _:protected;h.session.effective_semantic_role=lambda _:'character' if protected else ''
        dialogs=[]
        def execute(d):dialogs.append(d);return QDialog.Rejected
        with monkeypatch.context() as m:
            m.setattr(owner.CategoryDetailsDialog,'exec',execute);h._focus_category_details()
        d=dialogs[0];scope.show(d,size=(900,500));h._set_status('Changes save automatically. Wait for Saved before closing.')
        try:yield SimpleNamespace(h=h,d=d,state=o.state,results=o.results,page=page)
        finally:
            for child in d.findChildren(QDialog):
                if child.property('collectigenLearningLibraryOwner') and hasattr(child,'_note_baseline'):child._note_baseline=child.note.toPlainText()
            h._details_timer.stop();d.close();scope.settle(2)


@pytest.mark.parametrize('mode',['refusal','late_reading','session','field','candidate','proposal_scope','late_proposal_scope','accepted'])
def test_candidate_intent_rechecks_reading_after_confirmation(qt_test_scope,monkeypatch,mode):
    with host(qt_test_scope) as o:
        h=o.h;calls=[];previews=[];candidate={'category_id':'synthetic','target_id':'base','match_basis':'exact'}
        plan=SimpleNamespace(category_id='synthetic',target='Synthetic Base',category='Synthetic Category',evidence_label='Exact identity',
            member_scope='direct',effective_target_unchanged=False,scope_label='Direct members',affected_direct_member_count=1,direct_member_count=1,
            affected_descendant_member_count=0,descendant_category_count=0,descendant_member_count=0,changed_effective_base_count=1,tag_specific_base_override_count=0)
        h.session.preview_category_base_application=lambda *a,**kw:(previews.append(True) or plan)
        h.session.apply_category_base_application=lambda p:calls.append(p)
        proposal_scope=QComboBox(o.d);proposal_scope.setAccessibleName('Category Base candidate member scope')
        proposal_scope.addItem('Direct','direct');proposal_scope.addItem('Descendants','descendants')
        if mode=='proposal_scope':
            from qt_app import learning_help_search
            def settle(_):proposal_scope.setCurrentIndex(1);return True
            monkeypatch.setattr(learning_help_search,'close_learning_libraries',settle)
        if mode=='refusal':r=Reading(o.d);r.show()
        def question(*a):
            if mode=='late_reading':r=Reading(o.d);r.show()
            elif mode=='session':h.session=object()
            elif mode=='field':h.category_name.setText('Changed')
            elif mode=='candidate':candidate['target_id']='changed'
            elif mode=='late_proposal_scope':proposal_scope.setCurrentIndex(1)
            return owner.QMessageBox.Yes
        monkeypatch.setattr(owner.QMessageBox,'question',question)
        result=owner.CategoryWorkspace._apply_category_base_candidate(h,candidate)
        assert bool(result)==(mode=='accepted') and len(calls)==int(mode=='accepted')
        assert len(o.state.saves)==int(mode=='accepted')
        if mode=='refusal':assert not previews


def test_isolated_note_save_then_deliberate_category_retry(qt_test_scope,monkeypatch,library):
    with actor(qt_test_scope,monkeypatch) as o:
        guide,lib=open_library(o.d,library);lib._reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton)
        QTest.keyClicks(lib.note,'Synthetic Category correction note')
        monkeypatch.setattr(QMessageBox,'warning',lambda *a:QMessageBox.Cancel)
        o.h.category_description.setPlainText('Synthetic pending description');o.h._flush_details()
        assert not o.state.updates and o.d._draft_pending
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
        assert not o.state.updates
        QTest.mouseClick(lib.buttons.button(QDialogButtonBox.Close),Qt.LeftButton);wait_for(lambda:not lib.isVisible());guide.close()
        QTest.mouseClick(o.h._category_edit_buttons.button(QDialogButtonBox.Close),Qt.LeftButton)
        assert len(o.state.updates)==len(o.state.saves)==1 and o.h._category_edit_dialog is None


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_category_details_guidance(source_app,qt_test_scope,monkeypatch,library,theme):
    with actor(qt_test_scope,monkeypatch,theme) as o:
        h=o.h;d=o.d;group=theme+'-category-details'
        capture(d,group,'01_basics');QTest.keyClick(h.category_name,Qt.Key_F1)
        wait_for(lambda:d.help_button._help_dialog is not None and d.help_button._help_dialog.isVisible())
        guide=d.help_button._help_dialog;guide.resize(900,500);capture(guide,group,'02_help');guide.close()
        guide,lib=open_library(d,library);lib.resize(900,500);reader=lib._reader;reader.resize(900,500)
        assert lib._context=='category-details';capture(reader,group,'03_article')
        bar=reader.guide.verticalScrollBar();page=0
        while bar.value()<bar.maximum():
            assert page<20;bar.setValue(min(bar.maximum(),bar.value()+max(1,bar.pageStep()-24)));QTest.qWait(15)
            capture(reader,group,f'03_scroll_{page:02d}');page+=1
        QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'correction');QTest.keyClick(reader.find_text,Qt.Key_Return)
        assert reader.guide.textCursor().hasSelection();capture(reader,group,'04_find');reader.close();capture(lib,group,'05_library')
        QTest.mouseClick(lib.buttons.button(QDialogButtonBox.Close),Qt.LeftButton);wait_for(lambda:not lib.isVisible());guide.close()
        QTest.mouseClick(h.category_advanced_toggle,Qt.LeftButton);assert h.category_advanced_toggle.isChecked()
        scroll=d.findChild(QScrollArea);scroll.verticalScrollBar().setValue(scroll.verticalScrollBar().maximum());capture(d,group,'06_advanced')
        scroll.verticalScrollBar().setValue(0);QTest.mouseClick(h.category_advanced_toggle,Qt.LeftButton);assert not h.category_advanced_toggle.isChecked()
        r=Reading(d);r.show();h.category_description.setPlainText('Retained synthetic correction');h._flush_details()
        h._set_status('Category correction is still pending. Finish reading and review the current Category, then choose Close again.')
        r.refuse=False;r.close();capture(d,group,'07_pending');assert o.d._draft_pending and not o.state.updates
    with actor(qt_test_scope,monkeypatch,theme,protected=True) as o:
        capture(o.d,theme+'-category-details','08_protected')


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_advanced_category_extent_preserves_draft(source_app,qt_test_scope,monkeypatch,theme):
    with actor(qt_test_scope,monkeypatch,theme) as o:
        h=o.h;d=o.d;before=(h.category_name.text(),h.category_description.toPlainText())
        scroll=d.findChild(QScrollArea);scroll.ensureWidgetVisible(h.category_advanced_toggle)
        QTest.mouseClick(h.category_advanced_toggle,Qt.LeftButton);qt_test_scope.settle(3)
        assert h.category_advanced_group.isVisible() and h.category_advanced_toggle.isChecked()
        bar=scroll.verticalScrollBar();bar.setValue(min(bar.maximum(),h.category_advanced_group.y()))
        capture(d,theme+'-category-advanced','01_options');page=0
        while bar.value()<bar.maximum():
            assert page<8;bar.setValue(min(bar.maximum(),bar.value()+max(1,bar.pageStep()-24)));qt_test_scope.settle(2)
            capture(d,theme+'-category-advanced',f'02_scroll_{page:02d}');page+=1
        scroll.ensureWidgetVisible(h.category_advanced_toggle);qt_test_scope.settle(2)
        QTest.mouseClick(h.category_advanced_toggle,Qt.LeftButton)
        assert not h.category_advanced_toggle.isChecked() and before==(h.category_name.text(),h.category_description.toPlainText())
        assert not o.state.updates


def test_visible_return_to_library_preserves_category_draft(qt_test_scope,monkeypatch,library):
    with actor(qt_test_scope,monkeypatch) as o:
        before=(o.h.category_name.text(),o.h.category_description.toPlainText())
        guide,lib=open_library(o.d,library);reader=lib._reader
        back=next(button for button in reader.findChildren(QPushButton) if button.text()=='Return to Library')
        QTest.mouseClick(back,Qt.LeftButton);wait_for(lambda:not reader.isVisible() and lib.isVisible())
        assert lib._context=='category-details' and before==(o.h.category_name.text(),o.h.category_description.toPlainText())
        assert not o.state.updates and not o.state.saves
        QTest.mouseClick(lib.buttons.button(QDialogButtonBox.Close),Qt.LeftButton);guide.close()
