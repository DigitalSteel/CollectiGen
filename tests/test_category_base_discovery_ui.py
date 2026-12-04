from __future__ import annotations


def _report():
    from core.category_base_discovery import (
        CategoryBaseCandidate,CategoryBaseDiscoveryReport,
    )

    safe=CategoryBaseCandidate(
        category_id="hair",category="Hair",category_path="Appearance → Hair",
        target_id="hair",target="hair",match_basis="stable_id",
        before="Derived exact-identity fallback; no direct canonical Category Base relationship.",
        after="One reviewed canonical Category Base relationship with the same effective Tag target.",
        effective_target_unchanged=True,direct_member_count=23,
        affected_direct_member_count=22,descendant_category_count=0,
        descendant_member_count=0,tag_specific_base_override_count=7,
        downstream_effects=(
            "Would replace derived name matching with portable authority.",
            "Existing Tag-specific Broader Tags remain authoritative.",
            "Would not confirm a Tag on an image or rewrite Image Knowledge.",
        ),
    )
    held=CategoryBaseCandidate(
        category_id="animal",category="Animal",category_path="Appearance → Animal",
        target_id="animal",target="animal",match_basis="stable_id",
        before=safe.before,after=safe.after,effective_target_unchanged=True,
        direct_member_count=2,affected_direct_member_count=1,
        descendant_category_count=3,descendant_member_count=50,
        tag_specific_base_override_count=10,
        downstream_effects=safe.downstream_effects,
    )
    return CategoryBaseDiscoveryReport((safe,held),259,0,0)


def test_category_base_discovery_dialog_routes_all_candidates_and_is_bounded_at_1080p(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QItemSelectionModel
    from PySide6.QtWidgets import QApplication
    from qt_app.category_base_discovery_dialog import CategoryBaseDiscoveryDialog

    app=QApplication.instance() or QApplication([])
    dialog=CategoryBaseDiscoveryDialog(_report())
    dialog.show(); app.processEvents()
    try:
        assert dialog.model.total_count==2
        assert "Exact candidates: 2" in dialog.summary.text()
        assert "ready to apply: 1" in dialog.summary.text()
        assert "explicit direct/descendant" in dialog.summary.text()
        index=dialog.model.index(0,0)
        dialog.results.selectionModel().select(
            index,QItemSelectionModel.ClearAndSelect|QItemSelectionModel.Rows,
        )
        dialog.results.setCurrentIndex(index); app.processEvents()
        assert dialog.results.horizontalScrollBar().maximum()==0
        assert dialog.open_button.isEnabled()
        assert "Direct members affected: 22 of 23" in dialog.detail.toPlainText()
        assert "Descendant scope: 0 Categories / 0 members" in dialog.detail.toPlainText()
        assert dialog.open_button.accessibleDescription()
        button_bottom=dialog.open_button.mapTo(
            dialog,dialog.open_button.rect().bottomLeft(),
        ).y()
        assert button_bottom<=dialog.height()
        held_index=dialog.model.index(1,0)
        dialog.results.selectionModel().select(
            held_index,QItemSelectionModel.ClearAndSelect|QItemSelectionModel.Rows,
        )
        dialog.results.setCurrentIndex(held_index); app.processEvents()
        assert dialog.open_button.isEnabled()
        assert dialog.open_button.text()=="Review Held Candidate…"
        assert "Held: descendant scope decision" in dialog.detail.toPlainText()
        dialog._open_selected()
        assert dialog.selected_candidate().category_id=="animal"
        # A completed dialog must not publish a second candidate. Each new
        # review gets a new report dialog, matching the production caller.
        dialog.results.setCurrentIndex(index); app.processEvents()
        dialog._open_selected()
        assert dialog.selected_candidate().category_id=="animal"
        ready=CategoryBaseDiscoveryDialog(_report())
        try:
            ready.show(); app.processEvents()
            ready.results.setCurrentIndex(ready.model.index(0,0))
            ready._open_selected()
            assert ready.selected_candidate().category_id=="hair"
        finally:
            ready.close(); app.processEvents()
    finally:
        dialog.close(); app.processEvents()
