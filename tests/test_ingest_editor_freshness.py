from types import SimpleNamespace
import pytest


def _quick_review_page(tmp_path):
    from unittest.mock import Mock
    from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QTreeWidget
    from core import TagDatabase

    app = QApplication.instance() or QApplication([])
    page = SimpleNamespace(
        quick_review_items=QTreeWidget(), quick_review_status=QLabel(), quick_review_open=QPushButton(),
        state=SimpleNamespace(knowledge=TagDatabase(tmp_path / "quick-tags.json")),
        settings=SimpleNamespace(ignored_plain_language_sentences=[]), _set_quick_review_count=Mock(),
    )
    return app, page


@pytest.mark.parametrize("kind,value", [("tag", "red scarf"), ("description", "A bright scarf hangs by the window.")])
def test_quick_review_honors_each_source_deferral(tmp_path, kind, value):
    from core import ImageRecord, ImageWorkflowStateService
    from core.image_fact_decisions import FindingDecisionTarget, ImageFindingDecisionService
    from qt_app.dataset_page import DatasetPage

    app, page = _quick_review_page(tmp_path)
    image = tmp_path / "source-decisions.png"
    image.write_bytes(b"synthetic")
    record = ImageRecord(image)
    record.annotation.source["candidate_findings"] = [{
        "kind": kind, "value": value, "sources": ["TXT caption", "Image metadata"],
    }]
    decisions = ImageFindingDecisionService(record.annotation)
    decisions.defer((FindingDecisionTarget(kind, value, ("TXT caption",)),))
    DatasetPage._populate_quick_review(page, record)
    assert page.quick_review_items.topLevelItemCount() == 1
    assert ImageWorkflowStateService()._pending_findings(record) == (False, True)
    decisions.defer((FindingDecisionTarget(kind, value, ("Image metadata",)),))
    DatasetPage._populate_quick_review(page, record)
    assert page.quick_review_items.topLevelItemCount() == 0
    assert ImageWorkflowStateService()._pending_findings(record) == (False, False)
    app.processEvents()


def test_current_findings_merge_new_evidence_and_preserve_unreadable_sources():
    from copy import deepcopy
    from core import EvidenceSource, ImageEvidenceReport
    from core.evidence_freshness import current_candidate_findings

    cached = [
        {"kind": "tag", "value": "stale tag", "sources": ["TXT caption"]},
        {"kind": "tag", "value": "unreadable tag", "sources": ["Image metadata"]},
        {"kind": "tag", "value": "unknown origin", "sources": []},
        {"kind": "description", "value": "A stale sentence. A current sentence.",
         "sources": ["TXT caption"]},
    ]
    before = deepcopy(cached)
    report = ImageEvidenceReport(None, [
        EvidenceSource("TXT caption", available=True, tags=["new tag"],
                       plain_language=["A current sentence."]),
        EvidenceSource("Image metadata", error="unreadable"),
    ])
    findings = current_candidate_findings(cached, report)
    assert {item["value"] for item in findings} == {
        "new tag", "unreadable tag", "unknown origin", "A current sentence.",
    }
    assert cached == before


def test_fresh_source_reopens_edited_wording_after_external_change(tmp_path):
    from core import EvidenceSource, ImageEvidenceReport, ImageRecord, ImageWorkflowStateService
    from core.evidence_freshness import current_candidate_findings
    from core.image_fact_decisions import FindingDecisionTarget, ImageFindingDecisionService
    from core.image_knowledge_reconciliation import _fingerprint
    from qt_app.dataset_page import DatasetPage

    app, page = _quick_review_page(tmp_path)
    image = tmp_path / "edited-source.png"
    image.write_bytes(b"synthetic")
    record = ImageRecord(image)
    sentence = "A bright blue light fills the room."
    record.caption_path.write_text(sentence, encoding="utf-8")
    record.annotation.source["source_fingerprints"] = {"txt": _fingerprint(record.caption_path)}
    decisions = ImageFindingDecisionService(record.annotation)
    decisions.mark_used_as_edited((FindingDecisionTarget(
        "description", sentence, ("TXT caption",),
        source_fingerprint=decisions.source_fingerprint("TXT caption"),
    ),))
    report = ImageEvidenceReport(image, [EvidenceSource("TXT caption", available=True, plain_language=[sentence])])
    service = ImageWorkflowStateService()
    candidates = current_candidate_findings([], report, record=record)
    assert service._pending_findings(record, candidate_findings=candidates) == (False, False)
    DatasetPage._populate_quick_review(page, record, report)
    assert page.quick_review_items.topLevelItemCount() == 0
    record.caption_path.write_text(sentence + "\nChanged source context.", encoding="utf-8")
    candidates = current_candidate_findings([], report, record=record)
    assert service._pending_findings(record, candidate_findings=candidates) == (False, True)
    DatasetPage._populate_quick_review(page, record, report)
    assert page.quick_review_items.topLevelItemCount() == 1
    app.processEvents()


def test_vocabulary_refresh_reloads_expired_source_report(monkeypatch, tmp_path):
    from unittest.mock import Mock
    from qt_app import dataset_page as module

    image = tmp_path / "expired-report.png"
    image.write_bytes(b"synthetic")
    expected = module.DatasetPage._workflow_family_fingerprint(image)
    page = SimpleNamespace(
        state=SimpleNamespace(knowledge=object()),
        workflow_states=SimpleNamespace(context_fingerprint=lambda: "same"),
        categories=None, characters=None, _readiness_context_fingerprint="same",
        _invalidate_editor_load=Mock(), training_caption_projection=None, image_identity_correction=None,
        _defer_expensive_initialization=False, conflict_rule=Mock(),
        current_record=object(), current_path=image, current_report=object(),
        _current_report_fingerprint=expected, inspect_image=Mock(), _populate_image_inspector=Mock(),
    )
    page.conflict_rule.currentData.return_value = ""
    page.conflict_rule.findData.return_value = -1
    monkeypatch.setattr(module.ConflictRuleEngine, "load", lambda *_args, **_kwargs: SimpleNamespace(rules=[]))
    image.with_suffix(".txt").write_text("new evidence", encoding="utf-8")
    module.DatasetPage.refresh_system_knowledge(page)
    page.inspect_image.assert_called_once_with(str(image))
    page._populate_image_inspector.assert_not_called()


def test_dataset_discards_inspection_if_sources_changed_before_delivery(tmp_path):
    from unittest.mock import Mock
    from qt_app.dataset_page import DatasetPage

    image = tmp_path / "changed.png"
    image.write_bytes(b"synthetic")
    expected = DatasetPage._workflow_family_fingerprint(image)
    page = SimpleNamespace(
        current_path=image, _record_inspection_generation=3, _record_inspection_task=object(),
        inspect_image=Mock(), _populate_image_inspector=Mock(), _refresh_cached_workflow_state=Mock(),
    )
    image.with_suffix(".txt").write_text("new source", encoding="utf-8")
    DatasetPage._record_inspection_loaded(page, (3, str(image), object(), object(), True, expected, object()))
    page.inspect_image.assert_called_once_with(str(image))
    page._populate_image_inspector.assert_not_called()
    page._refresh_cached_workflow_state.assert_not_called()


def test_background_classification_keeps_fresh_selected_inspection(tmp_path):
    from unittest.mock import Mock
    from qt_app.dataset_page import DatasetPage

    image = tmp_path / "selected.png"
    image.write_bytes(b"synthetic")
    fresh = ((), object())
    page = SimpleNamespace(
        _filter_state_automatic=True, _filter_state_task=object(), _filter_generation=4,
        _readiness_cache={image: fresh}, current_path=image,
        _current_report_fingerprint=DatasetPage._workflow_family_fingerprint(image),
        _refresh_cached_workflow_state=Mock(), state=SimpleNamespace(finish_long_operation=Mock()),
        cancel_projection_button=Mock(), header=Mock(), apply_filters=Mock(), cards={},
        _notify_background_work_finished=Mock(),
    )
    DatasetPage._workflow_filter_complete(page, page._filter_state_task, (4, {image: ((), object())}, False, False, ()))
    assert page._readiness_cache[image] is fresh
    page._refresh_cached_workflow_state.assert_called_once()


def test_dataset_current_review_status_and_issue_details_use_loaded_sources(monkeypatch, tmp_path):
    from copy import deepcopy
    from unittest.mock import Mock
    from core import (DEFAULT_EXPORT_PROFILE, EvidenceSource, ImageEvidenceReport,
                      ImageRecord, ImageWorkflowStateService)
    from core.evidence_freshness import current_candidate_findings
    from qt_app.dataset_page import DatasetPage

    image = tmp_path / "fresh-summary.png"
    image.write_bytes(b"synthetic")
    record = ImageRecord(image)
    record.annotation.sdxl_tags = ["general", *[f"test tag {i}" for i in range(15)]]
    record.annotation.custom_groups = {f"group {i}": [f"test tag {i}"] for i in range(5)}
    record.annotation.plain_language = [
        "A person stands beside a bright window.", "Soft blue lighting fills the room.",
        "The tall window overlooks a grassy field.", "A black coat hangs from a wooden hook.",
    ]
    record.annotation.source["candidate_findings"] = [
        {"kind": "tag", "value": "old metadata tag", "sources": ["Image metadata"]},
    ]
    record.modified = True
    record.save_sidecar(force=True)
    before = deepcopy(record.annotation.to_dict())
    original = record.sidecar_path.read_bytes()
    service = ImageWorkflowStateService()
    page = SimpleNamespace(
        workflow_states=service, _readiness_cache={}, cards={str(image): Mock()},
        _workflow_signatures=lambda _path: (None, None), _persist_workflow_states=Mock(return_value=True),
        _configure_gallery_card=Mock(), characters=None, state=SimpleNamespace(knowledge=None),
        categories=None, conflicts=SimpleNamespace(evaluate=lambda _record: []),
    )
    assert service.assess_record(record).score == 92
    # No redundant record or source reads are needed for the refreshed score.
    monkeypatch.setattr("core.image_workflow_state.ImageRecord", Mock(side_effect=AssertionError("reopened")))
    for source, expected_score, pending in (
        (EvidenceSource("Image metadata", available=True), 100, False),
        (EvidenceSource("Image metadata", available=True, tags=["new metadata tag"]), 92, True),
        (EvidenceSource("Image metadata", error="unreadable"), 92, True),
    ):
        report = ImageEvidenceReport(image, [source])
        candidates = current_candidate_findings(record.annotation.source["candidate_findings"], report, record=record)
        workflow = service.assess_record(record, derived_result={"candidate_findings": candidates})
        current = DatasetPage._refresh_cached_workflow_state(page, image, workflow=workflow)
        assert current.score == expected_score
        assert current.ready is (not pending)
        assert page._readiness_cache[image][1] is current
        assert current.training_export_health_state == "missing"
        _, issues, actions = DatasetPage._build_training_details(
            page, image, (), DEFAULT_EXPORT_PROFILE, record=record,
            candidate_findings=candidates,
        )
        assert f"Image Knowledge completeness: {expected_score}/100" in issues
        assert any(item["action_id"] == "review_findings" for item in actions) is pending
    assert page._configure_gallery_card.call_count == 3
    assert record.annotation.to_dict() == before
    assert record.sidecar_path.read_bytes() == original


def test_current_source_keys_preserve_unreadable_evidence_and_filter_changed_values():
    from core import (
        EvidenceSource,ImageEvidenceReport,current_candidate_sources,
        current_evidence_keys_by_source,
    )

    report=ImageEvidenceReport(None,[
        EvidenceSource(
            "TXT caption",available=True,tags=["shirt"],
            plain_language=["A current sentence."],
        ),
        EvidenceSource("Image metadata",available=False,error="Metadata unavailable"),
        EvidenceSource("Missing source",available=False),
    ])
    current=current_evidence_keys_by_source(report)

    assert current_candidate_sources(
        "shirt","tag",("TXT caption",),current,
    )==("TXT caption",)
    assert current_candidate_sources(
        "stale tag","tag",("TXT caption",),current,
    )==()
    assert current_candidate_sources(
        "cached metadata tag","tag",("Image metadata",),current,
    )==("Image metadata",)
    assert current_candidate_sources(
        "cached missing tag","tag",("Missing source",),current,
    )==()


def test_ingest_and_editor_share_current_source_and_rejection_boundaries(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog,QLabel,QTreeWidget
    from core import (
        CharacterDatabase,EvidenceSource,ImageEvidenceReport,ImageRecord,
        TagDatabase,
    )
    import qt_app.image_data_editor as editor_module
    import qt_app.ingest_page as ingest_module

    class GuardedEngine:
        @staticmethod
        def is_evidence_rejected(value):
            return str(value).casefold()=="watermark"

        @staticmethod
        def conflicts_for_tags(_record,_values):
            return ()

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    engine=GuardedEngine()
    monkeypatch.setattr(editor_module,"active_automation_engine",lambda _knowledge=None:engine)
    monkeypatch.setattr(ingest_module,"active_automation_engine",lambda _knowledge=None:engine)

    image=tmp_path/"source-parity.png"; image.write_bytes(b"synthetic image")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["white shirt"]
    record.annotation.confirmed_absent=["lowres"]
    record.annotation.source["rejected_descriptions"]=["Rejected sentence."]
    record.annotation.source["candidate_findings"]=[
        {"kind":"tag","value":"shirt","sources":["TXT caption","Image metadata"]},
        {"kind":"tag","value":"dramatic lighting","sources":["Image metadata"]},
        {"kind":"tag","value":"blonde hair","sources":["Image metadata"]},
        {"kind":"tag","value":"watermark","sources":["Image metadata"]},
        {"kind":"tag","value":"lowres","sources":["Image metadata"]},
        {"kind":"description","value":"Current TXT sentence.","sources":["TXT caption","Image metadata"]},
        {"kind":"description","value":"Stale metadata sentence.","sources":["Image metadata"]},
        {"kind":"description","value":"Rejected sentence.","sources":["Image metadata"]},
    ]
    report=ImageEvidenceReport(image,[
        EvidenceSource(
            "TXT caption",available=True,tags=["shirt"],
            plain_language=["Current TXT sentence."],
        ),
        EvidenceSource(
            "Image metadata",available=True,
            tags=["dramatic lighting","watermark","lowres"],
            plain_language=["Rejected sentence."],
        ),
    ])
    knowledge=TagDatabase(tmp_path/"tags.json")
    for value in (
        "white shirt","shirt","dramatic lighting","blonde hair","watermark","lowres",
    ):
        knowledge.add_known_tag(value,category="uncategorized")
    characters=CharacterDatabase(tmp_path/"characters")

    page=SimpleNamespace(
        inline_suggestions=QTreeWidget(),additional_label=QLabel(),
        current_record=record,current_report=report,
        state=SimpleNamespace(knowledge=knowledge),
        settings=SimpleNamespace(ignored_plain_language_sentences=[]),
    )
    assert ingest_module.IngestPage.populate_inline_suggestions(page)==3
    ingest_rows={
        page.inline_suggestions.topLevelItem(index).text(0):
        page.inline_suggestions.topLevelItem(index).text(2)
        for index in range(page.inline_suggestions.topLevelItemCount())
    }
    assert ingest_rows=={
        "shirt":"TXT caption",
        "dramatic lighting":"Image metadata",
        "Current TXT sentence.":"TXT caption",
    }

    editor=editor_module.ImageDataEditor(
        record,report,knowledge=knowledge,characters=characters,
        allow_ai=False,image_knowledge_only=True,
    )
    try:
        editor_tags={
            chip.value for chip in editor.pending_tag_chips._chips
            if not chip.value.startswith("related-review:")
        }
        assert editor_tags=={"shirt","dramatic lighting"}
        assert sum(
            chip.value.startswith("related-review:")
            for chip in editor.pending_tag_chips._chips
        )==0
        assert len(editor.pending_tag_chips._chips)==2
        shirt_chip=next(
            chip for chip in editor.pending_tag_chips._chips if chip.value=="shirt"
        )
        assert "Suggested by: TXT caption" in shirt_chip.toolTip()
        assert "Suggested because: white shirt → shirt (Broader Tag)" in shirt_chip.toolTip()
        assert editor._suggested[("tag","shirt")]["source"]=="TXT caption"
        descriptions=[
            editor.description_suggestions.topLevelItem(index).text(0)
            for index in range(editor.description_suggestions.topLevelItemCount())
        ]
        assert descriptions==["Current TXT sentence."]
        description=editor._suggested[("description","current txt sentence")]
        assert description["source"]=="TXT caption"
        assert "Suppressed 1 SDXL Tag(s) rejected as incoming evidence by Automation" in editor.suggestion_status.text()
        assert "stale cached source" in editor.suggestion_status.text()
    finally:
        editor.done(QDialog.Rejected); app.processEvents()


def test_dataset_quick_review_filters_stale_cached_metadata_before_editor(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from unittest.mock import Mock

    from PySide6.QtWidgets import QApplication,QLabel,QPushButton,QTreeWidget
    from core import EvidenceSource,ImageEvidenceReport,ImageRecord,TagDatabase
    from qt_app import dataset_page as module

    app=QApplication.instance() or QApplication([])
    image=tmp_path/"dataset-freshness.png"; image.write_bytes(b"synthetic image")
    record=ImageRecord(image)
    record.annotation.source["candidate_findings"]=[
        {
            "kind":"description","value":"A stale cached sentence.",
            "sources":["Image metadata"],
        },
        {
            "kind":"description","value":"A current metadata sentence.",
            "sources":["Image metadata"],
        },
    ]
    report=ImageEvidenceReport(image,[
        EvidenceSource(
            "Image metadata",available=True,
            plain_language=["A current metadata sentence."],
        ),
    ])
    loaded_report=report
    page=SimpleNamespace(
        quick_review_items=QTreeWidget(),quick_review_status=QLabel(),
        quick_review_open=QPushButton(),
        state=SimpleNamespace(knowledge=TagDatabase(tmp_path/"tags.json")),
        settings=SimpleNamespace(ignored_plain_language_sentences=[]),
        _set_quick_review_count=Mock(),current_record=record,
        current_report=loaded_report,_batch_conflict_context={"old":"state"},
        _queue_data_editor_load=Mock(return_value=123),
    )

    module.DatasetPage._populate_quick_review(page,record,loaded_report)
    app.processEvents()

    assert page.quick_review_items.topLevelItemCount()==1
    assert page.quick_review_items.topLevelItem(0).text(0)==(
        "A current metadata sentence."
    )
    assert page.quick_review_status.text()=="1 finding ready for review."

    class UnexpectedInspector:
        def __init__(self,*_args,**_kwargs):
            raise AssertionError("Open Quick Review reread evidence on the UI thread")

    monkeypatch.setattr(module,"ImageEvidenceInspector",UnexpectedInspector)
    assert module.DatasetPage.open_data_editor(page)==123
    page._queue_data_editor_load.assert_called_once_with(
        record.image_path,record=record,report=loaded_report,
    )


def test_generator_fields_never_become_typed_metadata_findings():
    from core import MetadataSyncService

    values=MetadataSyncService._parse_embedded_item({
        "Subject":["shirt","dramatic lighting"],
        "Prompt":"blonde hair, lowres, watermark",
        "Parameters":"white shirt, Steps: 20, Sampler: Euler",
        "Workflow":{"positive_prompt":"striped shirt"},
    })

    assert values["tags"]==["shirt","dramatic lighting"]
    assert values["plain_language"]==[]
    assert set(values["raw_generation_fields"])=={"Prompt","Parameters","Workflow"}
