from __future__ import annotations

import json
import shutil
import time
from contextlib import contextmanager

import pytest

from core import (
    CharacterDatabase,CharacterRecord,CharacterTagBridge,ExportProfile,ImageAnnotation,
    OutfitRecord,TagDatabase,TagRecord,export_knowledge_pack,import_knowledge_pack,
)
from core.image_questions import CharacterQuestionIndex
from core.automation_rule_conversion import RulePairAdmission, RuleConversionAdmissionError
from core.knowledge_relationships import (
    ENTITY_TAG,IDENTITY_ALIAS,KnowledgeRelationship,RelationshipEndpoint,
)
from core.paths import DEFAULTS_DIR
from core.relationship_store import RelationshipStore
from core.tag_alias_relationships import (
    TagAliasRelationshipService,publish_tag_alias_storage_authority,
)


def _write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload) + "\n", encoding="utf-8")


def _databases(tmp_path, *, bound=False):
    user = tmp_path / "user"
    user.mkdir()
    for name, payload in (
        ("series.json", {"schema_version": 2, "series": []}),
        ("characters.json", {"schema_version": 2, "characters": []}),
        ("outfits.json", {"schema_version": 1, "outfits": []}),
    ):
        user.joinpath(name).write_text(json.dumps(payload) + "\n", encoding="utf-8")
    tags = TagDatabase(user / "tags.json", rule_pair_admission=RulePairAdmission(user) if bound else None)
    characters = CharacterDatabase(user)
    return tags, characters


def _tag(tags, name, *, category="character_identity", aliases=()):
    record = tags.add_known_tag(name, category=category)
    record.aliases = list(aliases)
    tags.save()
    tags.load()
    return tags.tags[record.id]


@pytest.mark.parametrize("action", ["safe", "reviewed", "setup", "recover", "background"])
def test_bound_bridge_pending_refuses_before_operation_or_recovery(tmp_path, monkeypatch, action):
    from core import CategoryRegistry
    from core import character_tag_bridge as module
    tags, characters = _databases(tmp_path, bound=True)
    tag = _tag(tags, "Synthetic Recovery Hero")
    record = characters.add_character(tag.display)
    bridge = CharacterTagBridge(tags, characters)
    before = {path: path.read_bytes() for path in characters.data_dir.glob("*.json")}
    pending = tags.rule_pair_admission.pending_root
    pending.mkdir(); (pending / "opaque").write_bytes(b"pending")
    for name in ("_apply_safe_links_admitted", "_apply_reviewed_link_admitted", "_ensure_tag_record_admitted"):
        monkeypatch.setattr(bridge, name, lambda *_a, **_k: pytest.fail("Bridge work started"))
    monkeypatch.setattr(CharacterTagBridge, "_recover_interrupted_locked",
        classmethod(lambda *_a, **_k: pytest.fail("Recovery enumerated")))
    monkeypatch.setattr(module, "_setup_character_tag_record_admitted", lambda *_: pytest.fail("Detached work started"))
    with pytest.raises(RuleConversionAdmissionError, match="pending"):
        if action == "safe": bridge.apply_safe_links()
        elif action == "reviewed": bridge.apply_reviewed_link("character", record.id, tag.id)
        elif action == "setup": bridge.ensure_tag_record(tag.id)
        elif action == "recover": bridge.recover_interrupted(characters.data_dir)
        else:
            categories = CategoryRegistry(DEFAULTS_DIR / "categories.json", tmp_path / "categories.json")
            request = module.CharacterTagSetupRequest(tag.id, tags.path, tags._loaded_bytes,
                characters.data_dir, categories.default_path, categories.user_path,
                tuple(categories._loaded_source_fingerprints.items()), tags.rule_pair_admission)
            module.setup_character_tag_record(request)
    assert {path: path.read_bytes() for path in before} == before
    assert not (characters.data_dir / "backups" / "character-tag-bridge").exists()


@pytest.mark.parametrize("action", ["safe", "reviewed", "setup", "background"])
def test_bound_bridge_pair_precedes_character_lock_and_covers_return(tmp_path, monkeypatch, action):
    from core import CategoryRegistry
    from core import character_tag_bridge as module
    tags, characters = _databases(tmp_path, bound=True)
    tag = _tag(tags, "Synthetic Bound Hero")
    record = characters.add_character(tag.display) if action != "setup" else None
    bridge = CharacterTagBridge(tags, characters)
    binding = tags.rule_pair_admission
    original_admit = RulePairAdmission.admit; depth = 0
    @contextmanager
    def admission(owner):
        nonlocal depth
        assert owner == binding
        with original_admit(owner):
            depth += 1
            try: yield
            finally: depth -= 1
    monkeypatch.setattr(RulePairAdmission, "admit", admission)
    original_lock = module.character_transaction_lock
    @contextmanager
    def character_lock(directory):
        assert depth > 0
        with original_lock(directory): yield
    monkeypatch.setattr(module, "character_transaction_lock", character_lock)
    original_atomic = module._atomic_json
    def atomic(*args):
        assert depth > 0
        return original_atomic(*args)
    monkeypatch.setattr(module, "_atomic_json", atomic)
    method = {"safe": "_apply_safe_links_admitted", "reviewed": "_apply_reviewed_link_admitted",
        "setup": "_ensure_tag_record_admitted", "background": "_ensure_tag_record_admitted"}[action]
    original = getattr(CharacterTagBridge, method)
    def checked(owner, *args, **kwargs):
        result = original(owner, *args, **kwargs)
        assert depth > 0 and owner.tags.rule_pair_admission == binding
        return result
    monkeypatch.setattr(CharacterTagBridge, method, checked)
    if action == "safe": result = bridge.apply_safe_links()
    elif action == "reviewed": result = bridge.apply_reviewed_link("character", record.id, tag.id)
    elif action == "setup": result = bridge.ensure_tag_record(tag.id)
    else:
        categories = CategoryRegistry(DEFAULTS_DIR / "categories.json", tmp_path / "categories.json")
        request = module.CharacterTagSetupRequest(tag.id, tags.path, tags._loaded_bytes,
            characters.data_dir, categories.default_path, categories.user_path,
            tuple(categories._loaded_source_fingerprints.items()), binding)
        result = module.setup_character_tag_record(request)
    assert depth == 0 and result is not None
    assert tags.rule_pair_admission == binding


@pytest.mark.parametrize("change", ["binding", "tag_path", "data_dir", "relationship_path"])
def test_bound_bridge_rejects_changed_profile_before_work(tmp_path, monkeypatch, change):
    tags, characters = _databases(tmp_path, bound=True)
    bridge = CharacterTagBridge(tags, characters)
    if change == "binding": tags.rule_pair_admission = None
    elif change == "tag_path": tags.path = tmp_path / "foreign" / "tags.json"
    elif change == "data_dir": characters.data_dir = tmp_path / "foreign"
    else: characters.relationship_path = tmp_path / "foreign" / "relationships.json"
    monkeypatch.setattr(bridge, "_apply_safe_links_admitted", lambda *_: pytest.fail("Work started"))
    with pytest.raises(RuleConversionAdmissionError, match="profile changed"):
        bridge.apply_safe_links()
    assert not (tmp_path / "foreign").exists()


def test_bound_bridge_constructor_rejects_foreign_profile_as_editor_validation(tmp_path):
    tags, characters = _databases(tmp_path, bound=True)
    characters.relationship_path = tmp_path / "foreign" / "relationships.json"
    with pytest.raises(ValueError, match="profile changed"):
        CharacterTagBridge(tags, characters)
    assert not (tmp_path / "foreign").exists()


@pytest.mark.parametrize("participant", ["tags", "records"])
def test_background_setup_refuses_foreign_participant_before_loading(tmp_path, monkeypatch, participant):
    from core import CategoryRegistry
    from core import character_tag_bridge as module
    tags, characters = _databases(tmp_path, bound=True)
    tag = _tag(tags, "Synthetic Background Hero")
    categories = CategoryRegistry(DEFAULTS_DIR / "categories.json", tmp_path / "categories.json")
    request = module.CharacterTagSetupRequest(tag.id,
        tmp_path / "foreign" / "tags.json" if participant == "tags" else tags.path,
        tags._loaded_bytes, tmp_path / "foreign" if participant == "records" else characters.data_dir,
        categories.default_path, categories.user_path,
        tuple(categories._loaded_source_fingerprints.items()), tags.rule_pair_admission)
    monkeypatch.setattr(module, "_setup_character_tag_record_admitted", lambda *_: pytest.fail("Detached work started"))
    with pytest.raises(RuleConversionAdmissionError, match="different Knowledge profile"):
        module.setup_character_tag_record(request)
    assert not (tmp_path / "foreign").exists()


def test_bound_bridge_operation_exception_releases_admission(tmp_path, monkeypatch):
    tags, characters = _databases(tmp_path, bound=True)
    bridge = CharacterTagBridge(tags, characters)
    original = RulePairAdmission.admit; depth = 0
    @contextmanager
    def admission(owner):
        nonlocal depth
        with original(owner):
            depth += 1
            try: yield
            finally: depth -= 1
    monkeypatch.setattr(RulePairAdmission, "admit", admission)
    def failure():
        assert depth > 0
        raise RuntimeError("Synthetic bridge failure")
    monkeypatch.setattr(bridge, "_apply_safe_links_admitted", failure)
    with pytest.raises(RuntimeError, match="Synthetic bridge failure"):
        bridge.apply_safe_links()
    assert depth == 0


@pytest.mark.parametrize("category,kind", [("character_identity","character"),("copyright_series","series")])
def test_automatic_tag_setup_creates_minimal_record_without_inventing_source(tmp_path,category,kind):
    tags, characters = _databases(tmp_path)
    tag = _tag(tags, "Synthetic Hero (Known World)", category=category)
    characters.add_series("Known World")
    before_tag = tags.path.read_bytes()
    bridge = CharacterTagBridge(tags, characters)
    result = bridge.ensure_tag_record(tag.id)
    assert result.status == "created" and result.entity_kind == kind
    assert characters.entity_tag_id(kind, result.entity_id) == tag.id
    record = bridge._records_for_kind(kind)[result.entity_id]
    assert record.name == tag.display
    if kind == "character":
        assert record.series_id is None and record.identity_type == "unknown"
        assert not record.plain_language and not record.tag_associations
    assert tags.path.read_bytes() == before_tag
    before = {path:path.read_bytes() for path in tags.path.parent.glob("*.json")}
    assert bridge.ensure_tag_record(tag.id).status == "existing"
    assert {path:path.read_bytes() for path in before} == before


def test_automatic_tag_setup_links_one_exact_alias_without_applying_other_ready_links(tmp_path):
    tags, characters = _databases(tmp_path)
    target = _tag(tags, "Exact Tag Alias")
    unrelated_tag = _tag(tags, "Unrelated")
    record = characters.add_character("Preferred Character", aliases=[target.display])
    unrelated = characters.add_character(unrelated_tag.display)
    result = CharacterTagBridge(tags, characters).ensure_tag_record(target.id)
    assert result.status == "linked" and result.entity_id == record.id
    assert characters.entity_tag_id("character", record.id) == target.id
    assert not characters.entity_tag_id("character", unrelated.id)
    assert characters.characters[record.id].knowledge_tag["basis"] == "declared_alias"


@pytest.mark.parametrize("hold", ["ambiguous","owned","excluded","role"])
def test_automatic_tag_setup_preserves_review_boundaries(tmp_path,hold):
    tags, characters = _databases(tmp_path)
    target = _tag(tags, "Same Name")
    first = characters.add_character(target.display)
    if hold == "ambiguous":
        source = characters.add_series("Another World")
        characters.add_character(target.display, series_id=source.id)
    elif hold == "owned":
        other = _tag(tags, "Already Owned")
        CharacterTagBridge(tags, characters).apply_reviewed_link("character", first.id, other.id)
    elif hold == "excluded":
        source = characters.add_series("Another World")
        second = characters.add_character(target.display, series_id=source.id)
        CharacterTagBridge(tags, characters).apply_reviewed_link("character", second.id, target.id)
        # Preserve the recorded rejection even when its previous winner no longer exists.
        characters.characters.pop(second.id)
        characters.save()
    else:
        target.category = "image"; tags.save()
    before = {path:path.read_bytes() for path in tags.path.parent.glob("*.json")}
    result = CharacterTagBridge(tags, characters).ensure_tag_record(target.id)
    assert result.status == ("unsupported" if hold == "role" else "review")
    assert {path:path.read_bytes() for path in before} == before


def test_background_tag_setup_rejects_stale_designation(tmp_path):
    from core import CategoryRegistry
    from core.character_tag_bridge import CharacterTagSetupRequest,setup_character_tag_record
    tags, characters = _databases(tmp_path)
    target = _tag(tags, "Background Hero")
    categories = CategoryRegistry(DEFAULTS_DIR/"categories.json",tmp_path/"categories.json")
    request = CharacterTagSetupRequest(target.id,tags.path,tags._loaded_bytes,characters.data_dir,
        categories.default_path,categories.user_path,tuple(categories._loaded_source_fingerprints.items()))
    target.category = "image"; tags.save()
    before = {path:path.read_bytes() for path in tags.path.parent.glob("*.json")}
    with pytest.raises(RuntimeError,match="Tag changed"):
        setup_character_tag_record(request)
    assert {path:path.read_bytes() for path in before} == before


def test_background_tag_setup_rechecks_category_after_match_report(monkeypatch,tmp_path):
    from core import CategoryRegistry
    from core.character_tag_bridge import CharacterTagSetupRequest,setup_character_tag_record
    tags, characters = _databases(tmp_path)
    target = _tag(tags,"Hero With Concurrent Category Edit")
    categories = CategoryRegistry(DEFAULTS_DIR/"categories.json",tmp_path/"categories.json")
    request = CharacterTagSetupRequest(target.id,tags.path,tags._loaded_bytes,characters.data_dir,
        categories.default_path,categories.user_path,tuple(categories._loaded_source_fingerprints.items()))
    original = CharacterTagBridge.report
    def concurrent_report(bridge):
        report = original(bridge)
        categories.user_path.write_text('{"categories": []}',encoding="utf-8")
        return report
    monkeypatch.setattr(CharacterTagBridge,"report",concurrent_report)
    before = {path:path.read_bytes() for path in tags.path.parent.glob("*.json")}
    with pytest.raises(RuntimeError,match="Category changed"):
        setup_character_tag_record(request)
    assert {path:path.read_bytes() for path in before} == before


@pytest.mark.usefixtures("qt_test_scope")
@pytest.mark.parametrize("accept", [False, True])
def test_tag_scoped_bridge_reviews_only_selected_identity(monkeypatch, tmp_path, accept):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QMessageBox
    from core import CategoryRegistry
    from qt_app.character_tag_bridge_dialog import CharacterTagBridgeDialog

    app = QApplication.instance() or QApplication([])
    tags, characters = _databases(tmp_path)
    categories = CategoryRegistry(DEFAULTS_DIR / "categories.json", tmp_path / "categories.json")
    tag = _tag(tags, "Synthetic Hero")
    _tag(tags, "Unrelated Hero")
    first = characters.add_series("First World")
    second = characters.add_series("Second World")
    winner = characters.add_character("Synthetic Hero", series_id=first.id)
    loser = characters.add_character("Synthetic Hero", series_id=second.id)
    unrelated = characters.add_character("Unrelated Hero")
    characters.add_outfit("Synthetic Hero", character_ids=[winner.id])
    before = {path: path.read_bytes() for path in tags.path.parent.glob("*.json")}
    confirmations = []
    def confirm(_parent, _title, message):
        confirmations.append(message)
        return QMessageBox.Yes if accept else QMessageBox.No
    monkeypatch.setattr(QMessageBox, "question", confirm)
    monkeypatch.setattr(QMessageBox, "information", lambda *_a, **_k: QMessageBox.Ok)
    dialog = CharacterTagBridgeDialog(CharacterTagBridge(tags, characters, categories), tags, characters, categories, tag_id=tag.id)
    try:
        dialog.show(); app.processEvents()
        assert dialog.filter.currentData() == "tag_matches"
        assert dialog.model.total_count == 2
        assert dialog.apply_button.isHidden()
        dialog.apply_verified_links()
        assert {path: path.read_bytes() for path in before} == before
        dialog.table.setCurrentIndex(dialog.model.index_for_id(f"character:{winner.id}"))
        app.processEvents()
        assert dialog.review_button.isEnabled()
        dialog.review_button.click(); app.processEvents()
        assert len(confirmations) == 1 and "competing typed record" in confirmations[0]
        assert dialog.applied is accept
        assert not characters.entity_tag_id("character", unrelated.id)
        if accept:
            reloaded = CharacterDatabase(tags.path.parent)
            assert reloaded.entity_tag_id("character", winner.id) == tag.id
            assert not reloaded.entity_tag_id("character", loser.id)
            assert tags.path.read_bytes() == before[tags.path]
        else:
            assert {path: path.read_bytes() for path in before} == before
    finally:
        dialog.close(); app.processEvents()


@pytest.mark.usefixtures("qt_test_scope")
def test_tag_scoped_bridge_finds_different_names_and_blocks_owned_records(monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CategoryRegistry
    from qt_app.character_tag_bridge_dialog import CharacterTagBridgeDialog

    app = QApplication.instance() or QApplication([])
    tags, characters = _databases(tmp_path)
    categories = CategoryRegistry(DEFAULTS_DIR / "categories.json", tmp_path / "categories.json")
    target = _tag(tags, "Unlinked Identity")
    owned = _tag(tags, "Already Linked")
    record = characters.add_character("Different Name", aliases=["Hidden Alias"])
    locked = characters.add_character("Already Linked")
    CharacterTagBridge(tags, characters, categories).apply_reviewed_link("character", locked.id, owned.id)
    bridge = CharacterTagBridge(tags, characters, categories)
    dialog = CharacterTagBridgeDialog(bridge, tags, characters, categories, tag_id=target.id)
    try:
        assert dialog.model.total_count == 0
        dialog.filter.setCurrentIndex(dialog.filter.findData("tag_all"))
        dialog.search.setText("Hidden Alias")
        assert dialog.model.total_count == 1
        dialog.table.setCurrentIndex(dialog.model.index_for_id(f"character:{record.id}"))
        assert dialog.review_button.isEnabled()
        dialog.search.clear()
        dialog.table.setCurrentIndex(dialog.model.index_for_id(f"character:{locked.id}"))
        assert not dialog.review_button.isEnabled()
        assert "different reviewed stable-ID link" in dialog.details.text()
    finally:
        dialog.close(); app.processEvents()


def test_exact_character_and_outfit_links_retain_typed_relationships(tmp_path):
    tags, characters = _databases(tmp_path)
    source_tag = _tag(tags, "Example Work", category="copyright_series")
    hero_tag = _tag(tags, "Example Hero")
    outfit_tag = _tag(tags, "Example Hero (winter)", category="character_outfit")
    source = characters.add_series("Example Work")
    hero = characters.add_character("Example Hero", series_id=source.id)
    outfit = characters.add_outfit(
        "Example Hero (winter)", character_ids=[hero.id], series_id=source.id,
        sdxl_tags=["Example Hero (winter)"],
    )

    report = CharacterTagBridge(tags, characters).report()
    hero_row = report.row("character", hero.id)
    outfit_row = report.row("outfit", outfit.id)
    source_row = report.row("series", source.id)

    assert source_row is not None and source_row.status == "ready"
    assert source_row.tag_ids == (source_tag.id,) and source_row.related_character_ids == (hero.id,)
    assert hero_row is not None and hero_row.status == "ready"
    assert hero_row.tag_ids == (hero_tag.id,) and hero_row.match_basis == "preferred_name"
    assert hero_row.character_source_id == source.id
    assert outfit_row is not None and outfit_row.status == "ready"
    assert outfit_row.tag_ids == (outfit_tag.id,) and outfit_row.related_character_ids == (hero.id,)
    assert report.linked_source_count == 0
    assert report.linked_character_count == 0 and report.linked_outfit_count == 0
    assert report.ready_count == 3
    assert report.character_source_count == 1 and report.needs_review_count == 0


def test_outfit_collection_tags_are_not_treated_as_representative_names(tmp_path):
    tags, characters = _databases(tmp_path)
    component = _tag(tags, "Other Named Outfit", category="character_outfit")
    outfit = characters.add_outfit(
        "Original Outfit Collection",
        sdxl_tags=[component.display, "white shirt"],
        style_tags=["striped clothes"],
    )

    row = CharacterTagBridge(tags, characters).report().row("outfit", outfit.id)

    assert row is not None and row.status == "missing"
    assert row.tag_ids == ()
    assert outfit.knowledge_tag == {}
    assert outfit.sdxl_tags == ["Other Named Outfit", "white shirt"]


def test_declared_alias_can_link_but_fuzzy_and_wrong_category_matches_cannot(tmp_path):
    tags, characters = _databases(tmp_path)
    alias_tag = _tag(tags, "Hero Prime", aliases=["The Example Hero"])
    _tag(tags, "Loose Match", category="action")
    source = characters.add_series("Example Work")
    alias_character = characters.add_character("The Example Hero", series_id=source.id)
    fuzzy_character = characters.add_character("Loose Matches", series_id=source.id)
    wrong_category_character = characters.add_character("Loose Match", series_id=source.id)

    report = CharacterTagBridge(tags, characters).report()

    alias_row = report.row("character", alias_character.id)
    assert alias_row is not None and alias_row.status == "ready"
    assert alias_row.tag_ids == (alias_tag.id,) and alias_row.match_basis == "declared_alias"
    assert report.row("character", fuzzy_character.id).status == "missing"
    assert report.row("character", wrong_category_character.id).status == "missing"


def test_character_bridge_uses_canonical_alias_not_stale_inline_projection(tmp_path):
    tags,characters=_databases(tmp_path)
    tag=_tag(tags,"Hero Prime",aliases=("Retired Hero",))
    current=characters.add_character("Current Hero")
    retired=characters.add_character("Retired Hero")
    default=tmp_path/"defaults"/"relationships.json"
    user=tmp_path/"user"/"relationships.json"
    default.parent.mkdir(parents=True)
    RelationshipStore(default).save_verified()
    store=RelationshipStore(user)
    store.replace((
        KnowledgeRelationship(
            id="alias.retired_hero",kind=IDENTITY_ALIAS,disabled=True,
            endpoints=(
                RelationshipEndpoint("alias_text","retired hero","Retired Hero"),
                RelationshipEndpoint("tag",tag.id,tag.display),
            ),
        ),
        KnowledgeRelationship(
            id="alias.current_hero",kind=IDENTITY_ALIAS,
            endpoints=(
                RelationshipEndpoint("alias_text","current hero","Current Hero"),
                RelationshipEndpoint("tag",tag.id,tag.display),
            ),
        ),
    )); store.save_verified()
    TagAliasRelationshipService(tags,default_path=default,user_path=user)

    report=CharacterTagBridge(tags,characters).report()

    assert report.row("character",current.id).tag_ids==(tag.id,)
    assert report.row("character",current.id).match_basis=="declared_alias"
    assert report.row("character",retired.id).status=="missing"


def test_multiple_character_matches_require_review_while_outfit_role_stays_distinct(tmp_path):
    tags, characters = _databases(tmp_path)
    _tag(tags, "Example Work", category="copyright_series")
    _tag(tags, "Luna")
    second = _tag(tags, "Moon Princess", aliases=["Luna"])
    source = characters.add_series("Example Work")
    luna = characters.add_character("Luna", series_id=source.id)

    shared_tag = _tag(tags, "Shared Identity")
    shared_character = characters.add_character("Shared Identity", series_id=source.id)
    shared_outfit = characters.add_outfit(
        "Shared Identity", character_ids=[shared_character.id], series_id=source.id,
    )

    report = CharacterTagBridge(tags, characters).report()
    luna_row = report.row("character", luna.id)
    character_row = report.row("character", shared_character.id)
    outfit_row = report.row("outfit", shared_outfit.id)

    assert luna_row.status == "ambiguous" and second.id in luna_row.tag_ids
    assert character_row.status == "ready"
    assert outfit_row.status == "missing"
    assert character_row.tag_ids == (shared_tag.id,)
    assert outfit_row.tag_ids == ()
    assert report.ambiguous_count == 1 and report.conflicting_count == 0
    assert report.needs_review_count == 2


def test_legacy_outfit_link_in_character_identity_stays_preserved_for_review(tmp_path):
    tags, characters = _databases(tmp_path)
    old_role_tag = _tag(tags, "Winter Variant")
    outfit = characters.add_outfit("Winter Variant")
    characters.outfits[outfit.id].knowledge_tag = {
        "tag_id": old_role_tag.id,
        "status": "reviewed",
        "basis": "legacy_test",
    }
    characters.save()
    before = characters.outfits_path.read_bytes()

    row = CharacterTagBridge(tags, characters).report().row("outfit", outfit.id)

    assert row is not None and row.status == "conflicting"
    assert row.tag_ids == (old_role_tag.id,)
    assert "no longer belongs to Character Outfit" in row.review_reason
    assert characters.outfits_path.read_bytes() == before


def test_conflicting_wrong_role_link_can_be_corrected_without_identity_transfer(tmp_path):
    tags, characters = _databases(tmp_path)
    old_role_tag = _tag(tags, "Winter Variant")
    correct_tag = _tag(tags, "Winter Outfit", category="character_outfit")
    outfit = characters.add_outfit("Winter Variant")
    characters.outfits[outfit.id].knowledge_tag = {
        "tag_id": old_role_tag.id,
        "status": "reviewed",
        "basis": "legacy_test",
    }
    characters.save()
    bridge = CharacterTagBridge(tags, characters)

    plan = bridge.reviewed_link_plan("outfit", outfit.id, correct_tag.id)
    result = bridge.apply_reviewed_link("outfit", outfit.id, correct_tag.id)

    assert plan.tag_id == correct_tag.id
    assert result.outfit_links == 1
    assert characters.outfits[outfit.id].knowledge_tag["tag_id"] == correct_tag.id
    assert bridge.report().row("outfit", outfit.id).status == "linked"


def test_same_name_characters_from_different_sources_do_not_collapse(tmp_path):
    tags, characters = _databases(tmp_path)
    shared_tag = _tag(tags, "Alex")
    first_source = characters.add_series("First Work")
    second_source = characters.add_series("Second Work")
    first = characters.add_character("Alex", series_id=first_source.id)
    second = characters.add_character("Alex", series_id=second_source.id)

    report = CharacterTagBridge(tags, characters).report()
    first_row = report.row("character", first.id)
    second_row = report.row("character", second.id)

    assert first_row.status == second_row.status == "conflicting"
    assert first_row.tag_ids == second_row.tag_ids == (shared_tag.id,)
    assert first_row.character_source_id != second_row.character_source_id
    assert report.linked_character_count == 0 and report.conflicting_count == 2


def test_reviewed_collision_resolution_links_winner_and_preserves_loser(tmp_path):
    tags, characters = _databases(tmp_path)
    shared_tag = _tag(tags, "Alex")
    first_source = characters.add_series("First Work")
    second_source = characters.add_series("Second Work")
    winner = characters.add_character("Alex", series_id=first_source.id)
    loser = characters.add_character("Alex", series_id=second_source.id)
    before_tags = tags.path.read_bytes()
    before_series = characters.series_path.read_bytes()
    bridge = CharacterTagBridge(tags, characters)

    plan = bridge.reviewed_link_plan("character", winner.id, shared_tag.id)
    assert plan.stable_id == f"character:{winner.id}"
    assert [row.stable_id for row in plan.excluded_competitors] == [f"character:{loser.id}"]

    result = bridge.apply_reviewed_link("character", winner.id, shared_tag.id)

    assert result.character_links == 1 and result.outfit_links == 0
    assert result.exclusion_decisions == 1
    assert tags.path.read_bytes() == before_tags
    assert characters.series_path.read_bytes() == before_series
    assert characters.characters[winner.id].knowledge_tag["basis"] == "manual_review"
    assert characters.characters[loser.id].knowledge_tag == {
        "status": "reviewed_exclusions",
        "excluded_tag_ids": [shared_tag.id],
        "reviewed_at": characters.characters[loser.id].knowledge_tag["reviewed_at"],
        "source": "character_tag_bridge",
    }
    report = bridge.report()
    assert report.row("character", winner.id).status == "linked"
    loser_row = report.row("character", loser.id)
    assert loser_row.status == "missing"
    assert loser_row.excluded_tag_ids == (shared_tag.id,)
    assert "reviewed as belonging to another" in loser_row.review_reason


def test_reviewed_link_can_resolve_missing_record_but_not_take_an_existing_link(tmp_path):
    tags, characters = _databases(tmp_path)
    first_tag = _tag(tags, "Canonical Hero")
    second_tag = _tag(tags, "Another Hero")
    first = characters.add_character("Local Hero")
    second = characters.add_character("Second Local Hero")
    bridge = CharacterTagBridge(tags, characters)

    assert bridge.report().row("character", first.id).status == "missing"
    result = bridge.apply_reviewed_link("character", first.id, first_tag.id)
    assert result.character_links == 1
    assert bridge.report().row("character", first.id).status == "linked"

    second_bridge = CharacterTagBridge(tags, characters)
    with pytest.raises(ValueError, match="already linked"):
        second_bridge.reviewed_link_plan("character", second.id, first_tag.id)
    with pytest.raises(ValueError, match="different reviewed stable-ID link"):
        second_bridge.reviewed_link_plan("character", first.id, second_tag.id)
    with pytest.raises(ValueError, match="Character Identity"):
        second_bridge.reviewed_link_plan("character", second.id, _tag(tags, "Wrong", category="action").id)
    assert second_tag.id in tags.tags


def test_reviewed_source_link_requires_a_copyright_series_tag(tmp_path):
    tags, characters = _databases(tmp_path)
    source_tag = _tag(tags, "Canonical Work", category="copyright_series")
    identity_tag = _tag(tags, "Wrong Identity")
    source = characters.add_series("Local Work")
    bridge = CharacterTagBridge(tags, characters)

    plan = bridge.reviewed_link_plan("series", source.id, source_tag.id)
    result = bridge.apply_reviewed_link("series", source.id, source_tag.id)

    assert plan.stable_id == f"series:{source.id}"
    assert result.source_links == 1 and result.total_links == 1
    assert characters.series[source.id].knowledge_tag["tag_id"] == source_tag.id
    with pytest.raises(ValueError, match="Character Source"):
        CharacterTagBridge(tags, characters).reviewed_link_plan(
            "series", source.id, identity_tag.id,
        )


def test_creation_requires_one_unambiguous_semantic_role_owner(tmp_path):
    tags, characters = _databases(tmp_path)

    class AmbiguousRoleCategories:
        @staticmethod
        def category_ids_for_role(_role):
            return ("character_identity", "custom_character_identity")

        @staticmethod
        def semantic_role_source(category_id):
            return category_id

    bridge = CharacterTagBridge(tags, characters, AmbiguousRoleCategories())

    assert bridge.creation_category_for_role("character_identity") == ""


def test_historical_character_bridge_links_do_not_change_export_or_identity_review_semantics(tmp_path):
    tags, characters = _databases(tmp_path)
    _tag(tags, "Example Hero")
    _tag(tags, "Example Hero winter", category="character_outfit")
    source = characters.add_series("Example Work")
    hero = characters.add_character("Example Hero", series_id=source.id)
    outfit = characters.add_outfit(
        "Example Hero winter", character_ids=[hero.id], series_id=source.id,
        sdxl_tags=["winter coat"], plain_language=["wearing a winter coat"],
    )
    annotation = ImageAnnotation("example.png")
    person = annotation.add_character(character_id=hero.id)
    person.outfit_ids.append(outfit.id)
    profile = ExportProfile(
        version=5, format_version=5,
        include_outfit_names=True, include_outfit_prose=True,
        apply_system_ordering=False, apply_automation_rules=False,
    )
    export_before = profile.project(annotation, characters, tags)
    questions_before = [item.details() for item in CharacterQuestionIndex(characters).questions({"example hero", "solo"}, set())]

    CharacterTagBridge(tags, characters).apply_safe_links()

    export_after = profile.project(annotation, characters, tags)
    questions_after = [item.details() for item in CharacterQuestionIndex(characters).questions({"example hero", "solo"}, set())]
    assert export_after == export_before
    assert questions_after == questions_before


def test_reviewed_links_and_collision_decisions_round_trip_through_knowledge_pack(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    for root in (source, destination):
        (root / "data" / "user").mkdir(parents=True)
        _write(root / "data" / "defaults" / "categories.json", {
            "schema_version": 4,
            "categories": [
                {"id": "character_identity", "name": "Character Identity"},
                {"id": "copyright_series", "name": "Copyright / Series"},
            ],
        })
    tags = TagDatabase(source / "data" / "user" / "tags.json")
    shared_tag = _tag(tags, "Alex")
    first_source_tag = _tag(tags, "First Work", category="copyright_series")
    _tag(tags, "Second Work", category="copyright_series")
    characters = CharacterDatabase(source / "data" / "user")
    first_source = characters.add_series("First Work")
    second_source = characters.add_series("Second Work")
    winner = characters.add_character("Alex", series_id=first_source.id)
    loser = characters.add_character("Alex", series_id=second_source.id)
    bridge = CharacterTagBridge(tags, characters)
    bridge.apply_reviewed_link("character", winner.id, shared_tag.id)
    bridge.apply_safe_links()

    pack = export_knowledge_pack(source, source / "character-links.zip")
    result = import_knowledge_pack(destination, pack)
    imported = CharacterDatabase(destination / "data" / "user")

    assert result["characters"]["added"] == 2
    assert imported.series[first_source.id].knowledge_tag["tag_id"] == first_source_tag.id
    assert imported.characters[winner.id].knowledge_tag["tag_id"] == shared_tag.id
    assert imported.characters[loser.id].knowledge_tag["status"] == "reviewed_exclusions"
    assert imported.characters[loser.id].knowledge_tag["excluded_tag_ids"] == [shared_tag.id]


def test_bridge_report_is_read_only(tmp_path):
    tags, characters = _databases(tmp_path)
    _tag(tags, "Example Hero")
    characters.add_character("Example Hero")
    paths = (tags.path, characters.series_path, characters.characters_path, characters.outfits_path)
    before = {path: path.read_bytes() for path in paths}

    first = CharacterTagBridge(tags, characters).report()
    second = CharacterTagBridge(tags, characters).report()

    assert first == second
    assert {path: path.read_bytes() for path in paths} == before


def test_apply_safe_links_preserves_unknown_fields_and_verifies_stable_links(tmp_path):
    tags, characters = _databases(tmp_path)
    source_tag = _tag(tags, "Example Work", category="copyright_series")
    hero_tag = _tag(tags, "Example Hero")
    outfit_tag = _tag(tags, "Example Hero (winter)", category="character_outfit")
    source = characters.add_series("Example Work")
    hero = characters.add_character("Example Hero", series_id=source.id)
    outfit = characters.add_outfit("Example Hero (winter)", character_ids=[hero.id], series_id=source.id)
    character_payload = json.loads(characters.characters_path.read_text(encoding="utf-8"))
    character_payload["schema_version"] = 7
    character_payload["future_top_level"] = {"kept": True}
    character_payload["characters"][0]["future_record_field"] = [1, 2, 3]
    characters.characters_path.write_text(json.dumps(character_payload) + "\n", encoding="utf-8")
    series_payload = json.loads(characters.series_path.read_text(encoding="utf-8"))
    series_payload["future_top_level"] = {"source": "kept"}
    series_payload["series"][0]["future_source_field"] = ["kept"]
    characters.series_path.write_text(json.dumps(series_payload) + "\n", encoding="utf-8")
    characters.load()
    before_tags = tags.path.read_bytes()

    result = CharacterTagBridge(tags, characters).apply_safe_links()

    assert result.source_links == 1 and result.character_links == 1
    assert result.outfit_links == 1 and result.total_links == 3
    assert result.backup_directory.joinpath("recovery.json").exists()
    assert tags.path.read_bytes() == before_tags
    saved_series = json.loads(characters.series_path.read_text(encoding="utf-8"))
    saved_characters = json.loads(characters.characters_path.read_text(encoding="utf-8"))
    saved_outfits = json.loads(characters.outfits_path.read_text(encoding="utf-8"))
    assert saved_series["schema_version"] == 4
    assert saved_series["future_top_level"] == {"source": "kept"}
    assert saved_series["series"][0]["future_source_field"] == ["kept"]
    assert saved_characters["schema_version"] == 7 and saved_outfits["schema_version"] == 4
    assert saved_characters["future_top_level"] == {"kept": True}
    assert saved_characters["characters"][0]["future_record_field"] == [1, 2, 3]
    assert characters.series[source.id].knowledge_tag["tag_id"] == source_tag.id
    assert characters.characters[hero.id].knowledge_tag["tag_id"] == hero_tag.id
    assert characters.outfits[outfit.id].knowledge_tag["tag_id"] == outfit_tag.id
    relationships=RelationshipStore(characters.relationship_path).relationships.values()
    entity_links=[item for item in relationships if item.kind==ENTITY_TAG and not item.disabled]
    assert len(entity_links)==3
    assert characters.entity_tag_id("series",source.id)==source_tag.id
    assert characters.entity_tag_id("character",hero.id)==hero_tag.id
    assert characters.entity_tag_id("outfit",outfit.id)==outfit_tag.id
    characters.characters[hero.id].aliases.append("Edited after migration")
    characters.save()
    round_tripped = json.loads(characters.characters_path.read_text(encoding="utf-8"))
    assert round_tripped["future_top_level"] == {"kept": True}
    assert round_tripped["characters"][0]["future_record_field"] == [1, 2, 3]
    assert "knowledge_tag" not in round_tripped["characters"][0]
    report = CharacterTagBridge(tags, characters).report()
    assert report.ready_count == 0
    assert report.row("series", source.id).status == "linked"
    assert report.row("character", hero.id).status == "linked"
    assert report.row("outfit", outfit.id).status == "linked"


def test_apply_safe_links_rejects_stale_character_files(tmp_path):
    tags, characters = _databases(tmp_path)
    _tag(tags, "Example Hero")
    characters.add_character("Example Hero")
    bridge = CharacterTagBridge(tags, characters)
    payload = json.loads(characters.characters_path.read_text(encoding="utf-8"))
    payload["external_change"] = True
    characters.characters_path.write_text(json.dumps(payload) + "\n", encoding="utf-8")
    before = characters.characters_path.read_bytes()

    with pytest.raises(RuntimeError, match="changed after this review opened"):
        bridge.apply_safe_links()

    assert characters.characters_path.read_bytes() == before


def test_apply_safe_links_rejects_stale_tag_vocabulary(tmp_path):
    tags, characters = _databases(tmp_path)
    _tag(tags, "Example Hero")
    characters.add_character("Example Hero")
    bridge = CharacterTagBridge(tags, characters)
    payload = json.loads(tags.path.read_text(encoding="utf-8"))
    payload["external_change"] = True
    tags.path.write_text(json.dumps(payload) + "\n", encoding="utf-8")
    before = {path: path.read_bytes() for path in (characters.characters_path, characters.outfits_path)}

    with pytest.raises(RuntimeError, match="SDXL Tag knowledge changed"):
        bridge.apply_safe_links()

    assert {path: path.read_bytes() for path in before} == before


def test_apply_safe_links_rejects_stale_canonical_relationships(tmp_path):
    tags, characters = _databases(tmp_path)
    _tag(tags, "Example Hero")
    characters.add_character("Example Hero")
    bridge = CharacterTagBridge(tags, characters)
    characters.relationship_path.write_text(
        json.dumps({"schema_version": 1, "relationships": [], "external": True}) + "\n",
        encoding="utf-8",
    )
    before = characters.characters_path.read_bytes()

    with pytest.raises(RuntimeError, match="changed after this review opened"):
        bridge.apply_safe_links()

    assert characters.characters_path.read_bytes() == before


@pytest.mark.parametrize("bound", [False, True])
def test_apply_safe_links_rolls_back_both_files_when_second_write_fails(monkeypatch, tmp_path, bound):
    import core.character_tag_bridge as bridge_module

    tags, characters = _databases(tmp_path, bound=bound)
    _tag(tags, "Example Hero")
    _tag(tags, "Example Hero (winter)", category="character_outfit")
    hero = characters.add_character("Example Hero")
    characters.add_outfit("Example Hero (winter)", character_ids=[hero.id])
    bridge = CharacterTagBridge(tags, characters)
    before = {path: path.read_bytes() for path in (characters.characters_path, characters.outfits_path)}
    original = bridge_module._atomic_json

    def fail_outfits(path, payload):
        if path == characters.outfits_path:
            raise OSError("simulated outfit write failure")
        original(path, payload)

    monkeypatch.setattr(bridge_module, "_atomic_json", fail_outfits)
    with pytest.raises(OSError, match="simulated outfit write failure"):
        bridge.apply_safe_links()

    assert {path: path.read_bytes() for path in before} == before
    assert not characters.relationship_path.exists()
    manifests = list((characters.data_dir / "backups" / "character-tag-bridge").glob("*/recovery.json"))
    assert len(manifests) == 1
    assert json.loads(manifests[0].read_text(encoding="utf-8"))["status"] == "restored"


def test_apply_safe_links_rolls_back_source_link_when_character_write_fails(monkeypatch, tmp_path):
    import core.character_tag_bridge as bridge_module

    tags, characters = _databases(tmp_path)
    _tag(tags, "Example Work", category="copyright_series")
    _tag(tags, "Example Hero")
    source = characters.add_series("Example Work")
    characters.add_character("Example Hero", series_id=source.id)
    bridge = CharacterTagBridge(tags, characters)
    paths = (characters.series_path, characters.characters_path, characters.outfits_path)
    before = {path: path.read_bytes() for path in paths}
    original = bridge_module._atomic_json

    def fail_characters(path, payload):
        if path == characters.characters_path:
            raise OSError("simulated character write failure")
        original(path, payload)

    monkeypatch.setattr(bridge_module, "_atomic_json", fail_characters)
    with pytest.raises(OSError, match="simulated character write failure"):
        bridge.apply_safe_links()

    assert {path: path.read_bytes() for path in paths} == before
    assert not characters.series[source.id].knowledge_tag
    manifests = list((characters.data_dir / "backups" / "character-tag-bridge").glob("*/recovery.json"))
    assert len(manifests) == 1
    assert json.loads(manifests[0].read_text(encoding="utf-8"))["status"] == "restored"


def test_interrupted_bridge_transaction_recovers_exact_character_files(tmp_path):
    tags, characters = _databases(tmp_path)
    originals = {path: path.read_bytes() for path in (characters.characters_path, characters.outfits_path)}
    backup = characters.data_dir / "backups" / "character-tag-bridge" / "pending_test"
    backup.mkdir(parents=True)
    files = []
    for index, (path, payload) in enumerate(originals.items()):
        name = f"{index}_{path.name}"
        backup.joinpath(name).write_bytes(payload)
        files.append({"target": str(path.resolve()), "backup": name, "existed": True})
        path.write_text("{}\n", encoding="utf-8")
    manifest = backup / "recovery.json"
    manifest.write_text(json.dumps({"status": "pending", "files": files}) + "\n", encoding="utf-8")

    restored = CharacterTagBridge.recover_interrupted(characters.data_dir)

    assert restored == [backup]
    assert {path: path.read_bytes() for path in originals} == originals
    assert json.loads(manifest.read_text(encoding="utf-8"))["status"] == "restored"


def test_bridge_report_stays_bounded_with_twenty_thousand_tags(tmp_path):
    tags, characters = _databases(tmp_path)
    tags.tags = {
        f"tag_{index}": TagRecord(
            f"tag_{index}", f"identity {index}",
            category=(
                "character_identity"
                if index < 2_660
                else "character_outfit"
                if index < 2_755
                else "image"
            ),
        )
        for index in range(20_000)
    }
    characters.characters = {
        f"character_{index}": CharacterRecord(f"character_{index}", f"identity {index}")
        for index in range(2_660)
    }
    characters.outfits = {
        f"outfit_{index}": OutfitRecord(f"outfit_{index}", f"identity {2_660 + index}")
        for index in range(95)
    }

    started = time.perf_counter()
    report = CharacterTagBridge(tags, characters).report()
    elapsed = time.perf_counter() - started

    assert len(report.rows) == 2_755 and report.ready_count == 2_755
    assert elapsed < 0.5


def test_shipped_character_knowledge_has_one_distinct_role_tag_per_typed_record(tmp_path):
    from core.category_registry import CategoryRegistry
    from core.default_sync import sync_promoted_defaults

    data_root = tmp_path / "data"
    user = data_root / "user"
    shadow_defaults = data_root / "defaults"
    shadow_defaults.mkdir(parents=True)
    shutil.copy2(
        DEFAULTS_DIR / "relationships.json",
        shadow_defaults / "relationships.json",
    )
    sync_promoted_defaults(DEFAULTS_DIR, user)
    tags = TagDatabase(user / "tags.json")
    relationships = tuple(
        RelationshipStore(shadow_defaults / "relationships.json").relationships.values()
    )
    publish_tag_alias_storage_authority(tags, relationships)
    characters = CharacterDatabase(user)
    categories = CategoryRegistry(
        DEFAULTS_DIR / "categories.json", user / "categories.json",
    )

    report = CharacterTagBridge(tags, characters, categories).report()

    assert len(characters.series) == 465
    assert len(characters.characters) == 2_632
    assert len(characters.outfits) == 128
    assert len(report.rows) == 3_225
    assert report.ready_count == 3_158
    assert (
        report.linked_character_count
        + report.linked_outfit_count
        + report.linked_source_count
    ) == 67
    assert report.needs_review_count == 0
    assert report.needs_review_count == report.conflicting_count == 0
    expected_roles = {
        "series": "character_source",
        "character": "character_identity",
        "outfit": "character_outfit",
    }
    for row in report.rows:
        assert len(row.tag_ids) == 1
        assert categories.effective_semantic_role(tags.tags[row.tag_ids[0]].category) == expected_roles[row.entity_kind]


def test_bridge_dialog_defaults_to_review_and_filters_relationship_columns(monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.character_tag_bridge_dialog import CharacterTagBridgeDialog

    app = QApplication.instance() or QApplication([])
    tags, characters = _databases(tmp_path)
    _tag(tags, "Example Work", category="copyright_series")
    _tag(tags, "Example Hero")
    _tag(tags, "Example Hero (winter)", category="character_outfit")
    source = characters.add_series("Example Work")
    hero = characters.add_character("Example Hero", series_id=source.id)
    characters.add_character("Missing Hero", series_id=source.id)
    characters.add_outfit(
        "Example Hero (winter)", character_ids=[hero.id], series_id=source.id,
    )
    dialog = CharacterTagBridgeDialog(CharacterTagBridge(tags, characters), tags, characters)
    dialog.show()
    app.processEvents()
    try:
        assert dialog.filter.currentData() == "review"
        assert dialog.model.total_count == 1
        assert "1 need review" in dialog.summary.text()
        dialog.filter.setCurrentIndex(dialog.filter.findData(""))
        app.processEvents()
        assert dialog.model.total_count == 4
        dialog.filter.setCurrentIndex(dialog.filter.findData("series"))
        app.processEvents()
        assert dialog.model.total_count == 1
        assert dialog.model.index(0, 0).data() == "Character Source"
        dialog.filter.setCurrentIndex(dialog.filter.findData(""))
        dialog.search.setText("winter")
        app.processEvents()
        assert dialog.model.total_count == 1
        assert dialog.model.index(0, 0).data() == "Outfit"
        assert dialog.model.index(0, 4).data() == "Example Work"
        assert dialog.model.index(0, 5).data() == "Example Hero"
        dialog.table.setCurrentIndex(dialog.model.index(0, 0))
        app.processEvents()
        assert "ready to save as a reviewed stable-ID link" in dialog.details.text()
        assert dialog.review_button.text() == "Save Verified Link"
    finally:
        dialog.close()
        app.processEvents()


def test_bridge_dialog_reviews_one_collision_with_existing_identity_tag(monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication,QDialog,QMessageBox
    import qt_app.character_tag_bridge_dialog as dialog_module

    app = QApplication.instance() or QApplication([])
    tags, characters = _databases(tmp_path)
    shared_tag = _tag(tags, "Alex")
    first_source = characters.add_series("First Work")
    second_source = characters.add_series("Second Work")
    winner = characters.add_character("Alex", series_id=first_source.id)
    loser = characters.add_character("Alex", series_id=second_source.id)
    captured = {}

    class Search:
        def setText(self, value):
            captured["query"] = value

    class Picker:
        def __init__(self, knowledge, categories, **kwargs):
            captured.update(knowledge=knowledge, categories=categories, kwargs=kwargs)
            self.search = Search()

        def exec(self):
            return QDialog.Accepted

        def selected_tag_id(self):
            return shared_tag.id

    monkeypatch.setattr(dialog_module, "TagReferencePickerDialog", Picker)
    monkeypatch.setattr(QMessageBox, "question", lambda *_args, **_kwargs: QMessageBox.Yes)
    monkeypatch.setattr(QMessageBox, "information", lambda *_args, **_kwargs: QMessageBox.Ok)
    dialog = dialog_module.CharacterTagBridgeDialog(CharacterTagBridge(tags, characters), tags, characters)
    dialog.show()
    app.processEvents()
    try:
        dialog.filter.setCurrentIndex(dialog.filter.findData(""))
        app.processEvents()
        index = dialog.model.index_for_id(f"character:{winner.id}")
        assert index.isValid()
        dialog.table.setCurrentIndex(index)
        app.processEvents()
        assert dialog.review_button.isEnabled()
        assert dialog.review_button.text() == "Compare and Choose Tag…"

        dialog.review_button.click()
        app.processEvents()

        assert captured["query"] == "Alex"
        assert captured["kwargs"]["category_ids"] == ("character_identity",)
        assert captured["kwargs"]["allow_identity_creation"] is False
        assert dialog.applied
        assert dialog.report.row("character", winner.id).status == "linked"
        assert dialog.report.row("character", loser.id).status == "missing"
    finally:
        dialog.close()
        app.processEvents()


def test_missing_bridge_row_offers_exact_creation_and_differently_named_choice(
    monkeypatch, tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.character_tag_bridge_dialog import CharacterTagBridgeDialog

    app = QApplication.instance() or QApplication([])
    tags, characters = _databases(tmp_path)
    missing = characters.add_character("Local Hero")
    dialog = CharacterTagBridgeDialog(CharacterTagBridge(tags, characters), tags, characters)
    dialog.show()
    app.processEvents()
    try:
        index = dialog.model.index_for_id(f"character:{missing.id}")
        dialog.table.setCurrentIndex(index)
        app.processEvents()

        assert dialog.review_button.text() == "Create and Link Tag…"
        assert dialog.review_button.isEnabled()
        assert dialog.choose_existing_button.isVisible()
        assert dialog.choose_existing_button.isEnabled()
        assert "Create an exact reusable Tag" in dialog.details.text()
        assert "different name" in dialog.details.text()
    finally:
        dialog.close()
        app.processEvents()


def test_missing_bridge_row_creates_in_role_category_then_links_separately(
    monkeypatch, tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication,QDialog,QMessageBox
    import qt_app.character_tag_bridge_dialog as dialog_module

    app = QApplication.instance() or QApplication([])
    tags, characters = _databases(tmp_path)
    missing = characters.add_character("Local Hero")
    captured = {}

    class Search:
        def setText(self, value):
            captured["query"] = value

    class Picker:
        def __init__(self, knowledge, categories, **kwargs):
            captured.update(kwargs=kwargs)
            self.knowledge = knowledge
            self.search = Search()
            self.created = ()

        def exec(self):
            record = self.knowledge.add_known_tag(
                "Local Hero", category=self.kwargs["identity_category_id"]
            )
            self.knowledge.save_verified()
            self.created = (record.id,)
            captured["tag_id"] = record.id
            return QDialog.Accepted

        @property
        def kwargs(self):
            return captured["kwargs"]

        def selected_tag_id(self):
            return captured["tag_id"]

        def created_tag_ids(self):
            return self.created

    monkeypatch.setattr(dialog_module, "TagReferencePickerDialog", Picker)
    monkeypatch.setattr(QMessageBox, "question", lambda *_args, **_kwargs: QMessageBox.Yes)
    monkeypatch.setattr(QMessageBox, "information", lambda *_args, **_kwargs: QMessageBox.Ok)
    dialog = dialog_module.CharacterTagBridgeDialog(CharacterTagBridge(tags, characters), tags, characters)
    dialog.show()
    app.processEvents()
    try:
        index = dialog.model.index_for_id(f"character:{missing.id}")
        dialog.table.setCurrentIndex(index)
        dialog.review_button.click()
        app.processEvents()

        assert captured["query"] == "Local Hero"
        assert captured["kwargs"]["allow_identity_creation"] is True
        assert captured["kwargs"]["identity_category_id"] == "character_identity"
        assert tags.tags[captured["tag_id"]].category == "character_identity"
        assert characters.characters[missing.id].knowledge_tag["tag_id"] == captured["tag_id"]
        assert dialog.report.row("character", missing.id).status == "linked"
        assert not dialog.review_button.isVisible()
        assert not dialog.choose_existing_button.isVisible()
    finally:
        dialog.close()
        app.processEvents()


def test_cancel_after_missing_tag_creation_preserves_context_and_typed_record(
    monkeypatch, tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication,QDialog,QMessageBox
    import qt_app.character_tag_bridge_dialog as dialog_module

    app = QApplication.instance() or QApplication([])
    tags, characters = _databases(tmp_path)
    missing = characters.add_character("Local Hero")
    stable_id = f"character:{missing.id}"

    class Search:
        def setText(self, _value):
            pass

    class Picker:
        def __init__(self, knowledge, _categories, **kwargs):
            self.knowledge = knowledge
            self.category = kwargs["identity_category_id"]
            self.search = Search()
            self.tag_id = ""

        def exec(self):
            record = self.knowledge.add_known_tag("Local Hero", category=self.category)
            self.knowledge.save_verified()
            self.tag_id = record.id
            return QDialog.Accepted

        def selected_tag_id(self):
            return self.tag_id

        def created_tag_ids(self):
            return (self.tag_id,)

    monkeypatch.setattr(dialog_module, "TagReferencePickerDialog", Picker)
    monkeypatch.setattr(QMessageBox, "question", lambda *_args, **_kwargs: QMessageBox.No)
    monkeypatch.setattr(QMessageBox, "information", lambda *_args, **_kwargs: QMessageBox.Ok)
    dialog = dialog_module.CharacterTagBridgeDialog(CharacterTagBridge(tags, characters), tags, characters)
    dialog.show()
    app.processEvents()
    try:
        dialog.search.setText("Local Hero")
        index = dialog.model.index_for_id(stable_id)
        dialog.table.setCurrentIndex(index)
        dialog.review_button.click()
        app.processEvents()

        assert tags.find("Local Hero") is not None
        assert characters.characters[missing.id].knowledge_tag == {}
        assert dialog.search.text() == "Local Hero"
        assert dialog.filter.currentData() == "review"
        assert dialog.model.stable_id(dialog.table.currentIndex()) == stable_id
        assert dialog.report.row("character", missing.id).status == "ready"
        assert not dialog.applied
    finally:
        dialog.close()
        app.processEvents()


def test_missing_bridge_row_can_link_a_differently_named_existing_tag(
    monkeypatch, tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication,QDialog,QMessageBox
    import qt_app.character_tag_bridge_dialog as dialog_module

    app = QApplication.instance() or QApplication([])
    tags, characters = _databases(tmp_path)
    canonical = _tag(tags, "Canonical Hero")
    missing = characters.add_character("Local Hero")
    captured = {}

    class Search:
        def setText(self, value):
            captured["query"] = value

    class Picker:
        def __init__(self, _knowledge, _categories, **kwargs):
            captured["kwargs"] = kwargs
            self.search = Search()

        def exec(self):
            return QDialog.Accepted

        def selected_tag_id(self):
            return canonical.id

    monkeypatch.setattr(dialog_module, "TagReferencePickerDialog", Picker)
    monkeypatch.setattr(QMessageBox, "question", lambda *_args, **_kwargs: QMessageBox.Yes)
    monkeypatch.setattr(QMessageBox, "information", lambda *_args, **_kwargs: QMessageBox.Ok)
    dialog = dialog_module.CharacterTagBridgeDialog(CharacterTagBridge(tags, characters), tags, characters)
    dialog.show()
    app.processEvents()
    try:
        index = dialog.model.index_for_id(f"character:{missing.id}")
        dialog.table.setCurrentIndex(index)
        dialog.choose_existing_button.click()
        app.processEvents()

        assert captured["query"] == ""
        assert captured["kwargs"]["allow_identity_creation"] is False
        assert characters.characters[missing.id].knowledge_tag["tag_id"] == canonical.id
        assert dialog.report.row("character", missing.id).status == "linked"
    finally:
        dialog.close()
        app.processEvents()


def test_character_link_failure_keeps_independently_created_tag_and_typed_record(
    monkeypatch, tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication,QDialog,QMessageBox
    import qt_app.character_tag_bridge_dialog as dialog_module

    app = QApplication.instance() or QApplication([])
    tags, characters = _databases(tmp_path)
    missing = characters.add_character("Local Hero")
    stable_id = f"character:{missing.id}"

    class Search:
        def setText(self, _value):
            pass

    class Picker:
        def __init__(self, knowledge, _categories, **kwargs):
            self.knowledge = knowledge
            self.category = kwargs["identity_category_id"]
            self.search = Search()
            self.tag_id = ""

        def exec(self):
            record = self.knowledge.add_known_tag("Local Hero", category=self.category)
            self.knowledge.save_verified()
            self.tag_id = record.id
            return QDialog.Accepted

        def selected_tag_id(self):
            return self.tag_id

        def created_tag_ids(self):
            return (self.tag_id,)

    def fail_character_save(self, *_args, **_kwargs):
        raise OSError("simulated Character Knowledge save failure")

    monkeypatch.setattr(dialog_module, "TagReferencePickerDialog", Picker)
    monkeypatch.setattr(dialog_module.CharacterTagBridge, "apply_reviewed_link", fail_character_save)
    monkeypatch.setattr(QMessageBox, "question", lambda *_args, **_kwargs: QMessageBox.Yes)
    dialog = dialog_module.CharacterTagBridgeDialog(CharacterTagBridge(tags, characters), tags, characters)
    dialog.show()
    app.processEvents()
    try:
        dialog.table.setCurrentIndex(dialog.model.index_for_id(stable_id))
        dialog.review_button.click()
        app.processEvents()

        assert tags.find("Local Hero") is not None
        assert characters.characters[missing.id].knowledge_tag == {}
        assert dialog.report.row("character", missing.id).status == "ready"
        assert dialog.model.stable_id(dialog.table.currentIndex()) == stable_id
        footer_message = dialog._window_status_footer.notice.toolTip()
        assert footer_message.startswith("Character Tag Link was not saved\n")
        assert "independently created reusable Tag remains saved" in footer_message
        assert not dialog.applied
    finally:
        dialog.close()
        app.processEvents()
