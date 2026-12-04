from dataclasses import replace
from pathlib import Path

import pytest

from core.export_profile import ExportProfile
from core.training_candidate_selection import TrainingCandidate, TrainingCandidatePlan, TrainingGoal
from core.training_configuration import TrainingConfiguration, package_caption


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _plan():
    candidate = TrainingCandidate(Path("synthetic.png"), "library:one", {}, None, "include", "training", "Synthetic",
        caption="青い帽子, café", projection_decisions=tuple(
            {"source_value": f"fact {index}", "source": f"Character {index % 2 + 1}",
             "owner_scope": f"character:{index % 2 + 1}", "action": "emitted", "output": f"fact {index}"}
            for index in range(20_000)))
    return TrainingCandidatePlan(TrainingGoal("Character identity", kind="character"), "Synthetic", "scope",
        ExportProfile(), (candidate,), configuration=TrainingConfiguration())


def test_caption_view_bounds_facts_text_and_preserves_exact_owner_on_last_page(app):
    from qt_app.training_caption_review_view import TrainingCaptionReviewView
    plan = _plan()
    view = TrainingCaptionReviewView()
    try:
        view.resize(1000, 580)
        view.set_candidate(plan, plan.candidates[0], can_edit=True)
        view.show(); app.processEvents()
        assert view.tree.topLevelItemCount() == 50
        assert view.fact_page.maximum() == 400
        view.fact_page.setValue(400)
        view.tree.setCurrentItem(view.tree.topLevelItem(49))
        assert "fact 19999" in view.detail.text.toPlainText()
        assert "character:2" in view.detail.text.toPlainText()
        assert view.caption.text.toPlainText() == package_caption(plan.candidates[0].caption, plan.configuration)
        changes = []
        view.edit_requested.connect(changes.append)
        view.edit.click()
        assert changes == [plan.candidates[0].stable_id]
        view.clear("Refresh required")
        assert view.tree.topLevelItemCount() == 0
        assert not view.edit.isEnabled() and not view.back.isEnabled()
        assert not view.caption.text.toPlainText() and not view.detail._text and not view.context._text
        assert view._candidate is None
    finally:
        view.close(); app.processEvents()


def test_caption_view_long_unicode_is_paged_without_horizontal_overflow(app):
    from qt_app.training_caption_review_view import TrainingCaptionReviewView
    plan = _plan()
    candidate = replace(plan.candidates[0], caption="界" * 20_000, projection_decisions=(
        {"source_value": "界" * 20_000, "source": "Owner", "action": "omitted", "reason": "Explicit profile"},))
    plan = replace(plan, candidates=(candidate,))
    view = TrainingCaptionReviewView()
    try:
        view.resize(1000, 600); view.show()
        view.set_candidate(plan, candidate)
        app.processEvents()
        assert len(view.caption.text.toPlainText()) == 4096
        assert view.caption.page.maximum() == 5
        view.caption.page.setValue(5)
        assert view.caption.text.toPlainText() == "界" * 3616
        assert view.caption.text.horizontalScrollBar().maximum() == 0
        assert len(view.tree.topLevelItem(0).text(0)) <= 161
        assert view.detail.page.maximum() > 1
    finally:
        view.close(); app.processEvents()


def test_dialog_caption_tab_keeps_exact_selection_and_refuses_stale_edit(app):
    from qt_app.training_candidate_plan_dialog import TrainingCandidatePlanDialog, CandidateFixAction
    # Keep construction cheap; separate test covers 20k projection decisions.
    plan = _plan()
    first = replace(plan.candidates[0], projection_decisions=())
    second = replace(first, image=Path("second.png"), stable_id="library:two", caption="Second caption")
    plan = replace(plan, candidates=(first, second))
    before = plan.to_manifest_dict()
    dialog = TrainingCandidatePlanDialog(plan, can_fix=True)
    try:
        dialog.show(); app.processEvents()
        dialog._focus_candidate(second.stable_id)
        dialog.tabs.setCurrentWidget(dialog.caption_review)
        app.processEvents()
        assert dialog.caption_review._candidate.stable_id == second.stable_id
        assert dialog.caption_review.caption.text.toPlainText() == "Second caption"
        requests = []
        dialog.fix_requested.connect(requests.append)
        dialog.caption_review.edit.click()
        assert requests[-1].stable_id == second.stable_id
        assert requests[-1].action == CandidateFixAction.KNOWLEDGE
        dialog.require_evidence_refresh("Synthetic source change")
        assert not dialog.caption_review.edit.isEnabled()
        dialog._edit_caption_candidate(second.stable_id)
        assert len(requests) == 1
        dialog.adopt_refreshed_plan(replace(plan), second.stable_id)
        assert dialog.caption_review._candidate.stable_id == second.stable_id
        dialog.caption_review.back.click()
        assert dialog.tabs.currentIndex() == 0
        assert dialog._selected_candidate().stable_id == second.stable_id
        dialog.candidate_search.setText("no match"); dialog._filter_candidates()
        dialog.tabs.setCurrentWidget(dialog.caption_review)
        assert dialog.caption_review._candidate is None
        assert not dialog.caption_review.caption._text
        assert plan.to_manifest_dict() == before
    finally:
        dialog._refresh_required = False
        dialog.close(); app.processEvents()


def test_caption_page_enter_and_context_keyboard_keep_the_dialog_open(app):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from qt_app.training_candidate_plan_dialog import TrainingCandidatePlanDialog
    plan = _plan()
    candidate = replace(plan.candidates[0], caption="Long caption " * 1_000,
                        projection_decisions=plan.candidates[0].projection_decisions[:120])
    plan = replace(plan, candidates=(candidate,))
    dialog = TrainingCandidatePlanDialog(plan)
    try:
        dialog.show(); app.processEvents()
        dialog._focus_candidate(candidate.stable_id)
        dialog.tabs.setCurrentWidget(dialog.caption_review)
        view = dialog.caption_review
        for spin in (view.fact_page, view.caption.page):
            spin.lineEdit().setFocus()
            spin.lineEdit().selectAll()
            QTest.keyClicks(spin.lineEdit(), "2")
            QTest.keyClick(spin.lineEdit(), Qt.Key_Return)
            app.processEvents()
            assert spin.value() == 2
            assert dialog.isVisible()
        view.context_button.setFocus()
        QTest.keyClick(view.context_button, Qt.Key_Space)
        assert not view.context.isHidden()
        assert "Exact tokenizer measurement is unavailable" in view.context._text
        assert view.fact_page.value() == 2
        changed = replace(plan, configuration=replace(plan.configuration,
                            caption_prefix_policy="trigger", trigger_term="new trigger"))
        dialog.adopt_refreshed_plan(changed, candidate.stable_id)
        assert view.caption._text.startswith("new trigger, ")
        assert "Package caption" in view.caption.status.text()
        dialog.set_review_busy(True, "Synthetic refresh")
        assert view._candidate is None and not view.edit.isEnabled()
        dialog.set_review_busy(False)
        assert view._candidate is candidate
    finally:
        dialog._refresh_required = False
        dialog.close(); app.processEvents()
