from __future__ import annotations

import json

import pytest

from core import AppSettings, AutomationEngine, AutomationRuleRepository, MergeRule, TagDatabase
from core.rule_intent_migration import (
    IMAGE_CORRECTION_REVIEW,
    MIGRATION_KIND,
    REJECT_INCOMING_EVIDENCE,
    TRAINING_PROJECTION,
    RuleIntentMigrationService,
)


def _service(tmp_path):
    defaults_path = tmp_path / "defaults.json"
    user_path = tmp_path / "user.json"
    knowledge_path = tmp_path / "tags.json"
    defaults_path.write_text("{}\n", encoding="utf-8")
    user_path.write_text(
        json.dumps(
            {
                "merge_rules": [
                    {
                        "remove": ["shirt", "blue shirt"],
                        "replace": "blue shirt",
                        "requires_review": True,
                        "source": "legacy_upgrade",
                    }
                ],
                "ignore_rules": [
                    {
                        "tag": "watermark",
                        "requires_review": True,
                        "source": "legacy_upgrade",
                    }
                ],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    knowledge = TagDatabase(knowledge_path)
    knowledge.merge_rules["merge_red_coat"] = MergeRule(
        "merge_red_coat",
        ["coat", "red coat"],
        "red coat",
        require_review=False,
        description="Reviewed stable-ID legacy merge",
        extras={"future_field": {"keep": True}},
    )
    knowledge.save()
    repository = AutomationRuleRepository(defaults_path, user_path)
    service = RuleIntentMigrationService(
        repository,
        knowledge,
        journal_path=tmp_path / "operation_journal.jsonl",
    )
    return service, repository, knowledge, user_path, knowledge_path


def _candidate(service, *, storage, kind):
    return next(
        candidate
        for candidate in service.candidates()
        if candidate.storage == storage and candidate.kind == kind
    )


def test_rule_intent_preview_keeps_image_knowledge_complete(tmp_path):
    service, _repository, _knowledge, _user_path, _knowledge_path = _service(tmp_path)
    merge = _candidate(service, storage="automation", kind="merge_rules")
    ignore = _candidate(service, storage="automation", kind="ignore_rules")

    projection = service.preview(merge, TRAINING_PROJECTION)
    assert projection.image_knowledge_before == projection.image_knowledge_after
    assert set(projection.image_knowledge_after) == {"shirt", "blue shirt"}
    assert projection.projection_after == ("blue shirt",)
    assert projection.incoming_evidence_before == projection.incoming_evidence_after

    rejection = service.preview(ignore, REJECT_INCOMING_EVIDENCE)
    assert rejection.image_knowledge_before == rejection.image_knowledge_after == ("watermark",)
    assert rejection.projection_before == rejection.projection_after == ("watermark",)
    assert rejection.incoming_evidence_after == ()

    correction = service.preview(merge, IMAGE_CORRECTION_REVIEW)
    assert correction.image_knowledge_before == correction.image_knowledge_after
    assert correction.projection_before == correction.projection_after
    assert correction.incoming_evidence_before == correction.incoming_evidence_after


def test_explicit_correction_review_intent_never_projects_or_rejects():
    engine = AutomationEngine(
        {
            "merge_rules": [
                {
                    "remove": ["shirt", "blue shirt"],
                    "replace": "blue shirt",
                    "intent": IMAGE_CORRECTION_REVIEW,
                }
            ],
            "wildcard_rules": [],
            "combine_rules": [],
            "ignore_rules": [
                {"tag": "watermark", "intent": IMAGE_CORRECTION_REVIEW}
            ],
        }
    )

    assert engine.project_tags(("shirt", "blue shirt", "watermark"))[0] == [
        "shirt",
        "blue shirt",
        "watermark",
    ]
    assert not engine.is_evidence_rejected("watermark")


def test_rule_intent_migration_preserves_ids_payload_and_restores_exact_files(tmp_path):
    service, repository, knowledge, user_path, knowledge_path = _service(tmp_path)
    before_user = user_path.read_bytes()
    before_knowledge = knowledge_path.read_bytes()
    candidates = service.candidates()
    selections = {
        candidate.id: (
            REJECT_INCOMING_EVIDENCE
            if candidate.kind == "ignore_rules"
            else TRAINING_PROJECTION
        )
        for candidate in candidates
    }

    operation_id = service.apply(selections)
    user_payload = json.loads(user_path.read_text(encoding="utf-8"))
    knowledge_payload = json.loads(knowledge_path.read_text(encoding="utf-8"))
    assert user_payload["merge_rules"][0]["intent"] == TRAINING_PROJECTION
    assert user_payload["merge_rules"][0]["requires_review"] is True
    assert user_payload["merge_rules"][0]["source"] == "legacy_upgrade"
    assert user_payload["ignore_rules"][0]["intent"] == REJECT_INCOMING_EVIDENCE
    stored_rule = knowledge_payload["merge_rules"][0]
    assert stored_rule["id"] == "merge_red_coat"
    assert stored_rule["intent"] == TRAINING_PROJECTION
    assert stored_rule["future_field"] == {"keep": True}
    operation = service.journal.latest(kind=MIGRATION_KIND, statuses=("complete",))
    assert operation is not None and operation.id == operation_id
    assert operation.expected == 2 and operation.completed == 2
    assert operation.metadata["rules_classified"] == 3

    engine = repository.load()
    from core import AutomationEngine

    evaluator = AutomationEngine(engine)
    assert set(evaluator.project_tags(("shirt", "blue shirt", "watermark"))[0]) == {
        "blue shirt",
        "watermark",
    }
    assert evaluator.is_evidence_rejected("watermark")

    restored_id = service.undo_last()
    assert restored_id == operation_id
    assert json.loads(user_path.read_text(encoding="utf-8")) == json.loads(
        before_user.decode("utf-8")
    )
    assert json.loads(knowledge_path.read_text(encoding="utf-8")) == json.loads(
        before_knowledge.decode("utf-8")
    )
    assert service.journal.latest(kind=MIGRATION_KIND).status == "undone"
    assert len(service.candidates()) == 3


def test_rule_intent_migration_refuses_stale_files_without_overwrite(tmp_path):
    service, _repository, _knowledge, user_path, knowledge_path = _service(tmp_path)
    candidate = _candidate(service, storage="automation", kind="merge_rules")
    before_knowledge = knowledge_path.read_bytes()
    external = json.loads(user_path.read_text(encoding="utf-8"))
    external["external_change"] = {"keep": True}
    user_path.write_text(json.dumps(external, indent=2) + "\n", encoding="utf-8")
    external_bytes = user_path.read_bytes()

    with pytest.raises(RuntimeError, match="changed after this action opened"):
        service.apply({candidate.id: TRAINING_PROJECTION})

    assert user_path.read_bytes() == external_bytes
    assert knowledge_path.read_bytes() == before_knowledge
    assert service.journal.latest(kind=MIGRATION_KIND).status == "failed"


def test_rule_intent_migration_rolls_back_first_store_if_second_store_fails(
    monkeypatch,
    tmp_path,
):
    service, _repository, knowledge, user_path, knowledge_path = _service(tmp_path)
    before_user = user_path.read_bytes()
    before_knowledge = knowledge_path.read_bytes()
    selections = {
        _candidate(service, storage="automation", kind="merge_rules").id:
            TRAINING_PROJECTION,
        _candidate(service, storage="system", kind="merge_rules").id:
            IMAGE_CORRECTION_REVIEW,
    }

    def fail_knowledge_save(**_kwargs):
        raise OSError("synthetic System Knowledge failure")

    monkeypatch.setattr(knowledge, "save_verified", fail_knowledge_save)
    with pytest.raises(OSError, match="synthetic System Knowledge failure"):
        service.apply(selections)

    assert user_path.read_bytes() == before_user
    assert knowledge_path.read_bytes() == before_knowledge
    assert service.journal.latest(kind=MIGRATION_KIND).status == "failed"
    assert len(service.candidates()) == 3


def test_rule_intent_migration_recovers_exact_after_state_left_by_process_exit(
    tmp_path,
):
    service, repository, _knowledge, user_path, _knowledge_path = _service(tmp_path)
    before = json.loads(user_path.read_text(encoding="utf-8"))
    after = json.loads(user_path.read_text(encoding="utf-8"))
    after["merge_rules"][0]["intent"] = TRAINING_PROJECTION
    operation_id = service.journal.begin(
        MIGRATION_KIND,
        expected=1,
        reason="Synthetic interrupted migration",
    )
    service.journal.append_change(
        operation_id,
        item=str(user_path.resolve()),
        before=before,
        after=after,
        reason="Synthetic user-rule write",
        metadata={"existed_before": True},
    )
    user_path.write_text(
        json.dumps(after, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    repository.load()

    assert service.recover_interrupted() == (operation_id,)
    assert json.loads(user_path.read_text(encoding="utf-8")) == before
    assert service.journal.latest(kind=MIGRATION_KIND).status == "failed"
    assert service.recover_interrupted() == ()
    assert len(service.candidates()) == 3


def test_rule_intent_migration_recovery_refuses_diverged_rules(tmp_path):
    service, _repository, _knowledge, user_path, _knowledge_path = _service(tmp_path)
    before = json.loads(user_path.read_text(encoding="utf-8"))
    after = json.loads(user_path.read_text(encoding="utf-8"))
    after["merge_rules"][0]["intent"] = TRAINING_PROJECTION
    operation_id = service.journal.begin(MIGRATION_KIND, expected=1)
    service.journal.append_change(
        operation_id,
        item=str(user_path.resolve()),
        before=before,
        after=after,
        metadata={"existed_before": True},
    )
    external = json.loads(user_path.read_text(encoding="utf-8"))
    external["external_change"] = {"keep": True}
    user_path.write_text(
        json.dumps(external, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    with pytest.raises(RuntimeError, match="refused to overwrite"):
        service.recover_interrupted()

    assert json.loads(user_path.read_text(encoding="utf-8")) == external
    operation = service.journal.latest(kind=MIGRATION_KIND)
    assert operation is not None
    assert operation.id == operation_id
    assert operation.status == "applying"


def test_rule_intent_migration_recovery_removes_file_created_by_interrupted_run(
    tmp_path,
):
    service, repository, _knowledge, _user_path, _knowledge_path = _service(tmp_path)
    created_path = tmp_path / "created-user-rules.json"
    service.repository.user.path = created_path
    after = repository.user._payload()
    operation_id = service.journal.begin(MIGRATION_KIND, expected=1)
    service.journal.append_change(
        operation_id,
        item=str(created_path.resolve()),
        before={},
        after=after,
        metadata={"existed_before": False},
    )
    created_path.write_text(
        json.dumps(after, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    assert service.recover_interrupted() == (operation_id,)
    assert not created_path.exists()
    assert service.journal.latest(kind=MIGRATION_KIND).status == "failed"


def test_new_rules_store_explicit_intent_instead_of_becoming_migration_candidates(tmp_path):
    defaults_path = tmp_path / "defaults.json"
    user_path = tmp_path / "user.json"
    defaults_path.write_text("{}\n", encoding="utf-8")
    user_path.write_text("{}\n", encoding="utf-8")
    repository = AutomationRuleRepository(defaults_path, user_path)
    repository.add_rule("merge_rules", ("shirt", "blue shirt"), "blue shirt")
    repository.add_ignore_tags_verified(("watermark",), source="test")
    knowledge = TagDatabase(tmp_path / "tags.json")
    knowledge.add_merge_rule(("coat", "red coat"), "red coat")
    knowledge.save()

    payload = json.loads(user_path.read_text(encoding="utf-8"))
    assert payload["merge_rules"][0]["intent"] == TRAINING_PROJECTION
    assert payload["ignore_rules"][0]["intent"] == REJECT_INCOMING_EVIDENCE
    assert next(iter(knowledge.merge_rules.values())).extras["intent"] == TRAINING_PROJECTION
    assert RuleIntentMigrationService(repository, knowledge).candidates() == ()


def test_automation_page_recovers_interrupted_rule_intent_migration(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from types import SimpleNamespace

    from PySide6.QtWidgets import QApplication

    from core import EventBus
    import qt_app.automation_page as automation_module

    app = QApplication.instance() or QApplication([])
    _source_service, _repository, knowledge, user_path, _knowledge_path = _service(
        tmp_path
    )
    ui_data = tmp_path / "ui"
    ui_data.mkdir()
    ui_rules_path = ui_data / "automation_rules.json"
    ui_rules_path.write_bytes(user_path.read_bytes())
    ui_repository = AutomationRuleRepository(
        automation_module.DEFAULTS_DIR / "automation_rules.json",
        ui_rules_path,
    )
    recovery_service = RuleIntentMigrationService(ui_repository, knowledge)
    before = json.loads(ui_rules_path.read_text(encoding="utf-8"))
    after = json.loads(ui_rules_path.read_text(encoding="utf-8"))
    after["merge_rules"][0]["intent"] = TRAINING_PROJECTION
    operation_id = recovery_service.journal.begin(
        MIGRATION_KIND,
        expected=1,
        reason="Synthetic interrupted UI migration",
    )
    recovery_service.journal.append_change(
        operation_id,
        item=str(ui_rules_path.resolve()),
        before=before,
        after=after,
        metadata={"existed_before": True},
    )
    ui_rules_path.write_text(
        json.dumps(after, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(automation_module, "USER_DATA_DIR", ui_data)
    state = SimpleNamespace(
        knowledge=knowledge,
        settings=AppSettings(),
        dataset=SimpleNamespace(images=[]),
        events=EventBus(),
    )
    page = automation_module.AutomationPage(state)
    page.show()
    page.tabs.setCurrentWidget(page.rules_tab)
    app.processEvents()
    try:
        assert json.loads(ui_rules_path.read_text(encoding="utf-8")) == before
        assert page.intent_migration_panel.isVisible()
        assert "Recovered an interrupted legacy-rule migration" in (
            page.intent_migration_status.text()
        )
        operation = recovery_service.journal.latest(kind=MIGRATION_KIND)
        assert operation is not None
        assert operation.id == operation_id
        assert operation.status == "failed"
    finally:
        page.close()
        app.processEvents()


def test_automation_rules_surfaces_previewed_legacy_intent_review(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from types import SimpleNamespace

    from PySide6.QtWidgets import QApplication

    from core import EventBus
    import qt_app.automation_page as automation_module

    app = QApplication.instance() or QApplication([])
    service, _repository, knowledge, user_path, _knowledge_path = _service(tmp_path)
    ui_data = tmp_path / "ui"
    ui_data.mkdir()
    (ui_data / "automation_rules.json").write_bytes(user_path.read_bytes())
    monkeypatch.setattr(automation_module, "USER_DATA_DIR", ui_data)
    state = SimpleNamespace(
        knowledge=knowledge,
        settings=AppSettings(),
        dataset=SimpleNamespace(images=[]),
        events=EventBus(),
    )
    page = automation_module.AutomationPage(state)
    page.show()
    page.tabs.setCurrentWidget(page.rules_tab)
    app.processEvents()
    dialog = automation_module.RuleIntentMigrationDialog(
        service,
        service.candidates(),
        page,
    )
    dialog.show()
    app.processEvents()
    try:
        assert page.intent_migration_panel.isVisible()
        assert "3 older rule(s)" in page.intent_migration_status.text()
        assert dialog.rules.topLevelItemCount() == 3
        assert "Confirmed Image Knowledge" in dialog.preview.toPlainText()
        assert "Before:" in dialog.preview.toPlainText()
        assert "After:" in dialog.preview.toPlainText()
        assert len(dialog.selections()) == 3
        first_id = dialog.rules.topLevelItem(0).data(0, automation_module.Qt.UserRole)
        combo = dialog._combos[first_id]
        correction_index = combo.findData(IMAGE_CORRECTION_REVIEW)
        assert correction_index >= 0
        combo.setCurrentIndex(correction_index)
        app.processEvents()
        assert "image-correction review finding" in dialog.preview.toPlainText()
        assert "does not open or modify an image" in next(
            label.text()
            for label in dialog.findChildren(automation_module.QLabel)
            if "does not open or modify an image" in label.text()
        )
    finally:
        dialog.close()
        page.close()
        app.processEvents()
