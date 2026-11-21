"""G103D definitions for the root final validation phase; no native setup.

Real source dialogs and temporary notes/settings only. Machine advice is stubbed
before construction; downloads, installation, reset and restart are not actors.
"""
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QMessageBox

from test_learning_evaluation_completion_ui import Reading
from test_learning_focused_help_ui import library,capture,wait_for
from test_learning_setup_export_review_ui import read,scroll
from test_learning_guided_review_completion_ui import guided_source_font
from test_model_usage_onboarding_ui import onboarding_usage_rig,finish


@pytest.mark.parametrize("route",["button","f1"])
def test_unfinished_ai_reading_declines_current_consent(qt_test_scope,tmp_path,monkeypatch,route):
    d,service,errors=onboarding_usage_rig(tmp_path,monkeypatch)
    qt_test_scope.show(d,size=(1000,800))
    opened=[]
    monkeypatch.setattr(d.help_button,"show_help",lambda:opened.append("guided-setup"))
    def read_instead(prompt):
        qt_test_scope.show(prompt)
        if route=="button":
            button=next(b for b in prompt.buttons() if b.text().replace("&","")=="Read Guide…")
            QTest.mouseClick(button,Qt.LeftButton)
        else:
            prompt.activateWindow()
            prompt.defaultButton().setFocus()
            wait_for(prompt.defaultButton().hasFocus)
            QTest.keyClick(prompt.defaultButton(),Qt.Key_F1)
        return QDialog.Rejected
    monkeypatch.setattr(QMessageBox,"exec",read_instead)
    assert d._confirm_unfinished_ai_setup()=="stay"
    assert opened==["guided-setup"] and not service.registry.path.exists()
    assert not (tmp_path/"settings.json").exists()
    QDialog.done(d,QDialog.Rejected)


def test_setup_source_replacement_during_note_close_holds_checkpoint(qt_test_scope,tmp_path,monkeypatch):
    d,service,errors=onboarding_usage_rig(tmp_path,monkeypatch)
    qt_test_scope.show(d,size=(1000,800))
    original=d.settings_path
    class Changed(QDialog):
        def closeEvent(self,event):
            d.settings_path=tmp_path/"replacement.json"
            event.accept()
    r=Changed(d)
    r.setProperty("collectigenLearningLibraryOwner",True)
    r.show()
    d.go_next()
    assert d.pages.currentIndex()==0 and not d._instruction_closed
    assert not original.exists() and not d.settings_path.exists()
    d.settings_path=original
    QDialog.done(d,QDialog.Rejected)


@pytest.fixture(params=["setup-0","setup-1","setup-2","setup-3","update"])
def decision(qt_test_scope,tmp_path,monkeypatch,request):
    kind=request.param
    if kind=="update":
        from qt_app.update_dialog import UpdateAvailableDialog
        d=UpdateAvailableDialog("1.2.3-alpha.1","preview","Synthetic signed release notes")
        context="app-update-review"
    else:
        d,service,errors=onboarding_usage_rig(tmp_path,monkeypatch)
        from core.dependencies import DependencyService
        from qt_app import onboarding_dialog
        # Reuse the stock pure formatter; the fake service must not render a
        # Mock object as installed size in the summary capture.
        monkeypatch.setattr(onboarding_dialog.DependencyService,"format_size",DependencyService.format_size)
        d.pages.setCurrentIndex(int(kind[-1]))
        d._page_changed()
        if kind=="setup-3":assert "<Mock" not in d.review_text.toPlainText()
        context="guided-setup"
    qt_test_scope.show(d,size=(min(max(d.width(),800),1500),min(max(d.height(),640),900)))
    results=[]
    d.finished.connect(results.append)
    yield NS(d=d,context=context,results=results,scope=qt_test_scope,kind=kind,
             action=d.reject if kind=="update" else lambda:d.done(QDialog.Rejected))
    for r in d.findChildren(Reading):
        r.refuse=False
        r.close()
    QDialog.done(d,QDialog.Rejected)


def test_reading_refusal_does_not_return_an_update_or_setup_intent(decision):
    o=decision
    d=o.d
    before=(getattr(d,"outcome",None),getattr(d,"open_components_requested",None))
    r=Reading(d,"collectigenLearningLibraryOwner")
    action=d.accept if o.kind=="update" else o.action
    action()
    assert d.isVisible() and not o.results and r.isVisible()
    assert before==(getattr(d,"outcome",None),getattr(d,"open_components_requested",None))
    r.refuse=False
    r.close()
    assert not o.results
    action()
    assert o.results==[QDialog.Accepted if o.kind=="update" else QDialog.Rejected]


@pytest.mark.parametrize("handler",["go_next","go_back","pause","skip_for_now",
    "_save_checkpoint","_save_model_usage_choice","_setup_recommended_ai",
    "_add_library","_edit_library","_make_default_library","_remove_library","_check_locations"])
def test_wizard_fresh_handlers_refuse_before_checkpoints_or_acquisition(qt_test_scope,tmp_path,monkeypatch,handler):
    d,service,errors=onboarding_usage_rig(tmp_path,monkeypatch)
    qt_test_scope.show(d,size=(1000,800))
    class CountedReading(Reading):
        attempts=0
        def closeEvent(self,event):
            self.attempts+=1
            super().closeEvent(event)
    r=CountedReading(d,"collectigenLearningLibraryOwner")
    def forbidden(*a,**k):pytest.fail("Setup actor reached while reading refused")
    import qt_app.onboarding_dialog as m
    monkeypatch.setattr(m,"checkpoint_onboarding",forbidden)
    monkeypatch.setattr(m,"save_settings_verified",forbidden)
    monkeypatch.setattr(service,"set_enabled",forbidden)
    before=(d.pages.currentIndex(),d.outcome,d.open_components_requested)
    if handler=="_save_checkpoint":d._save_checkpoint("completed","review")
    else:getattr(d,handler)()
    assert r.attempts>0 and r.isVisible() and d.isVisible()
    assert before==(d.pages.currentIndex(),d.outcome,d.open_components_requested)
    assert not (tmp_path/"settings.json").exists()
    r.refuse=False
    r.close()
    assert before==(d.pages.currentIndex(),d.outcome,d.open_components_requested)
    QDialog.done(d,QDialog.Rejected)


@pytest.mark.parametrize("decision",["update"],indirect=True)
def test_update_offer_changed_during_reading_cannot_accept(decision):
    d=decision.d
    class Changed(QDialog):
        def closeEvent(self,event):
            d._update_offer=("different","stable","different notes")
            event.accept()
    r=Changed(d)
    r.setProperty("collectigenLearningLibraryOwner",True)
    r.show()
    d.accept()
    assert not decision.results and d.isVisible()


def test_setup_finish_saves_only_temporary_preferences_and_returns_once(qt_test_scope,tmp_path,monkeypatch):
    from core.settings import AppSettings
    d,service,errors=onboarding_usage_rig(tmp_path,monkeypatch)
    results=[]
    d.finished.connect(results.append)
    d.remember_model_use.setChecked(True)
    finish(d)
    assert not errors and results==[QDialog.Accepted]
    assert d.outcome=="completed" and service.summary()["enabled"]
    assert AppSettings.load(tmp_path/"settings.json").onboarding_status=="completed"
    d.accept()
    assert results==[QDialog.Accepted]


def test_failed_note_save_then_readback_and_deliberate_return(decision,library,monkeypatch):
    o=decision
    guide,lib=read(o.d,library)
    lib._reader.close()
    lib.notes_button.click()
    note="Synthetic "+o.context+" independent reading note"
    QTest.keyClicks(lib.note,note)
    monkeypatch.setattr(QMessageBox,"warning",lambda *a,**k:QMessageBox.Cancel)
    save=library[0].save_note
    def fail(*a,**k):raise OSError("Synthetic note save failure")
    monkeypatch.setattr(library[0],"save_note",fail)
    lib.save_note_button.click()
    wait_for(lambda:lib._task is None)
    o.action()
    assert lib._note_dirty() and not o.results and o.d.isVisible()
    monkeypatch.setattr(library[0],"save_note",save)
    lib.save_note_button.click()
    wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note(lib._current.topic.topic_id)==note
    lib.close()
    guide.close()
    assert not o.results
    o.action()
    assert o.results==[QDialog.Rejected]


@pytest.mark.parametrize("theme",["light","dark"])
def test_visible_exact_f1_all_setup_pages_and_update(decision,library,guided_source_font,theme):
    from qt_app.theme import apply_theme
    o=decision
    apply_theme(o.scope.app,theme)
    group=theme+"-"+o.kind
    capture(o.d,group,"01_source_decision")
    o.d.activateWindow()
    o.d.help_button.setFocus()
    wait_for(o.d.help_button.hasFocus)
    QTest.keyClick(o.d.help_button,Qt.Key_F1)
    wait_for(lambda:o.d.help_button._help_dialog is not None and o.d.help_button._help_dialog.isVisible())
    assert o.d.help_button._help_dialog.windowModality()==Qt.WindowModal
    o.d.help_button._help_dialog.close()
    guide,lib=read(o.d,library)
    assert lib._context==o.context
    scroll(lib._reader.guide,lib._reader,group,"02_entire_guide")
    lib._reader.close()
    lib.close()
    guide.close()
    assert not o.results
    o.action()
    assert o.results==[QDialog.Rejected]
