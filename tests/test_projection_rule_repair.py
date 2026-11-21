from __future__ import annotations

import json

import pytest

from core import AutomationEngine, AutomationRuleRepository, MergeRule, TagDatabase
from core.projection_rule_repair import (
    REPAIR_KIND,
    ProjectionRuleRepairService,
)
from core.rule_intents import TRAINING_PROJECTION


def _rules(*merge_rules):
    return {
        "variables": {"color": ["blue", "red"]},
        "merge_rules": list(merge_rules),
        "combine_rules": [],
        "wildcard_rules": [],
        "ignore_rules": [],
    }


def _base_color_rule():
    return {
        "remove": ["thighhighs", "{color} thighhighs"],
        "replace": "{color} thighhighs",
        "intent": TRAINING_PROJECTION,
    }


def _redundant_combination_rule():
    return {
        "remove": [
            "thighhighs",
            "striped thighhighs",
            "{color} thighhighs",
        ],
        "replace": "{color} striped thighhighs",
        "intent": TRAINING_PROJECTION,
        "future_field": {"keep": True},
    }


def test_projection_rule_analysis_removes_only_proven_redundant_prerequisites():
    engine = AutomationEngine(_rules(_base_color_rule()))

    analysis = engine.analyze_projection_rule(
        (
            "thighhighs",
            "striped thighhighs",
            "{color} thighhighs",
        ),
        "{color} striped thighhighs",
    )

    assert analysis.sources == (
        "striped thighhighs",
        "{color} thighhighs",
    )
    assert analysis.redundant_sources == ("thighhighs",)
    assert analysis.changed
    assert not analysis.errors
    assert not analysis.warnings

    unrelated = engine.analyze_projection_rule(
        ("thighhighs", "striped thighhighs", "blue stockings"),
        "blue striped thighhighs",
    )
    assert unrelated.sources == (
        "thighhighs",
        "striped thighhighs",
        "blue stockings",
    )


def test_projection_rule_analysis_rejects_unbound_or_unknown_reusable_values():
    engine = AutomationEngine(_rules())

    unbound = engine.analyze_projection_rule(
        ("striped thighhighs", "blue thighhighs"),
        "{color} striped thighhighs",
    )
    unknown = engine.analyze_projection_rule(
        ("striped thighhighs", "{material} thighhighs"),
        "{material} striped thighhighs",
    )

    assert any("not bound" in error for error in unbound.errors)
    assert any("{material}" in error for error in unknown.errors)


def test_runtime_rule_with_unbound_result_fails_closed_without_changing_tags():
    engine = AutomationEngine(_rules({
        "remove": ["striped thighhighs", "blue thighhighs"],
        "replace": "{material} striped thighhighs",
        "intent": TRAINING_PROJECTION,
    }))

    projected, applied = engine.project_tags(
        ("striped thighhighs", "blue thighhighs")
    )

    assert projected == ["striped thighhighs", "blue thighhighs"]
    assert applied == []


def test_projection_holds_historical_unresolved_template_for_review():
    engine = AutomationEngine(_rules())

    projected, applied = engine.project_tags(
        ("solo", "{color} thighhighs")
    )

    assert projected == ["solo"]
    assert applied == [
        "Hold unresolved template: {color} thighhighs → omitted from projection"
    ]


def test_projection_rule_analysis_detects_duplicate_and_competing_results():
    engine = AutomationEngine(
        _rules(
            {
                "remove": [
                    "striped thighhighs",
                    "{color} thighhighs",
                ],
                "replace": "{color} striped thighhighs",
                "intent": TRAINING_PROJECTION,
            }
        )
    )

    duplicate = engine.analyze_projection_rule(
        ("{color} thighhighs", "striped thighhighs"),
        "{color} striped thighhighs",
    )
    competing = engine.analyze_projection_rule(
        ("{color} thighhighs", "striped thighhighs"),
        "striped legwear",
    )

    assert duplicate.duplicate
    assert any("already project" in warning for warning in competing.warnings)


def test_repository_normalizes_new_combination_rule_and_projects_the_result(
    tmp_path,
):
    defaults = tmp_path / "defaults.json"
    user = tmp_path / "user.json"
    defaults.write_text(json.dumps(_rules(_base_color_rule())), encoding="utf-8")
    user.write_text("{}\n", encoding="utf-8")
    repository = AutomationRuleRepository(defaults, user)

    analysis = repository.add_rule(
        "merge_rules",
        _redundant_combination_rule()["remove"],
        "{color} striped thighhighs",
    )

    assert analysis is not None and analysis.changed
    payload = json.loads(user.read_text(encoding="utf-8"))
    assert payload["merge_rules"][0]["remove"] == [
        "striped thighhighs",
        "{color} thighhighs",
    ]
    projected, _applied = AutomationEngine(repository.combined()).project_tags(
        ("thighhighs", "striped thighhighs", "blue thighhighs")
    )
    assert projected == ["blue striped thighhighs"]


def test_system_knowledge_normalizes_exact_combination_rules(tmp_path):
    knowledge = TagDatabase(tmp_path / "tags.json")
    knowledge.add_merge_rule(
        ("shirt", "blue shirt"),
        "blue shirt",
        require_review=False,
    )

    rule = knowledge.add_merge_rule(
        ("shirt", "striped shirt", "blue shirt"),
        "blue striped shirt",
        require_review=False,
    )

    assert rule.source_tags == ["striped shirt", "blue shirt"]


def _repair_service(tmp_path, *, include_system=False):
    defaults_path = tmp_path / "defaults.json"
    user_path = tmp_path / "user.json"
    knowledge_path = tmp_path / "tags.json"
    defaults_path.write_text(
        json.dumps(
            {
                "variables": {"color": ["blue", "red"]},
                "merge_rules": [],
                "combine_rules": [],
                "wildcard_rules": [],
                "ignore_rules": [],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    user_path.write_text(
        json.dumps(
            {
                "variables": {},
                "variable_overrides": {},
                "disabled_rules": [],
                "merge_rules": [
                    _base_color_rule(),
                    _redundant_combination_rule(),
                ],
                "combine_rules": [],
                "wildcard_rules": [],
                "ignore_rules": [],
                "forward_payload": {"keep": True},
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    knowledge = TagDatabase(knowledge_path)
    if include_system:
        knowledge.merge_rules["merge_red_striped"] = MergeRule(
            "merge_red_striped",
            [
                "thighhighs",
                "striped thighhighs",
                "{color} thighhighs",
            ],
            "{color} striped thighhighs",
            require_review=False,
            extras={
                "intent": TRAINING_PROJECTION,
                "future_field": {"keep": True},
            },
        )
    knowledge.save()
    repository = AutomationRuleRepository(defaults_path, user_path)
    service = ProjectionRuleRepairService(
        repository,
        knowledge,
        journal_path=tmp_path / "operation_journal.jsonl",
    )
    return service, repository, knowledge, user_path, knowledge_path


def test_retroactive_rule_repair_previews_applies_and_restores_exact_payload(
    tmp_path,
):
    service, repository, _knowledge, user_path, _knowledge_path = _repair_service(
        tmp_path
    )
    before = json.loads(user_path.read_text(encoding="utf-8"))
    review = service.review()
    candidates = review.candidates

    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate.before_sources == (
        "thighhighs",
        "striped thighhighs",
        "{color} thighhighs",
    )
    assert candidate.after_sources == (
        "striped thighhighs",
        "{color} thighhighs",
    )
    assert candidate.redundant_sources == ("thighhighs",)
    assert "thighhighs" in candidate.explanation

    operation_id = service.apply((candidate.id,), review=review)
    repaired = json.loads(user_path.read_text(encoding="utf-8"))
    assert repaired["merge_rules"][1]["remove"] == [
        "striped thighhighs",
        "{color} thighhighs",
    ]
    assert repaired["merge_rules"][1]["future_field"] == {"keep": True}
    assert repaired["forward_payload"] == {"keep": True}
    operation = service.journal.latest(kind=REPAIR_KIND, statuses=("complete",))
    assert operation is not None and operation.id == operation_id

    projected, _applied = AutomationEngine(repository.load()).project_tags(
        ("thighhighs", "striped thighhighs", "blue thighhighs")
    )
    assert projected == ["blue striped thighhighs"]

    assert service.undo_last() == operation_id
    assert json.loads(user_path.read_text(encoding="utf-8")) == before
    assert service.journal.latest(kind=REPAIR_KIND).status == "undone"
    assert len(service.candidates()) == 1


def test_retroactive_rule_repair_updates_stable_system_rule_and_preserves_extras(
    tmp_path,
):
    service, _repository, knowledge, _user_path, knowledge_path = _repair_service(
        tmp_path,
        include_system=True,
    )
    review = service.review()
    candidate = next(
        item for item in review.candidates if item.storage == "system"
    )

    service.apply((candidate.id,), review=review)

    payload = json.loads(knowledge_path.read_text(encoding="utf-8"))
    stored = next(
        item
        for item in payload["merge_rules"]
        if item["id"] == "merge_red_striped"
    )
    assert stored["source_tags"] == [
        "striped thighhighs",
        "{color} thighhighs",
    ]
    assert stored["future_field"] == {"keep": True}
    assert knowledge.merge_rules["merge_red_striped"].source_tags == [
        "striped thighhighs",
        "{color} thighhighs",
    ]


def test_retroactive_rule_repair_refuses_stale_file_without_overwrite(tmp_path):
    service, _repository, _knowledge, user_path, _knowledge_path = _repair_service(
        tmp_path
    )
    review = service.review()
    candidate = review.candidates[0]
    external = json.loads(user_path.read_text(encoding="utf-8"))
    external["external_change"] = {"keep": True}
    user_path.write_text(
        json.dumps(external, indent=2) + "\n",
        encoding="utf-8",
    )
    external_bytes = user_path.read_bytes()

    with pytest.raises(RuntimeError, match="changed after this action opened"):
        service.apply((candidate.id,), review=review)

    assert user_path.read_bytes() == external_bytes
    assert service.journal.latest(kind=REPAIR_KIND) is None


@pytest.mark.parametrize("case", (
    "default_removed", "proof_only_user_removed", "proof_only_knowledge_removed",
    "refreshed_default_same_id", "memory_defaults", "memory_user", "memory_knowledge",
))
def test_repair_binds_reviewed_supporting_authority(tmp_path, case):
    service, repository, knowledge, user, kp = _repair_service(
        tmp_path, include_system=case == "proof_only_user_removed"
    )
    defaults = repository.defaults.path
    if case != "proof_only_user_removed":
        payload = json.loads(user.read_text(encoding="utf-8"))
        payload["merge_rules"] = payload["merge_rules"][1:]
        user.write_text(json.dumps(payload), encoding="utf-8")
        if case == "proof_only_knowledge_removed":
            basis = _base_color_rule()
            knowledge.merge_rules["support"] = MergeRule(
                "support", basis["remove"], basis["replace"], require_review=False,
                extras={"intent": TRAINING_PROJECTION},
            )
            knowledge.save()
        else:
            payload = json.loads(defaults.read_text(encoding="utf-8"))
            payload["merge_rules"] = [_base_color_rule()]
            defaults.write_text(json.dumps(payload), encoding="utf-8")
        repository.load()
    review = service.review()
    target = next(c for c in review.candidates if c.storage == (
        "system" if case == "proof_only_user_removed" else "automation"
    ))
    if case == "proof_only_user_removed":
        payload = json.loads(user.read_text(encoding="utf-8"))
        payload["merge_rules"] = payload["merge_rules"][1:]
        user.write_text(json.dumps(payload), encoding="utf-8")
    elif case == "proof_only_knowledge_removed":
        payload = json.loads(kp.read_text(encoding="utf-8"))
        payload["merge_rules"] = []
        kp.write_text(json.dumps(payload), encoding="utf-8")
    elif case.startswith("memory_"):
        if case == "memory_defaults":
            repository.defaults.data["merge_rules"] = []
        elif case == "memory_user":
            repository.user.data["variables"]["color"] = ["green"]
        else:
            knowledge._payload_extras["unsaved_change"] = True
    else:
        payload = json.loads(defaults.read_text(encoding="utf-8"))
        payload["merge_rules"] = [] if case == "default_removed" else [{
            **_base_color_rule(), "remove": ["striped thighhighs", "{color} thighhighs"],
        }]
        defaults.write_text(json.dumps(payload), encoding="utf-8")
        if case == "refreshed_default_same_id":
            repository.load()
            new = next(c for c in service.candidates() if c.id == target.id)
            assert new.after_sources != target.after_sources
    before = {p: p.read_bytes() for p in (defaults, user, kp)}
    with pytest.raises(RuntimeError, match="review"):
        service.apply((target.id,), review=review)
    assert all(p.read_bytes() == raw for p, raw in before.items())
    assert service.journal.latest(kind=REPAIR_KIND) is None


@pytest.mark.parametrize("authority", ("defaults", "user", "knowledge"))
@pytest.mark.parametrize("damage", ("missing", "invalid", "unavailable"))
def test_repair_refuses_missing_invalid_unavailable_authority(tmp_path, monkeypatch, authority, damage):
    from pathlib import Path

    service, repository, knowledge, user, kp = _repair_service(tmp_path)
    review = service.review()
    p = {"defaults": repository.defaults.path, "user": user, "knowledge": kp}[authority]
    read_bytes = Path.read_bytes
    if damage == "missing":
        p.unlink()
    elif damage == "invalid":
        p.write_text("[broken", encoding="utf-8")
    else:
        def unavailable(path):
            if path == p:
                raise PermissionError("Synthetic unavailable authority")
            return read_bytes(path)
        monkeypatch.setattr(Path, "read_bytes", unavailable)
    before = {v: read_bytes(v) if v.exists() else None for v in (repository.defaults.path, user, kp)}
    with pytest.raises(RuntimeError):
        service.apply((review.candidates[0].id,), review=review)
    assert all((read_bytes(v) if v.exists() else None) == raw for v, raw in before.items())
    assert service.journal.latest(kind=REPAIR_KIND) is None


def test_repair_requires_review_and_refuses_foreign_selection(tmp_path):
    service, _repo, _knowledge, user, kp = _repair_service(tmp_path)
    review = service.review()
    before = (user.read_bytes(), kp.read_bytes())
    with pytest.raises(TypeError):
        service.apply((review.candidates[0].id,))
    with pytest.raises(RuntimeError):
        service.apply((review.candidates[0].id,), review=None)
    with pytest.raises(RuntimeError):
        service.apply(("not-reviewed",), review=review)
    with pytest.raises(ValueError):
        service.apply((), review=review)
    assert (user.read_bytes(), kp.read_bytes()) == before
    assert service.journal.latest(kind=REPAIR_KIND) is None


def test_review_rejects_already_stale_authority(tmp_path):
    service, repo, _knowledge, _user, _kp = _repair_service(tmp_path)
    repo.defaults.path.write_text("{}", encoding="utf-8")
    with pytest.raises(RuntimeError, match="review"):
        service.review()


@pytest.mark.parametrize("payload", ("[broken", '{"schema_version":999}'))
def test_review_refuses_invalid_loaded_user_source(tmp_path, payload):
    service, repo, _knowledge, user, _kp = _repair_service(tmp_path)
    user.write_text(payload, encoding="utf-8")
    repo.load()
    with pytest.raises(RuntimeError):
        service.review()
    assert user.read_text(encoding="utf-8") == payload


def test_reviewed_two_store_repair_preserves_undo_and_rollback(tmp_path, monkeypatch):
    service, _repo, knowledge, user, kp = _repair_service(tmp_path, include_system=True)
    before = {p: p.read_bytes() for p in (user, kp)}
    review = service.review()
    with monkeypatch.context() as m:
        def fail(**kwargs):
            raise OSError("Synthetic second-store save failure")
        m.setattr(knowledge, "save_verified", fail)
        with pytest.raises(OSError, match="second-store"):
            service.apply([c.id for c in review.candidates], review=review)
    assert all(p.read_bytes() == raw for p, raw in before.items())
    assert service.journal.latest(kind=REPAIR_KIND).status == "failed"
    review = service.review()
    service.apply([c.id for c in review.candidates], review=review)
    assert service.journal.latest(kind=REPAIR_KIND).status == "complete"
    assert list((user.parent / "backups" / "projection-rule-repair").iterdir())
    service.undo_last()
    assert all(json.loads(p.read_bytes()) == json.loads(raw) for p, raw in before.items())


@pytest.mark.parametrize("outcome", ("accept", "cancel", "stale", "invalid_review"))
def test_parent_hands_off_original_review_and_reports_refusal(monkeypatch, tmp_path, outcome):
    import os
    from pathlib import Path
    from types import SimpleNamespace
    from PySide6.QtCore import QTimer, Qt, Signal
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QPushButton, QWidget
    import qt_app.automation_page as module

    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    service, repo, _knowledge, user, kp = _repair_service(tmp_path, include_system=True)
    before = (user.read_bytes(), kp.read_bytes())
    if outcome == "invalid_review":
        user.write_text("[broken", encoding="utf-8")
        before = (user.read_bytes(), kp.read_bytes())
    class HarnessPage(QWidget):
        # Exercise the real parent handler without starting unrelated page jobs.
        knowledge_changed = Signal()
        review_projection_rule_repairs = module.AutomationPage.review_projection_rule_repairs
    page = HarnessPage()
    page.projection_repairs = service
    messages, events, statuses = [], [], []
    page.state = SimpleNamespace(events=SimpleNamespace(publish=events.append))
    page.header = SimpleNamespace(set_status=statuses.append)
    page.refresh = lambda: None
    def capture(widget, state):
        root = os.environ.get("REPAIR_REVIEW_CAPTURE_DIR")
        if not root:
            return
        path = Path(root) / (outcome + "_" + state + ".png")
        path.parent.mkdir(parents=True, exist_ok=True)
        assert not path.exists()
        app.processEvents()
        assert widget.grab().save(str(path))
    def critical(parent, title, text):
        messages.append((title, text))
        if os.environ.get("REPAIR_REVIEW_CAPTURE_DIR"):
            box = module.QMessageBox(module.QMessageBox.Critical, title, text, parent=parent)
            box.show(); capture(box, "error"); box.close(); box.deleteLater()
    monkeypatch.setattr(module.QMessageBox, "critical", critical)
    actual = module.ProjectionRuleRepairDialog
    reviewed = []
    class ReviewDialog(actual):
        def exec(self):
            reviewed.append(self.candidates)
            # Keep System Knowledge unchecked; selection is a separate authority.
            for i in range(self.rules.topLevelItemCount()):
                row = self.rules.topLevelItem(i)
                if str(row.data(0, Qt.UserRole)).startswith("system:"):
                    row.setCheckState(0, Qt.Unchecked)
            def choose():
                capture(self, "review")
                if outcome == "stale":
                    payload = json.loads(user.read_text(encoding="utf-8"))
                    payload["external_change"] = True
                    user.write_text(json.dumps(payload), encoding="utf-8")
                text = "Cancel" if outcome == "cancel" else "Repair Checked Rules"
                button = next(b for b in self.findChildren(QPushButton) if b.text() == text)
                QTest.mouseClick(button, Qt.LeftButton)
            QTimer.singleShot(0, choose)
            return super().exec()
    monkeypatch.setattr(module, "ProjectionRuleRepairDialog", ReviewDialog)
    button = QPushButton("Review Related Rule Repairs…", page)
    button.clicked.connect(page.review_projection_rule_repairs)
    page.show(); app.processEvents()
    try:
        QTest.mouseClick(button, Qt.LeftButton)
        app.processEvents()
        if outcome == "accept":
            assert reviewed and not messages
            assert service.journal.latest(kind=REPAIR_KIND).status == "complete"
            assert user.read_bytes() != before[0] and kp.read_bytes() == before[1]
            assert events == ["knowledge_changed"] and statuses
        else:
            assert service.journal.latest(kind=REPAIR_KIND) is None
            assert kp.read_bytes() == before[1] and not events and not statuses
            if outcome == "stale":
                assert messages and json.loads(user.read_bytes())["external_change"] is True
            else:
                assert user.read_bytes() == before[0]
                assert bool(messages) == (outcome == "invalid_review")
    finally:
        page.close(); page.deleteLater(); app.processEvents()


def test_related_rule_repair_dialog_shows_exact_before_and_after(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    from qt_app.automation_page import ProjectionRuleRepairDialog

    app = QApplication.instance() or QApplication([])
    service, _repository, _knowledge, _user_path, _knowledge_path = (
        _repair_service(tmp_path)
    )
    dialog = ProjectionRuleRepairDialog(service.candidates())
    dialog.show()
    app.processEvents()
    try:
        assert dialog.rules.topLevelItemCount() == 1
        assert "thighhighs + striped thighhighs" in dialog.rules.topLevelItem(
            0
        ).text(1)
        assert "striped thighhighs + {color} thighhighs" in dialog.rules.topLevelItem(
            0
        ).text(2)
        assert "Remove redundant prerequisite" in dialog.detail.toPlainText()
        assert len(dialog.selected_ids()) == 1
    finally:
        dialog.close()
        app.processEvents()


def _unfinished_repair(tmp_path, kind="repair", state="partial_after"):
    from core.projection_rule_repair import REPAIR_UNDO_KIND
    service, repo, knowledge, user, kp = _repair_service(tmp_path, include_system=True)
    paths = (user, kp); before_repair = {p: p.read_bytes() for p in paths}
    review = service.review()
    original = service.apply([c.id for c in review.candidates], review=review)
    after_repair = {p: p.read_bytes() for p in paths}
    if kind == "undo":
        service.undo_last(); operation = service.journal.latest(kind=REPAIR_UNDO_KIND)
        before, after = after_repair, {p: p.read_bytes() for p in paths}
    else:
        operation = service.journal.latest(kind=REPAIR_KIND)
        before, after = before_repair, after_repair
    events = [json.loads(v) for v in service.journal.path.read_text(encoding="utf-8").splitlines()]
    events = [e for e in events if not (e["operation_id"] == operation.id and e["event"] == "complete")
              and not (kind == "undo" and e["operation_id"] == original and e["event"] == "undone")]
    service.journal.path.write_text("".join(json.dumps(e) + "\n" for e in events), encoding="utf-8")
    for i,p in enumerate(paths):
        p.write_bytes(before[p] if state == "all_before" or (state != "all_after" and i == 1) else after[p])
    repo.load(); knowledge.load()
    return service, repo, knowledge, paths, before, operation.id, original


@pytest.mark.parametrize("kind", ("repair", "undo"))
@pytest.mark.parametrize("state", ("all_before", "partial_after", "all_after"))
def test_recovery_restores_own_before_state_once(tmp_path, kind, state):
    svc,repo,knowledge,paths,before,pending,original = _unfinished_repair(tmp_path,kind,state)
    current = {p:p.read_bytes() for p in paths}
    for action in (svc.review, svc.undo_last, lambda:svc.apply(("unused",),review=None)):
        with pytest.raises(RuntimeError,match="recovery"):action()
    assert svc.undoable_operation() is None
    assert svc.recover_interrupted() == (pending,)
    assert all(json.loads(p.read_bytes()) == json.loads(before[p]) for p in paths)
    if state == "all_before":assert all(p.read_bytes() == current[p] for p in paths)
    operation = next(o for o in svc.journal.operations() if o.id == pending)
    assert operation.status == "failed" and operation.result["recovered"] is True
    journal = svc.journal.path.read_bytes()
    assert svc.recover_interrupted() == () and svc.journal.path.read_bytes() == journal
    if kind == "undo":
        assert svc.undoable_operation().id == original
        assert svc.undo_last() == original
    else:assert svc.review().candidates
    assert json.loads(paths[0].read_bytes())["forward_payload"] == {"keep":True}


@pytest.mark.parametrize("kind", ("repair", "undo"))
@pytest.mark.parametrize("damage", ("diverged","missing","unavailable","unexpected_path",
    "missing_snapshot","corrupt_snapshot","duplicate_target","incomplete","begin_only",
    "future_schema","multiple_pending","alias_target","malformed_journal","duplicate_begin","native_bound"))
def test_unsafe_recovery_evidence_stays_held(tmp_path,monkeypatch,kind,damage):
    from pathlib import Path
    svc,repo,knowledge,paths,before,pending,original = _unfinished_repair(tmp_path,kind)
    events = [json.loads(v) for v in svc.journal.path.read_text(encoding="utf-8").splitlines()]
    changes = [e for e in events if e["operation_id"] == pending and e["event"] == "change"]
    sentinel = tmp_path/"unrelated.json"; sentinel.write_text('{"protected":true}',encoding="utf-8")
    if damage == "diverged":
        value = json.loads(paths[1].read_bytes()); value["newer"] = True
        paths[1].write_text(json.dumps(value),encoding="utf-8")
    elif damage == "missing":paths[1].unlink()
    elif damage == "unexpected_path":changes[0]["item"] = str(sentinel.resolve())
    elif damage == "alias_target":changes[0]["item"] = str(paths[0].parent/"sub"/".."/paths[0].name)
    elif damage in ("missing_snapshot","corrupt_snapshot"):
        p = svc.journal.snapshot_root/(changes[0]["before"]+".json")
        if damage == "missing_snapshot":p.unlink()
        else:p.write_text('{"changed":true}',encoding="utf-8")
    elif damage == "duplicate_target":changes[1]["item"] = changes[0]["item"]
    elif damage in ("incomplete","begin_only"):
        remove = changes[1:] if damage == "incomplete" else changes
        events = [e for e in events if not any(e is c for c in remove)]
    elif damage == "future_schema":changes[0]["before"] = svc.journal.store_snapshot({"schema_version":999})
    elif damage == "duplicate_begin":events.append(next(e.copy() for e in events if e["operation_id"] == pending and e["event"] == "begin"))
    elif damage == "native_bound":repo.rule_pair_admission = object()  # injected hold only
    svc.journal.path.write_text("".join(json.dumps(e)+"\n" for e in events),encoding="utf-8")
    if damage == "multiple_pending":svc.journal.begin(REPAIR_KIND,expected=1)
    if damage == "malformed_journal":
        with svc.journal.path.open("a",encoding="utf-8") as f:f.write("{broken")
    initial = {p:p.read_bytes() if p.exists() else None for p in (*paths,sentinel)}
    journal = svc.journal.path.read_bytes()
    with monkeypatch.context() as m:
        if damage == "unavailable":
            original_open = Path.open
            def blocked(p,*a,**kw):
                if p == paths[1]:raise PermissionError("Synthetic unavailable generated Knowledge")
                return original_open(p,*a,**kw)
            m.setattr(Path,"open",blocked)
        with pytest.raises((RuntimeError,ValueError)):svc.recover_interrupted()
    assert all((p.read_bytes() if p.exists() else None) == raw for p,raw in initial.items())
    assert svc.journal.path.read_bytes() == journal
    if damage not in ("malformed_journal","duplicate_begin"):
        assert any(o.id == pending for o in svc.pending_operations())


@pytest.mark.parametrize("fault", ("second_write","newer_second_store","newer_first_store","journal_changed"))
def test_failed_recovery_rolls_back_only_acknowledged_owned_bytes(tmp_path,monkeypatch,fault):
    svc,repo,knowledge,paths,before,pending,original = _unfinished_repair(tmp_path,state="all_after")
    initial = {p:p.read_bytes() for p in paths}; write = svc._write_json; calls = []
    def fail(path,payload):
        calls.append(path)
        if len(calls) == 2:raise OSError("Synthetic second recovery write failure")
        write(path,payload)
        if fault in ("newer_second_store","newer_first_store"):
            target = paths[1] if fault == "newer_second_store" else paths[0]
            value = json.loads(target.read_bytes()); value["external_newer"] = True
            target.write_text(json.dumps(value),encoding="utf-8")
        if fault == "journal_changed":svc.journal.append_checkpoint(pending,item="external-observation")
    with monkeypatch.context() as m:
        m.setattr(svc,"_write_json",fail)
        with pytest.raises(RuntimeError,match="held"):svc.recover_interrupted()
    assert svc.pending_operations()[0].id == pending
    for i,p in enumerate(paths):
        if fault == ("newer_first_store" if i == 0 else "newer_second_store"):
            assert json.loads(p.read_bytes())["external_newer"] is True
        else:assert p.read_bytes() == initial[p]
    if fault in ("second_write","journal_changed"):assert svc.recover_interrupted() == (pending,)


@pytest.mark.parametrize("after_append", (False,True))
def test_recovery_completion_acknowledgement_failure_preserves_consistent_state(tmp_path,monkeypatch,after_append):
    svc,repo,knowledge,paths,before,pending,original = _unfinished_repair(tmp_path,state="all_after")
    initial = {p:p.read_bytes() for p in paths}; finish = svc.journal.finish
    def fail(*a,**kw):
        if after_append:finish(*a,**kw)
        raise OSError("Synthetic recovery receipt acknowledgement failure")
    with monkeypatch.context() as m:
        m.setattr(svc.journal,"finish",fail)
        with pytest.raises(RuntimeError):svc.recover_interrupted()
    if after_append:
        assert all(json.loads(p.read_bytes()) == json.loads(before[p]) for p in paths)
        with pytest.raises(RuntimeError,match="acknowledgement"):svc.review()
    else:
        assert all(p.read_bytes() == initial[p] for p in paths)
        assert svc.pending_operations()[0].id == pending


@pytest.mark.parametrize("damage", ("missing_original","contradictory_link"))
def test_interrupted_undo_requires_matching_original_repair(tmp_path,damage):
    svc,repo,knowledge,paths,before,pending,original = _unfinished_repair(tmp_path,"undo")
    events = [json.loads(v) for v in svc.journal.path.read_text(encoding="utf-8").splitlines()]
    if damage == "missing_original":
        next(e for e in events if e["operation_id"] == pending and e["event"] == "begin")["metadata"]["restores"] = "missing"
    else:
        e = next(e for e in events if e["operation_id"] == pending and e["event"] == "change")
        payload = svc.journal.load_snapshot(e["before"]);payload["unreviewed_change"] = True
        e["before"] = svc.journal.store_snapshot(payload)
    svc.journal.path.write_text("".join(json.dumps(e)+"\n" for e in events),encoding="utf-8")
    initial = {p:p.read_bytes() for p in paths}
    with pytest.raises(RuntimeError):svc.recover_interrupted()
    assert all(p.read_bytes() == initial[p] for p in paths)


def test_recovery_rejects_hardlinked_store_alias(tmp_path):
    import os
    svc,repo,knowledge,paths,before,pending,original = _unfinished_repair(tmp_path)
    paths[1].unlink()
    try:os.link(paths[0],paths[1])
    except OSError as exc:pytest.skip('Generated hardlink unavailable: '+str(exc))
    initial={p:p.read_bytes() for p in paths}
    with pytest.raises(RuntimeError,match='ambiguous'):svc.recover_interrupted()
    assert all(p.read_bytes()==raw for p,raw in initial.items())


def test_recovery_checks_original_store_and_snapshot_path_chains(tmp_path,monkeypatch):
    import core.projection_rule_repair as module
    svc,repo,knowledge,paths,before,pending,original = _unfinished_repair(tmp_path)
    checked=[];check=module._reject_reparse
    def held(path):
        checked.append(path)
        if path==svc.journal.snapshot_root:raise RuntimeError('Injected snapshot path hold')
        return check(path)
    initial={p:p.read_bytes() for p in paths}
    monkeypatch.setattr(module,'_reject_reparse',held)
    with pytest.raises(RuntimeError,match='snapshot path hold'):svc.recover_interrupted()
    assert repo.user.path in checked and knowledge.path in checked
    assert all(p.read_bytes()==raw for p,raw in initial.items())


def test_recovery_holds_reported_store_alias_without_writing(tmp_path,monkeypatch):
    import core.projection_rule_repair as module
    svc,repo,knowledge,paths,before,pending,original = _unfinished_repair(tmp_path)
    initial={p:p.read_bytes() for p in paths};journal=svc.journal.path.read_bytes()
    with monkeypatch.context() as m:
        m.setattr(module.os.path,'samefile',lambda *_:True)
        with pytest.raises(RuntimeError,match='ambiguous'):svc.recover_interrupted()
    assert all(p.read_bytes()==raw for p,raw in initial.items())
    assert svc.journal.path.read_bytes()==journal


@pytest.mark.parametrize("theme", ("dark","light"))
@pytest.mark.parametrize("kind,outcome", (("repair","recover"),("undo","recover"),
    ("repair","cancel"),("undo","diverged"),("repair","delay_close")))
def test_visible_source_recovery_route(qt_test_scope,tmp_path,monkeypatch,theme,kind,outcome):
    """Real panel/action,source-unbound services;no enrolled/native Root trial."""
    import os
    from pathlib import Path
    from threading import Event, RLock
    from types import MethodType
    from PySide6.QtCore import QTimer,Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication,QMessageBox,QPushButton
    from core.app_state import AppState
    from core.background_jobs import BackgroundJobManager
    from qt_app import automation_page as ui
    from qt_app.theme import apply_theme
    from test_automation_ownership import _page
    defaults=tmp_path/'defaults';defaults.mkdir()
    for name in ('automation_rules','categories','relationships','conflicts','modifiers','concepts'):
        (defaults/(name+'.json')).write_text('{}',encoding='utf-8')
    monkeypatch.setattr(ui,'DEFAULTS_DIR',defaults)
    apply_theme(qt_test_scope.app,theme,False)
    app,page,state=_page(monkeypatch,tmp_path)
    qt_test_scope.show(page,size=(1100,900))
    svc,repo,knowledge,paths,before,pending,original=_unfinished_repair(tmp_path/'user',kind)
    old,knowledge_path=paths;canonical=tmp_path/'user/automation_rules.json'
    canonical.write_bytes(old.read_bytes())
    events=[json.loads(v) for v in svc.journal.path.read_text(encoding='utf-8').splitlines()]
    for e in events:
        if e.get('item')==str(old.resolve()):e['item']=str(canonical.resolve())
    svc.journal.path.write_text(''.join(json.dumps(e)+'\n' for e in events),encoding='utf-8')
    repo=AutomationRuleRepository(repo.defaults.path,canonical)
    svc=ProjectionRuleRepairService(repo,knowledge,journal_path=svc.journal.path)
    page.repository=repo;page.state.knowledge=knowledge;page.projection_repairs=svc
    state.jobs=BackgroundJobManager(limits={'cpu':1,'io':1})
    state._operation_lock=RLock();state._operation_gate={};state._ai_lease_owners=set()
    for name in ('begin_long_operation','update_long_operation','finish_long_operation','request_long_operation_cancel'):
        setattr(state,name,MethodType(getattr(AppState,name),state))
    page.refresh();app.processEvents()
    paths=(canonical,knowledge_path);expected={canonical:before[old],knowledge_path:before[knowledge_path]}
    if outcome=='diverged':
        value=json.loads(knowledge_path.read_bytes());value['newer_visible_correction']=True
        knowledge_path.write_text(json.dumps(value),encoding='utf-8')
    initial={p:p.read_bytes() for p in paths};journal=svc.journal.path.read_bytes()
    def wait(predicate):
        for _ in range(1000):
            if predicate():return
            QTest.qWait(10)
        assert predicate(),'Source recovery did not settle'
    def capture(widget,name):
        root=os.environ.get('REPAIR_RECOVERY_CAPTURE_DIR')
        selected=os.environ.get('REPAIR_RECOVERY_CAPTURE_STAGES','')
        if selected and name not in selected.split(','):return
        if root:
            target=Path(root)/(theme+'-'+kind+'-'+outcome)/(name+'.png')
            target.parent.mkdir(parents=True,exist_ok=True);assert not target.exists()
            app.processEvents();assert widget.grab().save(str(target))
    errors=[]
    def choose():
        box=QApplication.activeModalWidget()
        try:
            assert isinstance(box,QMessageBox)
            capture(box,'02_confirmation')
            QTest.mouseClick(box.button(QMessageBox.No if outcome=='cancel' else QMessageBox.Yes),Qt.LeftButton)
        except BaseException as exc:
            errors.append(exc)
            if box:box.reject()
    original_critical=ui.QMessageBox.critical
    def critical(parent,title,text):
        errors.append(str(text))
        original_critical(parent,title,str(text))
        capture(parent,'04_recovery_held')
    monkeypatch.setattr(ui.QMessageBox,'critical',critical)
    drivers=[]
    def drive_modal(title,action):
        timer=QTimer(page);timer.setInterval(10);attempts=[0]
        def tick():
            attempts[0]+=1;dialog=QApplication.activeModalWidget()
            if dialog is not None and dialog.isVisible() and dialog.windowTitle()==title:
                timer.stop()
                try:action(dialog)
                except BaseException as exc:
                    errors.append(exc);dialog.reject()
            elif attempts[0]>500:
                timer.stop();errors.append(AssertionError('Expected modal did not appear: '+title))
                if dialog is not None:dialog.reject()
        timer.timeout.connect(tick);drivers.append(timer);timer.start()
    started,release=Event(),Event()
    if outcome=='delay_close':
        recover=svc.recover_interrupted
        def delayed(progress=lambda *_:None):
            progress(0,0,'Checking interrupted rule records; no changes yet')
            started.set()
            if not release.wait(8):raise RuntimeError('Synthetic delay was not released')
            return recover(progress)
        monkeypatch.setattr(svc,'recover_interrupted',delayed)
    try:
        assert page.projection_repair_panel.isVisible()
        assert page.projection_repair_undo.text()=='Review Interrupted Rule Recovery…'
        assert not page.projection_repair_review.isVisible()
        capture(page,'01_pending_entry')
        drive_modal('Review interrupted rule recovery',lambda _dialog:choose())
        QTest.mouseClick(page.projection_repair_undo,Qt.LeftButton)
        if outcome=='cancel':
            assert page._task is None and svc.journal.path.read_bytes()==journal
            assert all(p.read_bytes()==raw for p,raw in initial.items())
            return
        if outcome=='delay_close':
            wait(started.is_set);QTest.qWait(1100)
            progress=page._projection_recovery_progress
            assert progress.activity.isVisible() and progress.activity.active
            assert progress.bar.value()==0 and 'Total not yet known' in progress.bar.format()
            phase=progress.activity._phase;QTest.qWait(120)
            if progress.activity._motion_enabled():assert progress.activity._phase!=phase
            assert 'Elapsed' in progress.bar.format()
            assert not page.projection_repair_undo.isEnabled()
            page.rule_search.setFocus();QTest.keyClicks(page.rule_search,'striped')
            assert page.rule_search.text()=='striped'
            capture(page,'03_responsive_delayed_phase')
            assert page.request_background_shutdown() is True
            assert page.has_active_background_work()
            assert all(p.read_bytes()==raw for p,raw in initial.items())
            release.set()
        wait(lambda:page._task is None)
        assert not state._operation_gate and not page.has_active_background_work()
        if outcome=='diverged':
            assert len(errors)==1 and isinstance(errors[0],str)
            assert all(p.read_bytes()==raw for p,raw in initial.items())
            assert svc.pending_operations()
            capture(page,'05_pending_hold_preserved')
        else:
            assert not errors and not svc.pending_operations()
            assert all(json.loads(p.read_bytes())==json.loads(expected[p]) for p in paths)
            capture(page,'04_recovered_current_rules')
            if kind=='undo':
                drive_modal('Restore related rule definitions',lambda dialog:QTest.mouseClick(dialog.button(QMessageBox.Yes),Qt.LeftButton))
                QTest.mouseClick(page.projection_repair_undo,Qt.LeftButton)
                assert svc.journal.latest(kind=REPAIR_KIND).status=='undone'
            if outcome!='delay_close':
                def cancel_review(dialog):
                    capture(dialog,'05_fresh_repair_review')
                    QTest.mouseClick(next(b for b in dialog.findChildren(QPushButton) if b.text()=='Cancel'),Qt.LeftButton)
                drive_modal('Review Related Projection Rules',cancel_review)
                QTest.mouseClick(page.projection_repair_review,Qt.LeftButton)
    finally:
        for driver in drivers:driver.stop()
        release.set()
        if page._task is not None:wait(lambda:page._task is None)
        assert state.jobs.shutdown(wait=True,timeout=3)
