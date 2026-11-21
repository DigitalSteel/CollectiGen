from __future__ import annotations


def test_organization_dialog_pages_selected_plan_and_fits_1080p(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog,QMessageBox
    from core.tag_template_organization import (
        TAG_TEMPLATE_ORGANIZE_CREATE,TagTemplateDestinationPlan,
        TagTemplateOrganizationItem,TagTemplateOrganizationReport,
    )
    from qt_app.tag_template_organization_dialog import (
        TagTemplateOrganizationDialog,
    )

    app=QApplication.instance() or QApplication([])
    destination=TagTemplateDestinationPlan(
        "panties_category","Underwear → Panties","Reviewed Category Base",
        False,"tag_template_category.color",
        "Underwear → Panties → Panties — Color","Create derived Category",
    )
    items=tuple(
        TagTemplateOrganizationItem(
            result_id=f"tag_template_expansion.{index:03}",
            value_id=f"color_{index:03}",value=f"color {index:03}",
            tag=f"color {index:03} panties",expansion_outcome="missing",
            existing_tag_ids=(),current_categories=(),
            destination_category_id=destination.category_id,
            destination_category=destination.category,
            action=TAG_TEMPLATE_ORGANIZE_CREATE,
        ) for index in range(205)
    )
    report=TagTemplateOrganizationReport(
        "tag_template.panties",2,"{color} panties","template-fingerprint",
        "expansion-fingerprint",destination,items,
        tuple(item.result_id for item in items),7,
    )
    dialog=TagTemplateOrganizationDialog(report)
    dialog.show(); app.processEvents()
    try:
        assert dialog.model.rowCount()==200
        assert dialog.model.total_count==205
        assert "Saved selected results: 205" in dialog.summary.text()
        assert "Create: 205" in dialog.summary.text()
        assert "Reviewed Category Base" in dialog.destination.text()
        assert "Create and organize opens a separate exact-scope confirmation" in dialog.findChildren(type(dialog.summary))[1].text()
        assert dialog.create_button.isEnabled()
        assert dialog.create_button.text()=="Create and Organize…"
        assert dialog.load_more.isVisible()
        assert "Rendered canonical name: color 000 panties" in dialog.detail.toPlainText()
        assert dialog.results.horizontalScrollBar().maximum()==0
        assert dialog.height()<=800

        dialog.load_more.click(); app.processEvents()
        assert dialog.model.rowCount()==205
        assert dialog.counts.text()=="Showing 205 of 205 selected plan results"
        prompts=[]
        monkeypatch.setattr(
            "qt_app.tag_template_organization_dialog.question_with_learning",
            lambda *args:(prompts.append(args) or QMessageBox.Yes),
        )
        dialog.create_button.click(); app.processEvents()
        assert dialog.result()==QDialog.Accepted and dialog.create_requested
        assert "Image Knowledge" in prompts[0][2]
        assert "Created" not in prompts[0][2]
    finally:
        dialog.close(); app.processEvents()
