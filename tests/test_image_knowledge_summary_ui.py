from __future__ import annotations


def _app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def test_summary_disclosures_keep_current_image_detail_compact_and_accessible(monkeypatch):
    app = _app(monkeypatch)
    from qt_app.image_knowledge_summary import ImageKnowledgeSummaryWidget

    widget = ImageKnowledgeSummaryWidget()
    edits = []
    widget.edit_requested.connect(lambda: edits.append(True))
    tags = tuple(f"tag-{index:02}" for index in range(14))
    descriptions = ("First description.", "Second description.", "Third description.")
    widget.set_summary(
        image_key="library:hero.png",
        status="Needs one description review.",
        tags=tags,
        descriptions=descriptions,
        characters=("Example Hero",),
        source_overview="Sidecar available; Metadata unavailable.",
        source_details=(
            "Stable identity: library:hero.png",
            "Image path: C:/synthetic/hero.png",
            "Sidecar path: C:/synthetic/hero.tags.json",
        ),
        issues=("Description needs review.",),
    )
    widget.show()
    app.processEvents()

    assert widget.tags_group.title() == "Confirmed Tags (14)"
    assert widget.descriptions_group.title() == "Confirmed Descriptions (3)"
    assert widget.characters_group.title() == "Characters (1)"
    assert widget.tags_disclosure.text() == "Show All Tags (14)"
    assert widget.tags_disclosure.accessibleName() == "Show All Tags (14)"
    assert widget.descriptions_disclosure.text() == "Show All Descriptions (3)"
    assert "tag-12" not in widget.tags_preview.text()
    assert "Third description." not in widget.descriptions_preview.text()
    assert not widget.source_details_text.isVisible()
    assert "Stable identity: library:hero.png" in widget.toPlainText()
    assert "Image path: C:/synthetic/hero.png" in widget.toPlainText()

    widget.tags_disclosure.click()
    widget.descriptions_disclosure.click()
    widget.source_details_button.click()
    widget.edit_button.click()
    app.processEvents()

    assert edits == [True]
    assert widget.tags_disclosure.text() == "Show Less Tags (14)"
    assert widget.tags_expanded.isVisible()
    assert "tag-13" in widget.tags_expanded.toPlainText()
    assert "Third description." in widget.descriptions_expanded.toPlainText()
    assert widget.source_details_text.isVisible()
    assert widget.source_details_text.toPlainText().endswith("hero.tags.json")

    # A refresh of the same image retains a deliberate disclosure choice.
    widget.set_summary(
        image_key="library:hero.png", status="Current after refresh.",
        tags=tags, descriptions=descriptions, characters=("Example Hero",),
        source_overview="Sidecar available.", source_details=("Stable identity: library:hero.png",),
    )
    assert widget.tags_expanded.isVisible()
    assert "tag-13" in widget.tags_expanded.toPlainText()
    assert widget.source_details_text.isVisible()

    # A same-image correction that shortens the content needs no disclosure.
    widget.set_summary(
        image_key="library:hero.png",status="Current after correction.",
        tags=("short",),descriptions=("Short description.",),
    )
    assert widget.tags_preview.isVisible()
    assert not widget.tags_expanded.isVisible()
    assert not widget.tags_disclosure.isVisible()
    assert widget.descriptions_preview.isVisible()

    # Another image begins compact and collapsed, avoiding stale details.
    widget.set_summary(
        image_key="library:other.png", status="Current.", tags=("other",),
        descriptions=("Other description.",), characters=(),
        source_overview="Image available.", source_details=("Stable identity: library:other.png",),
    )
    assert not widget.source_details_text.isVisible()
    assert "hero.png" not in widget.toPlainText()
    widget.close()


def test_long_preview_values_remain_bounded_but_expand_without_losing_text(monkeypatch):
    app = _app(monkeypatch)
    from PySide6.QtWidgets import QLabel
    from qt_app.image_knowledge_summary import ImageKnowledgeSummaryWidget

    widget = ImageKnowledgeSummaryWidget()
    huge_tag = "tag-" + ("x" * 1_000)
    huge_description = "Description " + ("y" * 1_000)
    tags = tuple(f"tag-{index:03}" for index in range(300)) + (huge_tag,)
    label_count = len(widget.findChildren(QLabel))
    widget.set_summary(
        image_key="library:large.png", status="Current.", tags=tags,
        descriptions=(huge_description,), characters=(),
        source_overview="Available.", source_details=("Stable identity: library:large.png",),
    )
    widget.resize(700, 400)
    widget.show()
    app.processEvents()

    assert len(widget.findChildren(QLabel)) == label_count
    assert widget.height() == 400
    assert len(widget.tags_preview.text()) <= widget.TAG_PREVIEW_CHARACTER_LIMIT
    assert len(widget.descriptions_preview.text()) <= widget.DESCRIPTION_PREVIEW_CHARACTER_LIMIT + 2
    assert widget.tags_disclosure.isVisible()
    assert widget.descriptions_disclosure.isVisible()
    assert widget.tags_expanded.maximumHeight() == widget.EXPANDED_DETAIL_HEIGHT
    assert widget.descriptions_expanded.maximumHeight() == widget.EXPANDED_DETAIL_HEIGHT

    widget.tags_disclosure.click()
    widget.descriptions_disclosure.click()
    app.processEvents()
    assert huge_tag in widget.tags_expanded.toPlainText()
    assert huge_description in widget.descriptions_expanded.toPlainText()
    assert huge_tag in widget.toPlainText()
    assert huge_description in widget.toPlainText()
    widget.set_summary(image_key="library:single-long.png",status="Current.",
                       tags=(huge_tag,),descriptions=(huge_description,))
    app.processEvents()
    assert len(widget.tags_preview.text())<=widget.TAG_PREVIEW_CHARACTER_LIMIT
    assert widget.width()==700
    assert widget.scroll.horizontalScrollBar().maximum()==0
    widget.tags_disclosure.click()
    assert widget.tags_expanded.toPlainText()==huge_tag
    widget.close()


def test_plain_text_state_clears_prior_sections_and_literal_markup(monkeypatch):
    app = _app(monkeypatch)
    from qt_app.image_knowledge_summary import ImageKnowledgeSummaryWidget

    widget = ImageKnowledgeSummaryWidget()
    widget.set_summary(
        image_key="library:markup.png", status="<b>Reported</b>",
        tags=("<tag>",), descriptions=("<description>",), characters=(),
        source_overview="<source>", source_details=("Path: <exact>",),
    )
    widget.show()
    app.processEvents()
    assert widget.status_label.text() == "<b>Reported</b>"
    assert widget.status_label.textFormat().name == "PlainText"
    assert widget.tags_preview.text() == "<tag>"

    widget.setPlainText("Reading Image Knowledge…")
    app.processEvents()
    assert widget.toPlainText() == "Reading Image Knowledge…"
    assert not widget.edit_button.isVisible()
    assert not widget.tags_group.isVisible()
    assert not widget.source_details_group.isVisible()
    assert widget.tags_preview.text()==""
    assert widget.tags_expanded.toPlainText()==""
    assert widget.source_details_text.toPlainText()==""
    widget.close()


def test_complete_stage_can_omit_redundant_status_block(monkeypatch):
    app = _app(monkeypatch)
    from qt_app.image_knowledge_summary import ImageKnowledgeSummaryWidget

    widget = ImageKnowledgeSummaryWidget()
    widget.set_summary(
        image_key="library:complete.png",status="",tags=("solo",),
        descriptions=("A complete synthetic description.",),
        source_overview="Sidecar available.",
    )
    widget.show(); app.processEvents()

    assert not widget.status_label.isVisible()
    assert not widget.toPlainText().startswith("\n")
    assert "Image Knowledge complete" not in widget.toPlainText()
    assert widget.edit_button.isVisible()
    assert widget.tags_group.isVisible()
    widget.setPlainText("Refreshing this image…")
    assert widget.status_label.isVisible()
    assert widget.toPlainText()=="Refreshing this image…"
    widget.close()


def test_dataset_complete_stage_suppresses_only_ready_summary_status():
    from types import SimpleNamespace
    from qt_app.dataset_page import DatasetPage

    ready=SimpleNamespace(
        ready=True,label="Image Knowledge complete",
        detail="Image Knowledge complete.",
    )
    held=SimpleNamespace(
        ready=False,label="Needs fact review",
        detail="One Description needs review.",
    )

    assert DatasetPage._inspector_summary_status(ready,"complete")==""
    assert "Image Knowledge complete" in DatasetPage._inspector_summary_status(
        ready,"all",
    )
    assert DatasetPage._inspector_summary_status(held,"complete")==(
        "Needs fact review\nOne Description needs review."
    )
    assert "assessment pending" in DatasetPage._inspector_summary_status(
        None,"complete",
    )


def test_zero_deduction_review_explains_exact_value_in_inspector():
    from core.image_workflow_state import ImageWorkflowState,ImageWorkflowScoreComponent,ImageWorkflowScoreIssue
    from qt_app.ingest_page import IngestPage
    state=ImageWorkflowState(
        "review","yellow","Needs fact review","",100,False,
        score_components=(ImageWorkflowScoreComponent("review_resolution",30,30),),
        score_issues=(ImageWorkflowScoreIssue(
            "typed_tag_boundary_review","Confirmed Tag needs review: <exact value>",0,
            "review_resolution","Open Edit Image Data and choose Review Value.",
        ),),
    )
    text=IngestPage._workflow_recommendation(state)
    assert "100/100" in text and "Review score 30/30" in text
    assert "Review required despite the completeness score" in text
    assert "&lt;exact value&gt;" in text and "<exact value>" not in text


def test_editor_boundary_review_targets_staged_values_and_undo(monkeypatch,tmp_path):
    from PySide6.QtCore import QCoreApplication,QEvent
    from PySide6.QtGui import QFont,QFontDatabase,QImage
    from core import AppSettings,CharacterDatabase,ImageRecord,TagDatabase
    from qt_app.gallery import ImageKnowledgeBadge
    from core.image_workflow_state import image_knowledge_coverage
    import qt_app.image_data_editor as module
    app=_app(monkeypatch)
    import os
    from pathlib import Path
    from qt_app.theme import apply_theme
    old_font=app.font(); old_palette=app.palette(); old_stylesheet=app.styleSheet()
    for filename in ("segoeui.ttf","segoeuib.ttf"):
        font_path=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"/filename
        if font_path.is_file():QFontDatabase.addApplicationFont(str(font_path))
    app.setFont(QFont("Segoe UI",10))
    apply_theme(app,"dark",False)
    monkeypatch.setattr(module,"CATEGORIES_PATH",tmp_path/"categories.json")
    path=tmp_path/"synthetic-boundary.png"
    pixels=QImage(64,64,QImage.Format_RGB32); pixels.fill(0xff777777); pixels.save(str(path))
    record=ImageRecord(path)
    tag="A woman stands near the window in a quiet room."
    description="blue_hair"
    record.annotation.sdxl_tags=["general",tag]
    record.annotation.plain_language=[description,"A quiet room contains a window."]
    record.save_sidecar(force=True)
    before=record.sidecar_path.read_bytes()
    knowledge=TagDatabase(tmp_path/"tags.json")
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    editor=module.ImageDataEditor(record,knowledge=knowledge,characters=characters,
        settings=AppSettings(),allow_ai=False,image_knowledge_only=True)
    badge=ImageKnowledgeBadge()
    try:
        editor.resize(1920,1000); editor.show(); app.processEvents()
        assert editor.boundary_review_panel.isVisible()
        assert editor.boundary_review_values.count()==2
        editor.boundary_review_values.setCurrentIndex(0)
        editor.boundary_review_button.click(); app.processEvents()
        assert editor.tabs.currentWidget() is editor.image_data_tab
        assert editor.tag_chips.selected_values()==(tag,)
        tag_capture=tmp_path/"boundary-tags-1080p.png"
        assert editor.grab().save(str(tag_capture))
        editor._remove_selected_confirmed_tags(); app.processEvents()
        assert editor.boundary_review_values.count()==1
        editor.undo_tag_button.click(); app.processEvents()
        assert editor.boundary_review_values.count()==2
        editor.boundary_review_values.setCurrentIndex(1)
        editor.boundary_review_button.click(); app.processEvents()
        assert editor.tabs.currentWidget() is editor.description_tab
        assert editor.prose.textCursor().selectedText()==description
        description_capture=tmp_path/"boundary-descriptions-1080p.png"
        assert editor.grab().save(str(description_capture))
        import hashlib,json,subprocess
        from pathlib import Path
        from version import VERSION
        root=Path(__file__).resolve().parents[1]
        sources=("core/typed_boundary.py","qt_app/image_data_editor.py","tests/test_image_knowledge_summary_ui.py")
        (tmp_path/"boundary-capture-provenance.json").write_text(json.dumps({
            "version":VERSION,"revision":subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip(),
            "runner_hash":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "source_fingerprints":{name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in sources},
            "captures":[str(tag_capture),str(description_capture)],"window_size":[1920,1000],
        },indent=2),encoding="utf-8")
        print(f"Boundary review captures: {tmp_path}")
        editor.prose.textCursor().insertText("Blue hair frames the woman's face.")
        app.processEvents()
        assert editor.boundary_review_values.count()==1
        editor.prose.undo(); app.processEvents()
        assert editor.boundary_review_values.count()==2
        assert record.sidecar_path.read_bytes()==before
        assert editor.width()==1920 and editor.height()==1000
        assert editor.boundary_review_button.isVisible()
        assert editor.boundary_review_button.geometry().right() < editor.boundary_review_panel.width()

        for kind,expected in (("tag",["yellow","green"]),("description",["green","yellow"])):
            from core.image_workflow_state import ImageWorkflowState,ImageWorkflowScoreComponent
            state=ImageWorkflowState("review","yellow","Needs fact review","",100,False,
                issue_codes=(f"typed_{kind}_boundary_review",),
                score_components=(ImageWorkflowScoreComponent("authoritative_record",70,70),),
                has_saved_tags=True,has_saved_descriptions=True,
                has_pending_tags=False,has_pending_descriptions=False)
            badge.coverage=image_knowledge_coverage(state)
            assert [badge.background_status(i) for i in (0,1)]==expected
            assert badge.coverage.review_pending
    finally:
        editor._confirm_discard=lambda:True
        editor.close(); badge.close(); editor.deleteLater(); badge.deleteLater()
        QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
        app.setFont(old_font); app.setPalette(old_palette); app.setStyleSheet(old_stylesheet)
