from __future__ import annotations


def _report():
    from core.tag_broader_discovery import (
        TagBroaderDiscoveryReport,TagBroaderProposal,
    )

    common={
        "target_id":"light","target":"light",
        "target_category_id":"lighting",
        "target_category_path":"Scene → Lighting",
        "pattern_id":"common_lighting",
        "pattern_name":"Common lighting vocabulary",
        "pattern_source":"default","confidence":0.98,
        "basis":"Exact enabled reusable pattern.",
        "evidence_fingerprint":"evidence",
    }
    safe=TagBroaderProposal(
        tag_id="backlighting",tag="backlighting",category_id="lighting",
        category_path="Scene → Lighting",
        source_key="tag_broader:backlighting:evidence",
        proposed_category_id="lighting",
        proposed_category_path="Scene → Lighting",**common,
    )
    held=TagBroaderProposal(
        tag_id="sidelighting",tag="sidelighting",category_id="other",
        category_path="Other",
        source_key="tag_broader:sidelighting:evidence",
        proposed_category_id="lighting",
        proposed_category_path="Scene → Lighting",
        review_boundary="category_change_required",**common,
    )
    return TagBroaderDiscoveryReport(
        (safe,),(),"authority",13_967,0,0,(held,),
    ),safe,held


def test_broader_discovery_dialog_queues_ready_or_held_row_and_fits_1080p(
    monkeypatch,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QItemSelectionModel
    from PySide6.QtWidgets import QApplication
    from qt_app.tag_broader_discovery_dialog import TagBroaderDiscoveryDialog

    app=QApplication.instance() or QApplication([])
    report,safe,held=_report()
    dialog=TagBroaderDiscoveryDialog(report,(safe,),(held,))
    dialog.show(); app.processEvents()
    try:
        assert dialog.model.total_count==2
        assert "New ready proposals: 1" in dialog.summary.text()
        assert "Held for broader Category review: 1" in dialog.summary.text()
        safe_index=dialog.model.index(0,0)
        dialog.results.selectionModel().select(
            safe_index,QItemSelectionModel.ClearAndSelect|QItemSelectionModel.Rows,
        )
        dialog.results.setCurrentIndex(safe_index); app.processEvents()
        assert dialog.results.horizontalScrollBar().maximum()==0
        assert dialog.queue_button.isEnabled()
        assert "backlighting → light" in dialog.detail.toPlainText()
        assert dialog.queue_button.accessibleDescription()
        assert dialog.queue_button.mapTo(
            dialog,dialog.queue_button.rect().bottomLeft(),
        ).y()<=dialog.height()

        held_index=dialog.model.index(1,0)
        dialog.results.selectionModel().select(
            held_index,QItemSelectionModel.ClearAndSelect|QItemSelectionModel.Rows,
        )
        dialog.results.setCurrentIndex(held_index); app.processEvents()
        assert dialog.queue_button.isEnabled()
        assert dialog.queue_button.text()=="Queue Held Finding for Review…"
        assert "Held: Category move required" in dialog.detail.toPlainText()
        assert "Other → Scene → Lighting" in dialog.detail.toPlainText()
        dialog._queue_selected()
        assert dialog.selected_candidate()==held

        dialog.results.selectionModel().select(
            safe_index,QItemSelectionModel.ClearAndSelect|QItemSelectionModel.Rows,
        )
        dialog.results.setCurrentIndex(safe_index); app.processEvents()
        dialog._queue_selected()
        assert dialog.selected_candidate()==safe
        assert dialog.selected_candidate()!=held
    finally:
        dialog.close(); app.processEvents()
