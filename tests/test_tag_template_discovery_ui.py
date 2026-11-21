from __future__ import annotations


def _report():
    from core.tag_template_discovery import (
        TagTemplateCandidate,TagTemplateDiscoveryReport,TagTemplateMatch,
    )

    match=TagTemplateMatch(
        tag_id="blue_fur",tag="blue fur",matched_name="blue fur",
        name_basis="Exact canonical name",value_id="blue",value="blue",
        category_id="appearance_fur",category="Appearance → Fur",
        base_resolution="Reviewed Tag-specific Broader Tag",
        modifier_resolution="Matches existing reviewed modifier value",
    )
    ready=TagTemplateCandidate(
        id="tag_template_candidate.ready",template="{color} fur",
        anchor_ids=("fur",),anchor="fur",anchor_forms=("fur",),
        anchor_basis="Exact canonical name",modifier_family_id="modifier_color",
        modifier_family="Color",placeholder="color",token_position="prefix",
        policy_source="Explicit reviewed policy",policy_fingerprint="policy-1",
        matches=(match,),
    )
    held=TagTemplateCandidate(
        id="tag_template_candidate.held",template="horn {style}",
        anchor_ids=("horn_a","horn_b"),anchor="horn A / horn B",anchor_forms=("horn",),
        anchor_basis="Ambiguous exact canonical or Other Name",
        modifier_family_id="modifier_style",modifier_family="Style",
        placeholder="style",token_position="suffix",policy_source="No unique anchor authority",
        policy_fingerprint="",matches=(match,),
        hold_reasons=("The exact anchor name belongs to more than one stable Tag.",),
    )
    return TagTemplateDiscoveryReport((ready,held),13_967,0,0)


def test_template_discovery_dialog_discloses_every_match_and_fits_1080p(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.tag_template_discovery_dialog import TagTemplateDiscoveryDialog

    app=QApplication.instance() or QApplication([])
    dialog=TagTemplateDiscoveryDialog(_report())
    dialog.show(); app.processEvents()
    try:
        assert dialog.model.total_count==2
        assert dialog.match_model.total_count==1
        assert "Candidate families: 2" in dialog.summary.text()
        assert "Ready for later review: 1" in dialog.summary.text()
        assert "changes nothing" in dialog.findChildren(type(dialog.summary))[1].text().casefold()
        assert "separate confirmation can approve a disabled template" in dialog.findChildren(type(dialog.summary))[1].text()
        assert "Stable anchor: fur (fur)" in dialog.detail.toPlainText()
        assert dialog.candidate_counts.text()=="Showing 2 of 2 candidate families"
        assert dialog.match_counts.text()=="Showing 1 of 1 exact decompositions"
        assert dialog.results.horizontalScrollBar().maximum()==0
        assert dialog.matches.horizontalScrollBar().maximum()==0
        assert dialog.height()<=800
    finally:
        dialog.close(); app.processEvents()


def test_template_discovery_dialog_pages_every_retained_family_and_match(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from dataclasses import replace
    from PySide6.QtWidgets import QApplication
    from core.tag_template_discovery import TagTemplateDiscoveryReport
    from qt_app.tag_template_discovery_dialog import TagTemplateDiscoveryDialog

    app=QApplication.instance() or QApplication([])
    base=_report().candidates[0]
    matches=tuple(
        replace(
            base.matches[0],tag_id=f"blue_fur_{index:03}",
            tag=f"blue fur {index:03}",matched_name=f"blue fur {index:03}",
        )
        for index in range(205)
    )
    candidates=tuple(
        replace(
            base,id=f"tag_template_candidate.{index:03}",
            template=f"{{color}} fur {index:03}",matches=matches if index==0 else base.matches,
        )
        for index in range(205)
    )
    dialog=TagTemplateDiscoveryDialog(
        TagTemplateDiscoveryReport(candidates,20_000,0,0),
    )
    dialog.show(); app.processEvents()
    try:
        assert dialog.model.rowCount()==200
        assert dialog.model.total_count==205
        assert dialog.candidate_load_more.isVisible()
        dialog.candidate_load_more.click(); app.processEvents()
        assert dialog.model.rowCount()==205

        dialog.results.setCurrentIndex(dialog.model.index(0,0)); app.processEvents()
        assert dialog.match_model.rowCount()==200
        assert dialog.match_model.total_count==205
        assert dialog.match_load_more.isVisible()
        dialog.match_load_more.click(); app.processEvents()
        assert dialog.match_model.rowCount()==205
        assert dialog.match_counts.text()=="Showing 205 of 205 exact decompositions"
    finally:
        dialog.close(); app.processEvents()


def test_only_a_ready_family_can_continue_to_expansion_preview(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.tag_template_discovery_dialog import TagTemplateDiscoveryDialog

    app=QApplication.instance() or QApplication([])
    report=_report(); dialog=TagTemplateDiscoveryDialog(report)
    dialog.show(); app.processEvents()
    try:
        assert dialog.preview_button.isEnabled()
        dialog.results.setCurrentIndex(dialog.model.index(1,0)); app.processEvents()
        assert not dialog.preview_button.isEnabled()
        assert dialog.selected_candidate is None
        dialog.results.setCurrentIndex(dialog.model.index(0,0)); app.processEvents()
        dialog.preview_button.click(); app.processEvents()
        assert dialog.selected_candidate is report.candidates[0]
    finally:
        dialog.close(); app.processEvents()


def test_template_expansion_dialog_pages_every_result_and_fits_1080p(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from core.tag_template_expansion import (
        TAG_TEMPLATE_MISSING,TAG_TEMPLATE_TOMBSTONED,
        TagTemplateExpansionItem,TagTemplateExpansionReport,
    )
    from qt_app.tag_template_expansion_dialog import TagTemplateExpansionDialog

    app=QApplication.instance() or QApplication([])
    candidate=_report().candidates[0]
    items=tuple(
        TagTemplateExpansionItem(
            id=f"tag_template_expansion.{index:03}",value_id=f"value_{index:03}",
            value=f"value {index:03}",generated_tag=f"value {index:03} fur",
            normalized_tag=f"value {index:03} fur",outcome=(
                TAG_TEMPLATE_TOMBSTONED if index==204 else TAG_TEMPLATE_MISSING
            ),
            identity_basis="No active exact identity",
            hold_reasons=(
                ("Deletion history reserves this identity.",) if index==204 else ()
            ),
        ) for index in range(205)
    )
    dialog=TagTemplateExpansionDialog(
        TagTemplateExpansionReport(candidate,items,205,0),
    )
    dialog.show(); app.processEvents()
    try:
        assert dialog.model.rowCount()==200
        assert dialog.model.total_count==205
        assert "Potential values: 205" in dialog.summary.text()
        assert "New (missing): 204" in dialog.summary.text()
        assert dialog.approve_button.isEnabled()
        assert dialog.approve_button.text()=="Approve Template…"
        assert dialog.select_ready.text()=="Select All Ready"
        assert dialog.load_more.isVisible()
        assert "Rendered canonical name: value 000 fur" in dialog.detail.toPlainText()
        assert dialog.results.horizontalScrollBar().maximum()==0
        assert dialog.height()<=800
        assert dialog.model.selected_ids==()
        first_index=dialog.model.index(0,0)
        assert dialog.model.setData(first_index,Qt.Checked,Qt.CheckStateRole)
        assert dialog.model.selected_ids==("tag_template_expansion.000",)
        dialog.clear_selection.click(); app.processEvents()
        assert dialog.model.selected_ids==()
        dialog.select_ready.click(); app.processEvents()
        assert len(dialog.model.selected_ids)==204
        assert "204 of 204 ready" in dialog.selection_count.text()
        dialog.load_more.click(); app.processEvents()
        assert dialog.model.rowCount()==205
        assert dialog.counts.text()=="Showing 205 of 205 expansion results"
        held_index=dialog.model.index(204,0)
        assert dialog.model.data(held_index,Qt.CheckStateRole) is None
        assert not (dialog.model.flags(held_index)&Qt.ItemIsUserCheckable)
        dialog.approve_button.click(); app.processEvents()
        assert dialog.approve_requested
        assert len(dialog.selected_result_ids)==204
        assert "tag_template_expansion.204" not in dialog.selected_result_ids
    finally:
        dialog.close(); app.processEvents()


def test_template_expansion_dialog_restores_ready_saved_selection(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core.tag_template_expansion import (
        TAG_TEMPLATE_MISSING,TAG_TEMPLATE_TOMBSTONED,
        TagTemplateExpansionItem,TagTemplateExpansionReport,
    )
    from qt_app.tag_template_expansion_dialog import TagTemplateExpansionDialog

    app=QApplication.instance() or QApplication([])
    candidate=_report().candidates[0]
    ready_id="tag_template_expansion.ready"
    held_id="tag_template_expansion.held"
    items=(
        TagTemplateExpansionItem(
            id=ready_id,value_id="blue",value="blue",generated_tag="blue fur",
            normalized_tag="blue fur",outcome=TAG_TEMPLATE_MISSING,
            identity_basis="No active exact identity",
        ),
        TagTemplateExpansionItem(
            id=held_id,value_id="red",value="red",generated_tag="red fur",
            normalized_tag="red fur",outcome=TAG_TEMPLATE_TOMBSTONED,
            identity_basis="Deletion history reserves this identity",
            hold_reasons=("Deletion history reserves this identity.",),
        ),
    )
    dialog=TagTemplateExpansionDialog(
        TagTemplateExpansionReport(candidate,items,2,0),
        initial_selected_ids=(ready_id,held_id,"tag_template_expansion.removed"),
    )
    dialog.show(); app.processEvents()
    try:
        assert dialog.model.selected_ids==(ready_id,)
        assert dialog.unavailable_initial_result_ids==(
            held_id,"tag_template_expansion.removed",
        )
        assert "Restored 1 ready result" in dialog.saved_selection_status.text()
        assert "2 previously selected result" in dialog.saved_selection_status.text()

        dialog.approve_button.click(); app.processEvents()
        assert dialog.selected_result_ids==(ready_id,)
    finally:
        dialog.close(); app.processEvents()


def test_template_selection_model_enforces_the_per_plan_limit(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from qt_app.components import IncrementalResultRow
    from qt_app.tag_template_expansion_dialog import (
        TagTemplateExpansionSelectionModel,
    )

    app=QApplication.instance() or QApplication([])
    ids=tuple(f"tag_template_expansion.{index}" for index in range(3))
    model=TagTemplateExpansionSelectionModel(
        ("Generated Tag",),selectable_ids=ids,max_selected=2,
    )
    model.set_rows(tuple(
        IncrementalResultRow(stable_id,(stable_id,)) for stable_id in ids
    ))

    model.set_selected_ids(ids)
    assert model.selected_ids==ids[:2]
    assert not model.setData(model.index(2,0),Qt.Checked,Qt.CheckStateRole)
    assert model.selected_ids==ids[:2]
