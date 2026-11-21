import json
from pathlib import Path
from tempfile import TemporaryDirectory

from core import (
    CharacterDatabase, DatasetScope, ExportProfile, ImageRecord, TagCollection,
    TagDatabase, ReviewTaskDatabase, find_suggestions,
    MergeReviewScanService, MoveHistoryService, parse_generated_caption,
)


def _test_knowledge(root, *values):
    knowledge = TagDatabase(Path(root) / "tags.json")
    for value in values:
        knowledge.add_known_tag(value, category="uncategorized")
    knowledge.save()
    return knowledge


def run_tests() -> None:
    tags = TagCollection(["Blue_Hair", "solo", "blue hair"])
    assert tags.to_list() == ["Blue_Hair", "solo"]
    assert "blue hair" in tags
    assert tags.replace("solo", "1girl")
    assert tags.to_list() == ["Blue_Hair", "1girl"]

    with TemporaryDirectory() as folder:
        root = Path(folder)
        data_dir = root / "data"
        db = CharacterDatabase(data_dir)

        series = db.add_series("Teen Titans")
        raven = db.add_character(
            "Raven",
            series_id=series.id,
            aliases=["Rachel Roth"],
            default_tags=["purple hair"],
            sdxl_tags=["raven", "purple hair", "purple eyes"],
            plain_language=["Raven from Teen Titans"],
            original_style_tags=["western animation"],
            tag_associations=[{"tag":"purple hair","observations":4,"sample_count":5,"confidence":.55}],
        )
        assert db.find_character("Rachel Roth").id == raven.id
        assert db.character_label(raven.id) == "Raven — Teen Titans"
        reloaded_db = CharacterDatabase(data_dir)
        assert reloaded_db.characters[raven.id].sdxl_tags == [
            "raven", "purple hair", "purple eyes"
        ]
        assert reloaded_db.characters[raven.id].plain_language == [
            "Raven from Teen Titans"
        ]
        assert reloaded_db.characters[raven.id].identity_type == "canonical"
        assert reloaded_db.characters[raven.id].tag_associations[0]["observations"] == 4
        one_piece=db.add_series("One Piece",aliases=["one_piece"])
        nami=db.add_character("Nami (One Piece)",series_id=one_piece.id)
        assert db.find_character("Nami from one_piece").id==nami.id

        image = root / "example.png"
        caption = root / "example.txt"
        image.touch()
        caption.write_text(
            "2girls, blue_hair, Digital illustration of two characters standing in a forest, with dramatic lighting",
            encoding="utf-8",
        )

        record = ImageRecord(image)
        assert record.imported_from_legacy
        assert record.annotation.sdxl_tags == ["2girls", "blue_hair"]
        assert record.annotation.plain_language[0].startswith("Digital illustration")
        assert record.annotation.source["detected_format"] == "mixed_tags_and_prose"

        parsed = parse_generated_caption(
            "1girl, blue hair, A woman wearing a dress, standing beside a window."
        )
        assert parsed.sdxl_tags == ["1girl", "blue hair"]
        assert parsed.plain_language == [
            "A woman wearing a dress, standing beside a window."
        ]

        parsed_with_trailing_tag = parse_generated_caption(
            "Digital drawing of an elf standing beneath a bright moon with "
            "glowing wings and a surprised expression., small breasts"
        )
        assert parsed_with_trailing_tag.plain_language == [
            "Digital drawing of an elf standing beneath a bright moon with "
            "glowing wings and a surprised expression."
        ]
        assert parsed_with_trailing_tag.sdxl_tags == ["small breasts"]

        parsed_with_short_sentences = parse_generated_caption(
            "1girl, solo, Digital illustration of a girl holding a doughnut in her right hand., "
            "She has medium breasts, a black choker, and a white cropped shirt., "
            "Her skin is shiny, and she has a small ear piercing., "
            "Her bangs are partially visible., The lighting is warm, highlighting the wooden textures."
        )
        assert parsed_with_short_sentences.sdxl_tags == ["1girl", "solo"]
        assert parsed_with_short_sentences.plain_language == [
            "Digital illustration of a girl holding a doughnut in her right hand.",
            "She has medium breasts, a black choker, and a white cropped shirt.",
            "Her skin is shiny, and she has a small ear piercing.",
            "Her bangs are partially visible.",
            "The lighting is warm, highlighting the wooden textures.",
        ]

        character_1 = record.add_character(role="female character")
        character_1.tags["appearance"] = ["blue eyes", "black hair"]
        record.assign_character(1, raven.id)

        character_2 = record.add_character(role="female character")
        character_2.tags["appearance"] = ["green eyes", "red hair"]
        assert character_2.character_id is None

        record.annotation.global_tags["subject_count"] = ["2girls"]
        record.annotation.scene["location"] = ["forest"]
        record.annotation.uncategorized = []
        record.modified = True

        profile = ExportProfile(
            include_plain_language=False,
            include_sdxl=False,
            include_uncategorized=False,
        )
        output = record.output_text(profile, db)
        assert "Raven" in output
        assert "Teen Titans" in output
        assert "blue eyes" in output
        assert "green eyes" in output
        assert "forest" in output

        assert record.save(profile=profile, character_db=db)
        assert record.sidecar_path.exists()
        sidecar = json.loads(record.sidecar_path.read_text(encoding="utf-8"))
        assert sidecar["characters"][0]["character_id"] == raven.id
        assert sidecar["characters"][1]["character_id"] is None

        reloaded = ImageRecord(image)
        assert not reloaded.imported_from_legacy
        assert reloaded.annotation.get_character(1).character_id == raven.id
        assert reloaded.annotation.get_character(2).character_id is None
        assert "blue eyes" in reloaded

        # Character-slot-specific search data remains distinct.
        assert "blue eyes" in reloaded.annotation.get_character(1).tags["appearance"]
        assert "blue eyes" not in reloaded.annotation.get_character(2).tags["appearance"]

        nested = root / "nested"
        nested.mkdir()
        nested_image = nested / "nested.webp"
        nested_image.touch()
        nested_image.with_suffix(".txt").write_text("solo, blue eyes", encoding="utf-8")

        flat_scope = DatasetScope(root, include_subfolders=False)
        recursive_scope = DatasetScope(root, include_subfolders=True)
        assert nested_image not in list(flat_scope.iter_images())
        assert nested_image in list(recursive_scope.iter_images())
        assert (nested_image, nested_image.with_suffix(".txt")) in list(
            recursive_scope.iter_image_caption_pairs()
        )

        # Relational tag database and merge-review engine.
        tag_db_path = root / "tags.json"
        tag_db = TagDatabase(tag_db_path)
        rule = tag_db.add_merge_rule(
            ["shirt", "blue shirt", "striped shirt"],
            "blue striped shirt",
        )
        tag_db.save()
        tag_db = TagDatabase(tag_db_path)
        assert tag_db.merge_rules[rule.id].target_tag == "blue striped shirt"

        merge_image = root / "merge.png"
        merge_image.touch()
        merge_image.with_suffix(".txt").write_text(
            "shirt, blue shirt, striped shirt, solo", encoding="utf-8"
        )
        merge_record = ImageRecord(merge_image)
        suggestions = find_suggestions(merge_record, tag_db.merge_rules.values())
        assert len(suggestions) == 1
        assert suggestions[0].location == "sdxl_tags"
        assert suggestions[0].preview_tags() == ["solo", "blue striped shirt"]
        assert "blue striped shirt" not in merge_record
        assert "blue shirt" in merge_record
        assert "striped shirt" in merge_record
        assert "solo" in merge_record

        # A merge may collapse related tags into a target that is itself
        # one of the selected source tags.
        existing_target_rule = tag_db.add_merge_rule(
            ["star (sky)", "starry sky"],
            "starry sky",
        )
        sky_image = root / "sky.png"
        sky_image.touch()
        sky_image.with_suffix(".txt").write_text(
            "star (sky), starry sky, night", encoding="utf-8"
        )
        sky_record = ImageRecord(sky_image)
        sky_suggestions = find_suggestions(sky_record, [existing_target_rule])
        assert len(sky_suggestions) == 1
        assert sky_suggestions[0].preview_tags() == ["night", "starry sky"]
        assert "starry sky" in sky_record
        assert "star (sky)" in sky_record
        assert "night" in sky_record

        legacy_record = ImageRecord(nested_image, auto_load=False)
        legacy_record.load()
        assert legacy_record.imported_from_legacy
        assert legacy_record.save_sidecar(force=True)
        assert nested_image.with_suffix(".tags.json").exists()

        # Review tasks are persistent and deduplicated by source key.
        task_db_path = root / "tasks.json"
        task_db = ReviewTaskDatabase(task_db_path)
        task_1 = task_db.add_task(
            task_type="unknown_tag",
            title="Review new tag",
            image_path=image,
            source_key="unknown_tag:test",
        )
        task_2 = task_db.add_task(
            task_type="unknown_tag",
            title="Review new tag updated",
            image_path=image,
            source_key="unknown_tag:test",
        )
        assert task_1.id == task_2.id
        assert len(task_db.pending()) == 1
        assert task_db.set_status(task_1.id, "resolved")
        task_db.save()
        loaded_tasks = ReviewTaskDatabase(task_db_path)
        assert loaded_tasks.tasks[task_1.id].status == "resolved"

    print("Core tests passed.")


if __name__ == "__main__":
    run_tests()


def test_merge_rule_builder_backend():
    from tempfile import TemporaryDirectory
    from core import TagDatabase

    with TemporaryDirectory() as temp:
        path = Path(temp) / "tags.json"
        db = TagDatabase(path)
        first = db.add_merge_rule(
            ["shirt", "blue shirt", "striped shirt"],
            "blue striped shirt",
            description="test rule",
        )
        second = db.add_merge_rule(
            ["striped shirt", "shirt", "blue shirt"],
            "blue striped shirt",
        )
        assert first.id == second.id
        target = db.find("blue striped shirt")
        assert target is not None
        db.save()

        loaded = TagDatabase(path)
        assert first.id in loaded.merge_rules
        assert loaded.merge_rules[first.id].matches(["solo", "shirt", "blue shirt", "striped shirt"])


def test_merge_review_scan_counts_projection_matches_without_queueing_cleanup():
    with TemporaryDirectory() as temp:
        root=Path(temp); image=root/"merge.png"; image.touch()
        image.with_suffix(".txt").write_text("shirt, blue shirt, striped shirt, solo",encoding="utf-8")
        knowledge=TagDatabase(root/"tags.json")
        knowledge.add_merge_rule(["shirt","blue shirt","striped shirt"],"blue striped shirt")
        reviews=ReviewTaskDatabase(root/"tasks.json")
        service=MergeReviewScanService(knowledge,reviews)
        first=service.scan([image]); second=service.scan([image])
        assert first.scanned==1 and first.created==0 and first.matched==1
        assert second.scanned==1 and second.created==0 and second.matched==1
        assert reviews.counts().get("pending:merge_suggestion",0)==0


def test_confirmed_merge_batch_is_blocked_without_writing_image_data():
    from core import MergeBatchApplyService,MergeBatchItem

    with TemporaryDirectory() as temp:
        root=Path(temp); image=root/"merge.png"; image.touch()
        original="shirt, blue shirt, solo"
        image.with_suffix(".txt").write_text(original,encoding="utf-8")
        knowledge=TagDatabase(root/"tags.json")
        safe=knowledge.add_merge_rule(["shirt","blue shirt"],"blue shirt",require_review=False)

        service=MergeBatchApplyService(knowledge)
        empty=service.apply([],backup_root=root/"backups")
        assert empty.applied==0 and empty.images_changed==0
        try:
            service.apply(
                [MergeBatchItem(image,safe.id,"sdxl_tags","legacy-task")],
                backup_root=root/"backups",
            )
        except RuntimeError as exc:
            assert "training projections" in str(exc)
        else:
            raise AssertionError("A merge projection rewrote confirmed Image Knowledge")
        assert not image.with_suffix(".tags.json").exists()
        assert image.with_suffix(".txt").read_text(encoding="utf-8")==original
        assert not (root/"backups").exists()


def test_confirmed_merge_batch_guard_runs_before_any_image_save(monkeypatch):
    from core import MergeBatchApplyService,MergeBatchItem
    import core.merge_review as merge_review

    with TemporaryDirectory() as temp:
        root=Path(temp); knowledge=TagDatabase(root/"tags.json")
        rule=knowledge.add_merge_rule(["shirt","blue shirt"],"blue shirt",require_review=False)
        images=[]
        for name in ("first.png","second.png"):
            image=root/name; image.touch(); image.with_suffix(".txt").write_text("shirt, blue shirt, solo",encoding="utf-8"); images.append(image)
        save=monkeypatch.spy(merge_review.ImageRecord,"save") if hasattr(monkeypatch,"spy") else None
        if save is None:
            calls=[]
            monkeypatch.setattr(
                merge_review.ImageRecord,"save",
                lambda *args,**kwargs:calls.append((args,kwargs)),
            )
        service=MergeBatchApplyService(knowledge)
        try:
            service.apply([MergeBatchItem(image,rule.id,"sdxl_tags") for image in images],backup_root=root/"backups")
        except RuntimeError as exc:
            assert "training projections" in str(exc)
        else:
            raise AssertionError("A merge projection reached the image write path")
        if save is not None:
            assert save.call_count==0
        else:
            assert calls==[]
        for image in images:
            assert image.with_suffix(".txt").read_text(encoding="utf-8")=="shirt, blue shirt, solo"
            assert not image.with_suffix(".tags.json").exists()
        assert not (root/"backups").exists()


if __name__ == "__main__":
    test_merge_rule_builder_backend()


def test_v020_foundation():
    from tempfile import TemporaryDirectory
    from core import AppState, DatasetManager, EventBus, create_diagnostic_bundle, create_rules_support_bundle

    with TemporaryDirectory() as temp:
        root = Path(temp)
        image = root / "sample.png"
        image.touch()
        image.with_suffix(".txt").write_text("solo, blue eyes", encoding="utf-8")

        events = EventBus()
        received = []
        events.subscribe("changed", lambda **payload: received.append(payload["value"]))
        events.publish("changed", value=3)
        assert received == [3]

        manager = DatasetManager()
        summary = manager.load(root, include_subfolders=False)
        assert summary.images == 1
        assert summary.captions == 1
        # TXT is a tag-oriented source; unknown non-prose names remain typed so
        # vocabulary intake and deterministic rules can process them.
        assert summary.unique_tags == 2
        assert manager.tag_counts == {"solo":1,"blue eyes":1}

        app_root = root / "app"
        (app_root / "data").mkdir(parents=True)
        (app_root / "data" / "tags.json").write_text('{"schema_version": 1, "tags": [], "merge_rules": []}', encoding="utf-8")
        diagnostics = create_diagnostic_bundle(app_root, manager)
        support = create_rules_support_bundle(app_root, manager)
        assert diagnostics.exists()
        assert support.exists()

        state = AppState()
        state.dataset = manager
        state.set_status("Loaded", busy=False)
        assert state.status == "Loaded"


if __name__ == "__main__":
    test_v020_foundation()


def test_v021_categories():
    from tempfile import TemporaryDirectory
    from core import CategoryRegistry

    with TemporaryDirectory() as temp:
        root = Path(temp)
        defaults = root / "defaults.json"
        user = root / "user.json"
        defaults.write_text(
            '{"schema_version":1,"categories":['
            '{"id":"appearance","name":"Appearance"},'
            '{"id":"appearance_face","name":"Face","parent_id":"appearance"}'
            ']}',
            encoding="utf-8",
        )
        registry = CategoryRegistry(defaults, user)
        assert registry.path_label("appearance_face") == "Appearance → Face"
        custom = registry.add("Animal Features", parent_id="appearance_face")
        assert registry.path_label(custom.id) == "Appearance → Face → Animal Features"
        loaded = CategoryRegistry(defaults, user)
        assert loaded.get(custom.id) is not None


if __name__ == "__main__":
    test_v021_categories()


def test_v030_patterns_and_knowledge_pack():
    import json
    import zipfile
    from tempfile import TemporaryDirectory
    from core import (
        AutomationEngine,AutomationRuleStore,ContentSensitivity,LegacyAutomationEngine,
            PatternRegistry, TagRecord, export_knowledge_pack, inspect_knowledge_pack,
            import_knowledge_pack, knowledge_pack_summary, plan_knowledge_pack_import,
            status_from_attention, status_from_confidence,
        status_from_severity,
    )

    assert AutomationEngine is not None and AutomationRuleStore is not None
    assert LegacyAutomationEngine is AutomationEngine

    assert [status_from_confidence(value) for value in (.2,.6,.8,.95,None)] == ["red","orange","yellow","green","neutral"]
    assert [status_from_attention(value) for value in (100,50,10,0)] == ["red","orange","yellow","green"]
    assert status_from_severity("high") == "red" and status_from_severity("review") == "orange"

    sensitivity = ContentSensitivity("explicit", ["sexual activity"], 1.0, "reviewed")
    tag = TagRecord("example", "example", content_sensitivity=sensitivity)
    restored = TagRecord.from_dict(tag.to_dict())
    assert restored.content_sensitivity.minimum_rating == "explicit"
    assert restored.content_sensitivity.content_flags == ["sexual activity"]

    with TemporaryDirectory() as temp:
        root = Path(temp)
        defaults = root / "defaults.json"
        user = root / "user.json"
        defaults.write_text(
            '{"schema_version":1,"patterns":['
            '{"id":"color_hair","name":"Color Hair","regex":"(?:blue|green) hair",'
            '"category":"hair_color","auto_apply":true}'
            ']}',
            encoding="utf-8",
        )
        user.write_text('{"schema_version":1,"patterns":[]}', encoding="utf-8")
        patterns = PatternRegistry(defaults, user)
        assert patterns.match("blue hair") is not None
        assert patterns.match("striped shirt") is None

        app = root / "app"
        (app / "data" / "user").mkdir(parents=True)
        (app / "data" / "defaults").mkdir(parents=True)
        (app / "data" / "defaults" / "foundation_tags.json").write_text(
            '{"schema_version":1,"tags":[{"id":"foundation_blue","display":"blue"}],"merge_rules":[]}',
            encoding="utf-8",
        )
        (app / "data" / "user" / "tags.json").write_text(
            '{"schema_version":2,"tags":['
            '{"id":"foundation_blue","display":"blue","seen_count":12},'
            '{"id":"blue_hair","display":"blue hair","seen_count":7,'
            '"first_seen":"local","last_seen":"local","provenance":[{"image":"C:/private.png"}]}'
            '],"merge_rules":[]}',
            encoding="utf-8",
        )
        (app / "data" / "user" / "outfits.json").write_text(
            '{"schema_version":1,"outfits":[{"id":"blue_uniform","name":"Blue uniform",'
            '"character_ids":[],"sdxl_tags":["blue hair"],'
            '"plain_language":["a blue formal uniform"]}]}', encoding="utf-8"
        )
        (app / "data" / "user" / "discovered_tags.json").write_text(
            '{"schema_version":1,"discovered_tags":[{"display":"local only"}]}', encoding="utf-8"
        )
        (app / "data" / "defaults" / "modifiers.json").write_text('{}', encoding="utf-8")
        (app / "data" / "defaults" / "concepts.json").write_text('{}', encoding="utf-8")
        (app / "data" / "user" / "patterns.json").write_text(
            '{"schema_version":1,"patterns":[]}', encoding="utf-8"
        )
        summary=knowledge_pack_summary(app)
        assert summary=={
            "tags":1,"merge_rules":0,"removed_tag_archives":0,
            "legacy_removed_tag_ids":0,"characters":0,"series":0,"outfits":1,
            "categories":0,"patterns":0,"consumer_policies":0,
            "relationships":0,
        }
        pack = export_knowledge_pack(app, root / "pack.zip")
        assert pack.exists()
        assert inspect_knowledge_pack(pack)==summary
        with zipfile.ZipFile(pack) as archive:
            names = set(archive.namelist())
            manifest = json.loads(archive.read("manifest.json"))
            exported_tags = json.loads(archive.read("data/user/tags.json"))["tags"]
            assert manifest["scope"] == "user_layer_patch"
            assert manifest["schema_version"] == 8
            assert manifest["content_rating_boundary"] == "explicit"
            assert "data/user/outfits.json" in names
            assert "data/user/discovered_tags.json" not in names
            assert "data/defaults/modifiers.json" not in names
            assert "data/defaults/concepts.json" not in names
            assert [item["id"] for item in exported_tags] == ["blue_hair"]
            assert exported_tags[0]["seen_count"] == 0
            assert exported_tags[0]["first_seen"] is None
            assert exported_tags[0]["provenance"] == []

        second = root / "second"
        (second / "data" / "user").mkdir(parents=True)
        result = import_knowledge_pack(second, pack)
        assert result["tags"]["added"] == 1
        assert result["outfits"]["added"] == 1
        assert (second / "data" / "user" / "tags.json").exists()
        outfit = json.loads((second / "data" / "user" / "outfits.json").read_text(encoding="utf-8"))["outfits"][0]
        assert outfit["sdxl_tags"] == ["blue hair"]
        assert outfit["plain_language"] == ["a blue formal uniform"]

        duplicate_target = root / "duplicate_target"
        (duplicate_target / "data" / "user").mkdir(parents=True)
        (duplicate_target / "data" / "user" / "tags.json").write_text(
            '{"schema_version":3,"tags":[{"id":"different_local_id","display":"Blue Hair"}],'
            '"merge_rules":[]}', encoding="utf-8"
        )
        duplicate_plan = plan_knowledge_pack_import(duplicate_target, pack)
        assert not duplicate_plan.can_apply
        duplicate_decision = next(
            item for item in duplicate_plan.record_decisions if item.kind == "tag"
        )
        assert duplicate_decision.outcome == "hold"
        assert "different local SDXL Tag" in duplicate_decision.reason
        duplicate_tags = json.loads(
            (duplicate_target / "data" / "user" / "tags.json").read_text(encoding="utf-8")
        )["tags"]
        assert len(duplicate_tags) == 1

        unsafe_pack=root/"unsafe.zip"
        with zipfile.ZipFile(unsafe_pack,"w") as archive:
            archive.writestr("manifest.json",'{"format":"tagmanager_knowledge_pack"}')
            archive.writestr("../../outside.json","{}")
        try:
            import_knowledge_pack(root/"unsafe_target",unsafe_pack)
        except ValueError as exc:
            assert "unsafe path" in str(exc)
        else:
            raise AssertionError("Knowledge Pack path traversal was not rejected")
        assert not (root/"outside.json").exists()
        assert not (root/"unsafe_target"/"backups").exists()


if __name__ == "__main__":
    test_v030_patterns_and_knowledge_pack()


def test_v040_suggestions(tmp_path):
    from core import FoundationKnowledge, PatternRegistry, SuggestionEngine, TagDatabase
    root = Path(__file__).resolve().parent
    db = TagDatabase(tmp_path / "tags.json")
    patterns = PatternRegistry(root / "data/defaults/patterns.json", tmp_path / "patterns.json")
    engine = SuggestionEngine(FoundationKnowledge(root / "data/defaults/modifiers.json", root / "data/defaults/concepts.json"), patterns, db)
    s = engine.suggest("blue denim shorts")
    assert s.category == "clothing_bottoms"
    assert s.concept_id == "shorts"
    assert s.properties.get("color") == "blue"
    assert s.properties.get("material") == "denim"
    body = engine.suggest("bare legs")
    assert body.category == "appearance_body"
    assert body.concept_id == "legs"
    assert body.properties.get("state") == "bare"
    assert body.confidence >= 0.95
    assert engine.suggest("2girls").category == "image_subject_count"
    for lighting_tag in ("light", "lighting", "backlighting", "side lighting", "sidelighting"):
        lighting = engine.suggest(lighting_tag)
        assert lighting.category == "lighting"
        assert lighting.confidence >= 0.95
        assert lighting.pattern_id == "common_lighting"
    for bangs_tag in ("bangs", "arched bangs", "bangs pinned back"):
        bangs = engine.suggest(bangs_tag)
        assert bangs.category == "appearance_hair"
        assert bangs.confidence >= 0.95
        assert bangs.pattern_id == "bangs_family"
    assert engine.suggest("bangs").concept_id == "bangs"
    red_bangs=engine.suggest("red bangs")
    assert red_bangs.concept_id=="bangs" and red_bangs.properties=={"color":"red"}
    denim_shirt=engine.suggest("blue denim shirt")
    assert denim_shirt.concept_id=="shirt" and denim_shirt.properties=={"color":"blue","material":"denim"}
    reversed_shirt=engine.suggest("denim blue shirt")
    assert list(reversed_shirt.properties)==["color","material"]
    for value in ("crystal glow","soft glow","blue glow","radiant glow"):
        db.add_known_tag(value,category="effects")
    related=engine.suggest("ethereal glow")
    assert related.category=="effects"
    assert related.confidence>=.90
    assert "4 of 4" in related.reason
    assert related.generic_tag=="glow"
    db.add_known_tag("ancient mark",category="appearance_body")
    db.add_known_tag("magic mark",category="effects")
    assert engine.suggest("ritual mark").category=="uncategorized"


def test_v050_services():
    from core import (
        AppSettings, AutomationRuleRepository, DatasetManager, DatasetQueryEngine,
        ProblemFileService, TagEditService,
    )
    from qt_app.main_window import TagManagerWindow
    s=AppSettings.load()
    assert hasattr(s,'dataset_directory')
    d=DatasetManager(); q=DatasetQueryEngine(d)
    assert q.dataset is d
    assert TagEditService is not None
    assert TagManagerWindow.PAGE_NAMES==(
        "Dashboard",
        "Ingest",
        "Dataset",
        "Review Center",
        "Tag Encyclopedia",
        "Rules & Automation",
        "Setup",
        "Generate",
        "Training",
    )
    assert AutomationRuleRepository is not None

    with TemporaryDirectory() as temp:
        root = Path(temp)
        settings_path = root / "settings.json"
        configured = AppSettings(
            ingest_directory=str(root / "ingest"),
            working_directory=str(root / "working"),
            problems_directory=str(root / "problems"),
        )
        configured.save(settings_path)
        loaded = AppSettings.load(settings_path)
        assert loaded.ingest_directory == str(root / "ingest")
        assert loaded.working_directory == str(root / "working")
        assert loaded.problems_directory == str(root / "problems")

        source = root / "ingest" / "nested"
        source.mkdir(parents=True)
        image = source / "sample.png"
        image.touch()
        image.with_suffix(".txt").write_text("solo", encoding="utf-8")
        image.with_suffix(".tags.json").write_text("{}", encoding="utf-8")
        image.with_suffix(".xmp").write_text("metadata", encoding="utf-8")
        destination = root / "working"
        (destination / "nested").mkdir(parents=True)
        (destination / "nested" / "sample.txt").write_text(
            "existing", encoding="utf-8"
        )
        moved = ProblemFileService().move_pair(
            image, destination, relative_to=root / "ingest"
        )
        assert {path.name for path in moved} == {
            "sample_2.png", "sample_2.txt", "sample_2.tags.json", "sample_2.xmp"
        }
        assert all(path.parent == destination / "nested" for path in moved)

        problem_source = root / "working" / "characters" / "raven"
        problem_source.mkdir(parents=True)
        problem_image = problem_source / "issue.png"
        problem_image.touch()
        problem_image.with_suffix(".txt").write_text("raven", encoding="utf-8")
        problem_destination = root / "problems"
        problem_files = ProblemFileService().move_pair(
            problem_image,
            problem_destination,
            relative_to=root / "working",
        )
        assert all(
            path.parent == problem_destination / "characters" / "raven"
            for path in problem_files
        )

        active = root / "working" / "general" / "active.png"
        active.parent.mkdir(parents=True)
        active.touch()
        nested_problems = root / "working" / "problems"
        ignored_problem = nested_problems / "general" / "ignored.png"
        ignored_problem.parent.mkdir(parents=True)
        ignored_problem.touch()
        trash = root / "working" / ".dtrash" / "trash.png"
        trash.parent.mkdir(parents=True)
        trash.touch()
        recovery = root / "working" / ".tagmanager-backups" / "active_save" / "01_active.png"
        recovery.parent.mkdir(parents=True)
        recovery.touch()
        recovery.with_suffix(".tags.json").write_text('{"schema_version":3}',encoding="utf-8")
        scoped = DatasetScope(
            root / "working",
            include_subfolders=True,
            excluded_directories=(nested_problems,),
        )
        assert active in list(scoped.iter_images())
        assert ignored_problem not in list(scoped.iter_images())
        assert trash not in list(scoped.iter_images())
        assert recovery not in list(scoped.iter_images())
        assert recovery.with_suffix(".tags.json") not in list(scoped.iter_sidecars())


def test_user_data_consolidation():
    from tempfile import TemporaryDirectory
    from core.user_data_migration import migrate_user_data

    with TemporaryDirectory() as temp:
        root = Path(temp)
        data = root / "data"
        user = data / "user"
        user.mkdir(parents=True)
        (data / "tags.json").write_text(
            '{"schema_version":3,"tags":['
            '{"id":"shared","display":"shared","seen_count":9},'
            '{"id":"new","display":"new tag"}],"merge_rules":[]}',
            encoding="utf-8",
        )
        (user / "tags.json").write_text(
            '{"schema_version":2,"tags":['
            '{"id":"shared","display":"shared","notes":"keep me","seen_count":2},'
            '{"id":"user","display":"user tag"}],"merge_rules":[]}',
            encoding="utf-8",
        )
        (data / "discovered_tags.json").write_text(
            '{"schema_version":1,"discovered_tags":['
            '{"display":"blue hair","seen_count":5}]}', encoding="utf-8"
        )
        (user / "discovered_tags.json").write_text(
            '{"schema_version":1,"discovered_tags":['
            '{"display":"green hair","seen_count":3}]}', encoding="utf-8"
        )

        report = migrate_user_data(root)
        merged = json.loads((user / "tags.json").read_text(encoding="utf-8"))
        tags = {item["id"]: item for item in merged["tags"]}
        assert set(tags) == {"shared", "new", "user"}
        assert tags["shared"]["seen_count"] == 9
        assert tags["shared"]["notes"] == "keep me"
        discovered = json.loads((user / "discovered_tags.json").read_text(encoding="utf-8"))
        assert {item["display"] for item in discovered["discovered_tags"]} == {
            "blue hair", "green hair"
        }
        assert Path(report["backup"]).exists()
        assert migrate_user_data(root)["already_consolidated"] is True


def test_folder_organization_audit():
    from tempfile import TemporaryDirectory
    from core import FolderAuditAnalyzer, TagDatabase, folder_context

    with TemporaryDirectory() as temp:
        root = Path(temp)
        folder = (
            root / "general" / "semi-realistic" / "Specific Character"
            / "One Piece" / "Nami"
        )
        folder.mkdir(parents=True)
        image = folder / "sample.png"
        image.touch()
        image.with_suffix(".txt").write_text(
            "questionable, semi realistic, nami (one piece), shirt, blue shirt, striped shirt",
            encoding="utf-8",
        )
        context = folder_context(image, root)
        assert context.rating == "general"
        assert context.style == "semi-realistic"
        assert context.series == "One Piece"
        assert context.character == "Nami"

        database = TagDatabase(root / "tags.json")
        database.add_merge_rule(
            ["shirt", "blue shirt", "striped shirt"], "blue striped shirt"
        )
        issues = FolderAuditAnalyzer(root, database.merge_rules.values()).audit(image)
        codes = {issue.code for issue in issues}
        assert "rating_mismatch" in codes
        assert "redundant_tags" not in codes
        assert "missing_style" not in codes
        assert "missing_character" not in codes


def test_tag_edits_preserve_plain_language():
    from tempfile import TemporaryDirectory
    from core import TagEditService

    with TemporaryDirectory() as temp:
        root = Path(temp)
        image = root / "sample.png"
        image.touch()
        record = ImageRecord(image)
        record.annotation.sdxl_tags = ["1girl", "blue hair"]
        record.annotation.plain_language = [
            "A woman is standing beside a window."
        ]
        record.modified = True
        record.save_sidecar(force=True)

        knowledge=_test_knowledge(
            root,"1girl","blue hair","green eyes",
        )
        service = TagEditService(root / "history.json",knowledge)
        service.apply(image, add=["green eyes"], remove=["blue hair"])
        updated = ImageRecord(image)
        assert updated.annotation.sdxl_tags == ["1girl", "green eyes"]
        assert updated.annotation.plain_language == [
            "A woman is standing beside a window."
        ]


def test_adding_a_tag_clears_not_needed_memory():
    from tempfile import TemporaryDirectory
    from core import TagEditService

    with TemporaryDirectory() as temp:
        root=Path(temp)
        image=root/"sample.png"
        image.touch()
        record=ImageRecord(image)
        record.annotation.sdxl_tags=["1girl"]
        record.annotation.source["rejected_tags"]=["blue eyes","long hair"]
        record.modified=True
        record.save_sidecar(force=True)

        knowledge=_test_knowledge(root,"1girl","blue eyes")
        service=TagEditService(root/"history.json",knowledge)
        change=service.apply(image,add=["blue eyes"])
        updated=ImageRecord(image)
        assert "blue eyes" in updated.annotation.sdxl_tags
        assert updated.annotation.source["rejected_tags"] == ["long hair"]

        service.restore(change)
        restored=ImageRecord(image)
        assert "blue eyes" not in restored.annotation.sdxl_tags
        assert restored.annotation.source["rejected_tags"] == ["blue eyes","long hair"]


def test_image_evidence_combines_sources():
    from tempfile import TemporaryDirectory
    from core import ImageEvidenceInspector

    class FakeMetadata:
        def read_embedded(self, image):
            return {
                "tags": ["green eyes", "blue hair"],
                "plain_language": ["Embedded description."],
            }

    with TemporaryDirectory() as temp:
        root = Path(temp)
        image = root / "sample.png"
        image.touch()
        image.with_suffix(".txt").write_text(
            "1girl, blue hair, A woman is standing beside a window.",
            encoding="utf-8",
        )
        record = ImageRecord(image)
        record.annotation.sdxl_tags = ["1girl", "red dress"]
        record.annotation.plain_language = ["Structured description."]
        record.modified = True
        record.save_sidecar(force=True)

        class Knowledge:
            def find(self,value):
                return object() if value in {"1girl","blue hair","red dress"} else None
        report = ImageEvidenceInspector(FakeMetadata(),knowledge=Knowledge()).inspect(image)
        assert set(report.all_tags) == {"1girl", "blue hair", "red dress", "green eyes"}
        sources = report.tag_sources()
        assert sources["blue hair"] == ["TXT caption", "Image metadata"]
        assert "Structured description." in report.all_plain_language
        assert "Embedded description." in report.all_plain_language


def test_character_reference_search():
    from tempfile import TemporaryDirectory
    from core import CharacterReferenceIndex

    with TemporaryDirectory() as temp:
        root = Path(temp)
        folder = root / "general" / "Specific Character" / "Teen Titans" / "Raven"
        folder.mkdir(parents=True)
        image = folder / "raven.png"
        image.touch()
        record = ImageRecord(image)
        character = record.add_character(character_id="raven_teen_titans")
        character.tags["appearance"] = ["purple hair"]
        record.annotation.sdxl_tags = ["raven", "purple hair", "cloak"]
        record.annotation.plain_language = ["Raven wearing her purple cloak."]
        record.annotation.visual_style.relationship = "original"
        record.annotation.visual_style.source_series_ids = ["teen_titans"]
        record.modified = True
        record.save_sidecar(force=True)

        index = CharacterReferenceIndex(root)
        index.build()
        results = index.search(
            character_id="raven_teen_titans",
            character_name="Raven",
            required_tags=["cloak"],
            style_relationship="original",
        )
        assert len(results) == 1
        assert dict(index.common_tags(results))["cloak"] == 1


def test_image_question_applies_only_confirmed_data():
    from tempfile import TemporaryDirectory
    from core import ImageQuestionService

    with TemporaryDirectory() as temp:
        root = Path(temp)
        image = root / "sample.png"
        image.touch()
        record = ImageRecord(image)
        record.annotation.sdxl_tags = ["1girl"]
        record.annotation.plain_language = ["A character standing outside."]
        record.modified = True
        record.save_sidecar(force=True)
        knowledge=_test_knowledge(root,"1girl","blue eyes","anime")
        changed = ImageQuestionService.apply(
            image,
            {"action": "add_sdxl_tags", "values": ["blue eyes"]},
            knowledge,
        )
        assert changed
        updated = ImageRecord(image)
        assert updated.annotation.sdxl_tags == ["1girl", "blue eyes"]
        assert updated.annotation.plain_language == ["A character standing outside."]
        changed = ImageQuestionService.apply(
            image,
            {
                "action":"classify_visual_style","values":["anime","Example Series"],
                "selected_relationship":"cross_source","selected_style_series_id":"example_series",
            },
            knowledge,
        )
        assert changed
        updated = ImageRecord(image)
        assert updated.annotation.visual_style.relationship=="cross_source"
        assert updated.annotation.visual_style.style_tags==["anime"]
        assert updated.annotation.visual_style.source_series_ids==["example_series"]


def test_image_questions_queue_without_reopening_resolved_decisions():
    from core import ImageQuestionService,ReviewTaskDatabase

    with TemporaryDirectory() as temp:
        root=Path(temp); image=root/"sample.png"; image.touch()
        image.with_suffix(".txt").write_text("blue eyes, solo",encoding="utf-8")
        tasks=ReviewTaskDatabase(root/"tasks.json")
        service=ImageQuestionService(root,inspect_metadata=False)
        first=service.queue_for_images([image],tasks)
        assert first["created"]>=1 and first["errors"]==0
        task=next(item for item in tasks.tasks.values() if item.task_type=="image_question")
        assert task.image_path==str(image) and task.details["action"]
        second=service.queue_for_images([image],tasks)
        assert second["created"]==0 and second["refreshed"]==0 and second["skipped"]==1
        tasks.set_status(task.id,"resolved"); tasks.save()
        third=service.queue_for_images([image],tasks)
        assert third["created"]==0
        assert ReviewTaskDatabase(root/"tasks.json").tasks[task.id].status=="resolved"


def test_character_identity_questions_use_exact_tags_and_distinctive_bundles():
    from core import CharacterDatabase,ImageQuestionService

    with TemporaryDirectory() as temp:
        database=CharacterDatabase(Path(temp)); series=database.add_series("Example Series")
        hero=database.add_character("Example Hero",series_id=series.id,aliases=["hero tag"],tag_associations=[
            {"tag":"violet hair","sample_count":20,"rate":.9,"lift":12,"confidence":.70},
            {"tag":"gold eyes","sample_count":20,"rate":.85,"lift":15,"confidence":.65},
            {"tag":"star hairclip","sample_count":20,"rate":.8,"lift":40,"confidence":.60},
            {"tag":"long hair","sample_count":20,"rate":.75,"lift":3.5,"confidence":.55},
        ])
        exact=ImageQuestionService.character_questions({"hero tag"},set(),database)
        assert len(exact)==1 and exact[0].action=="assign_character" and exact[0].confidence==.99
        inferred=ImageQuestionService.character_questions({"violet hair","gold eyes","star hairclip"},set(),database)
        assert len(inferred)==1 and inferred[0].values[0]==hero.id and inferred[0].confidence<.99
        named=ImageQuestionService.character_questions(set(),set(),database,["Example Hero is standing outside."])
        assert len(named)==1 and named[0].values[0]==hero.id and named[0].confidence==.96
        companion=database.add_character("Example Companion",series_id=series.id)
        additional=ImageQuestionService.character_questions(set(),{hero.id},database,["Example Hero and Example Companion are standing outside."])
        assert len(additional)==1 and additional[0].values[0]==companion.id
        prose_traits=ImageQuestionService.character_questions(set(),set(),database,["A person with violet hair, gold eyes, and a star hairclip."])
        assert len(prose_traits)==1 and prose_traits[0].values[0]==hero.id and prose_traits[0].confidence<=.90
        assert ImageQuestionService.character_questions({"violet hair","gold eyes"},set(),database)==[]
        assert ImageQuestionService.character_questions({"violet hair","gold eyes","star hairclip"},{hero.id},database)==[]


def test_image_attention_ranking():
    from tempfile import TemporaryDirectory
    from core import ImageAttentionService

    with TemporaryDirectory() as temp:
        root = Path(temp)
        database = TagDatabase(root / "tags.json")
        complete = root / "complete.png"
        complete.touch()
        complete_record = ImageRecord(complete)
        complete_record.annotation.sdxl_tags = ["known tag"]
        complete_record.annotation.plain_language = ["A complete caption."]
        complete_record.modified = True
        complete_record.save_sidecar(force=True)
        complete_record.export_caption(force=True)
        database.add_known_tag("known tag", category="other")

        incomplete = root / "incomplete.png"
        incomplete.touch()
        service = ImageAttentionService(root, database)
        ranked = service.rank([complete, incomplete])
        assert ranked[0].image == incomplete
        assert ranked[0].score > 0


def test_ai_evidence_is_separate_and_rejections_are_remembered():
    from tempfile import TemporaryDirectory
    from core import AIInterrogationService, ImageRecord, InterrogationResult, TagPrediction

    with TemporaryDirectory() as temp:
        image = Path(temp) / "sample.png"
        image.write_bytes(b"test image bytes")
        record = ImageRecord(image)
        record.annotation.sdxl_tags = ["blue hair"]
        record.modified = True
        record.save_sidecar(force=True)

        result = InterrogationResult(
            model_id="test/model",
            kind="sdxl_tags",
            tags=[TagPrediction("blue hair", 0.99), TagPrediction("green eyes", 0.91)],
        )
        service = AIInterrogationService()
        comparison = service.reconcile(record, result)
        assert [item.tag for item in comparison.already_present] == ["blue hair"]
        assert [item.tag for item in comparison.suggested_tags] == ["green eyes"]

        evidence = service.save_evidence(record, result)
        service.reject_tags(record, evidence, ["green eyes"])
        reloaded = ImageRecord(image)
        assert "green eyes" not in reloaded.annotation.sdxl_tags
        comparison = service.reconcile(reloaded, result)
        assert [item.tag for item in comparison.previously_rejected] == ["green eyes"]

        reloaded.annotation.ai_evidence=[]
        reloaded.annotation.source["rejected_tags"]=["green eyes"]
        comparison = service.reconcile(reloaded, result)
        assert [item.tag for item in comparison.previously_rejected] == ["green eyes"]


def test_ai_batch_analysis_queues_only_new_evidence():
    from core import AIInterrogationService, InterrogationResult, TagPrediction

    class Backend:
        known_facts=[]
        def analyze(self,image):
            return InterrogationResult(
                model_id="test/batch",kind="sdxl_tags",
                tags=[TagPrediction("blue hair",.99),TagPrediction("green eyes",.91)],
            )

    with TemporaryDirectory() as temp:
        root=Path(temp); first=root/"first.png"; second=root/"second.png"
        first.write_bytes(b"first"); second.write_bytes(b"second")
        for image,tags in ((first,["blue hair"]),(second,["blue hair","green eyes"])):
            record=ImageRecord(image); record.annotation.sdxl_tags=tags; record.modified=True; record.save_sidecar(force=True)
        progress=[]; service=AIInterrogationService()
        result=service.analyze_batch([first,second],Backend(),progress=lambda *values:progress.append(values))
        assert result.processed==2 and not result.errors
        assert result.review_paths==[first]
        assert len(progress)==2 and progress[-1][:2]==(2,2)
        assert ImageRecord(first).annotation.ai_evidence


def test_managed_ai_backend_reports_load_release_and_frees_resources():
    from core import AIInterrogationService,InterrogationResult

    class Backend:
        model_id="test/managed"
        released=0
        def analyze(self,_image): return InterrogationResult(self.model_id,"sdxl_tags")
        def release(self): self.released+=1

    with TemporaryDirectory() as temp:
        image=Path(temp)/"managed.png"; image.write_bytes(b"image"); backend=Backend(); progress=[]
        result=AIInterrogationService().analyze_batch([image],backend,progress=lambda *values:progress.append(values))
        assert result.processed==1 and backend.released==1
        assert progress[0]==(1,3,"Loading managed…")
        assert progress[-1]==(3,3,"Finished managed")


def test_ai_duration_estimate_uses_current_provider_and_batch_size():
    from core import estimate_ai_duration

    class Settings:
        wd_execution_provider="cuda"; wd_batch_size=4
        ai_model_benchmarks={"test/model":{
            "seconds_per_image":.5,"recommended_provider":"cpu",
            "measurements":{"cuda":{"cold_seconds":2.0,"batches":{"4":{"seconds_per_image":.25}}}},
        }}
    estimate=estimate_ai_duration(Settings(),8,["test/model","test/missing"])
    assert estimate.warm_seconds==2.0 and estimate.first_run_seconds==3.75
    assert estimate.benchmarked_models==("test/model",) and estimate.missing_models==("test/missing",)


def test_ai_batch_remembers_matching_work_and_requires_force_to_repeat():
    from core import AIInterrogationService, InterrogationResult, TagPrediction

    class Backend:
        calls=0
        def evidence_identity(self):
            return {"model_id":"test/repeat","model_revision":"","kind":"sdxl_tags","prompt":"","settings":{"threshold":.5,"execution_provider":"CUDAExecutionProvider"}}
        def analyze(self,image):
            self.calls+=1
            return InterrogationResult("test/repeat","sdxl_tags",tags=[TagPrediction("blue eyes",.9)],settings={"threshold":.5,"execution_provider":"CPUExecutionProvider"})

    with TemporaryDirectory() as temp:
        image=Path(temp)/"repeat.png"; image.write_bytes(b"unchanged image")
        backend=Backend(); service=AIInterrogationService()
        first=service.analyze_batch([image],backend)
        second=service.analyze_batch([image],backend)
        forced=service.analyze_batch([image],backend,force=True)
        assert first.processed==1 and first.skipped_existing==0
        assert second.processed==0 and second.skipped_existing==1
        assert forced.processed==1 and backend.calls==2


def test_windowless_model_download_supplies_writable_progress_streams():
    import sys
    import types
    from unittest.mock import patch
    from core import JoyCaptionBackend
    from core import ai_interrogation

    with TemporaryDirectory() as temp:
        target=Path(temp)/"joycaption"; created_from=len(ai_interrogation._LIBRARY_OUTPUT_HANDLES)
        fake_hub=types.ModuleType("huggingface_hub")
        def snapshot_download(**kwargs):
            assert sys.stdout is not None and sys.stderr is not None
            sys.stdout.write("download started")
            sys.stderr.write("progress")
            return str(kwargs["local_dir"])
        fake_hub.snapshot_download=snapshot_download
        try:
            with patch.dict(sys.modules,{"huggingface_hub":fake_hub}), patch.object(sys,"stdout",None), patch.object(sys,"stderr",None):
                assert JoyCaptionBackend.download(target)==target
        finally:
            for handle in ai_interrogation._LIBRARY_OUTPUT_HANDLES[created_from:]: handle.close()
            del ai_interrogation._LIBRARY_OUTPUT_HANDLES[created_from:]


def test_joycaption_uses_cpu_fallback_when_cuda_torch_is_unavailable():
    import sys
    import types
    from unittest.mock import patch
    from core import JoyCaptionBackend

    with TemporaryDirectory() as temp:
        model=Path(temp)/"joycaption"; model.mkdir(); (model/"config.json").write_text("{}",encoding="utf-8")
        calls=[]; transformers=types.ModuleType("transformers")
        transformers.pipeline=lambda *args,**kwargs:(calls.append((args,kwargs)) or object())
        torch=types.ModuleType("torch"); torch.cuda=types.SimpleNamespace(is_available=lambda:False)
        with patch.dict(sys.modules,{"transformers":transformers,"torch":torch}):
            JoyCaptionBackend(model)._load()
        assert calls[0][1]["device_map"]=={"":"cpu"}


def test_dependency_subprocesses_suppress_windows_consoles():
    import subprocess
    from unittest.mock import patch
    from core import AppSettings,DependencyService

    with TemporaryDirectory() as temp:
        service=DependencyService(AppSettings(ai_models_directory=str(Path(temp)/"models")))
        with patch("core.dependencies.subprocess.run") as run:
            service.install_packages(["example-package"])
        assert run.call_args.kwargs["creationflags"]==getattr(subprocess,"CREATE_NO_WINDOW",0)


def test_dependency_dialog_snapshot_does_not_recheck_exiftool_per_component():
    from unittest.mock import patch
    from core import AppSettings,DependencyService

    with TemporaryDirectory() as temp:
        executable=Path(temp)/"exiftool.exe"; executable.touch()
        service=DependencyService(AppSettings(
            ai_models_directory=str(Path(temp)/"models"),exiftool_path=str(executable),
        ))
        with patch("core.dependencies.DependencyService._verify_exiftool",return_value="test") as verify:
            components=service.components()
            for component in components: assert service.component(component.name) is component
        assert verify.call_count==1


def test_ai_model_setup_automatically_installs_its_complete_runtime_bundle():
    from unittest.mock import patch
    from core import AppSettings,DependencyService,WD_EVA02_MODEL

    with TemporaryDirectory() as temp:
        service=DependencyService(AppSettings(ai_models_directory=str(Path(temp)/"models")))
        wd_packages=["numpy-test","onnx-test","hub-test"]
        joy_packages=["torch-test","transformers-test","accelerate-test"]

        def wd_download(target,model_id):
            assert model_id==WD_EVA02_MODEL
            target.mkdir(parents=True,exist_ok=True); (target/"model.onnx").touch(); (target/"selected_tags.csv").touch()

        def joy_download(target):
            target.mkdir(parents=True,exist_ok=True); (target/"config.json").write_text("{}",encoding="utf-8")

        with patch.object(service,"missing_packages",return_value=wd_packages) as missing, \
             patch.object(service,"install_profile") as install, \
             patch("core.dependencies.WDEva02Backend.download",side_effect=wd_download):
            service.setup_wd(None,download_model=True,model_ids=[WD_EVA02_MODEL])
            missing.assert_called_once_with(DependencyService.WD_PACKAGES)
            install.assert_called_once_with("wd")

        with patch.object(service,"missing_packages",return_value=joy_packages) as missing, \
             patch.object(service,"install_profile") as install, \
             patch("core.dependencies.JoyCaptionBackend.download",side_effect=joy_download):
            service.setup_joycaption(None,download_model=True)
            missing.assert_called_once_with(DependencyService.JOY_BASE_PACKAGES)
            install.assert_called_once_with("joy")


def test_long_operation_events_include_global_progress_and_completion():
    from core import AppState

    state=AppState(); events=[]
    state.events.subscribe("long_operation_changed",lambda **payload:events.append(payload))
    assert state.begin_long_operation("test","Testing images")== (True,"")
    state.update_long_operation("test",3,10,"sample.png")
    state.finish_long_operation("test")
    assert events[0]["active"] and events[0]["label"]=="Testing images"
    assert events[1]["current"]==3 and events[1]["total"]==10 and events[1]["message"]=="sample.png"
    assert events[-1]["active"] is False


def test_wd_provider_prefers_cuda_without_tensorrt_compile():
    from core import WDEva02Backend

    available=["TensorrtExecutionProvider","CUDAExecutionProvider","CPUExecutionProvider"]
    assert WDEva02Backend.preferred_providers(available)==[
        "CUDAExecutionProvider","CPUExecutionProvider",
    ]
    assert WDEva02Backend.preferred_providers(["CPUExecutionProvider"])==["CPUExecutionProvider"]


def test_wd_cuda_preload_prefers_pytorch_compatible_default_search():
    from core import WDEva02Backend
    from unittest.mock import Mock

    ort=Mock()
    WDEva02Backend(Path("model"))._prepare_cuda_runtime(ort)

    ort.preload_dlls.assert_called_once_with()


def test_ai_batch_stops_retrying_one_systemic_cuda_dll_failure():
    from core import AIInterrogationService

    class Backend:
        calls=0
        model_id="test/captioner"
        def evidence_identity(self):
            return {
                "model_id":self.model_id,"model_revision":"",
                "kind":"plain_language","prompt":"","settings":{},
            }
        def analyze(self,_image):
            self.calls+=1
            raise OSError(
                '[WinError 127] The specified procedure could not be found. '
                'Error loading "cudnn_cnn64_9.dll" or one of its dependencies.'
            )

    with TemporaryDirectory() as folder:
        images=[]
        for index in range(3):
            image=Path(folder)/f"{index}.png"
            image.write_bytes(str(index).encode())
            images.append(image)
        backend=Backend()

        result=AIInterrogationService().analyze_batch(images,backend)

    assert backend.calls==1
    assert len(result.errors)==3
    assert all(
        "Restart CollectiGen" in error
        and "update both AI components together in Setup" in error
        for error in result.errors
    )


def test_ai_batch_keeps_ordinary_image_failures_independent():
    from core import AIInterrogationService,InterrogationResult

    class Backend:
        calls=0
        def evidence_identity(self):
            return {
                "model_id":"test/captioner","model_revision":"",
                "kind":"plain_language","prompt":"","settings":{},
            }
        def analyze(self,image):
            self.calls+=1
            if Path(image).name=="0.png":
                raise ValueError("synthetic image decode failure")
            return InterrogationResult(
                "test/captioner","plain_language",
                plain_language="A synthetic image.",
            )

    with TemporaryDirectory() as folder:
        images=[]
        for index in range(3):
            image=Path(folder)/f"{index}.png"
            image.write_bytes(str(index).encode())
            images.append(image)
        backend=Backend()

        result=AIInterrogationService().analyze_batch(images,backend)

    assert backend.calls==3
    assert result.processed==2
    assert result.errors==["0.png: synthetic image decode failure"]


def test_multiple_wd_taggers_merge_consensus_and_keep_odd_tags_reviewable():
    from core import AIInterrogationService,ImageRecord,InterrogationResult,TagPrediction

    class Backend:
        def __init__(self,model_id,tags): self.model_id=model_id; self.tags=tags
        def evidence_identity(self):
            return {"model_id":self.model_id,"model_revision":"","kind":"sdxl_tags","prompt":"","settings":{}}
        def analyze(self,_image):
            return InterrogationResult(self.model_id,"sdxl_tags",tags=[TagPrediction(value,.9) for value in self.tags])

    with TemporaryDirectory() as folder:
        image=Path(folder)/"consensus.png"; image.write_bytes(b"image")
        knowledge=_test_knowledge(folder,"blue hair")
        backends=[Backend("test/one",["blue hair","odd one"]),Backend("test/two",["blue hair","odd two"])]
        result=AIInterrogationService().analyze_taggers(
            [image],backends,knowledge,auto_merge=True,minimum_agreement=2,
        )
        record=ImageRecord(image)
        assert record.has_tag("blue hair")
        assert not record.has_tag("odd one") and not record.has_tag("odd two")
        assert result.auto_merged==1 and result.review_paths==[image]
        assert len(record.annotation.ai_evidence)==2


def test_repeated_single_image_tag_scan_merges_matching_evidence_cache():
    from core import AIInterrogationService,InterrogationResult,TagPrediction

    with TemporaryDirectory() as folder:
        image=Path(folder)/"cache.png"; image.write_bytes(b"image")
        record=ImageRecord(image); service=AIInterrogationService()
        first=service.save_evidence(record,InterrogationResult(
            model_id="tagger",model_revision="v1",kind="sdxl_tags",prompt="tags",settings={"threshold":.35},
            tags=[TagPrediction("watermark",.8)],raw_output={"run":1},
        ))
        first.decisions["watermark"]="rejected"; record.modified=True; record.save_sidecar(force=True)
        second=service.save_evidence(record,InterrogationResult(
            model_id="tagger",model_revision="v1",kind="sdxl_tags",prompt="tags",settings={"threshold":.35},
            tags=[TagPrediction("watermark",.9),TagPrediction("blue eyes",.85)],raw_output={"run":2},
        ))
        reloaded=ImageRecord(image)
        assert second.id==first.id and len(reloaded.annotation.ai_evidence)==1
        assert {item["tag"] for item in second.tags}=={"watermark","blue eyes"}
        assert second.decisions["watermark"]=="rejected" and second.raw_output=={"run":2}


def test_ai_cache_keeps_each_models_novel_findings_without_training_rule_pruning():
    from core import AIInterrogationService,AutomationEngine,InterrogationResult,TagPrediction

    with TemporaryDirectory() as folder:
        image=Path(folder)/"novel-cache.png"; image.write_bytes(b"image")
        record=ImageRecord(image); record.annotation.sdxl_tags=["solo","blue shirt"]
        record.annotation.plain_language=["A person stands outside."]
        record.annotation.source["rejected_tags"]=["watermark"]
        record.modified=True; record.save_sidecar(force=True)
        service=AIInterrogationService(); engine=AutomationEngine({
            "variables":{},
            "merge_rules":[{"remove":["shirt","blue shirt"],"replace":"blue shirt","confidence":1.0}],
            "wildcard_rules":[],"combine_rules":[],"ignore_rules":[{"tag":"signature"}],
        })
        first=service.save_evidence(record,InterrogationResult(
            "model/one","sdxl_tags",
            tags=[
                TagPrediction("solo",.99),TagPrediction("shirt",.95),
                TagPrediction("watermark",.9),TagPrediction("signature",.88),
                TagPrediction("green eyes",.85),
            ],
            raw_output={"run":1},
        ),automation_engine=engine)
        assert [item["tag"] for item in first.tags]==["shirt","signature","green eyes"]
        assert first.plain_language=="" and first.raw_output=={"run":1}

        second=service.save_evidence(record,InterrogationResult(
            "model/two","sdxl_tags",
            tags=[TagPrediction("green eyes",.93),TagPrediction("snow",.82)],
            raw_output={"run":2},
        ),automation_engine=engine)
        assert [item["tag"] for item in second.tags]==["green eyes","snow"]
        assert second.plain_language==""


def test_duplicate_description_refreshes_raw_provenance_without_empty_cache_entry():
    from core import AIInterrogationService,AutomationEngine,InterrogationResult

    with TemporaryDirectory() as folder:
        image=Path(folder)/"description-cache.png"; image.write_bytes(b"image")
        record=ImageRecord(image); service=AIInterrogationService()
        engine=AutomationEngine({
            "variables":{},"merge_rules":[],"wildcard_rules":[],
            "combine_rules":[],"ignore_rules":[],
        })
        first=service.save_evidence(record,InterrogationResult(
            "captioner","plain_language",plain_language="A fox stands in snow.",
            prompt="describe",raw_output={"run":1},
        ),automation_engine=engine)
        second=service.save_evidence(record,InterrogationResult(
            "captioner","plain_language",plain_language="A fox stands in snow.",
            prompt="describe",raw_output={"run":2},
        ),automation_engine=engine)
        reloaded=ImageRecord(image)
        assert second.id==first.id and len(reloaded.annotation.ai_evidence)==1
        assert second.plain_language=="A fox stands in snow." and second.raw_output=={"run":2}


def test_multi_tagger_consensus_keeps_the_agreeing_finding_under_each_model():
    from core import AIInterrogationService,InterrogationResult,TagPrediction

    class Backend:
        def __init__(self,model_id): self.model_id=model_id
        def evidence_identity(self):
            return {"model_id":self.model_id,"model_revision":"","kind":"sdxl_tags","prompt":"","settings":{}}
        def analyze(self,_image):
            return InterrogationResult(self.model_id,"sdxl_tags",tags=[TagPrediction("blue eyes",.9)])

    with TemporaryDirectory() as folder:
        image=Path(folder)/"votes.png"; image.write_bytes(b"image")
        knowledge=_test_knowledge(folder,"blue eyes")
        result=AIInterrogationService().analyze_taggers(
            [image],[Backend("one"),Backend("two")],knowledge,
            auto_merge=True,minimum_agreement=2,
        )
        record=ImageRecord(image)
        assert record.has_tag("blue eyes") and result.auto_merged==1
        assert {
            evidence.model_id: [item["tag"] for item in evidence.tags]
            for evidence in record.annotation.ai_evidence
        }=={"one":["blue eyes"],"two":["blue eyes"]}


def test_ai_batch_uses_configured_multi_image_calls():
    from core import AIInterrogationService,InterrogationResult,TagPrediction

    class Backend:
        batch_size=2
        calls=[]
        def evidence_identity(self): return {"model_id":"test/batched","model_revision":"","kind":"sdxl_tags","prompt":"","settings":{}}
        def analyze_many(self,images):
            self.calls.append(len(images))
            return [InterrogationResult("test/batched","sdxl_tags",tags=[TagPrediction("blue hair",.9)]) for _ in images]

    with TemporaryDirectory() as folder:
        images=[]
        for index in range(3):
            image=Path(folder)/f"{index}.png"; image.write_bytes(str(index).encode()); images.append(image)
        result=AIInterrogationService().analyze_batch(images,Backend())
        assert result.processed==3 and not result.errors
        assert Backend.calls==[2,1]


def test_ai_batch_reports_per_image_consume_failures(monkeypatch):
    from core import AIInterrogationService,InterrogationResult,TagPrediction

    class Backend:
        batch_size=2
        def evidence_identity(self): return {"model_id":"test/batched","model_revision":"","kind":"sdxl_tags","prompt":"","settings":{}}
        def analyze_many(self,images):
            return [InterrogationResult("test/batched","sdxl_tags",tags=[TagPrediction("blue hair",.9)]) for _ in images]

    with TemporaryDirectory() as folder:
        images=[]
        for index in range(2):
            image=Path(folder)/f"{index}.png"; image.write_bytes(str(index).encode()); images.append(image)
        service=AIInterrogationService(); consume=service._consume_analysis
        def fail_first(record,*args,**kwargs):
            if record.image_path.name=="0.png": raise RuntimeError("synthetic save failure")
            return consume(record,*args,**kwargs)
        monkeypatch.setattr(service,"_consume_analysis",fail_first)

        result=service.analyze_batch(images,Backend())

        assert result.processed==1 and len(result.errors)==1
        assert result.errors==["0.png: synthetic save failure"]


def test_universal_editor_persists_model_independent_ignored_tags(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import AIInterrogationService,ImageRecord,InterrogationResult,TagPrediction
    from qt_app.image_data_editor import ImageDataEditor

    app=QApplication.instance() or QApplication([])
    with TemporaryDirectory() as folder:
        image=Path(folder)/"ignored.png"; image.write_bytes(b"image")
        knowledge=_test_knowledge(folder)
        record=ImageRecord(image); AIInterrogationService().save_evidence(
            record,InterrogationResult("test/model","sdxl_tags",tags=[TagPrediction("green eyes",.9)]),
        )
        editor=ImageDataEditor(ImageRecord(image),knowledge=knowledge,allow_ai=False)
        editor._ignore_tag_suggestions(["green eyes"])
        assert "rejected_tags" not in ImageRecord(image).annotation.source
        assert editor._save_record()
        editor.close()
        reloaded=ImageRecord(image); evidence=reloaded.annotation.ai_evidence[-1]
        assert "green eyes" in reloaded.annotation.source["rejected_tags"]
        assert evidence.decisions["green eyes"]=="rejected"
        assert ("tag","green eyes") not in editor._suggested
    app.processEvents()


def test_plain_language_review_deduplicates_sources_and_ingest_suppresses_confirmed_clause(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from types import SimpleNamespace
    from PySide6.QtWidgets import QApplication
    from core import AppSettings,EvidenceSource,ImageEvidenceInspector,ImageEvidenceReport,ImageRecord
    from qt_app.image_data_editor import ImageDataEditor
    from qt_app.ingest_page import IngestPage

    app=QApplication.instance() or QApplication([])
    image=tmp_path/"plain-language.png"; image.write_bytes(b"image")
    record=ImageRecord(image)
    sentence="Digital anime-style illustration of two women in a dimly lit room."
    report=ImageEvidenceReport(image,[
        EvidenceSource("TXT caption",available=True,plain_language=[sentence]),
        EvidenceSource("Image metadata",available=True,plain_language=[sentence.lower().rstrip(".")]),
    ])
    knowledge=_test_knowledge(tmp_path)
    editor=ImageDataEditor(record,report=report,knowledge=knowledge,allow_ai=False)
    description_items=[
        editor.description_suggestions.topLevelItem(index)
        for index in range(editor.description_suggestions.topLevelItemCount())
    ]
    assert len(description_items)==1
    assert editor._suggestion_value(description_items[0])==sentence
    assert description_items[0].text(1)=="TXT + Metadata"
    assert description_items[0].toolTip(1)=="TXT caption, Image metadata"
    editor.close()

    confirmed="To the left of the monitor, there are two black speakers."
    record.annotation.plain_language=[confirmed]; record.modified=True; record.save_sidecar(force=True)
    image.with_suffix(".txt").write_text(confirmed,encoding="utf-8")
    inspected=ImageEvidenceInspector().inspect(image,include_metadata=False)
    assert inspected.sources[0].plain_language==[confirmed]

    page=IngestPage(SimpleNamespace(
        settings=AppSettings(),
        moves=MoveHistoryService(tmp_path/"moves.json",recover=False),
        knowledge=knowledge,
    ))
    page.current_record=ImageRecord(image); page.current_report=inspected
    assert page.populate_inline_suggestions()==0
    assert page._pending_imports==[]
    page.close(); app.processEvents()


def test_ingest_and_editor_hide_rejected_prose_and_stale_metadata_cache(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from types import SimpleNamespace
    from PySide6.QtWidgets import QApplication
    from core import AppSettings,EvidenceSource,ImageEvidenceReport,ImageRecord
    from qt_app.image_data_editor import ImageDataEditor
    from qt_app.ingest_page import IngestPage

    app=QApplication.instance() or QApplication([])
    image=tmp_path/"stale-ingest-findings.png"; image.write_bytes(b"image")
    record=ImageRecord(image)
    record.annotation.confirmed_absent=["blue eyes"]
    rejected_description="A removed description should stay ignored."
    record.annotation.source["rejected_descriptions"]=[rejected_description]
    record.annotation.source["candidate_findings"]=[
        {"kind":"tag","value":"blonde hair","sources":["Image metadata"]},
        {"kind":"description","value":rejected_description,"sources":["TXT caption"]},
    ]
    fresh_description="A genuinely new description remains reviewable."
    report=ImageEvidenceReport(image,[
        EvidenceSource("TXT caption",available=True,plain_language=[rejected_description,fresh_description]),
        EvidenceSource(
            "Image metadata",
            available=True,
            tags=["green eyes","blue eyes"],
        ),
    ])

    knowledge=_test_knowledge(tmp_path)
    page=IngestPage(SimpleNamespace(
        settings=AppSettings(),
        moves=MoveHistoryService(tmp_path/"moves.json",recover=False),
        knowledge=knowledge,
    ))
    page.current_record=record; page.current_report=report
    assert page.populate_inline_suggestions()==2
    ingest_values={page.inline_suggestions.topLevelItem(index).text(0)
                   for index in range(page.inline_suggestions.topLevelItemCount())}
    assert ingest_values=={"green eyes",fresh_description}

    editor=ImageDataEditor(record,report=report,knowledge=knowledge,allow_ai=False)
    editor_values={
        chip.value for chip in editor.pending_tag_chips._chips
    }|{
        editor._suggestion_value(
            editor.description_suggestions.topLevelItem(index)
        )
        for index in range(
            editor.description_suggestions.topLevelItemCount()
        )
    }
    assert editor_values==ingest_values
    assert not editor._selected_pending_tag_values()
    assert not editor.description_suggestions.selectedItems()
    editor.close(); page.close(); app.processEvents()


def test_editor_suppresses_stale_metadata_fragments_and_exposes_scoped_description_clear(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import EvidenceSource,ImageEvidenceReport,ImageRecord
    from qt_app.image_data_editor import ImageDataEditor

    app=QApplication.instance() or QApplication([])
    image=tmp_path/"quoted-metadata.png"; image.write_bytes(b"image")
    sentence='the artist\'s watermark "lumie-boy, " is visible on her top'
    fragments=['the artist\'s watermark "lumie-boy','" is visible on her top']
    record=ImageRecord(image); record.annotation.sdxl_tags=["solo","white hair"]
    record.annotation.plain_language=["A white-haired character sits on a red couch."]
    record.annotation.source["character_type"]="Known character"
    record.annotation.add_character(character_id="unknown-to-test-database")
    record.annotation.source["candidate_findings"]=[
        {"kind":"tag","value":value,"sources":["Image metadata"]} for value in fragments
    ]
    report=ImageEvidenceReport(image,[EvidenceSource(
        "Image metadata",available=True,ambiguous_fragments=[sentence],
        tag_fields={"Subject":sentence},
        type_issues=["Subject is a tag field but contains quoted sentence-like content; it was not promoted."],
    )])

    knowledge=_test_knowledge(tmp_path,"solo","white hair")
    editor=ImageDataEditor(record,report=report,knowledge=knowledge,allow_ai=False)

    finding_values={
        chip.value for chip in editor.pending_tag_chips._chips
    }|{
        editor._suggestion_value(
            editor.description_suggestions.topLevelItem(index)
        )
        for index in range(
            editor.description_suggestions.topLevelItemCount()
        )
    }
    assert not set(fragments)&finding_values
    assert "Suppressed 2 stale cached source finding(s)" in editor.suggestion_status.text()
    assert editor.dismiss_suggestions.text()=="Decide Later"
    assert editor.discard_suggestions.text()=="Ignore Selected on This Image"
    assert not hasattr(editor,"clear_confirmed_button")
    assert editor.clear_descriptions_action.text()=="Clear Descriptions…"
    assert editor.clear_descriptions_action.isVisible()
    # A description correction deliberately leaves Tags and character identity
    # to their own scoped actions until the user confirms and saves it.
    assert editor.current_tags.to_list()==["solo","white hair"]
    assert editor.prose.toPlainText()=="A white-haired character sits on a red couch."
    assert record.annotation.sdxl_tags==["solo","white hair"]
    assert record.annotation.plain_language==["A white-haired character sits on a red couch."]
    assert record.annotation.characters[0].character_id=="unknown-to-test-database"
    assert not editor.has_unsaved_changes()
    editor._confirm_discard=lambda:True
    editor.close(); app.processEvents()


def test_universal_editor_removes_and_ignores_checked_tags_on_save(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    monkeypatch.setattr("qt_app.image_data_editor.MetadataSyncService.is_available",lambda _self:False)
    from PySide6.QtWidgets import QApplication
    from core import ImageRecord
    from qt_app.image_data_editor import ImageDataEditor

    app=QApplication.instance() or QApplication([])
    with TemporaryDirectory() as folder:
        image=Path(folder)/"remove-ignore.png"; image.write_bytes(b"image")
        knowledge=_test_knowledge(
            folder,"solo","large breasts","outdoors",
        )
        record=ImageRecord(image); record.annotation.sdxl_tags=["solo","large breasts","outdoors"]
        record.save_sidecar(force=True)
        editor=ImageDataEditor(
            ImageRecord(image),knowledge=knowledge,allow_ai=False,
        )
        editor._remove_and_ignore_chip_tag("large breasts")

        assert "large breasts" not in editor.current_tags.normalized_set()
        assert "large breasts" in editor._ignored_tags()
        assert editor.has_unsaved_changes()
        assert any(
            editor.ignored_items.topLevelItem(index).text(0)=="large breasts"
            for index in range(editor.ignored_items.topLevelItemCount())
        )
        assert editor._save_record()
        editor.close()

        reloaded=ImageRecord(image)
        assert "large breasts" not in reloaded.annotation.sdxl_tags
        assert "large breasts" in reloaded.annotation.source["rejected_tags"]
    app.processEvents()


def test_universal_editor_edits_all_structured_tags_without_flattening(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    monkeypatch.setattr("qt_app.image_data_editor.MetadataSyncService.is_available",lambda _self:False)
    from PySide6.QtWidgets import QApplication
    from core import ImageRecord
    from qt_app.image_data_editor import ImageDataEditor

    app=QApplication.instance() or QApplication([])
    with TemporaryDirectory() as folder:
        image=Path(folder)/"structured-tags.png"; image.write_bytes(b"image")
        knowledge=_test_knowledge(folder,"solo","glasses","indoors")
        record=ImageRecord(image); record.annotation.uncategorized=["solo","glasses"]
        record.annotation.scene["location"]=["indoors"]; record.save_sidecar(force=True)
        editor=ImageDataEditor(
            ImageRecord(image),knowledge=knowledge,allow_ai=False,
        )
        visible=set(editor.current_tags)
        assert visible=={"solo","glasses","indoors"}
        editor._remove_chip_tag("glasses")
        editor._stage_add_tag("red sweater")
        assert editor._save_record(); editor.close()

        reloaded=ImageRecord(image).annotation
        assert reloaded.scene["location"]==["indoors"]
        assert reloaded.uncategorized==["solo"]
        assert reloaded.sdxl_tags==["red sweater"]
        assert set(reloaded.all_structured_tags())=={"solo","indoors","red sweater"}
    app.processEvents()


def test_universal_editor_adds_exact_tags_without_inferring_metadata_character(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CharacterDatabase,EvidenceSource,ImageEvidenceReport,ImageRecord
    from qt_app.image_data_editor import ImageDataEditor

    app=QApplication.instance() or QApplication([])
    image=tmp_path/"recognized-character.png"; image.write_bytes(b"image")
    characters=CharacterDatabase(tmp_path/"character-data")
    knowledge=_test_knowledge(tmp_path)
    series=characters.add_series("Brand New Animal")
    character=characters.add_character("Kagemori Michiru",series_id=series.id)
    character_tag=knowledge.add_known_tag(
        "Kagemori Michiru",category="character_identity",
    )
    character.knowledge_tag={
        "tag_id":character_tag.id,"status":"reviewed",
    }
    report=ImageEvidenceReport(image,[
        EvidenceSource("Image metadata",available=True,tags=["kagemori michiru"]),
    ])
    editor=ImageDataEditor(
        ImageRecord(image),report=report,knowledge=knowledge,
        characters=characters,allow_ai=False,
    )

    assert not hasattr(editor,"use_character_tag_button")
    assert not editor.record.annotation.characters
    assert editor._pending_character_tag_values()==(character_tag.display,)
    assert editor._character_review_count==1
    editor.tabs.setCurrentWidget(editor.character_tab)
    assert not editor.review_character_findings_button.isHidden()
    editor.review_character_findings_button.click()
    editor.pending_tag_chips.select_values((character_tag.display,))
    editor._confirm_selected_tag_suggestions()

    assert "kagemori michiru" in editor.current_tags.normalized_set()
    assert not editor.record.annotation.characters
    assert editor._character_view.identity_count==1
    assert editor._character_view.facts[0].linked_id==character.id
    assert editor.tabs.currentWidget() is editor.image_data_tab
    assert editor.new_tag_panel.isHidden()
    editor.add_exact_tags_button.click(); assert not editor.new_tag_panel.isHidden()
    editor.new_tag.setText("raccoon paws"); editor.add_tag_button.click()
    assert "raccoon paws" in editor.current_tags.normalized_set()
    assert editor.new_tag_panel.isHidden()
    assert editor.has_unsaved_changes()
    editor._confirm_discard=lambda:True
    editor.close(); app.processEvents()

def test_app_state_owns_shared_services():
    from core import AppState

    state = AppState()
    assert state.dataset is not None
    assert state.knowledge is not None
    assert state.reviews is not None
    assert state.edits is not None
    assert state.moves is not None
    assert state.ai is not None
    started,_=state.begin_long_operation("dataset","Dataset AI review")
    duplicate,active=state.begin_long_operation("dataset","Dataset AI review")
    competing,competing_active=state.begin_long_operation("ingest","Ingest preparation")
    assert started and not duplicate and active=="Dataset AI review"
    assert not competing and competing_active=="Dataset AI review"
    state.finish_long_operation("dataset")
    assert state.begin_long_operation("ingest","Ingest preparation")[0]
    state.finish_long_operation("ingest")
    observed = []
    state.events.subscribe("image_selected", lambda image: observed.append(image))
    state.select_image("sample.png")
    assert state.selected_image == "sample.png"
    assert observed == ["sample.png"]


def test_destination_suggestion_uses_confirmed_structure():
    from tempfile import TemporaryDirectory
    from core import CharacterDatabase, DestinationSuggestionEngine, ImageRecord

    with TemporaryDirectory() as temp:
        root = Path(temp)
        working = root / "working"
        destination = working / "general" / "Specific Character" / "Teen Titans" / "Raven"
        destination.mkdir(parents=True)
        database = CharacterDatabase(root / "user")
        series = database.add_series("Teen Titans")
        character = database.add_character("Raven", series_id=series.id)
        image = root / "incoming.png"
        image.write_bytes(b"image")
        record = ImageRecord(image)
        record.annotation.sdxl_tags = ["general"]
        record.add_character(character_id=character.id)
        record.modified = True
        record.save_sidecar(force=True)
        suggestion = DestinationSuggestionEngine(working, database).suggest(image)
        assert suggestion.destination == destination
        assert suggestion.ready


def test_evidence_resolver_combines_agreement_and_flags_conflicts():
    from core import EvidenceCandidate, EvidenceResolver

    resolver = EvidenceResolver()
    agreed = resolver.resolve([
        EvidenceCandidate("rating", "general", "TXT caption", 0.82),
        EvidenceCandidate("rating", "general", "Image metadata", 0.78),
    ], "rating")
    assert agreed.value == "general"
    assert agreed.confidence > 0.95
    assert not agreed.conflict
    conflicting = resolver.resolve([
        EvidenceCandidate("rating", "general", "Structured JSON", 1.0, True),
        EvidenceCandidate("rating", "explicit", "Structured JSON", 1.0, True),
    ], "rating")
    assert conflicting.conflict
    assert conflicting.recommendation == "review_conflict"


def test_mixed_caption_does_not_treat_medium_tags_as_prose():
    from core.caption_import import parse_generated_caption

    raw = (
        "painting (medium), multicolored background, watercolor (medium), "
        "colorful, beak, paint splatter, talons, acrylic paint (medium), parrot, "
        "Watercolor-style digital drawing of a vibrant green parrot with yellow "
        "and blue accents. The parrot has a large black beak and expressive eyes."
    )
    parsed = parse_generated_caption(raw,known_tags=[
        "painting (medium)", "multicolored background", "watercolor (medium)",
        "colorful", "beak", "paint splatter", "talons",
        "acrylic paint (medium)", "parrot",
    ])
    assert parsed.sdxl_tags == [
        "painting (medium)", "multicolored background", "watercolor (medium)",
        "colorful", "beak", "paint splatter", "talons",
        "acrylic paint (medium)", "parrot",
    ]
    assert len(parsed.plain_language) == 1
    assert parsed.plain_language[0].startswith("Watercolor-style digital drawing")


def test_mixed_caption_keeps_short_opening_clause_with_plain_language():
    raw = (
        "general, solo, black fur, claws, fangs, The creature has large, "
        "pointed ears, sharp fangs, and intricate glowing yellow patterns on its body., "
        "It stands on all fours, looking directly at the viewer with a confident expression., "
        "Its long, flowing tail has a similar glowing pattern., "
        "Small glowing particles are scattered throughout the background, adding to the magical feel."
    )
    parsed = parse_generated_caption(raw,known_tags=[
        "general", "solo", "black fur", "claws", "fangs",
    ])
    assert parsed.sdxl_tags == ["general", "solo", "black fur", "claws", "fangs"]
    assert parsed.plain_language == [
        "The creature has large, pointed ears, sharp fangs, and intricate glowing yellow patterns on its body.",
        "It stands on all fours, looking directly at the viewer with a confident expression.",
        "Its long, flowing tail has a similar glowing pattern.",
        "Small glowing particles are scattered throughout the background, adding to the magical feel.",
    ]


def test_dataset_index_reuses_only_unchanged_records():
    from tempfile import TemporaryDirectory
    from core import DatasetIndex

    with TemporaryDirectory() as temp:
        root=Path(temp); image=root/'sample.png'; caption=root/'sample.txt'
        image.write_bytes(b'image'); caption.write_text('blue hair',encoding='utf-8')
        index=DatasetIndex(root,root/'cache')
        assert index.get_if_fresh(image) is None


def test_dataset_manager_restores_saved_snapshot_without_rescanning():
    from tempfile import TemporaryDirectory
    from core import DatasetIndex, DatasetManager

    with TemporaryDirectory() as temp:
        root=Path(temp); image=root/'sample.png'; caption=root/'sample.txt'
        image.write_bytes(b'image'); caption.write_text('blue hair',encoding='utf-8')
        cache=root/'cache'; index=DatasetIndex(root,cache)
        index.put(image,['blue hair'],tag_sources={'blue hair':['TXT caption','Image metadata']})
        connection=index.connect()
        try:
            connection.execute(
                "UPDATE images SET tags_json=?,tag_sources_json=? WHERE path=?",
                (
                    json.dumps(['blue hair','her expression is confident and smiling','"']),
                    json.dumps({
                        'blue hair':['TXT caption','Image metadata'],
                        'her expression is confident and smiling':['Image metadata'],
                        '"':['Image metadata'],
                    }),
                    str(image),
                ),
            )
            connection.commit()
        finally:
            connection.close()
        index._records_cache=None
        manager=DatasetManager()
        summary=manager.restore_cached(root,cache_dir=cache)
        assert summary is not None
        assert manager.images == [image]
        assert manager.summary.captions == 1
        assert manager.summary.reused_from_cache == 1
        assert manager.tag_counts == {'blue hair':1}
        assert manager.tag_sources == {'blue hair':{'TXT caption','Image metadata'}}
        assert manager.tag_examples == {'blue hair':str(image)}
        index.put(image,['blue hair'])
        cached=index.get_if_fresh(image)
        assert cached is not None and cached.tags == ['blue hair'] and cached.caption_exists
        caption.write_text('green hair',encoding='utf-8')
        assert index.get_if_fresh(image) is None


def test_dataset_manager_restores_cached_snapshot_when_library_is_offline():
    import shutil
    from tempfile import TemporaryDirectory
    from core import DatasetIndex,DatasetManager

    with TemporaryDirectory() as temp:
        base=Path(temp); root=base/"network-library"; root.mkdir(); image=root/"sample.png"
        image.write_bytes(b"image"); cache=base/"local-cache"; DatasetIndex(root,cache).put(image,["blue hair"])
        shutil.rmtree(root)

        manager=DatasetManager(); summary=manager.restore_cached(root,cache_dir=cache)

        assert summary is not None and summary.images==1
        assert manager.images==[image] and manager.tag_counts=={"blue hair":1}


def test_dataset_refresh_worker_can_restore_cache_without_blocking_validation():
    from core.dataset_manager import DatasetSummary
    from qt_app.workers import DatasetRefreshWorker

    class FakeDataset:
        def __init__(self): self.calls=[]
        def restore_cached(self,path,*,include_subfolders):
            self.calls.append(("restore",Path(path),include_subfolders))
            return DatasetSummary(images=12,reused_from_cache=12)
        def inventory(self,*args,**kwargs):
            raise AssertionError("validation should be skipped")

    dataset=FakeDataset(); cached=[]; completed=[]; finished=[]
    worker=DatasetRefreshWorker(
        dataset,Path("remembered-library"),True,
        restore_cached=True,validate=False,
    )
    worker.cached_ready.connect(cached.append)
    worker.complete.connect(completed.append)
    worker.finished.connect(lambda:finished.append(True))
    worker.run()

    assert dataset.calls == [("restore",Path("remembered-library"),True)]
    assert cached[0].images == 12
    assert completed == cached
    assert finished == [True]


def test_dataset_refresh_worker_rechecks_only_changed_sidecars_after_schema_checkpoint(monkeypatch,tmp_path):
    from core.annotation import SCHEMA_VERSION
    from core.image_schema_migration import ImageSchemaMigrationPlan,ImageSchemaMigrationService
    from qt_app.workers import DatasetRefreshWorker

    images=[tmp_path/f"image_{index}.png" for index in range(3)]
    class FakeIndex:
        def __init__(self): self.values={"image_schema_checked_version":str(SCHEMA_VERSION)}
        def metadata(self,key,default=""): return self.values.get(key,default)
        def set_metadata(self,key,value): self.values[key]=value
    class FakeDataset:
        def __init__(self):
            self.images=images; self.schema_migration_candidates=[images[1]]; self.index=FakeIndex()
    seen=[]
    def preview(self,items,*,progress=None,should_cancel=None):
        seen.extend(items); return ImageSchemaMigrationPlan()
    monkeypatch.setattr(ImageSchemaMigrationService,"preview_many",preview)
    worker=DatasetRefreshWorker(FakeDataset(),tmp_path,True,migrate_legacy=True)

    worker._migrate_legacy()

    assert seen==[images[1]]


def test_dataset_index_snapshot_cache_invalidates_after_updates():
    from tempfile import TemporaryDirectory
    from core import DatasetIndex,DatasetManager,DatasetQueryEngine

    with TemporaryDirectory() as temp:
        root=Path(temp); image=root/'sample.png'; image.write_bytes(b'image')
        index=DatasetIndex(root,root/'cache'); index.put(image,['blue hair','solo'])
        first=index.all_records()
        assert index.all_records() is first
        index.put(image,['green hair','solo'])
        second=index.all_records()
        assert second is not first and second[0].tags==['green hair','solo']
        manager=DatasetManager(root=root,images=[image],index=index)
        query=DatasetQueryEngine(manager)
        assert query.search(present=['green hair'])==[image]
        assert query.search(present=['blue hair'])==[]


def test_capability_surface_is_preserved():
    """Guard major workflows and preserved legacy sources against quiet removal."""
    from core import (
        AIInterrogationService, DatasetManager, DatasetQueryEngine,
        DestinationSuggestionEngine, ImageEvidenceInspector, MetadataSyncService,
        PatternRegistry, ProblemFileService, TagEditService, WDEva02Backend,
    )

    assert callable(DatasetManager.load)
    assert callable(DatasetQueryEngine.search)
    assert callable(DatasetQueryEngine.conflicts)
    assert callable(TagEditService.apply)
    assert callable(TagEditService.restore)
    assert callable(ProblemFileService.move_pair)
    assert callable(MetadataSyncService.sync_from_sidecar)
    assert callable(ImageEvidenceInspector.inspect)
    assert callable(AIInterrogationService.reconcile)
    assert callable(AIInterrogationService.save_evidence)
    assert callable(WDEva02Backend.analyze)
    assert callable(DestinationSuggestionEngine.suggest)
    assert callable(PatternRegistry.match)

    root=Path(__file__).resolve().parent
    native_entry_points=('qt_main.py','qt_app/main_window.py','qt_app/ingest_page.py','qt_app/dataset_page.py','qt_app/review_page.py','qt_app/knowledge_page.py','qt_app/automation_page.py')
    assert all((root/name).is_file() for name in native_entry_points)


def test_window_geometry_clamp_keeps_decorated_header_on_screen():
    from PySide6.QtCore import QRect
    from qt_app.main_window import TagManagerWindow

    available=QRect(0,0,1920,1040)
    client=QRect(318,-29,1600,900)
    frame=QRect(310,-60,1616,939)
    restored=TagManagerWindow._visible_client_geometry(available,client,frame)
    restored_frame=QRect(
        restored.x()-(client.x()-frame.x()),
        restored.y()-(client.y()-frame.y()),
        restored.width()+(frame.width()-client.width()),
        restored.height()+(frame.height()-client.height()),
    )
    assert available.contains(restored_frame.topLeft())
    assert available.contains(restored_frame.bottomRight())


def test_main_window_defers_heavy_workflow_pages_until_opened(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen"); monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    from PySide6.QtWidgets import QApplication
    from qt_app.main_window import TagManagerWindow

    app=QApplication.instance() or QApplication([]); window=TagManagerWindow()
    assert not any(hasattr(window,name) for name in (
        "ingest_page","dataset_page","review_page","knowledge_page","automation_page","setup_page",
    ))

    window.navigation.setCurrentRow(2); app.processEvents()

    assert window.stack.currentWidget() is window.dataset_page
    assert not hasattr(window,"knowledge_page")
    window.close()


def test_review_related_pattern_lookup_uses_only_cached_family_evidence():
    from qt_app.review_page import ReviewCenterPage

    task=type("Task",(),{"details":{"tag":"blue eyes"}})()
    cached=type("Task",(),{"details":{"tag":"green eyes","suggestion":{"pattern_id":"cached:eyes"}}})()

    assert ReviewCenterPage._cached_related_pattern_id(task)==""
    assert ReviewCenterPage._cached_related_pattern_id(cached)=="cached:eyes"


def test_ingest_batch_keeps_metadata_unconfirmed_until_requested():
    """Metadata-only clues must not silently become training data."""
    from core import BatchPreparationService,ImagePreparationItem

    with TemporaryDirectory() as folder:
        root=Path(folder)
        image=root/"incoming.png"
        image.write_bytes(b"not-needed-for-this-record-test")
        image.with_suffix(".txt").write_text("",encoding="utf-8")
        item=ImagePreparationItem(
            image=image,missing_record=True,has_txt=True,has_tags=False,has_prose=False,
            metadata_tags=["blue hair"],metadata_prose=["A person with blue hair."],
            standard_metadata={"width":1024,"height":1536,"format":"PNG"},evidence=[{
                "name": "Image metadata",
                "tags": ["blue hair"],
                "plain_language": ["A person with blue hair."],
                "generation_reference": ["prompt: blue-haired person; seed: 123"],
                "error": "",
            }],
        )

        BatchPreparationService.apply(
            item,prepare_from_txt=True,remember_evidence=True,fill_gaps_from_metadata=False,
        )
        prepared=ImageRecord(image)
        assert not prepared.has_tag("blue hair")
        assert prepared.annotation.plain_language == []
        assert prepared.annotation.source["evidence"][0]["name"] == "Image metadata"
        assert prepared.annotation.source["evidence"][0]["generation_reference"] == [
            "prompt: blue-haired person; seed: 123"
        ]
        assert prepared.annotation.source["candidate_findings"] == [
            {"kind":"tag","value":"blue hair","sources":["Image metadata"]},
            {"kind":"description","value":"A person with blue hair.","sources":["Image metadata"]},
        ]
        assert prepared.annotation.standard_metadata == {
            "width":1024,"height":1536,"format":"PNG",
        }

        knowledge=_test_knowledge(root,"blue hair")
        BatchPreparationService.apply(
            item,prepare_from_txt=False,remember_evidence=True,
            fill_gaps_from_metadata=True,knowledge=knowledge,
        )
        confirmed=ImageRecord(image)
        assert confirmed.has_tag("blue hair")
        assert confirmed.annotation.plain_language == ["A person with blue hair."]


def test_new_txt_and_metadata_are_cached_without_becoming_authoritative():
    from core import BatchPreparationService, ImagePreparationItem

    with TemporaryDirectory() as folder:
        root=Path(folder)
        image=root/"library.png"
        image.write_bytes(b"not-needed-for-this-record-test")
        image.with_suffix(".txt").write_text("solo",encoding="utf-8")
        item=ImagePreparationItem(
            image=image,
            missing_record=True,
            has_txt=True,
            has_tags=True,
            has_prose=False,
            metadata_tags=["blue hair"],
            metadata_prose=["A person standing alone."],
            evidence=[{"name":"Image metadata","tags":["blue hair"],"plain_language":["A person standing alone."],"error":""}],
        )

        assert BatchPreparationService.apply(
            item,
            prepare_from_txt=True,
            remember_evidence=True,
            fill_gaps_from_metadata=False,
        )
        record=ImageRecord(image)
        assert not record.has_tag("solo")
        assert not record.has_tag("blue hair")
        assert record.annotation.plain_language == []
        findings=record.annotation.source["candidate_findings"]
        assert {item["value"] for item in findings} == {"blue hair","A person standing alone."}
        assert all(item["sources"] == ["Image metadata"] for item in findings)


def test_assessed_txt_candidates_are_cached_and_source_attributed():
    from core import BatchPreparationService

    with TemporaryDirectory() as folder:
        image=Path(folder)/"captioned.png"; image.write_bytes(b"image")
        image.with_suffix(".txt").write_text(
            "solo, blue hair, A person stands in falling snow.",encoding="utf-8",
        )
        service=BatchPreparationService(); item=service.assess(image,include_metadata=False)

        assert service.apply(
            item,prepare_from_txt=True,remember_evidence=True,fill_gaps_from_metadata=False,
        )
        record=ImageRecord(image)
        assert record.annotation.sdxl_tags == []
        assert record.annotation.plain_language == []
        findings=record.annotation.source["candidate_findings"]
        assert {item["value"] for item in findings} == {
            "solo","blue hair","A person stands in falling snow.",
        }
        assert all(item["sources"] == ["TXT caption"] for item in findings)


def test_candidate_cache_deduplicates_sources_and_obeys_rejection_rules():
    from core import AutomationEngine,BatchPreparationService,ImagePreparationItem

    with TemporaryDirectory() as folder:
        image=Path(folder)/"filtered.png"; image.write_bytes(b"image")
        record=ImageRecord(image); record.annotation.sdxl_tags=["blue hair"]
        record.annotation.source["rejected_tags"]=["signature"]
        record.modified=True; record.save_sidecar(force=True)
        item=ImagePreparationItem(image=image,evidence=[
            {"name":"TXT caption","tags":["blue hair","green eyes","signature"],"plain_language":[],"error":""},
            {"name":"Image metadata","tags":["green eyes"],"plain_language":[],"error":""},
        ])
        engine=AutomationEngine({"variables":{},"merge_rules":[],"wildcard_rules":[],
            "combine_rules":[],"ignore_rules":[{"tag":"watermark"}],"disabled_rules":[],
            "variable_overrides":{}})

        assert BatchPreparationService.apply(
            item,prepare_from_txt=False,remember_evidence=True,fill_gaps_from_metadata=False,
            automation_engine=engine,
        )
        findings=ImageRecord(image).annotation.source["candidate_findings"]
        assert findings == [{
            "kind":"tag","value":"green eyes","sources":["TXT caption","Image metadata"],
        }]
        assert not BatchPreparationService.apply(
            item,prepare_from_txt=False,remember_evidence=True,fill_gaps_from_metadata=False,
            automation_engine=engine,
        )


def test_candidate_plain_language_uses_only_exact_sentence_redundancy():
    from core import AutomationEngine,BatchPreparationService,ImageRecord

    with TemporaryDirectory() as folder:
        image=Path(folder)/"plain-language-boundary.png"; image.write_bytes(b"image")
        record=ImageRecord(image)
        record.annotation.plain_language=["Keep this exact wording."]
        record.annotation.source["rejected_descriptions"]=["This sentence was ignored."]
        evidence=[{
            "name":"AI description","tags":["watermark"],
            "plain_language":[
                "A watermark appears beside a red scarf. Keep this exact wording. This sentence was ignored."
            ],"error":"",
        }]
        engine=AutomationEngine({
            "variables":{},"merge_rules":[],"wildcard_rules":[],"combine_rules":[],
            "ignore_rules":[{"tag":"watermark"}],"disabled_rules":[],"variable_overrides":{},
        })

        BatchPreparationService.update_candidate_findings(record,evidence,automation_engine=engine)
        findings=record.annotation.source["candidate_findings"]
        assert findings==[{
            "kind":"description","value":"A watermark appears beside a red scarf.",
            "sources":["AI description"],
        }]


def test_batch_preparation_does_not_rewrite_unchanged_evidence():
    from core import BatchPreparationService,ImagePreparationItem

    with TemporaryDirectory() as folder:
        image=Path(folder)/"stable.png"; image.write_bytes(b"image")
        item=ImagePreparationItem(
            image=image,missing_record=True,has_txt=False,has_tags=False,has_prose=False,
            evidence=[{"name":"Image metadata","tags":[],"plain_language":[],"error":""}],
        )
        assert BatchPreparationService.apply(
            item,prepare_from_txt=False,remember_evidence=True,fill_gaps_from_metadata=False,
        )
        sidecar=image.with_suffix(".tags.json"); before=sidecar.stat().st_mtime_ns
        assert not BatchPreparationService.apply(
            item,prepare_from_txt=False,remember_evidence=True,fill_gaps_from_metadata=False,
        )
        assert sidecar.stat().st_mtime_ns==before


def test_batch_preparation_ignores_regenerated_generation_record_ids():
    from core import BatchPreparationService,ImagePreparationItem

    with TemporaryDirectory() as folder:
        image=Path(folder)/"stable-id.png"; image.write_bytes(b"image")
        def item(record_id):
            return ImagePreparationItem(
                image=image,evidence=[{"name":"Image metadata","generation_records":[{"id":record_id,"format":"automatic1111","seed":7}]}],
            )
        assert BatchPreparationService.apply(item("first"),prepare_from_txt=False,remember_evidence=True,fill_gaps_from_metadata=False)
        assert not BatchPreparationService.apply(item("second"),prepare_from_txt=False,remember_evidence=True,fill_gaps_from_metadata=False)


def test_ingest_detects_missing_and_contextually_weak_tag_sets_for_ai_comparison():
    from core import BatchPreparationService

    with TemporaryDirectory() as folder:
        root=Path(folder); service=BatchPreparationService()
        missing=root/"missing.png"; missing.write_bytes(b"image")
        assert service.needs_tag_analysis(missing)

        weak=root/"weak.png"; weak.write_bytes(b"image")
        weak_record=ImageRecord(weak); weak_record.annotation.sdxl_tags=["solo","1girl"]
        weak_record.modified=True; weak_record.save_sidecar(force=True)
        assert service.needs_tag_analysis(weak)

        strong=root/"strong.png"; strong.write_bytes(b"image")
        strong_record=ImageRecord(strong)
        strong_record.annotation.sdxl_tags=[
            "1girl","solo","blue eyes","long hair","smile","standing","looking at viewer",
            "blue dress","outdoors","garden","day","sunlight","portrait","upper body","detailed background",
        ]
        strong_record.modified=True; strong_record.save_sidecar(force=True)
        assert not service.needs_tag_analysis(strong)


def test_smart_completion_prioritizes_safe_txt_preparation():
    from core import SmartCompletionService

    with TemporaryDirectory() as folder:
        root=Path(folder)
        image=root/"incomplete.png"
        image.write_bytes(b"not-needed-for-completion-test")
        image.with_suffix(".txt").write_text("solo, blue hair",encoding="utf-8")
        database=TagDatabase(root/"tags.json")
        database.load()

        completion=SmartCompletionService(root,database).analyze(image)
        assert completion.state == "incomplete"
        assert any(
            item.code == "prepare_txt" and item.safe_automatic
            for item in completion.suggestions
        )
        assert completion.preparation is not None
        assert completion.preparation.can_prepare_from_txt


def test_background_jobs_report_completion():
    import time
    from core import BackgroundJobManager

    manager=BackgroundJobManager()
    job=manager.submit("test",lambda progress: progress.update(2,2,"done"))
    deadline=time.time()+2
    while job.state not in {"complete","failed"} and time.time()<deadline:
        time.sleep(0.01)
    assert job.state == "complete"
    assert job.percent == 100


def test_background_jobs_deduplicate_and_enforce_resource_limits():
    import threading
    import time
    from core import BackgroundJobManager

    manager=BackgroundJobManager(limits={"cpu":1,"io":1,"gpu":1})
    cpu_started=threading.Event(); release_cpu=threading.Event()
    second_started=threading.Event(); io_started=threading.Event()
    def first_worker(_progress):
        cpu_started.set(); assert release_cpu.wait(2)
    first=manager.submit("first cpu",first_worker,resource="cpu",key="same-work")
    assert cpu_started.wait(2)
    duplicate=manager.submit(
        "duplicate cpu",lambda _progress:(_ for _ in ()).throw(AssertionError("duplicate ran")),
        resource="cpu",key="same-work",
    )
    second=manager.submit(
        "second cpu",lambda _progress:second_started.set(),resource="cpu",key="second-work",
    )
    io_job=manager.submit(
        "independent io",lambda _progress:io_started.set(),resource="io",key="io-work",
    )

    assert duplicate is first
    assert io_started.wait(2)
    assert not second_started.is_set() and second.state=="queued"
    release_cpu.set()
    deadline=time.time()+2
    while second.state not in {"complete","failed"} and time.time()<deadline:
        time.sleep(.01)
    assert first.state=="complete" and second.state=="complete" and io_job.state=="complete"


def test_app_state_visible_work_uses_exclusive_resource_aware_coordinator():
    from core import AppState

    state=AppState(); events=[]
    state.events.subscribe("long_operation_changed",lambda **payload:events.append(payload))
    started,_=state.begin_long_operation("ai","Analyzing",resource="gpu")
    competing,label=state.begin_long_operation("scan","Scanning",resource="io")
    assert started and not competing and label=="Analyzing"
    active=state.jobs.active()
    assert len(active)==1 and active[0].resource=="gpu" and active[0].external
    assert state.request_long_operation_cancel("ai") and active[0].cancel_requested
    state.finish_long_operation("ai")
    assert active[0].state=="cancelled"
    assert state.begin_long_operation("scan","Scanning",resource="io")[0]
    state.finish_long_operation("scan")
    assert events[0]["resource"]=="gpu" and events[-1]["active"] is False


def test_ai_settings_round_trip_and_grounded_caption_prompt():
    from core import AppSettings, JoyCaptionBackend, normalize_plain_language_exclusion

    with TemporaryDirectory() as folder:
        path=Path(folder)/"settings.json"
        settings=AppSettings(
            joycaption_max_new_tokens=256,joycaption_num_beams=4,
            joycaption_quantization="nf4",joycaption_do_sample=False,
            wd_rating_threshold=.4,color_blind_mode=True,
            enabled_wd_taggers=["SmilingWolf/wd-eva02-large-tagger-v3","SmilingWolf/wd-vit-large-tagger-v3"],
            wd_consensus_minimum=2,auto_merge_ai_tags=True,wd_execution_provider="cuda",wd_batch_size=4,
            auto_run_wd_on_managed_images=True,auto_run_joy_on_managed_images=True,
            auto_import_source_evidence=False,
            ai_model_benchmarks={"test/model":{"seconds_per_image":.5}},gallery_page_size=72,gallery_card_width=140,
            ignored_plain_language_sentences=[
                "The artist’s name is not visible.","  the artist's name is not visible  ",
            ],
        )
        settings.save(path)
        loaded=AppSettings.load(path)
        assert loaded.joycaption_max_new_tokens == 256
        assert loaded.joycaption_num_beams == 4
        assert loaded.joycaption_quantization == "nf4"
        assert loaded.joycaption_do_sample is False
        assert loaded.wd_rating_threshold == .4
        assert loaded.color_blind_mode is True
        assert loaded.enabled_wd_taggers==settings.enabled_wd_taggers
        assert loaded.wd_consensus_minimum==2 and loaded.auto_merge_ai_tags is True
        assert loaded.auto_run_wd_on_managed_images is True
        assert loaded.auto_run_joy_on_managed_images is True
        assert loaded.auto_import_source_evidence is False
        assert loaded.wd_execution_provider=="cuda" and loaded.wd_batch_size==4
        assert loaded.ai_model_benchmarks["test/model"]["seconds_per_image"]==.5
        assert loaded.gallery_page_size==72 and loaded.gallery_card_width==140
        assert loaded.ignored_plain_language_sentences==["The artist’s name is not visible."]
        assert (normalize_plain_language_exclusion(" THE ARTIST'S NAME IS NOT VISIBLE! ")
                ==normalize_plain_language_exclusion(loaded.ignored_plain_language_sentences[0]))
        assert "missing or unknown artist names" in AppSettings().joycaption_prompt
        assert "distinctive visual evidence" in AppSettings().joycaption_prompt
        assert "Do not infer identity from art style alone" in AppSettings().joycaption_prompt
        backend=JoyCaptionBackend(Path(folder),known_facts=["blue hair","red dress"])
        assert backend.known_facts == ["blue hair","red dress"]
        assert JoyCaptionBackend._text([{"generated_text":[{"role":"assistant","content":"A person with blue hair."}]}]) == "A person with blue hair."


def test_previous_default_caption_prompt_upgrades_without_replacing_custom_copy():
    from core import AppSettings,DEFAULT_JOYCAPTION_PROMPT
    from core.settings import PREVIOUS_DEFAULT_JOYCAPTION_PROMPT

    with TemporaryDirectory() as folder:
        default_path=Path(folder)/"previous-default.json"
        AppSettings(
            joycaption_prompt=PREVIOUS_DEFAULT_JOYCAPTION_PROMPT,
        ).save(default_path)
        assert AppSettings.load(default_path).joycaption_prompt==DEFAULT_JOYCAPTION_PROMPT

        custom_path=Path(folder)/"customized-default.json"
        custom_prompt=PREVIOUS_DEFAULT_JOYCAPTION_PROMPT+" Keep this custom instruction."
        AppSettings(joycaption_prompt=custom_prompt).save(custom_path)
        assert AppSettings.load(custom_path).joycaption_prompt==custom_prompt


def test_joycaption_removes_full_chat_prompt_from_generated_description():
    from core import JoyCaptionBackend

    formatted=(
        "<|start_header_id|>system<|end_header_id|>\n\n"
        "You are a helpful image captioner.<|eot_id|>"
        "<|start_header_id|>user<|end_header_id|>\n\n"
        "Describe only what is visible.<|eot_id|>"
        "<|start_header_id|>assistant<|end_header_id|>\n\n"
    )
    output=formatted + "A red-haired character sits beside a snowy pool.<|eot_id|>"
    assert JoyCaptionBackend._text(
        [{"generated_text":output}],
        formatted_prompt=formatted,
        user_prompt="Describe only what is visible.",
    ) == "A red-haired character sits beside a snowy pool."


def test_legacy_ai_evidence_cleans_chat_tokens_but_preserves_raw_output():
    from core.annotation import AIEvidence

    raw={"generated_text":"exact raw result"}
    evidence=AIEvidence.from_dict({
        "prompt":"Describe only what is visible.",
        "plain_language":(
            "<|start_header_id|>system<|end_header_id|>System text.<|eot_id|>"
            "<|start_header_id|>user<|end_header_id|>Describe only what is visible."
            "<|eot_id|><|start_header_id|>assistant<|end_header_id|>"
            "A clean description.<|eot_id|>"
        ),
        "raw_output":raw,
    })
    assert evidence.plain_language == "A clean description."
    assert evidence.raw_output == raw


def test_joycaption_uses_string_chat_template_and_separate_image_input():
    from PIL import Image
    from core import JoyCaptionBackend

    class FakeProcessor:
        def apply_chat_template(self,messages,**kwargs):
            assert all(isinstance(message["content"],str) for message in messages)
            assert kwargs=={"tokenize":False,"add_generation_prompt":True}
            return "formatted caption request"

    class FakePipeline:
        processor=FakeProcessor()
        def __init__(self): self.kwargs={}
        def __call__(self,**kwargs):
            self.kwargs=kwargs
            return [{"generated_text":"A concise generated description."}]

    with TemporaryDirectory() as folder:
        image=Path(folder)/"caption.png"; Image.new("RGB",(8,8),"blue").save(image)
        pipeline=FakePipeline(); backend=JoyCaptionBackend(Path(folder),known_facts=["blue background"]); backend._pipeline=pipeline
        result=backend.analyze(image)
        assert result.plain_language=="A concise generated description."
        assert pipeline.kwargs["text"]=="formatted caption request"
        assert pipeline.kwargs["images"].size==(8,8)


def test_generated_description_imports_as_sentence_level_image_knowledge():
    from core import merge_plain_language_in_source_order,split_plain_language

    paragraph=(
        "Digital anime-style illustration of a fox-eared character. She's kneeling in a glowing pool. "
        "Her tail is white and fluffy. The background features a lantern-lit path. "
        "Her expression is playful."
    )
    assert split_plain_language(paragraph)==[
        "Digital anime-style illustration of a fox-eared character.",
        "She's kneeling in a glowing pool.",
        "Her tail is white and fluffy.",
        "The background features a lantern-lit path.",
        "Her expression is playful.",
    ]
    source=["First source sentence.","Second source sentence.","Third source sentence.","Fourth source sentence."]
    existing=["A manual note stays first.",source[1],source[3]]
    assert merge_plain_language_in_source_order(existing,[source[2],source[0]],[source])==[
        "A manual note stays first.",*source,
    ]


def test_metadata_writer_clears_list_tags_before_writing_replacement(monkeypatch):
    from core import MetadataSyncService

    calls=[]
    monkeypatch.setattr(
        "core.metadata_sync.subprocess.run",
        lambda command,**kwargs:calls.append((command,kwargs)),
    )
    MetadataSyncService("exiftool").write_xmp(
        Path("example.png"),["alpha tag","beta tag"],"A description.",
    )
    assert len(calls)==2
    assert calls[0][0]==["exiftool","-@","-"]
    first=calls[0][1]["input"].decode("utf-8")
    second=calls[1][1]["input"].decode("utf-8")
    assert "#[CSTR]-XMP:Subject=\n" in first
    assert "#[CSTR]-XMP:Subject=alpha tag\n" in second
    assert "#[CSTR]-XMP:Subject+=beta tag\n" in second
    assert "#[CSTR]-XMP:Description=A description.\n" in second


def test_metadata_writer_replaces_xml_incompatible_control_characters(monkeypatch):
    from core import MetadataSyncService

    calls=[]
    monkeypatch.setattr(
        "core.metadata_sync.subprocess.run",
        lambda command,**kwargs:calls.append((command,kwargs)),
    )
    MetadataSyncService("exiftool").write_xmp(
        Path("example.png"),["blue\vfur","invalid\ufffevalue"],
        "A fox\x1fstands nearby.",
    )

    written=calls[1][1]["input"].decode("utf-8")
    assert "#[CSTR]-XMP:Subject=blue fur\n" in written
    assert "#[CSTR]-XMP:Subject+=invalid\N{REPLACEMENT CHARACTER}value\n" in written
    assert "#[CSTR]-XMP:Description=A fox stands nearby.\n" in written


def test_metadata_writer_streams_unicode_multiline_and_long_values_as_utf8(monkeypatch):
    from core import MetadataSyncService

    calls=[]
    monkeypatch.setattr(
        "core.metadata_sync.subprocess.run",
        lambda command,**kwargs:calls.append((command,kwargs)),
    )
    description=("Glac\N{LATIN SMALL LETTER E WITH ACUTE}on \N{SPARKLES}\n"+"long text "*4000).strip()

    MetadataSyncService("exiftool").write_xmp(
        Path("unicode image.png"),["glac\N{LATIN SMALL LETTER E WITH ACUTE}on"],description,
    )

    command,kwargs=calls[1]
    payload=kwargs["input"]
    assert command==["exiftool","-@","-"]
    assert len(" ".join(command))<100
    assert "#[CSTR]-XMP:Subject=glac\N{LATIN SMALL LETTER E WITH ACUTE}on\n".encode("utf-8") in payload
    assert "Glac\N{LATIN SMALL LETTER E WITH ACUTE}on \N{SPARKLES}\\nlong text".encode("utf-8") in payload
    assert len(payload)>40_000
    assert kwargs["check"] and kwargs["capture_output"]


def test_bundled_exiftool_round_trips_unicode_multiline_and_long_xmp(tmp_path):
    import os

    import pytest
    from PIL import Image

    from core import MetadataSyncService

    if os.name!="nt":
        pytest.skip("The bundled ExifTool encoding regression is Windows-specific.")
    image=tmp_path/"unicode metadata.png"
    Image.new("RGB",(8,8),"white").save(image)
    description=(
        "Glac\N{LATIN SMALL LETTER E WITH ACUTE}on \N{SPARKLES}\n"
        + "long description text. "*2400
    ).strip()
    service=MetadataSyncService()
    if not service.is_available():
        pytest.skip("Bundled ExifTool is unavailable.")
    try:
        service.write_xmp(
            image,["glac\N{LATIN SMALL LETTER E WITH ACUTE}on"],description,
        )
        values=service.read_embedded(image)
    finally:
        service.close()

    assert values["tag_fields"]["Subject"]==(
        "glac\N{LATIN SMALL LETTER E WITH ACUTE}on"
    )
    assert values["description_fields"]["Description"]==description


def test_outfits_are_reusable_character_knowledge():
    from core import CharacterDatabase, ExportProfile, ImageAnnotation

    with TemporaryDirectory() as folder:
        database=CharacterDatabase(Path(folder)); database.load()
        character=database.add_character("Example Hero")
        outfit=database.add_outfit(
            "Festival outfit",character_ids=[character.id],
            sdxl_tags=["red dress","gold trim"],
            plain_language=["The character wears a red festival dress with gold trim."],
        )
        annotation=ImageAnnotation(image="example.png")
        slot=annotation.add_character(character_id=character.id); slot.outfit_ids.append(outfit.id)
        rendered=ExportProfile().render(annotation,database)
        assert "Festival outfit" not in rendered
        assert "red dress" in rendered
        assert "red festival dress" not in rendered
        expanded=ExportProfile(include_outfit_names=True,include_outfit_prose=True).render(annotation,database)
        assert "Festival outfit" in expanded
        assert "red festival dress" in expanded
        reloaded=CharacterDatabase(Path(folder)); reloaded.load()
        assert reloaded.find_outfit("Festival outfit",character_ids=[character.id]).id == outfit.id


def test_training_readiness_uses_one_shared_definition():
    from core import TrainingReadinessService

    with TemporaryDirectory() as folder:
        image=Path(folder)/"image.png"; image.write_bytes(b"test")
        assessment=TrainingReadinessService().assess(image)
        codes={issue.code for issue in assessment.issues}
        assert {"missing_record","missing_tags","missing_description"}.issubset(codes)
        assert not assessment.ready


def test_ai_reconciliation_collapses_known_aliases_and_existing_tags():
    from core import AIInterrogationService, ImageRecord, InterrogationResult, TagPrediction

    with TemporaryDirectory() as folder:
        root=Path(folder); image=root/"image.png"; image.write_bytes(b"test")
        record=ImageRecord(image); record.annotation.sdxl_tags=["gray hair"]; record.modified=True; record.save_sidecar(force=True)
        database=TagDatabase(root/"tags.json"); known=database.add_known_tag("gray hair",category="Appearance")
        known.aliases.append("grey hair"); database._rebuild_lookup()
        result=InterrogationResult("test","sdxl_tags",tags=[TagPrediction("grey hair",.95),TagPrediction("blue eyes",.9)])
        comparison=AIInterrogationService().reconcile(ImageRecord(image),result,database)
        assert [item.tag for item in comparison.already_present] == ["gray hair"]
        assert [item.tag for item in comparison.suggested_tags] == ["blue eyes"]


def test_contextual_conflicts_respect_character_ownership():
    from core import ConflictRuleEngine, ImageRecord

    engine=ConflictRuleEngine.load(Path(__file__).parent/"data"/"defaults"/"conflicts.json")
    with TemporaryDirectory() as folder:
        root=Path(folder)

        single=root/"single.png"; single.write_bytes(b"x")
        record=ImageRecord(single)
        record.annotation.sdxl_tags=["1girl","long hair","short hair"]
        record.modified=True; record.save_sidecar(force=True)
        matches=engine.evaluate(single)
        hair=[item for item in matches if item.rule.id=="hair_length_same_character"]
        assert len(hair)==1 and not hair[0].ambiguous

        multiple=root/"multiple.png"; multiple.write_bytes(b"x")
        record=ImageRecord(multiple)
        record.annotation.sdxl_tags=["2girls","long hair","short hair"]
        record.modified=True; record.save_sidecar(force=True)
        hair=[item for item in engine.evaluate(multiple) if item.rule.id=="hair_length_same_character"]
        assert len(hair)==1 and hair[0].ambiguous

        mixed=root/"mixed.png"; mixed.write_bytes(b"x")
        record=ImageRecord(mixed); record.annotation.sdxl_tags=["1girl","1boy","long hair","short hair"]
        record.modified=True; record.save_sidecar(force=True)
        hair=[item for item in engine.evaluate(mixed) if item.rule.id=="hair_length_same_character"]
        assert len(hair)==1 and hair[0].ambiguous

        unassigned=root/"unassigned.png"; unassigned.write_bytes(b"x")
        record=ImageRecord(unassigned); record.annotation.sdxl_tags=["2girls","long hair","short hair"]
        record.annotation.add_character(); record.annotation.add_character()
        record.modified=True; record.save_sidecar(force=True)
        hair=[item for item in engine.evaluate(unassigned) if item.rule.id=="hair_length_same_character"]
        assert len(hair)==1 and hair[0].ambiguous

        owned=root/"owned.png"; owned.write_bytes(b"x")
        record=ImageRecord(owned); record.annotation.sdxl_tags=["2girls"]
        first=record.annotation.add_character(); first.tags["appearance"]=["long hair"]
        second=record.annotation.add_character(); second.tags["appearance"]=["short hair"]
        record.modified=True; record.save_sidecar(force=True)
        assert not [item for item in engine.evaluate(owned) if item.rule.id=="hair_length_same_character"]
        second.tags["appearance"].append("long hair")
        record.modified=True; record.save_sidecar(force=True)
        hair=[item for item in engine.evaluate(owned) if item.rule.id=="hair_length_same_character"]
        assert len(hair)==1 and hair[0].character_slot==2

        ears=root/"ears.png"; ears.write_bytes(b"x")
        record=ImageRecord(ears)
        record.annotation.sdxl_tags=["1girl","wolf ears","fox ears"]
        record.modified=True; record.save_sidecar(force=True)
        matches=[item for item in engine.evaluate(ears) if item.rule.id=="animal_ear_species_same_character"]
        assert len(matches)==1 and not matches[0].ambiguous
        assert "Choose the correct tag" in matches[0].message

        multiple_ears=root/"multiple_ears.png"; multiple_ears.write_bytes(b"x")
        record=ImageRecord(multiple_ears); record.annotation.sdxl_tags=["2girls","wolf ears","fox ears"]
        record.modified=True; record.save_sidecar(force=True)
        matches=[item for item in engine.evaluate(multiple_ears) if item.rule.id=="animal_ear_species_same_character"]
        assert len(matches)==1 and matches[0].ambiguous

        owned_ears=root/"owned_ears.png"; owned_ears.write_bytes(b"x")
        record=ImageRecord(owned_ears); record.annotation.sdxl_tags=["2girls","wolf ears","fox ears"]
        first=record.annotation.add_character(); first.tags["appearance"]=["wolf ears"]
        second=record.annotation.add_character(); second.tags["appearance"]=["fox ears"]
        record.modified=True; record.save_sidecar(force=True)
        assert not [item for item in engine.evaluate(owned_ears) if item.rule.id=="animal_ear_species_same_character"]


def test_knowledge_curator_preserves_user_choices_and_adds_structure():
    from core import DiscoveryRegistry, KnowledgeCurator

    with TemporaryDirectory() as folder:
        database=TagDatabase(Path(folder)/"tags.json")
        shirt=database.add_known_tag("black shirt",category="uncategorized")
        custom=database.add_known_tag("short hair",category="my_custom_category")
        one=database.add_known_tag("1girl",category="uncategorized")
        two=database.add_known_tag("2girls",category="uncategorized")
        long_hair=database.add_known_tag("long hair",category="hair")
        tree=database.add_known_tag("tree",category="uncategorized")
        explicit=database.add_known_tag("sex",category="action")
        database.save()
        discovery=DiscoveryRegistry(Path(folder)/"discovered.json"); discovery.observe("tree"); discovery.save()
        report=KnowledgeCurator(database).apply(backup=False,discovery_registry=discovery)
        assert shirt.category=="clothing_tops" and shirt.concept_id=="shirt"
        assert custom.category=="my_custom_category" and custom.concept_id=="hair"
        assert one.category=="image_subject_count" and one.concept_id=="subject_count"
        assert one.properties["count"]=="1" and one.properties["subject_kind"]=="female"
        assert two.properties["count"]=="2" and not one.conflicts and not two.conflicts
        assert not report.relations_added and not report.relation_change_ids
        assert long_hair.category=="appearance_hair_length"
        assert tree.category=="objects"
        assert explicit.content_sensitivity.minimum_rating=="explicit"
        assert explicit.content_sensitivity.classification_status=="reviewed"
        assert report.discoveries_reconciled==1 and not discovery.items
        assert "black shirt" in report.categories_assigned


def test_knowledge_curator_preview_is_non_mutating_and_checked_apply_is_selective():
    from core import DiscoveryRegistry, KnowledgeCurator

    with TemporaryDirectory() as folder:
        root=Path(folder); database=TagDatabase(root/"tags.json")
        shirt=database.add_known_tag("black shirt",category="uncategorized")
        explicit=database.add_known_tag("sex",category="action")
        subject=database.add_known_tag("1girl",category="uncategorized")
        database.save(); original=(root/"tags.json").read_bytes()
        discovery=DiscoveryRegistry(root/"discovered.json"); discovery.observe("black shirt"); discovery.save()
        curator=KnowledgeCurator(database)

        preview=curator.preview(discovery_registry=discovery)

        assert (root/"tags.json").read_bytes()==original
        assert database.tags[shirt.id].category=="uncategorized"
        assert database.tags[explicit.id].content_sensitivity.classification_status=="unclassified"
        assert "black shirt" in discovery.items
        assert {change.tag_id for change in preview.changes if change.tag_id}=={shirt.id,explicit.id,subject.id}
        assert any(change.area=="Subject semantics" and change.tag_id==subject.id for change in preview.changes)
        assert preview.discovery_names==["black shirt"]

        report=curator.apply(
            backup=False,discovery_registry=discovery,
            selected_tag_ids={shirt.id},selected_discovery_names=set(),
        )
        assert database.tags[shirt.id].category=="clothing_tops"
        assert database.tags[explicit.id].content_sensitivity.classification_status=="unclassified"
        assert database.tags[subject.id].properties=={}
        assert report.sensitivity_classified==[]
        assert "black shirt" in discovery.items


def test_missing_tag_search_exceptions_are_scoped_and_resettable():
    from core import MissingTagExceptionStore, MissingTagSearch

    with TemporaryDirectory() as folder:
        root=Path(folder); image=root/"nested"/"image.png"
        image.parent.mkdir(); image.write_bytes(b"x")
        store=MissingTagExceptionStore(root/"exceptions.json")
        search=MissingTagSearch("long hair",["1girl","solo"],["short hair"])
        other=MissingTagSearch("long hair",["2girls"],["short hair"])
        store.hide(search,[image],root)
        assert store.hidden(search,image,root)
        assert not store.hidden(other,image,root)
        assert store.count(search)==1
        reloaded=MissingTagExceptionStore(root/"exceptions.json")
        assert reloaded.hidden(search,image,root)
        reloaded.show(search,[image],root)
        assert not reloaded.hidden(search,image,root)
        reloaded.hide(search,[image],root)
        assert reloaded.clear(search)==1
        assert not reloaded.hidden(search,image,root)


def test_image_exception_inventory_can_be_forgotten_selectively():
    from core import MissingTagExceptionStore,MissingTagSearch

    with TemporaryDirectory() as folder:
        root=Path(folder); image=root/"sample.png"; image.touch()
        store=MissingTagExceptionStore(root/"exceptions.json")
        first=MissingTagSearch("blue hair",mode="missing")
        second=MissingTagSearch("solo",required=["1girl"],mode="missing")
        store.hide(first,[image],root); store.hide(second,[image],root)
        assert store.searches_for_image(image,root)==sorted([first.key,second.key])
        assert store.forget_image(image,root,[])==0
        assert store.forget_image(image,root,[first.key])==1
        assert not store.hidden(first,image,root) and store.hidden(second,image,root)
        assert store.forget_image(image,root)==1
        assert store.searches_for_image(image,root)==[]


def test_dependency_inventory_is_capability_based_and_model_aware():
    from unittest.mock import patch
    from core import AppSettings,DependencyService

    with TemporaryDirectory() as folder:
        root=Path(folder); settings=AppSettings(ai_models_directory=str(root/"models"))
        service=DependencyService(settings)
        with patch.object(service,"_loadable",side_effect=lambda name:name in {"PySide6","PIL"}), \
             patch.object(service,"_distribution_version",return_value=""), \
             patch.object(service,"_distribution_size",return_value=0), \
             patch.object(service,"exiftool_path",return_value=""):
            items={item.name:item for item in service.components()}
            assert items["PySide6"].required and items["Pillow"].required
            assert items["ExifTool"].required and items["ExifTool"].group=="Core application"
            assert "Tkinter" not in items
            assert not items["WD EVA02 model"].installed and items["WD EVA02 model"].action=="wd_model"
            missing_packages=service.missing_packages(DependencyService.WD_PACKAGES)
            assert {"numpy==2.2.5","onnxruntime-gpu==1.26.0","huggingface-hub==0.34.4"}.issubset(missing_packages)
            service.wd_model_dir.mkdir(parents=True); (service.wd_model_dir/"model.onnx").touch(); (service.wd_model_dir/"selected_tags.csv").touch()
            assert {item.name:item for item in service.components()}["WD EVA02 model"].installed

        settings.exiftool_path=str(root/"missing-exiftool.exe")
        with patch("core.dependencies.PRIVATE_EXIFTOOL_DIR",root/"missing-runtime"), \
             patch("core.dependencies.shutil.which",return_value=None):
            assert service.exiftool_path()==""

        from core import MetadataSyncService
        with patch("core.dependencies.DependencyService.exiftool_path",return_value="portable-exiftool.exe"):
            assert MetadataSyncService().exiftool=="portable-exiftool.exe"
        with patch("core.dependencies.DependencyService.exiftool_path",return_value=""):
            assert not MetadataSyncService().is_available()


def test_automation_projection_preview_blocks_writes_and_restores_legacy_checkpoint():
    from core import AutomationChange,AutomationCheckpointStore,AutomationEngine

    with TemporaryDirectory() as folder:
        root=Path(folder); image=root/"automation.png"; image.touch()
        record=ImageRecord(image); record.annotation.sdxl_tags=["shirt","blue shirt","solo"]; record.modified=True; record.save(force=True)
        engine=AutomationEngine({"variables":{},"merge_rules":[{"remove":["shirt","blue shirt"],"replace":"blue shirt"}],"wildcard_rules":[],"combine_rules":[]})
        impacts=engine.preview([image])
        assert len(impacts)==1 and impacts[0].confidence==1.0
        try:
            engine.apply(impacts[0])
        except RuntimeError as exc:
            assert "training-projection policy" in str(exc)
        else:
            raise AssertionError("A training projection rewrote Image Knowledge")
        assert ImageRecord(image).annotation.sdxl_tags==["shirt","blue shirt","solo"]

        before=ImageRecord(image).annotation.to_dict()
        legacy=ImageRecord(image); legacy.annotation.sdxl_tags=["solo","blue shirt"]
        after=legacy.annotation.to_dict()
        legacy.modified=True; legacy.save(force=True)
        change=AutomationChange(str(image),before,after,["Legacy cleanup"])
        checkpoint=AutomationCheckpointStore(root/"automation_checkpoint.json")
        checkpoint.begin(1); checkpoint.append(change); checkpoint.complete()
        assert checkpoint.exists() and len(checkpoint.changes())==1
        assert set(ImageRecord(image).annotation.sdxl_tags)=={"solo","blue shirt"}
        engine.restore(checkpoint.changes()[0]); checkpoint.clear()
        assert ImageRecord(image).annotation.sdxl_tags==["shirt","blue shirt","solo"] and not checkpoint.exists()


def test_automation_ignore_rule_projects_existing_tag_and_rejects_matching_evidence():
    from core import AutomationEngine

    engine=AutomationEngine({
        "variables":{},"merge_rules":[],"wildcard_rules":[],"combine_rules":[],
        "ignore_rules":[{"tag":"watermark"}],
    })
    tags,applied=engine.apply_to_tags(["solo","watermark"])
    assert tags==["solo"] and applied==["Ignore: watermark → removed"]
    assert engine.is_evidence_rejected("WATERMARK")
    assert engine.is_redundant_addition(["solo"],"watermark")


def test_automation_exact_rule_fast_path_preserves_variable_rules():
    from core import AutomationEngine

    engine=AutomationEngine({
        "variables":{"color":["blue","red"]},
        "merge_rules":[{"remove":["shirt","blue shirt"],"replace":"blue shirt"}],
        "wildcard_rules":[{"pattern":"{color} eyes","remove":"eyes"}],
        "combine_rules":[],
    })
    tags,applied=engine.apply_to_tags(["shirt","blue shirt","eyes","red eyes","solo"])
    assert set(tags)=={"blue shirt","solo","red eyes"}
    assert len(applied)==2


def test_automation_merge_rule_binds_and_renders_reusable_wildcard():
    from core import AutomationEngine

    engine=AutomationEngine({
        "variables":{"color":["blue","red"]},
        "merge_rules":[{
            "remove":["shirt","striped shirt","{color} shirt"],
            "replace":"{color} striped shirt",
        }],
        "wildcard_rules":[],"combine_rules":[],"ignore_rules":[],
    })
    tags,applied=engine.apply_to_tags(["shirt","striped shirt","blue shirt","solo"])
    assert tags==["solo","blue striped shirt"]
    assert len(applied)==1 and applied[0].endswith("blue striped shirt")
    unchanged,_=engine.apply_to_tags(["shirt","striped shirt","solo"])
    assert unchanged==["shirt","striped shirt","solo"]


def test_automation_preview_holds_new_semantic_conflicts_for_review():
    from core import AutomationEngine,ConflictRuleEngine
    from core.paths import DEFAULTS_DIR

    with TemporaryDirectory() as folder:
        image=Path(folder)/"conflict.png"; image.touch()
        record=ImageRecord(image); record.annotation.sdxl_tags=["1girl","long hair","hair","bob cut"]
        record.modified=True; record.save(force=True)
        engine=AutomationEngine({
            "variables":{},
            "merge_rules":[{"remove":["hair","bob cut"],"replace":"short hair"}],
            "wildcard_rules":[],"combine_rules":[],"ignore_rules":[],
        },conflicts=ConflictRuleEngine.load(DEFAULTS_DIR/"conflicts.json"))
        impact=engine.preview([image])[0]
        assert set(impact.after)=={"1girl","long hair","short hair"}
        assert any("Contrary Hair Lengths" in warning for warning in impact.warnings)


def test_automation_suggests_ranked_uncovered_broad_specific_merges():
    from core import AutomationEngine,AutomationRuleAuditService

    with TemporaryDirectory() as folder:
        root=Path(folder); images=[]
        for index,tags in enumerate((["shirt","blue shirt","solo"],["shirt","blue shirt","1girl"],["eyes","green eyes","solo"])):
            image=root/f"{index}.png"; image.touch(); record=ImageRecord(image); record.annotation.sdxl_tags=list(tags); record.modified=True; record.save(force=True); images.append(image)
        service=AutomationRuleAuditService(AutomationEngine({"variables":{},"merge_rules":[],"wildcard_rules":[],"combine_rules":[],"ignore_rules":[]}))
        candidates=service.suggest_merges(images)
        assert (candidates[0].broad_tag,candidates[0].specific_tag,candidates[0].image_count)==("shirt","blue shirt",2)
        covered=AutomationRuleAuditService(AutomationEngine({"variables":{},"merge_rules":[{"remove":["shirt","blue shirt"],"replace":"blue shirt"}],"wildcard_rules":[],"combine_rules":[],"ignore_rules":[]}))
        assert all(candidate.specific_tag!="blue shirt" for candidate in covered.suggest_merges(images))


def test_automation_preview_supports_independent_rule_decisions():
    from core import AutomationEngine,RuleImpact

    with TemporaryDirectory() as folder:
        image=Path(folder)/"independent.png"; image.touch()
        record=ImageRecord(image); record.annotation.sdxl_tags=["shirt","blue shirt","eyes","red eyes","solo"]
        record.modified=True; record.save(force=True)
        engine=AutomationEngine({
            "variables":{"color":["red"]},
            "merge_rules":[{"remove":["shirt","blue shirt"],"replace":"blue shirt"}],
            "wildcard_rules":[{"pattern":"{color} eyes","remove":"eyes"}],
            "combine_rules":[],
        })
        impact=engine.preview([image])[0]
        assert len(impact.steps)==2
        clothing=engine.compose_impact(impact,{0}); eyes=engine.compose_impact(impact,{1}); both=engine.compose_impact(impact,{0,1})
        assert set(clothing.after)=={"blue shirt","eyes","red eyes","solo"}
        assert set(eyes.after)=={"shirt","blue shirt","red eyes","solo"}
        assert set(both.after)=={"blue shirt","red eyes","solo"} and len(both.rules)==2
        assert RuleImpact(image,["a"],["b"],["rule"],1.0).steps==[]


def test_automation_rules_identify_redundant_prospective_suggestions():
    from core import AutomationEngine

    engine=AutomationEngine({
        "variables":{"animal":["fox"]},
        "merge_rules":[{"remove":["nude","completely nude"],"replace":"completely nude"}],
        "wildcard_rules":[{"pattern":"{animal} ears","remove":"animal ears"}],
        "combine_rules":[],
    })
    assert engine.is_redundant_addition(["completely nude"],"nude")
    assert engine.is_redundant_addition(["fox ears"],"animal ears")
    assert not engine.is_redundant_addition(["fox ears"],"fox tail")


def test_automation_defaults_are_layered_and_legacy_intent_is_curated():
    from core import AutomationRuleRepository

    with TemporaryDirectory() as folder:
        root=Path(folder); defaults=root/"defaults.json"; user=root/"user.json"; legacy=root/"saved_rules.json"
        defaults.write_text(json.dumps({
            "variables":{"color":["blue"],"held_item":["book"]},"merge_rules":[],
            "wildcard_rules":[{"pattern":"holding {held_item}","remove":"holding","confidence":.98}],
            "combine_rules":[],
        }),encoding="utf-8")
        legacy.write_text(json.dumps({
            "variables":{"color":["blue","dark","blonde"],"holding":["book"]},"merge_rules":[],
            "wildcard_rules":[{"pattern":"holding {holding}","remove":"holding"}],
            "combine_rules":[{"remove":["blue shirt","striped shirt"],"replace":"blue striped shirt"}],
        }),encoding="utf-8")
        repository=AutomationRuleRepository(defaults,user,legacy); combined=repository.combined()
        assert combined["variables"]["color"]==["blue"] and combined["variables"]["held_item"]==["book"]
        assert len(combined["wildcard_rules"])==1
        assert combined["combine_rules"][0]["confidence"]==.75 and combined["combine_rules"][0]["requires_review"]
        assert user.is_file()


def test_automation_wildcards_preserve_identifier_separators():
    from core import AutomationEngine,AutomationRuleAuditService

    engine=AutomationEngine({
        "variables":{
            "held_item":["book"],
            "skin color":["blue"],
            "accent-color":["red"],
        },
        "merge_rules":[],
        "wildcard_rules":[
            {"pattern":"holding {held_item}","remove":"holding","confidence":.98},
            {"pattern":"{skin color} skin","remove":"skin","confidence":.98},
            {"pattern":"{accent-color} trim","remove":"trim","confidence":.98},
        ],
        "combine_rules":[],
        "ignore_rules":[],
    })

    assert engine._match("holding {held_item}","holding book",{})=={"held_item":"book"}
    assert engine._match("{skin color} skin","blue skin",{})=={"skin color":"blue"}
    assert engine._match("{accent-color} trim","red trim",{})=={"accent-color":"red"}
    assert engine._render("Holding {HELD_ITEM}",{"held_item":"book"})=="Holding book"
    assert engine._match("holding {missing_value}","holding book",{}) is None
    assert engine.is_redundant_addition(["holding book"],"holding")
    report=AutomationRuleAuditService(engine).audit()
    assert not [issue for issue in report.issues if "missing value list" in issue]


def test_automation_defaults_support_private_rule_and_value_overrides():
    from core import AutomationRuleRepository

    with TemporaryDirectory() as folder:
        root=Path(folder); defaults=root/"defaults.json"; user=root/"user.json"
        defaults.write_text(json.dumps({
            "variables":{"color":["blue","red"]},
            "merge_rules":[{"remove":["shirt","blue shirt"],"replace":"blue shirt"}],
            "wildcard_rules":[],"combine_rules":[],
        }),encoding="utf-8")
        repository=AutomationRuleRepository(defaults,user)
        repository.delete_rule("Default","merge_rules",0)
        repository.add_rule("merge_rules",["shirt","red shirt"],"red shirt")
        repository.add_rule("ignore_rules",["watermark"],"")
        repository.override_variable("color",["green","purple"])
        repository.override_variable("lighting",["rim lighting","soft lighting"])
        combined=repository.combined()
        assert combined["variables"]["color"]==["green","purple"]
        assert combined["variables"]["lighting"]==["rim lighting","soft lighting"]
        assert combined["merge_rules"]==[{
            "remove":["shirt","red shirt"],
            "replace":"red shirt",
            "intent":"training_projection",
        }]
        assert combined["ignore_rules"]==[{
            "tag":"watermark",
            "intent":"reject_incoming_evidence",
        }]
        restored=AutomationRuleRepository(defaults,user)
        assert restored.combined()==combined


def test_automation_reusable_values_show_one_effective_row_per_layered_name():
    from core import AutomationRuleRepository

    with TemporaryDirectory() as folder:
        root=Path(folder); defaults=root/"defaults.json"; user=root/"user.json"
        defaults.write_text(json.dumps({
            "variables":{"height":["tall","short"],"size":["large","small"]},
            "merge_rules":[],"wildcard_rules":[],"combine_rules":[],
        }),encoding="utf-8")
        user.write_text(json.dumps({
            "variables":{"height":["tall","short"],"size":["large","medium"]},
            "variable_overrides":{},"merge_rules":[],"wildcard_rules":[],"combine_rules":[],
        }),encoding="utf-8")
        repository=AutomationRuleRepository(defaults,user)

        rows={name:(origin,values) for origin,name,values in repository.variables_with_origin()}

        assert len(rows)==2
        assert rows["height"]==("Default + User",["tall","short"])
        assert rows["size"]==("Default + User",["large","small","medium"])


def test_merge_rules_register_concrete_source_and_target_tags():
    from core import TagDatabase

    with TemporaryDirectory() as folder:
        database=TagDatabase(Path(folder)/"tags.json")
        database.add_merge_rule(["shirt","{color} shirt"],"blue shirt")
        database.tags.pop(database.find("shirt").id); database._rebuild_lookup()
        database.add_merge_rule(["shirt","{color} shirt"],"blue shirt")
        assert database.find("shirt") is not None
        assert database.find("blue shirt") is not None
        assert database.find("{color} shirt") is None


def test_knowledge_promotion_is_portable_validated_and_upgrade_safe():
    import zipfile
    from core import export_knowledge_pack,sync_promoted_defaults
    from core.knowledge_promotion import KnowledgePromotionService

    with TemporaryDirectory() as folder:
        app=Path(folder); defaults=app/"data/defaults"; user=app/"data/user"; defaults.mkdir(parents=True); user.mkdir(parents=True)
        (defaults/"foundation_tags.json").write_text(json.dumps({"schema_version":1,"tags":[{"id":"blue","display":"blue","category":"color"}],"merge_rules":[]}),encoding="utf-8")
        (defaults/"categories.json").write_text(json.dumps({"schema_version":1,"categories":[{"id":"color","name":"Color"},{"id":"uncategorized","name":"Uncategorized"}]}),encoding="utf-8")
        (defaults/"patterns.json").write_text('{"schema_version":1,"patterns":[]}',encoding="utf-8")
        (defaults/"automation_rules.json").write_text(json.dumps({"variables":{"color":["blue"]},"merge_rules":[],"wildcard_rules":[],"combine_rules":[]}),encoding="utf-8")
        (user/"tags.json").write_text(json.dumps({"schema_version":3,"tags":[
            {"id":"blue","display":"blue","category":"color","seen_count":99,"provenance":[{"image":"C:/private.png"}]},
            {"id":"hair","display":"hair","category":"appearance_hair"},
            {"id":"blue_hair","display":"blue hair","category":"appearance_hair","seen_count":7,"first_seen":"local","provenance":[{"image":"C:/private.png"}]},
        ],"merge_rules":[{"id":"merge_blue_hair","source_tags":["hair","blue hair"],"target_tag":"blue hair"}]}),encoding="utf-8")
        (user/"categories.json").write_text(json.dumps({"schema_version":1,"categories":[{"id":"appearance_hair","name":"Hair appearance"}]}),encoding="utf-8")
        (user/"series.json").write_text(json.dumps({"series":[{"id":"series_a","name":"Series A"}]}),encoding="utf-8")
        (user/"characters.json").write_text(json.dumps({"characters":[{"id":"hero_a","name":"Hero A","series_id":"series_a","identity_type":"canonical","sdxl_tags":["blue hair"]}]}),encoding="utf-8")
        (user/"outfits.json").write_text(json.dumps({"outfits":[{"id":"uniform_a","name":"Uniform","character_ids":["hero_a"],"series_id":"series_a","sdxl_tags":["blue"]}]}),encoding="utf-8")
        (user/"patterns.json").write_text('{"patterns":[]}',encoding="utf-8")
        (user/"automation_rules.json").write_text(json.dumps({"variables":{"lighting":["rim lighting"]},"merge_rules":[],"wildcard_rules":[],"combine_rules":[]}),encoding="utf-8")

        service=KnowledgePromotionService(app); candidates=service.candidates()
        assert not any(item.kind=="tag" and item.label=="blue" for item in candidates)
        assert {"tag","merge_rule","category","series","character","outfit","automation_variable"}.issubset({item.kind for item in candidates})
        assert service.validate(candidates)==[]
        promoted_tag=next(item for item in candidates if item.kind=="tag")
        assert promoted_tag.payload["seen_count"]==0 and promoted_tag.payload["provenance"]==[]
        assert "private.png" not in json.dumps(promoted_tag.payload)
        report=service.apply(candidates)
        assert sum(report.promoted.values())==len(candidates)
        assert (defaults/"promoted_tags.json").is_file() and (defaults/"characters.json").is_file()
        assert service.candidates()==[]
        pack=export_knowledge_pack(app,app/"portable.zip")
        with zipfile.ZipFile(pack) as archive:
            members=set(archive.namelist())
            assert json.loads(archive.read("data/user/tags.json"))["tags"]==[]
            assert not {
                "data/user/characters.json",
                "data/user/series.json",
                "data/user/outfits.json",
            } & members
            manifest=json.loads(archive.read("manifest.json"))
            assert set(manifest["files"])==members-{"manifest.json"}

        clean=app/"clean_user"; first=sync_promoted_defaults(defaults,clean)
        assert first["tags"]==3 and first["characters"]==1 and first["outfits"]==1
        clean_tags=json.loads((clean/"tags.json").read_text(encoding="utf-8")); blue_hair=next(item for item in clean_tags["tags"] if item["id"]=="blue_hair"); blue_hair["category"]="local_choice"; clean_tags["tags"][clean_tags["tags"].index(next(item for item in clean_tags["tags"] if item["id"]=="blue_hair"))]=blue_hair
        (clean/"tags.json").write_text(json.dumps(clean_tags),encoding="utf-8")
        promoted=json.loads((defaults/"promoted_tags.json").read_text(encoding="utf-8")); promoted["tags"][0]["category"]="new_default"; (defaults/"promoted_tags.json").write_text(json.dumps(promoted),encoding="utf-8")
        sync_promoted_defaults(defaults,clean)
        preserved=next(item for item in json.loads((clean/"tags.json").read_text(encoding="utf-8"))["tags"] if item["id"]=="blue_hair")
        assert preserved["category"]=="local_choice"


def test_knowledge_promotion_teaches_high_confidence_categories_locally_and_by_default():
    import shutil
    from core.knowledge_promotion import KnowledgePromotionService

    source=Path(__file__).resolve().parent/"data/defaults"
    with TemporaryDirectory() as folder:
        app=Path(folder); defaults=app/"data/defaults"; user=app/"data/user"; defaults.mkdir(parents=True); user.mkdir(parents=True)
        for name in ("categories.json","patterns.json","modifiers.json","concepts.json"):
            shutil.copy2(source/name,defaults/name)
        categories=json.loads((defaults/"categories.json").read_text(encoding="utf-8"))
        for category in categories.get("categories",[]):
            category.pop("base_tag_id",None)
            if category.get("base_tag_policy")=="own":
                category["base_tag_policy"]="inherit" if category.get("parent_id") else "none"
        (defaults/"categories.json").write_text(json.dumps(categories),encoding="utf-8")
        (defaults/"foundation_tags.json").write_text('{"schema_version":1,"tags":[],"merge_rules":[]}',encoding="utf-8")
        (defaults/"automation_rules.json").write_text('{"variables":{},"merge_rules":[],"wildcard_rules":[],"combine_rules":[]}',encoding="utf-8")
        (user/"tags.json").write_text(json.dumps({"schema_version":3,"tags":[{"id":"green_eyes","display":"green eyes","category":"uncategorized","seen_count":4}]}),encoding="utf-8")

        service=KnowledgePromotionService(app); candidates=service.candidates(); tag=next(item for item in candidates if item.kind=="tag")
        assert tag.payload["category"]=="appearance_eyes"
        assert any("98%" in note for note in tag.warnings)
        assert service.validate([tag])==[]
        service.apply([tag])
        local=json.loads((user/"tags.json").read_text(encoding="utf-8"))["tags"][0]
        shipped=json.loads((defaults/"promoted_tags.json").read_text(encoding="utf-8"))["tags"][0]
        assert local["category"]=="appearance_eyes"
        assert shipped["category"]=="appearance_eyes"


def test_community_defaults_enrich_missing_fields_without_overwriting_local_choices():
    from core import sync_promoted_defaults

    with TemporaryDirectory() as folder:
        root=Path(folder); defaults=root/"defaults"; user=root/"user"; defaults.mkdir(); user.mkdir()
        (defaults/"foundation_tags.json").write_text(json.dumps({"schema_version":1,"tags":[{
            "id":"foundation_bangs","display":"bangs","category":"appearance_hair","concept_id":"bangs"
        }]}),encoding="utf-8")
        (defaults/"community_tags.json").write_text(json.dumps({"schema_version":1,"tags":[
            {"id":"green_eyes","display":"green eyes","category":"appearance_eyes_color","aliases":["green_eyes"]},
            {"id":"arched_bangs","display":"arched bangs","category":"appearance_hair","concept_id":"bangs",
             "relations":{"parent":"foundation_bangs","implies":["foundation_bangs"]}},
        ]}),encoding="utf-8")
        (user/"tags.json").write_text(json.dumps({"schema_version":3,"tags":[{
            "id":"local_green","display":"green eyes","category":"uncategorized","aliases":[]
        }]}),encoding="utf-8")
        sync_promoted_defaults(defaults,user)
        payload=json.loads((user/"tags.json").read_text(encoding="utf-8")); tag=payload["tags"][0]
        assert tag["category"]=="appearance_eyes_color" and "green_eyes" in tag["aliases"]
        by_name={item["display"]:item for item in payload["tags"]}
        assert by_name["arched bangs"]["relations"]["parent"]=="foundation_bangs"
        assert by_name["bangs"]["id"]=="foundation_bangs"
        state=json.loads((user/"default_knowledge_state.json").read_text(encoding="utf-8"))
        assert state["input_fingerprint"] and sync_promoted_defaults(defaults,user)=={}
        tag["category"]="reviewed_local_choice"; (user/"tags.json").write_text(json.dumps(payload),encoding="utf-8")
        community=json.loads((defaults/"community_tags.json").read_text(encoding="utf-8")); community["tags"][0]["category"]="changed_default"; (defaults/"community_tags.json").write_text(json.dumps(community),encoding="utf-8")
        sync_promoted_defaults(defaults,user)
        assert json.loads((user/"tags.json").read_text(encoding="utf-8"))["tags"][0]["category"]=="reviewed_local_choice"


def test_promotion_does_not_preselect_caption_fragments_as_tags():
    from core.knowledge_promotion import KnowledgePromotionService

    with TemporaryDirectory() as folder:
        app=Path(folder); defaults=app/"data/defaults"; user=app/"data/user"; defaults.mkdir(parents=True); user.mkdir(parents=True)
        (defaults/"foundation_tags.json").write_text('{"tags":[]}',encoding="utf-8")
        (defaults/"categories.json").write_text('{"categories":[{"id":"uncategorized","name":"Uncategorized"}]}',encoding="utf-8")
        (defaults/"patterns.json").write_text('{"patterns":[]}',encoding="utf-8")
        (defaults/"automation_rules.json").write_text('{"variables":{}}',encoding="utf-8")
        (user/"tags.json").write_text(json.dumps({"tags":[{"id":"fragment","display":"with purple hair in twin pigtails","category":"uncategorized"}]}),encoding="utf-8")
        service=KnowledgePromotionService(app); candidate=next(item for item in service.candidates() if item.kind=="tag")
        assert not candidate.selected_by_default
        assert service.record_exclusions([candidate])==1 and service.candidates()==[]
        ledger=(defaults/"promotion_exclusions.json").read_text(encoding="utf-8")
        assert "purple hair" not in ledger
        local=json.loads((user/"tags.json").read_text(encoding="utf-8")); local["tags"][0]["notes"]="Reviewed correction"; (user/"tags.json").write_text(json.dumps(local),encoding="utf-8")
        assert len(service.candidates())==1


def test_promotion_ignores_untouched_seeded_records_and_flags_semantic_conflicts():
    from core import sync_promoted_defaults
    from core.knowledge_promotion import KnowledgePromotionService

    with TemporaryDirectory() as folder:
        app=Path(folder); defaults=app/"data/defaults"; user=app/"data/user"; defaults.mkdir(parents=True); user.mkdir(parents=True)
        (defaults/"categories.json").write_text('{"categories":[{"id":"appearance_hair","name":"Hair"}]}',encoding="utf-8")
        (defaults/"foundation_tags.json").write_text('{"tags":[]}',encoding="utf-8")
        (defaults/"community_tags.json").write_text(json.dumps({"tags":[{"id":"two_tone_hair","display":"two-tone hair","category":"appearance_hair","properties":{"pattern":"two-tone"}}]}),encoding="utf-8")
        (defaults/"characters.json").write_text(json.dumps({"characters":[{"id":"hero","name":"Hero","tag_associations":[]}]}),encoding="utf-8")
        (defaults/"patterns.json").write_text('{"patterns":[]}',encoding="utf-8"); (defaults/"automation_rules.json").write_text('{"variables":{}}',encoding="utf-8")
        sync_promoted_defaults(defaults,user)
        updated=json.loads((defaults/"characters.json").read_text(encoding="utf-8")); updated["characters"][0]["tag_associations"]=[{"tag":"purple hair","sample_count":10}]; (defaults/"characters.json").write_text(json.dumps(updated),encoding="utf-8")
        assert not any(item.kind=="character" for item in KnowledgePromotionService(app).candidates())
        tags=json.loads((user/"tags.json").read_text(encoding="utf-8")); tags["tags"][0]["properties"]={"pattern":"gradient"}; (user/"tags.json").write_text(json.dumps(tags),encoding="utf-8")
        candidate=next(item for item in KnowledgePromotionService(app).candidates() if item.kind=="tag")
        assert candidate.selected_by_default and any("deliberately changes" in note for note in candidate.warnings)


def test_shipped_sensitivity_rules_are_conservative_and_separate_from_categories():
    payload=json.loads((Path(__file__).resolve().parent/"data/defaults/community_tags.json").read_text(encoding="utf-8"))
    tags={item["display"]:item for item in payload["tags"]}
    assert tags["pussy"]["content_sensitivity"]["minimum_rating"]=="explicit"
    assert tags["nude"]["content_sensitivity"]["minimum_rating"]=="questionable"
    assert tags["lingerie"]["content_sensitivity"]["minimum_rating"]=="sensitive"
    assert tags["blood splatter"]["content_sensitivity"]["minimum_rating"]=="sensitive"
    assert tags["severed limb"]["content_sensitivity"]["minimum_rating"]=="explicit"
    assert tags["crotchless panties"]["content_sensitivity"]["minimum_rating"]=="sensitive"
    assert tags["panties aside"]["content_sensitivity"]["minimum_rating"]=="questionable"
    assert tags["bondage"]["content_sensitivity"]["minimum_rating"]=="sensitive"
    assert "content_sensitivity" not in tags["mixed-sex bathing"]
    assert "content_sensitivity" not in tags["blood bag"]
    assert tags["lingerie"]["category"]!="sensitive"


def test_shipped_source_grounded_categories_are_narrow_and_reviewable():
    from core.default_sync import load_effective_tag_defaults
    from core.tag_semantic_relationships import TagSemanticRelationshipService

    root=Path(__file__).resolve().parent
    payload=json.loads((root/"data/defaults/community_tags.json").read_text(encoding="utf-8"))
    tags={item["display"]:item for item in payload["tags"]}
    assert tags["astronaut"]["category"]=="subject_occupation"
    assert tags["brother and sister"]["category"]=="subject_relationship"
    assert tags["mount fuji"]["category"]=="scene_location"
    assert tags["chess piece"]["category"]=="objects"
    assert tags["playing games"]["category"]=="action"
    assert tags["flower bracelet"]["category"]=="clothing_accessories"
    assert tags["opening door"]["category"]=="action"
    assert tags["pov doorway"]["category"]=="composition"
    assert sum(item["category"]=="uncategorized" for item in payload["tags"])==5018
    for name in ("astronaut","brother and sister","mount fuji","chess piece"):
        provenance=tags[name]["provenance"][0]
        assert provenance["classification_confidence"]>=.97 and provenance.get("tag_groups")
    bangs=[item for item in payload["tags"] if item["display"]=="bangs" or item["display"].endswith(" bangs") or item["display"].startswith("bangs ")]
    assert len(bangs)==16
    assert all(item["category"]=="appearance_hair" and item["concept_id"]=="bangs" for item in bangs)
    with TemporaryDirectory() as folder:
        effective=load_effective_tag_defaults(root/"data/defaults")
        tags_path=Path(folder)/"tags.json"
        tags_path.write_text(json.dumps({
            "schema_version":TagDatabase.SCHEMA_VERSION,
            "tags":list(effective.tags),"merge_rules":[],
            "removed_tag_ids":sorted(effective.removed_tag_ids),
            "merged_tag_ids":effective.merged_tag_ids,
        }),encoding="utf-8")
        knowledge=TagDatabase(tags_path)
        TagSemanticRelationshipService(
            knowledge,
            default_path=root/"data/defaults/relationships.json",
            user_path=Path(folder)/"relationships.json",
        )
        current_bang_ids={
            effective.canonical_id(item["id"])
            for item in bangs
            if effective.canonical_id(item["id"]) in knowledge.tags
        }
        assert len(current_bang_ids)==14
        for bang_id in current_bang_ids:
            record=knowledge.tags[bang_id]
            ancestor_id=record.id
            seen=set()
            while ancestor_id and ancestor_id!="foundation_bangs":
                assert ancestor_id not in seen
                seen.add(ancestor_id)
                ancestor_id=knowledge.effective_parent_id(ancestor_id)
            assert ancestor_id=="foundation_bangs"
            assert "foundation_bangs" not in knowledge.effective_implies(record)
        assert knowledge.effective_parent_id("backlighting")==""
        assert knowledge.effective_parent_id("sidelighting")==""
    for name in ("light","backlighting","sidelighting"):
        assert tags[name]["category"]=="lighting" and tags[name]["concept_id"]=="lighting"


def test_shipped_automation_defaults_support_clean_and_upgraded_profiles():
    import shutil
    from core import AppSettings,AutomationEngine,AutomationRuleRepository

    app_root=Path(__file__).resolve().parent; defaults=app_root/"data/defaults/automation_rules.json"
    with TemporaryDirectory() as folder:
        root=Path(folder); clean_user=root/"clean"/"automation_rules.json"
        clean=AutomationRuleRepository(defaults,clean_user); rules=clean.combined()
        assert not clean_user.exists() and len(rules["wildcard_rules"])>=20
        tags,applied=AutomationEngine(rules).apply_to_tags(["shirt","blue shirt","solo"])
        assert "shirt" not in tags and "blue shirt" in tags and applied

        legacy_source=app_root/"saved_rules.json"
        if legacy_source.is_file():
            legacy=root/"saved_rules.json"; shutil.copy2(legacy_source,legacy)
            upgraded_user=root/"upgraded"/"automation_rules.json"
            upgraded=AutomationRuleRepository(defaults,upgraded_user,legacy); combined=upgraded.combined()
            assert upgraded_user.is_file()
            assert "dark" not in combined["variables"]["color"] and "blonde" not in combined["variables"]["color"]
            assert all(rule.get("source")=="legacy_upgrade" for kind in ("merge_rules","wildcard_rules","combine_rules") for rule in upgraded.user.data[kind])

        settings_path=root/"settings.json"; settings=AppSettings(gallery_content_level="questionable",show_tooltips=False)
        settings.save(settings_path); restored=AppSettings.load(settings_path)
        assert restored.gallery_content_level=="questionable" and not restored.show_tooltips


def test_image_question_scan_is_fingerprinted_cached_incremental_and_cancellable(monkeypatch):
    from core import ImageQuestionService,ReviewTaskDatabase

    with TemporaryDirectory() as folder:
        root=Path(folder); images=[]
        for index in range(2):
            image=root/f"image_{index}.png"; image.write_bytes(f"image-{index}".encode()); image.with_suffix(".txt").write_text("solo, blue eyes",encoding="utf-8"); images.append(image)
        cache=root/"scan-cache.json"; tasks=ReviewTaskDatabase(root/"tasks.json")
        service=ImageQuestionService(root,inspect_metadata=False,cache_path=cache)
        calls=[]; original=service.questions_for
        monkeypatch.setattr(service,"questions_for",lambda image:(calls.append(image) or original(image)))
        first=service.queue_for_images(images,tasks)
        assert first["processed"]==2 and first["cached"]==0 and len(calls)==2 and cache.is_file()
        calls.clear(); cache_saves=[]; task_saves=[]; original_cache_save=service._save_cache; original_task_save=tasks.save
        monkeypatch.setattr(service,"_save_cache",lambda payload:(cache_saves.append(True),original_cache_save(payload))[1])
        monkeypatch.setattr(tasks,"save",lambda:(task_saves.append(True),original_task_save())[1])
        monkeypatch.setattr(service,"_knowledge_signature",lambda:(_ for _ in ()).throw(AssertionError("knowledge was rehashed per image")))
        second=service.queue_for_images(images,tasks)
        assert second["cached"]==2 and second["skipped"]==2 and calls==[] and cache_saves==task_saves==[]
        images[0].with_suffix(".txt").write_text("solo, green eyes",encoding="utf-8")
        third=service.queue_for_images(images,tasks)
        assert third["cached"]==1 and calls==[images[0]] and len(cache_saves)==1
        assert task_saves==[]  # The current question payload did not change.
        images[0].with_suffix(".txt").unlink(); fourth=service.queue_for_images(images,tasks)
        assert fourth["retired"]>=1
        stopped=service.queue_for_images(images,tasks,should_cancel=lambda:True)
        assert stopped["cancelled"] and stopped["processed"]==0


def test_review_queue_triage_and_bulk_disposition_preserve_meaningful_work():
    from core import ReviewTaskDatabase

    with TemporaryDirectory() as folder:
        tasks=ReviewTaskDatabase(Path(folder)/"tasks.json")
        meaningful=tasks.add_task(task_type="new_tag",title="blue eyes",details={"tag":"blue eyes"})
        punctuation=tasks.add_task(task_type="new_tag",title="...",details={"tag":"..."})
        fragment=tasks.add_task(task_type="new_tag",title="A person is standing beside a tree.",details={"tag":"A person is standing beside a tree."})
        duplicate=tasks.add_task(task_type="new_tag",title="blue eyes again",details={"tag":" blue   eyes "})
        counts=tasks.triage_pending()
        assert counts=={"meaningful":1,"punctuation":1,"caption_fragment":1,"duplicate":1}
        noise=[item.id for item in tasks.pending() if item.details["queue_health"]["category"]!="meaningful"]
        assert tasks.bulk_set_status(noise,"ignored")==3 and tasks.tasks[meaningful.id].status=="pending"
        assert tasks.tasks[punctuation.id].status==tasks.tasks[fragment.id].status==tasks.tasks[duplicate.id].status=="ignored"


def test_operation_journal_keeps_compact_refs_for_historical_automation_recovery():
    from core import AutomationChange,AutomationCheckpointStore,AutomationEngine

    with TemporaryDirectory() as folder:
        root=Path(folder); images=[]
        for name in ("first","second"):
            image=root/f"{name}.png"; image.touch(); record=ImageRecord(image); record.annotation.sdxl_tags=["shirt","blue shirt","solo"]; record.modified=True; record.save(force=True); images.append(image)
        engine=AutomationEngine({"variables":{},"merge_rules":[{"remove":["shirt","blue shirt"],"replace":"blue shirt"}],"wildcard_rules":[],"combine_rules":[]})
        impacts=engine.preview(images); checkpoint=AutomationCheckpointStore(root/"legacy-checkpoint.json")
        checkpoint.begin(2,impacts)
        first=ImageRecord(images[0]).annotation.to_dict()
        first_after=dict(first); first_after["sdxl_tags"]=["solo","blue shirt"]
        checkpoint.append(AutomationChange(str(images[0]),first,first_after,["Legacy cleanup"]))
        reopened=AutomationCheckpointStore(root/"legacy-checkpoint.json"); remaining=reopened.remaining_impacts()
        assert reopened.pending() and len(remaining)==1 and remaining[0].image==images[1]
        journal=(root/"operation_journal.jsonl").read_text(encoding="utf-8")
        assert '"before":"' in journal and '"sdxl_tags"' not in journal
        second=ImageRecord(images[1]).annotation.to_dict()
        second_after=dict(second); second_after["sdxl_tags"]=["solo","blue shirt"]
        reopened.append(AutomationChange(str(images[1]),second,second_after,["Legacy cleanup"]))
        reopened.complete()
        assert len(reopened.changes())==2
        assert all("shirt" in ImageRecord(image).annotation.sdxl_tags for image in images)


def test_redundancy_semantics_are_safe_idempotent_and_shared_with_export():
    from core import AutomationRuleAuditService,ExportProfile,ImageAnnotation,RepresentativeRuleCase,active_automation_engine

    engine=active_automation_engine()
    cases=[
        RepresentativeRuleCase("exact merge",("tongue","tongue out","solo"),("tongue out","solo")),
        RepresentativeRuleCase("wildcard specificity",("shirt","blue shirt","solo"),("blue shirt","solo")),
        RepresentativeRuleCase("animal specificity",("animal ears","fox ears","solo"),("fox ears","solo")),
    ]
    report=AutomationRuleAuditService(engine).audit(cases,[case.before for case in cases]+[("hat","red hat","solo")])
    assert report.passed_cases==3 and not report.issues and ("hat","red hat") in report.candidates
    annotation=ImageAnnotation("sample.png",sdxl_tags=["shirt","blue shirt","solo"])
    rendered=ExportProfile(apply_system_ordering=False,canonicalize_aliases=False).render(annotation)
    expected,_=engine.apply_to_tags(annotation.sdxl_tags,automatic_only=True)
    assert rendered==", ".join(expected)
    assert engine.is_redundant_addition(["blue shirt","solo"],"shirt")


def test_character_identity_aliases_use_series_evidence_and_review_single_subject_mismatches():
    from core import CharacterDatabase,ImageQuestionService

    with TemporaryDirectory() as folder:
        database=CharacterDatabase(Path(folder)); first_series=database.add_series("First Series",aliases=["first ip"]); second_series=database.add_series("Second Series",aliases=["second ip"])
        first=database.add_character("Alex One",series_id=first_series.id,aliases=["alex"]); second=database.add_character("Alex Two",series_id=second_series.id,aliases=["alex"])
        assert ImageQuestionService.character_questions({"alex"},set(),database)==[]
        resolved=ImageQuestionService.character_questions({"alex","second ip"},set(),database)
        assert len(resolved)==1 and resolved[0].values[0]==second.id and "series evidence" in resolved[0].source
        mismatch=ImageQuestionService.character_questions({"alex","second ip","solo"},{first.id},database)
        assert len(mismatch)==1 and mismatch[0].action=="replace_character" and mismatch[0].values[:2]==[second.id,first.id]


def test_legacy_ui_cleanup_contract():
    root=Path(__file__).resolve().parent
    removed=(
        "main.py","ingest_workspace.py","cleanup_workspace.py","review_queue.py",
        "automation_workspace.py","legacy_main.py","processor.py","rules.py",
        "index.py","tags.py","ui_visual_test.py","Start_Tag_Manager_Qt_Preview.bat",
    )
    assert not any((root/name).exists() for name in removed)
    forbidden=("import "+"tkinter","from "+"tkinter")
    for path in [*root.glob("*.py"),*(root/"core").rglob("*.py"),*(root/"qt_app").rglob("*.py")]:
        source=path.read_text(encoding="utf-8")
        assert all(value not in source for value in forbidden)


def test_gallery_safety_policy_blurs_only_above_user_level():
    from types import SimpleNamespace
    from core import AppSettings
    from qt_app.content_safety import GalleryContentSafetyPolicy

    with TemporaryDirectory() as folder:
        root=Path(folder); image=root/"rated.png"; image.touch(); database=TagDatabase(root/"tags.json")
        known=database.add_known_tag("adult action",category="action"); known.content_sensitivity.minimum_rating="explicit"; known.content_sensitivity.classification_status="reviewed"; database.save()
        record=ImageRecord(image); record.annotation.sdxl_tags=["adult action"]; record.modified=True; record.save(force=True)
        captured=[]; card=SimpleNamespace(set_content_blurred=lambda blurred,rating:captured.append((blurred,rating)))
        policy=GalleryContentSafetyPolicy(AppSettings(gallery_content_level="general"),database)
        assert policy.rating_for(image)=="explicit"  # performed by the owning page's worker
        policy(image,card)
        assert captured[-1]==(True,"explicit")
        policy.settings.gallery_content_level="explicit"; policy(image,card)
        assert captured[-1]==(False,"explicit")


def test_rating_controls_health_and_export_contract():
    from core import (
        AppSettings, ContentSensitivity, ExportProfile, ImageAnnotation,
        KnowledgeCurator, TrainingReadinessService, rating_conflict_detail,
        rating_conflicts, sensitivity_health,
    )

    with TemporaryDirectory() as folder:
        root=Path(folder); database=TagDatabase(root/"tags.json")
        explicit=database.add_known_tag("adult action",category="action")
        explicit.content_sensitivity=ContentSensitivity("explicit",["sexual activity"],1.0,"reviewed")
        suggested=database.add_known_tag("suggested adult",category="action")
        suggested.content_sensitivity=ContentSensitivity("explicit",[],.99,"suggested")
        missing=database.add_known_tag("gore",category="other")
        conflicting=database.add_known_tag("nude",category="appearance_body")
        conflicting.content_sensitivity=ContentSensitivity("sensitive",["nudity"],1.0,"reviewed")
        low=database.add_known_tag("blood",category="other")
        low.content_sensitivity=ContentSensitivity("sensitive",["violence"],.4,"reviewed")
        database.save()

        annotation=ImageAnnotation("image.png",sdxl_tags=["adult action"])
        assert ExportProfile(maximum_content_rating="questionable").render(annotation,None,database)==""
        assert ExportProfile(maximum_content_rating="explicit").render(annotation,None,database)=="adult action"
        image=root/"image.png"; image.touch(); image_record=ImageRecord(image)
        image_record.annotation=annotation; image_record.modified=True; image_record.save(export_txt=False,force=True)
        readiness=TrainingReadinessService(knowledge=database).assess(image,ExportProfile(maximum_content_rating="questionable"))
        assert any(issue.code=="rating_excluded" for issue in readiness.issues)
        assert readiness.export_preview==""
        general_rating=database.add_known_tag("general",category="rating")
        general_rating.content_sensitivity=ContentSensitivity("general",[],1.0,"reviewed"); database.save()
        annotation.sdxl_tags=["general","adult action"]
        assert rating_conflicts(annotation,database)==["Confirmed rating is general, but reviewed tags imply at least explicit"]
        detail=rating_conflict_detail(annotation,database)
        assert detail is not None
        assert detail.declared_ratings==("general",)
        assert detail.required_rating=="explicit"
        assert detail.implied_tags==(("adult action","explicit"),)
        annotation.sdxl_tags=["general","sensitive"]
        detail=rating_conflict_detail(annotation,database)
        assert detail is not None
        assert detail.declared_ratings==("general","sensitive")
        assert detail.required_rating=="sensitive"
        assert not detail.implied_tags
        annotation.sdxl_tags=["suggested adult"]
        assert ExportProfile(maximum_content_rating="general").render(annotation,None,database)=="suggested adult"

        report=sensitivity_health(database.tags.values(),KnowledgeCurator.SENSITIVITY)
        assert [item.display for item in report.obvious_unclassified]==["gore"]
        assert any(item.display=="nude" for item in report.conflicting)
        assert [item.display for item in report.low_confidence]==["blood"]

        path=root/"settings.json"
        settings=AppSettings(gallery_hidden_ratings=["explicit"],remember_content_reveals=False,export_content_level="questionable")
        settings.save(path); restored=AppSettings.load(path)
        assert restored.gallery_hidden_ratings==["explicit"]
        assert not restored.remember_content_reveals
        assert restored.export_content_level=="questionable"


def test_gallery_safety_policy_blurs_selected_ratings_and_remembers_intentional_reveals():
    from types import SimpleNamespace
    from core import AppSettings,ContentSensitivity
    from qt_app.content_safety import GalleryContentSafetyPolicy

    class RevealSignal:
        def __init__(self): self.callback=None
        def connect(self,callback): self.callback=callback

    with TemporaryDirectory() as folder:
        root=Path(folder); image=root/"rated.png"; image.touch(); database=TagDatabase(root/"tags.json")
        known=database.add_known_tag("adult action",category="action")
        known.content_sensitivity=ContentSensitivity("explicit",[],1.0,"reviewed"); database.save()
        record=ImageRecord(image); record.annotation.sdxl_tags=["adult action"]; record.modified=True; record.save(force=True)
        settings=AppSettings(gallery_content_level="general",gallery_hidden_ratings=["explicit"])
        policy=GalleryContentSafetyPolicy(settings,database)
        assert policy.visible(image)
        assert policy.rating_for(image)=="explicit"  # performed by the owning page's worker
        assert policy.visible(image)
        captured=[]; signal=RevealSignal()
        card=SimpleNamespace(revealed=signal,set_content_rating=lambda rating,basis="":captured.append(("rating",rating)),set_content_blurred=lambda blurred,rating:captured.append((blurred,rating)))
        policy(image,card); assert captured[-1]==(True,"explicit")
        signal.callback(str(image)); policy(image,card)
        assert captured[-1]==(False,"explicit")


def test_gallery_safety_policy_visibility_never_reads_ratings(monkeypatch):
    from types import SimpleNamespace
    from core import AppSettings
    from qt_app.content_safety import GalleryContentSafetyPolicy

    policy=GalleryContentSafetyPolicy(AppSettings(gallery_hidden_ratings=[]),SimpleNamespace(tags={}))
    monkeypatch.setattr(policy,"rating_for",lambda _path:(_ for _ in ()).throw(AssertionError("rating read")))

    assert policy.visible("unread-image.png")


def test_default_dataset_filters_do_not_probe_every_image(monkeypatch):
    from types import SimpleNamespace
    from qt_app.dataset_page import DatasetPage

    paths=[Path(f"missing-{index}.png") for index in range(10_000)]
    control=SimpleNamespace(currentIndex=lambda:0)
    page=SimpleNamespace(
        dataset=SimpleNamespace(root=Path("disposable"),index=None,images=paths),
        search=SimpleNamespace(text=lambda:""),caption_filter=control,record_filter=control,
        batch_selected=set(),page=99,render_page=lambda:None,
    )
    monkeypatch.setattr(Path,"is_file",lambda _path:(_ for _ in ()).throw(AssertionError("file probe")))

    DatasetPage.apply_filters(page)

    assert page.filtered==paths and page.page==0


def test_rating_aware_dataset_export_is_non_destructive():
    from core import ContentSensitivity,DatasetCaptionExportService,ExportProfile

    with TemporaryDirectory() as folder:
        root=Path(folder); source=root/"source"; output=root/"export"; source.mkdir()
        database=TagDatabase(root/"tags.json")
        adult=database.add_known_tag("adult action",category="action")
        adult.content_sensitivity=ContentSensitivity("explicit",[],1.0,"reviewed"); database.save()
        general=source/"general.png"; explicit=source/"explicit.png"; general.touch(); explicit.touch()
        general_record=ImageRecord(general); general_record.annotation.sdxl_tags=["landscape"]; general_record.modified=True; general_record.save_sidecar(force=True)
        explicit_record=ImageRecord(explicit); explicit_record.annotation.sdxl_tags=["adult action"]; explicit_record.modified=True; explicit_record.save_sidecar(force=True)
        explicit_record.caption_path.write_text("existing source caption",encoding="utf-8")
        result=DatasetCaptionExportService(database).export(
            [general,explicit],output,dataset_root=source,
            profile=ExportProfile(maximum_content_rating="general"),
        )
        assert result.exported==[output/"general.txt"]
        assert result.excluded_by_rating==[explicit]
        assert (output/"general.txt").read_text(encoding="utf-8")=="landscape"
        assert not (output/"explicit.txt").exists()
        assert explicit_record.caption_path.read_text(encoding="utf-8")=="existing source caption"


def test_full_default_health_and_reviewed_decisions():
    from core import (
        ContentSensitivity,apply_sensitivity_decisions,reviewed_sensitivity_proposals,
        sensitivity_health,
    )

    with TemporaryDirectory() as folder:
        root=Path(folder); defaults=root/"defaults.json"
        defaults.write_text(json.dumps({"tags":[{"display":"blood on hands","content_sensitivity":{"minimum_rating":"sensitive","content_flags":["violence"],"classification_confidence":.98,"classification_status":"reviewed"}}]}),encoding="utf-8")
        proposals=reviewed_sensitivity_proposals([defaults]); database=TagDatabase(root/"tags.json")
        conflict=database.add_known_tag("blood on hands",category="other")
        conflict.content_sensitivity=ContentSensitivity("explicit",["violence"],1.0,"reviewed")
        suggested=database.add_known_tag("possible adult tag",category="other")
        suggested.content_sensitivity=ContentSensitivity("questionable",[],.2,"suggested")
        ambiguous=database.add_known_tag("ambiguous phrase",category="other"); database.save()
        report=sensitivity_health(database.tags.values(),proposals)
        assert any(item.tag_id==conflict.id and item.code=="reviewed_default_conflict" for item in report.conflicting)
        assert any(item.tag_id==suggested.id for item in report.low_confidence)
        result=apply_sensitivity_decisions(database,[conflict.id],"use_default",proposals,backup=False)
        assert result.changed==1 and conflict.content_sensitivity.minimum_rating=="sensitive"
        result=apply_sensitivity_decisions(database,[ambiguous.id],"intentionally_unclassified",proposals,backup=False)
        assert result.changed==1
        database.load(); assert database.tags[ambiguous.id].content_sensitivity.classification_status=="intentionally_unclassified"


def test_gallery_filter_helper_keeps_blurred_ratings_in_consumer_paging():
    from core import AppSettings,ContentSensitivity
    from qt_app.content_safety import GalleryContentSafetyPolicy
    from qt_app.gallery import filter_content_paths,set_content_safety_policy

    with TemporaryDirectory() as folder:
        root=Path(folder); general=root/"general.png"; explicit=root/"explicit.png"; general.touch(); explicit.touch()
        database=TagDatabase(root/"tags.json"); adult=database.add_known_tag("adult action",category="action")
        adult.content_sensitivity=ContentSensitivity("explicit",[],1.0,"reviewed"); database.save()
        record=ImageRecord(explicit); record.annotation.sdxl_tags=["adult action"]; record.modified=True; record.save_sidecar(force=True)
        policy=GalleryContentSafetyPolicy(AppSettings(gallery_hidden_ratings=["explicit"]),database); set_content_safety_policy(policy)
        try:
            policy.rating_for(general); policy.rating_for(explicit)
            visible,hidden=filter_content_paths([general,explicit])
            assert visible==[general,explicit] and hidden==0
            assert policy.should_blur(explicit)
        finally: set_content_safety_policy(None)


def test_sensitivity_only_local_review_is_eligible_for_default_promotion():
    from core.knowledge_promotion import KnowledgePromotionService

    with TemporaryDirectory() as folder:
        app=Path(folder); defaults=app/"data/defaults"; user=app/"data/user"; defaults.mkdir(parents=True); user.mkdir(parents=True)
        default_tag={"id":"reviewed_tag","display":"reviewed tag","category":"other","content_sensitivity":{"minimum_rating":"sensitive","content_flags":[],"classification_confidence":1.0,"classification_status":"reviewed","provenance":[]}}
        local_tag=json.loads(json.dumps(default_tag)); local_tag["content_sensitivity"]["minimum_rating"]="questionable"; local_tag["content_sensitivity"]["provenance"]=[{"source":"local review"}]
        (defaults/"foundation_tags.json").write_text(json.dumps({"tags":[default_tag]}),encoding="utf-8")
        (defaults/"community_tags.json").write_text('{"tags":[]}',encoding="utf-8"); (defaults/"promoted_tags.json").write_text('{"tags":[]}',encoding="utf-8")
        (defaults/"categories.json").write_text('{"categories":[{"id":"other","name":"Other"}]}',encoding="utf-8")
        (defaults/"patterns.json").write_text('{"patterns":[]}',encoding="utf-8"); (defaults/"automation_rules.json").write_text('{"variables":{}}',encoding="utf-8")
        (user/"tags.json").write_text(json.dumps({"tags":[local_tag]}),encoding="utf-8")
        service=KnowledgePromotionService(app); candidate=next(item for item in service.candidates() if item.kind=="tag")
        assert candidate.payload["content_sensitivity"]["minimum_rating"]=="questionable"
        report=service.apply([candidate]); assert report.promoted=={"tag":1}
        promoted=json.loads((defaults/"promoted_tags.json").read_text(encoding="utf-8"))["tags"]
        assert promoted[0]["content_sensitivity"]["minimum_rating"]=="questionable"


def test_qt_bootstrap_checks_pyside_before_importing_qt():
    import subprocess
    from unittest.mock import patch
    from types import SimpleNamespace
    import qt_main

    with patch("qt_main.importlib.util.find_spec",return_value=object()):
        assert qt_main._bootstrap_qt()
    with patch("qt_main.importlib.util.find_spec",return_value=None), \
         patch("qt_main._confirm_core_install",return_value=False):
        assert not qt_main._bootstrap_qt()
    assert qt_main._is_dependency_failure(ModuleNotFoundError("missing",name="PySide6"))
    assert qt_main._is_dependency_failure(ImportError("DLL load failed while importing QtCore"))
    assert not qt_main._is_dependency_failure(ModuleNotFoundError("missing",name="local_typo"))
    native=SimpleNamespace(user32=SimpleNamespace(MessageBoxW=lambda *_:6))
    with patch("qt_main.sys.platform","win32"), patch("qt_main.ctypes.windll",native,create=True):
        assert qt_main._native_confirmation("Repair","Continue?")
        assert qt_main._native_error("Startup failed","Details")
    with patch("qt_main._ensure_pip",return_value=True), patch("qt_main.subprocess.run") as run:
        assert qt_main._install_core_packages(["example-package"])
    assert run.call_args.kwargs["creationflags"]==getattr(subprocess,"CREATE_NO_WINDOW",0)


def test_portable_runtime_contract():
    root=Path(__file__).resolve().parent
    builder=(root/"tools/Build-PortableRuntime.ps1").read_text(encoding="utf-8")
    pins=json.loads((root/"tools/runtime-pins.json").read_text(encoding="utf-8"))
    assert pins["python"]["version"]=="3.13.15"
    assert pins["python"]["sha256"]=="d1f04d990aee1253d8569e8e5104e30fa9f5fa830899f14843448872d936a2cf"
    assert pins["exiftool"]["version"]=="13.59"
    assert pins["exiftool"]["sha256"]=="44b512b25af500724ba579d0a53c8fc5851628b692dd5e5d94ae4a15c2cba9ec"
    requirements=(root/"requirements.txt").read_text(encoding="utf-8")
    assert "PySide6-Essentials>=6.10,<7" in requirements
    assert "runtime-pins.json" in builder and "requirements-runtime.lock" in builder and "--require-hashes" in builder
    assert "Get-FileHash" in builder and "exiftool.exe" in builder
    update_check=(root/"tools/Check-CoreDependencyUpdates.ps1").read_text(encoding="utf-8")
    assert "pypi.org/pypi/PySide6-Essentials/json" in update_check
    assert "python.org/ftp/python" in update_check and "exiftool.org" in update_check
    text=(root/"Start_CollectiGen.bat").read_text(encoding="utf-8")
    bundled=text.index("data\\runtime\\python\\python.exe")
    bundled_windowless=text.index("data\\runtime\\python\\pythonw.exe")
    system=text.index("where py")
    assert bundled < bundled_windowless < system
    assert 'start "" "%BUNDLED_PYTHONW%"' in text
    assert "--validate-runtime" in text and "Repair-PortableRuntime.ps1" in text
    assert text.index('if exist "%COLLECTIGEN_APP_ROOT%portable-package.json"') < system
    assert "will not install application dependencies into a system Python" in text
    assert not (root/"Start_Tag_Manager.bat").exists()
    assert not (root/"Start_Tag_Manager_Qt_Preview.bat").exists()


def test_custom_organization_profile_routes_known_and_unknown_characters():
    from core import CharacterDatabase,ImageRecord,OrganizationProfile,OrganizationRouter
    from core.organization import LEVEL_LABELS

    assert LEVEL_LABELS["series"]=="Character Source"

    with TemporaryDirectory() as folder:
        root=Path(folder); working=root/"working"; working.mkdir()
        database=CharacterDatabase(root/"characters"); database.load()
        series=database.add_series("Example: Series")
        character=database.add_character("Hero/One",series_id=series.id)
        outfit=database.add_outfit("Blue Outfit",character_ids=[character.id])
        profile=OrganizationProfile(
            levels=["rating","style","character_type"],
            use_known_character_route=True,
            known_character_levels=["rating","series","character","outfit"],
            fallback_enabled=True,
            fallback_folder="Needs Review",
        )
        known=root/"known.png"; known.write_bytes(b"x")
        record=ImageRecord(known); record.annotation.sdxl_tags=["general"]
        slot=record.annotation.add_character(character_id=character.id); slot.outfit_ids=[outfit.id]
        record.modified=True; record.save_sidecar(force=True)
        suggestion=OrganizationRouter(working,database,profile).suggest(known)
        assert suggestion.components==["general","Example- Series","Hero-One","Blue Outfit"]
        assert suggestion.destination==working.joinpath(*suggestion.components)
        assert suggestion.ready

        unknown=root/"unknown.png"; unknown.write_bytes(b"x")
        record=ImageRecord(unknown); record.annotation.sdxl_tags=["explicit"]
        record.annotation.source["character_type"]="Original character"
        record.modified=True; record.save_sidecar(force=True)
        suggestion=OrganizationRouter(working,database,profile).suggest(unknown)
        assert suggestion.components[0]=="explicit"
        assert suggestion.components[-1]=="Original character"
        assert "Needs Review" in suggestion.components


def test_workflow_state_and_move_preview_share_ready_and_fallback_decisions():
    from core import (
        AIEvidence,CharacterDatabase,ImageRecord,ImageWorkflowStateService,
        LibraryMovePlanningService,OrganizationProfile,
    )

    with TemporaryDirectory() as folder:
        root=Path(folder); working=root/"working"; working.mkdir()
        characters=CharacterDatabase(root/"characters"); characters.load()
        ready=root/"ready.png"; ready.write_bytes(b"ready")
        record=ImageRecord(ready); annotation=record.annotation
        annotation.sdxl_tags=[
            "general","1girl","solo","blue hair","green eyes","long hair",
            "black coat","standing","looking down","indoors","window","night",
            "city lights","blue lighting","anime","smile","upper body","portrait",
        ]
        annotation.global_tags={"rating":["general"],"subject_count":["1girl","solo"]}
        annotation.scene={"action":["standing","looking down"],"setting":["indoors","window","night"],"style":["anime","blue lighting"]}
        annotation.custom_groups={"appearance":["blue hair","green eyes","long hair"],"clothing":["black coat"]}
        annotation.plain_language=[
            "A woman with blue hair stands beside a window at night.",
            "She wears a black coat beneath blue city lighting.",
            "The portrait shows her looking down with a quiet smile.",
            "The indoor scene includes a window and distant city lights.",
        ]
        annotation.source["character_type"]="Original character"
        annotation.visual_style.relationship="original"; annotation.review_status="reviewed"
        record.modified=True; record.save_sidecar(force=True); record.export_caption(force=True)

        state=ImageWorkflowStateService(characters=characters).assess(ready)
        assert state.ready and state.key=="reviewed" and state.color=="green"
        assert {component.key for component in state.score_components}=={
            "authoritative_record","review_resolution",
        }
        assert state.training_export_health_state=="current"
        assert state.metadata_backup_health_state=="not_assessed"
        annotation.source["ai_analysis_runs"]={
            "tag-run":{
                "kind":"sdxl_tags","status":"complete",
                "completed_at":"2026-07-24T13:20:00+00:00",
            },
            "plain-run":{
                "kind":"plain_language","status":"complete",
                "completed_at":"2026-07-24T14:35:00+00:00",
            },
        }
        record.modified=True; record.save_sidecar(force=True)
        state=ImageWorkflowStateService(characters=characters).assess(ready)
        assert state.last_sdxl_ai_scan=="2026-07-24T13:20:00+00:00"
        assert state.last_plain_language_ai_scan=="2026-07-24T14:35:00+00:00"

        incomplete=root/"incomplete.png"; incomplete.write_bytes(b"incomplete")
        incomplete_record=ImageRecord(incomplete)
        incomplete_record.annotation.sdxl_tags=list(annotation.sdxl_tags)
        incomplete_record.annotation.global_tags=dict(annotation.global_tags)
        incomplete_record.annotation.scene=dict(annotation.scene)
        incomplete_record.annotation.custom_groups=dict(annotation.custom_groups)
        incomplete_record.annotation.source["character_type"]="Original character"
        incomplete_record.annotation.visual_style.relationship="original"
        incomplete_record.annotation.review_status="needs_review"
        incomplete_record.modified=True; incomplete_record.save_sidecar(force=True)
        incomplete_record.export_caption(force=True)
        incomplete_state=ImageWorkflowStateService(characters=characters).assess(incomplete)
        assert not incomplete_state.ready
        assert incomplete_state.label=="Description needed"
        assert any(
            issue.code=="missing_description" and issue.deduction==10.5
            for issue in incomplete_state.score_issues
        )
        assert incomplete_state.next_image_knowledge_action.startswith("Add a useful confirmed Description")

        annotation.ai_evidence=[AIEvidence(
            kind="plain_language",plain_language="A red scarf lies beside the window.",
        )]
        record.modified=True; record.save_sidecar(force=True)
        state=ImageWorkflowStateService(characters=characters).assess(ready)
        assert not state.ready and state.key=="ai"
        annotation.ai_evidence[0].decisions["plain_language"]="rejected"
        record.modified=True; record.save_sidecar(force=True)
        assert ImageWorkflowStateService(characters=characters).assess(ready).ready

        annotation.ai_evidence=[]
        annotation.source["candidate_findings"]=[{
            "kind":"description","value":"A removable watermark is visible.",
            "sources":["Metadata"],
        }]
        record.modified=True; record.save_sidecar(force=True)
        state=ImageWorkflowStateService(characters=characters).assess(ready)
        assert not state.ready and state.key=="review"
        ignored_state=ImageWorkflowStateService(
            characters=characters,
            ignored_plain_language=["A removable watermark is visible!"],
        ).assess(ready)
        assert ignored_state.ready
        annotation.source.pop("candidate_findings")
        record.modified=True; record.save_sidecar(force=True)

        profile=OrganizationProfile(levels=["rating","character_type"],use_known_character_route=False,fallback_folder="Needs Review")
        planner=LibraryMovePlanningService(working,characters,profile)
        plan=planner.preview([ready],include_metadata=False)
        assert len(plan.ready)==1 and not plan.pending
        assert plan.ready[0].destination==working/"general"/"Original character"
        assert not plan.ready[0].destination.exists()
        assert planner.is_current(plan.ready[0])

        annotation.sdxl_tags.append("short hair")
        record.modified=True; record.save_sidecar(force=True)
        conflict_plan=planner.preview([ready],include_metadata=False)
        assert not conflict_plan.ready and len(conflict_plan.pending)==1
        assert conflict_plan.pending[0].state.label=="Needs fact review"
        assert "Contrary Hair Lengths" in conflict_plan.pending[0].state.detail

        annotation.source["accepted_conflict_rules"]=["hair_length_same_character"]
        record.modified=True; record.save_sidecar(force=True)
        accepted_plan=planner.preview([ready],include_metadata=False)
        assert len(accepted_plan.ready)==1 and not accepted_plan.pending

        ready.with_suffix(".txt").write_text("changed after preview",encoding="utf-8")
        assert not planner.is_current(accepted_plan.ready[0])

        fallback=root/"fallback.png"; fallback.write_bytes(b"fallback")
        fallback_record=ImageRecord(fallback); fallback_record.annotation.sdxl_tags=["general","landscape"]
        fallback_record.annotation.plain_language=["A broad landscape stretches beneath a bright open sky."]
        fallback_record.modified=True; fallback_record.save_sidecar(force=True); fallback_record.export_caption(force=True)
        fallback_profile=OrganizationProfile(
            levels=["rating","style"],use_known_character_route=False,
            fallback_enabled=True,fallback_folder="Needs Review",
        )
        fallback_plan=LibraryMovePlanningService(working,characters,fallback_profile).preview([fallback],include_metadata=False)
        assert len(fallback_plan.pending)==1 and len(fallback_plan.fallback)==1
        assert fallback_plan.items[0].missing_levels==("Visual style",)
        assert "Needs Review" in fallback_plan.items[0].destination.parts
        assert not fallback_plan.items[0].destination.exists()


def test_generation_metadata_remains_reference_not_training_tags():
    import json
    from types import SimpleNamespace
    from unittest.mock import patch
    from core import MetadataSyncService

    payload=[{
        "Subject":["red eyes","solo"],
        "Description":"A character standing beneath red lanterns.",
        "Parameters":"blue hair, ornate dress, night\nSteps: 30, Sampler: euler, CFG scale: 7",
        "Prompt":"cinematic lighting, masterpiece",
        "ImageWidth":1024,
        "ImageHeight":768,
    }]
    completed=SimpleNamespace(stdout=json.dumps(payload))
    with patch("core.metadata_sync.subprocess.run",return_value=completed):
        result=MetadataSyncService(
            "exiftool",persistent_reads=False,
        ).read_embedded(Path("example.png"))
    assert set(result["tags"])=={"red eyes","solo"}
    assert result["plain_language"]==["A character standing beneath red lanterns."]
    assert len(result["generation_info"])==2
    assert len(result["generation_records"])==2
    parameters=result["generation_records"][0]
    assert parameters["steps"]==30
    assert parameters["sampler"]=="euler"
    assert parameters["cfg_scale"]==7.0
    assert (parameters["width"],parameters["height"])==(1024,768)
    assert (parameters["stages"][0]["width"],parameters["stages"][0]["height"])==(1024,768)
    assert "blue hair" not in result["tags"]


def test_batched_metadata_never_crosses_named_source_files():
    import json
    from types import SimpleNamespace
    from unittest.mock import patch
    from core import MetadataSyncService

    first=Path("missing.png"); second=Path("present.png")
    payload=[{"SourceFile":str(second),"Subject":["belongs to second"]}]
    completed=SimpleNamespace(stdout=json.dumps(payload),stderr="")
    with patch("core.metadata_sync.subprocess.run",return_value=completed):
        results=MetadataSyncService(
            "exiftool",persistent_reads=False,
        ).read_embedded_many([first,second])

    assert isinstance(results[first],RuntimeError)
    assert results[second]["tags"]==["belongs to second"]


def test_batched_metadata_decodes_exiftool_json_as_utf8_bytes():
    import json
    from types import SimpleNamespace
    from unittest.mock import patch
    from core import MetadataSyncService

    first=Path("first.png"); second=Path("second.png")
    payload=[
        {"SourceFile":str(first),"Description":"Café portrait — 美しい lighting"},
        {"SourceFile":str(second),"Subject":["blue hair"]},
    ]
    completed=SimpleNamespace(
        stdout=json.dumps(payload,ensure_ascii=False).encode("utf-8"),
        stderr=b"    2 image files read\n",returncode=0,
    )
    service=MetadataSyncService("exiftool",persistent_reads=False)
    with patch.object(service,"is_available",return_value=True), \
         patch("core.metadata_sync.subprocess.run",return_value=completed) as run:
        results=service.read_embedded_many([first,second])

    assert results[first]["plain_language"]==["Café portrait — 美しい lighting"]
    assert results[second]["tags"]==["blue hair"]
    assert "text" not in run.call_args.kwargs and "encoding" not in run.call_args.kwargs


def test_metadata_reads_reuse_one_persistent_exiftool_session():
    import json
    from unittest.mock import Mock,patch
    from core import MetadataSyncService

    first=Path("first.png"); second=Path("second.png")
    reader=Mock()
    reader.execute.side_effect=[
        json.dumps([{"SourceFile":str(first),"Subject":["blue hair"]}]).encode("utf-8"),
        json.dumps([{"SourceFile":str(second),"Subject":["green eyes"]}]).encode("utf-8"),
    ]
    service=MetadataSyncService("exiftool"); service._reader=reader
    with patch.object(service,"is_available",return_value=True), \
         patch("core.metadata_sync.subprocess.run") as run:
        first_result=service.read_embedded(first)
        second_result=service.read_embedded(second)

    assert first_result["tags"]==["blue hair"]
    assert second_result["tags"]==["green eyes"]
    assert reader.execute.call_count==2 and run.call_count==0
    service.close(); reader.close.assert_called_once()


def test_metadata_persistent_failure_falls_back_to_verified_one_shot_read():
    import json
    from types import SimpleNamespace
    from unittest.mock import Mock,patch
    from core import MetadataSyncService

    image=Path("recovered.png"); reader=Mock()
    reader.execute.side_effect=RuntimeError("stay-open process stopped")
    completed=SimpleNamespace(
        stdout=json.dumps([{"SourceFile":str(image),"Subject":["recovered tag"]}]).encode("utf-8"),
        stderr=b"",returncode=0,
    )
    service=MetadataSyncService("exiftool"); service._reader=reader
    with patch.object(service,"is_available",return_value=True), \
         patch("core.metadata_sync.subprocess.run",return_value=completed) as run:
        result=service.read_embedded(image)

    assert result["tags"]==["recovered tag"]
    assert run.call_count==1 and service._reader is None
    reader.close.assert_called_once_with(force=True)


def test_metadata_invalid_persistent_json_falls_back_to_one_shot_read():
    import json
    from types import SimpleNamespace
    from unittest.mock import Mock,patch
    from core import MetadataSyncService

    image=Path("recovered-json.png"); reader=Mock()
    reader.execute.return_value=b"truncated json"
    completed=SimpleNamespace(
        stdout=json.dumps([{"SourceFile":str(image),"Subject":["recovered tag"]}]).encode("utf-8"),
        stderr=b"",returncode=0,
    )
    service=MetadataSyncService("exiftool"); service._reader=reader
    with patch.object(service,"is_available",return_value=True), \
         patch("core.metadata_sync.subprocess.run",return_value=completed) as run:
        result=service.read_embedded(image)

    assert result["tags"]==["recovered tag"]
    assert run.call_count==1 and service._reader is None
    reader.close.assert_called_once_with(force=True)


def test_metadata_read_never_reports_successful_exiftool_summary_as_an_error():
    from core import MetadataSyncService

    assert MetadataSyncService._read_error_detail("64 image files read",0)==(
        "ExifTool returned no Metadata record for this image."
    )


def test_metadata_warning_dialog_distinguishes_created_authority_from_image_files():
    from types import SimpleNamespace
    from core.image_authority_initialization import ImageAuthorityInitializationIssue
    from qt_app.main_window import authority_issue_dialog

    result=SimpleNamespace(issues=[ImageAuthorityInitializationIssue(
        Path("sample.png"),"metadata_unavailable",
        "Image Knowledge was initialized, but Metadata could not be read: unavailable",
        "Refresh Metadata to retry.",blocking=False,
    )])

    title,message=authority_issue_dialog(result)
    assert title=="Some Metadata could not be read"
    assert "Image Knowledge was created or updated" in message
    assert "image files were not changed" in message
    assert "Metadata could not be read" in message and "examples: sample.png" in message


def test_repeated_metadata_warnings_are_grouped_into_one_compact_recovery():
    from types import SimpleNamespace
    from core.image_authority_initialization import ImageAuthorityInitializationIssue
    from qt_app.main_window import authority_issue_dialog

    issues=[ImageAuthorityInitializationIssue(
        Path(f"sample-{index}.png"),"metadata_unavailable",
        "Image Knowledge was initialized, but Metadata could not be read: unavailable",
        "Refresh Metadata to retry.",blocking=False,
    ) for index in range(576)]
    _,message=authority_issue_dialog(SimpleNamespace(issues=issues))

    assert "576 image(s)" in message
    assert message.count("Refresh Metadata to retry.")==1
    assert len(message)<700


def test_generation_metadata_is_structured_and_round_trips():
    from core import GenerationRecord, ImageAnnotation, parse_generation_payload

    raw=(
        "a detailed portrait <lora:detail_slider:0.7>\n"
        "Negative prompt: blurry, malformed\n"
        "Steps: 30, Sampler: DPM++ 3M SDE, Schedule type: Exponential, CFG scale: 3, "
        "Seed: 1860515741, Size: 2572x1447, Model hash: b06367b8b8, Model: SteelMix_v11, "
        "Denoising strength: 0.4, ADetailer model: face_yolov8n.pt"
    )
    record=parse_generation_payload(raw,source_field="Parameters")
    assert record.positive_prompt.startswith("a detailed portrait")
    assert record.negative_prompt=="blurry, malformed"
    assert record.steps==30 and record.seed==1860515741
    assert record.sampler=="DPM++ 3M SDE" and record.scheduler=="Exponential"
    assert record.cfg_scale==3.0 and (record.width,record.height)==(2572,1447)
    assert record.model=="SteelMix_v11" and record.model_hash=="b06367b8b8"
    assert record.denoising_strength==0.4
    assert record.loras==[{"name":"detail_slider","weight":0.7}]
    assert record.extras["ADetailer model"]=="face_yolov8n.pt"

    annotation=ImageAnnotation("example.png")
    assert annotation.add_generation_record(record)
    assert not annotation.add_generation_record(GenerationRecord.from_dict(record.to_dict()))
    restored=ImageAnnotation.from_dict(annotation.to_dict(),"example.png")
    assert restored.generation_records[0].raw==raw
    assert restored.generation_records[0].model=="SteelMix_v11"


def test_swarm_generation_metadata_keeps_generator_specific_values():
    from core import parse_generation_payload

    raw={"sui_image_params":{
        "prompt":"a fox in a forest", "negativeprompt":"blurry", "model":"example.safetensors",
        "sampler":"dpmpp_2m", "scheduler":"karras", "seed":42, "steps":24,
        "cfgscale":5.5, "width":1024, "height":768,
        "loras":["detail","style"], "loraweights":[0.7,1.0], "personalnote":"keep me",
    }}
    record=parse_generation_payload(raw,source_field="Comment")
    assert record.format=="swarmui"
    assert record.positive_prompt=="a fox in a forest" and record.negative_prompt=="blurry"
    assert record.model=="example.safetensors" and record.cfg_scale==5.5
    assert record.loras[0]=={"name":"detail","weight":0.7}
    assert any(key.endswith("personalnote") for key in record.extras)


def test_raw_generation_metadata_display_does_not_change_storage():
    from core import ImageAnnotation, format_raw_generation_payload, parse_generation_payload

    raw_text="prompt with  double spaces\r\nSteps: 20, Sampler: Euler a, Seed: 7"
    record=parse_generation_payload(raw_text,source_field="Parameters")
    assert format_raw_generation_payload(record.raw)==raw_text
    raw_json={"sui_image_params":{"prompt":"a fox","seed":7},"custom":[1,{"keep":True}]}
    record=parse_generation_payload(raw_json,source_field="Comment")
    rendered=format_raw_generation_payload(record.raw)
    assert json.loads(rendered)==raw_json
    assert record.raw is raw_json
    annotation=ImageAnnotation("example.png",generation_records=[record])
    annotation.sdxl_tags=["fox","forest"]
    restored=ImageAnnotation.from_dict(annotation.to_dict(),"example.png")
    assert restored.generation_records[0].raw==raw_json


def test_qt_migration_contract():
    from qt_app.migration_audit import FEATURES,NATIVE,RETIRED,is_complete,validate

    problems=validate(Path(__file__).resolve().parent)
    assert not problems,"\n".join(problems)
    active=[feature for feature in FEATURES if feature.status!=RETIRED]
    assert active
    assert any(feature.status==NATIVE for feature in active)
    assert all(feature.status==NATIVE for feature in active)
    assert is_complete()


def test_file_group_moves_are_durably_undoable():
    with TemporaryDirectory() as folder:
        root=Path(folder); source=root/"incoming"; destination=root/"library"/"general"
        source.mkdir(parents=True)
        image=source/"sample.png"
        for path,value in (
            (image,b"image"),
            (image.with_suffix(".txt"),b"tags"),
            (image.with_suffix(".tags.json"),b"{}"),
            (image.with_suffix(".xmp"),b"metadata"),
        ):
            path.write_bytes(value)
        history=root/"user"/"move_history.json"
        service=MoveHistoryService(history)
        record=service.move(image,destination,reason="test organization")
        assert len(record.files)==4
        assert not image.exists() and (destination/"sample.png").exists()
        assert service.can_undo()

        reloaded=MoveHistoryService(history)
        restored=reloaded.undo_last()
        assert restored.undone
        assert image.exists() and image.with_suffix(".txt").exists()
        assert image.with_suffix(".tags.json").exists() and image.with_suffix(".xmp").exists()
        assert not reloaded.can_undo()


def test_problem_image_can_restore_its_specific_move():
    with TemporaryDirectory() as folder:
        root=Path(folder); incoming=root/"incoming"; problems=root/"problems"; incoming.mkdir(); problems.mkdir()
        first=incoming/"first.png"; second=incoming/"second.png"
        first.write_bytes(b"first"); first.with_suffix(".txt").write_text("first",encoding="utf-8")
        second.write_bytes(b"second")
        service=MoveHistoryService(root/"history.json")
        service.move(first,problems,relative_to=incoming,reason="send incoming image to Problems")
        service.move(second,problems,relative_to=incoming,reason="send incoming image to Problems")
        moved_first=problems/"first.png"; moved_second=problems/"second.png"
        record=service.record_for_path(moved_first)
        assert record is not None and record.reason=="send incoming image to Problems"
        restored=service.restore_path(moved_first)
        assert restored.undone and first.exists() and first.with_suffix(".txt").exists()
        assert moved_second.exists() and service.record_for_path(moved_second) is not None
        assert service.record_for_path(moved_first) is None


def test_new_vocabulary_can_be_acknowledged_before_deeper_review():
    from types import SimpleNamespace
    from core import (
        AutomationEngine,AutomationRuleRepository,DiscoveryRegistry,FoundationKnowledge,NewVocabularyItem,
        PatternRegistry,SuggestionEngine,VocabularyIntakeService,
    )

    with TemporaryDirectory() as folder:
        root=Path(folder); user=root/"user"
        knowledge=TagDatabase(user/"tags.json")
        reviews=ReviewTaskDatabase(user/"tasks.json")
        discovery=DiscoveryRegistry(user/"discovered.json")
        app_root=Path(__file__).resolve().parent
        patterns=PatternRegistry(app_root/"data/defaults/patterns.json",user/"patterns.json")
        engine=SuggestionEngine(
            FoundationKnowledge(app_root/"data/defaults/modifiers.json",app_root/"data/defaults/concepts.json"),
            patterns,knowledge,
        )
        default_rules=root/"default_rules.json"
        default_rules.write_text(json.dumps({
            "variables":{},"merge_rules":[],"wildcard_rules":[],"combine_rules":[],
            "ignore_rules":[],"disabled_rules":[],"variable_overrides":{},
        }),encoding="utf-8")
        automation=AutomationRuleRepository(default_rules,user/"automation_rules.json")
        service=VocabularyIntakeService(knowledge,reviews,discovery,engine,automation)
        records=[SimpleNamespace(path=str(root/"one.png"),tags=["blue hair","solo"])]
        found=service.find_new(
            {"blue hair":7,"solo":3,"her expression is confident and smiling":9},records,
            tag_sources={
                "blue hair":{"TXT caption","Image metadata"},
                "her expression is confident and smiling":{"Image metadata"},
            },
        )
        assert [item.tag for item in found]==["blue hair","solo"]
        assert found[0].example_image.endswith("one.png")
        assert set(found[0].sources)=={"TXT caption","Image metadata"}
        accepted=service.acknowledge(found[:1])
        assert accepted==["blue hair"]
        assert knowledge.find("blue hair") is not None
        assert knowledge.find("blue hair").category==found[0].suggested_category
        task=reviews.find_by_source_key("new_tag:blue hair")
        assert task is not None and task.status=="pending"
        assert task.details["acknowledged"] is True
        assert [item.tag for item in service.find_new({"blue hair":7,"solo":3},records)]==["solo"]
        restarted_knowledge=TagDatabase(user/"tags.json")
        restarted_reviews=ReviewTaskDatabase(user/"tasks.json")
        restarted=VocabularyIntakeService(
            restarted_knowledge,restarted_reviews,DiscoveryRegistry(user/"discovered.json"),
            engine,AutomationRuleRepository(default_rules,user/"automation_rules.json"),
        )
        assert [item.tag for item in restarted.find_new({" BLUE   HAIR ":7,"solo":3},records)]==["solo"]
        assert sum(
            task.source_key=="new_tag:blue hair" for task in restarted_reviews.tasks.values()
        )==1

        animal_ears=knowledge.add_known_tag("animal ears",category="appearance")
        knowledge.save()
        aliased=service.alias([NewVocabularyItem(
            "kemonomimi",2,sources=("TXT caption","Image metadata"),
            alias_target_id=animal_ears.id,
        )])
        assert aliased==["kemonomimi"]
        assert knowledge.find("KEMONOMIMI").id==animal_ears.id
        reloaded_aliases=TagDatabase(user/"tags.json")
        from core.tag_alias_relationships import TagAliasRelationshipService
        TagAliasRelationshipService(
            reloaded_aliases,
            default_path=service.default_relationships_path,
            user_path=service.user_relationships_path,
        )
        assert reloaded_aliases.find("kemonomimi").id==animal_ears.id
        canonicalized=AutomationEngine({
            "variables":{},"merge_rules":[],"wildcard_rules":[],
            "combine_rules":[],"ignore_rules":[],
        },knowledge).apply_to_tags(["kemonomimi"])[0]
        assert canonicalized==["animal ears"]

        ignored=service.ignore([NewVocabularyItem("side lighting",4)])
        assert ignored==["side lighting"] and knowledge.find("side lighting") is None
        restarted_automation=AutomationRuleRepository(default_rules,user/"automation_rules.json")
        restarted_engine=AutomationEngine(restarted_automation.combined())
        assert restarted_engine.is_evidence_rejected("SIDE LIGHTING")
        assert not restarted_engine.is_redundant_addition([],"SIDE LIGHTING")
        assert restarted_automation.user.data["ignore_rules"][0]["source"]=="library_vocabulary_intake"
        ignored_restart=VocabularyIntakeService(
            TagDatabase(user/"tags.json"),ReviewTaskDatabase(user/"tasks.json"),
            DiscoveryRegistry(user/"discovered.json"),engine,restarted_automation,
        )
        assert ignored_restart.find_new({" SIDE   LIGHTING ":4},records)==[]
        restarted_automation.delete_rule("User","ignore_rules",0)
        reversed_service=VocabularyIntakeService(
            TagDatabase(user/"tags.json"),ReviewTaskDatabase(user/"tasks.json"),
            DiscoveryRegistry(user/"discovered.json"),engine,
            AutomationRuleRepository(default_rules,user/"automation_rules.json"),
        )
        assert [item.tag for item in reversed_service.find_new({"side lighting":4},records)]==["side lighting"]

        reviews.tasks.pop(task.id); reviews._source_lookup.pop("new_tag:blue hair"); reviews.save()
        repair_service=VocabularyIntakeService(
            TagDatabase(user/"tags.json"),ReviewTaskDatabase(user/"tasks.json"),
            DiscoveryRegistry(user/"discovered.json"),engine,
            AutomationRuleRepository(default_rules,user/"automation_rules.json"),
        )
        assert repair_service.repair_acknowledged({"blue hair":7})==["blue hair"]
        assert repair_service.repair_acknowledged({"blue hair":7})==[]
        reviews.load()
        progress=[]
        bulk=[NewVocabularyItem(f"bulk tag {index}",index+1) for index in range(1200)]
        assert len(service.acknowledge(bulk,checkpoint_size=200,progress=lambda done,total:progress.append((done,total))))==1200
        reloaded=TagDatabase(user/"tags.json")
        assert len(reloaded.tags)==1202 and reloaded.find("bulk tag 1199") is not None
        assert progress[-1]==(1200,1200)
        assert service.acknowledge(bulk)==[]


def test_vocabulary_dialog_acceptance_uses_the_qdialog_class_result():
    from PySide6.QtWidgets import QDialog
    from qt_app.main_window import _dialog_accepted

    class ResultOnlyDialog:
        def __init__(self, result):
            self.result=result

        def exec(self):
            return self.result

    # PySide6 exposes Accepted on QDialog, not on dialog instances. The stub
    # intentionally has no Accepted attribute so the live startup path cannot
    # regress to a silent post-dialog AttributeError.
    assert _dialog_accepted(ResultOnlyDialog(QDialog.Accepted))
    assert not _dialog_accepted(ResultOnlyDialog(QDialog.Rejected))


def test_system_knowledge_priority_is_deterministic_contextual_and_migratable():
    from core import ContentSensitivity,ImageAnnotation,ORDER_GROUP_DEFAULT_PRIORITY,ORDER_GROUPS

    with TemporaryDirectory() as folder:
        root=Path(folder); path=root/"tags.json"
        path.write_text(json.dumps({"schema_version":3,"tags":[
            {"id":"legacy_style","display":"anime","category":"style","aliases":[]},
        ]}),encoding="utf-8")
        knowledge=TagDatabase(path)
        assert knowledge.find("anime").ordering.group=="image_style"
        assert knowledge.find("anime").ordering.reviewed is False

        def add(name,category,aliases=()):
            record=knowledge.add_known_tag(name,category=category); record.aliases=list(aliases); return record

        general=add("general","rating",["safe_rating"])
        count=add("2girls","image_subject_count")
        alpha=add("Alpha","character_identity"); series_a=add("Series A","copyright_series")
        zeta=add("Zeta","character_identity"); series_z=add("Series Z","copyright_series")
        blue=add("blue eyes","appearance_eyes_color",["blue_eyes"]); blue.ordering.priority=25; blue.ordering.reviewed=True
        add("green eyes","appearance_eyes_color")
        add("red dress","clothing_dresses")
        running=add("running","action"); running.content_sensitivity=ContentSensitivity("explicit",["example"],1.0,"reviewed")
        add("forest","scene_location"); misc=add("miscellaneous","other")
        knowledge._rebuild_lookup(); knowledge.save(); knowledge=TagDatabase(path)
        saved_payload=json.loads(path.read_text(encoding="utf-8"))
        assert saved_payload["schema_version"]==TagDatabase.SCHEMA_VERSION
        assert saved_payload["removed_tag_ids"]==[]
        assert running.ordering.group=="action"
        assert general.ordering.group=="rating"
        assert general.ordering.priority==900 and count.ordering.priority==700
        assert ORDER_GROUP_DEFAULT_PRIORITY["other"]==100
        assert tuple(ORDER_GROUPS)==("rating","image_style","subject_count","identity","subject_traits","outfit","action","scene","other")

        characters=CharacterDatabase(root/"people")
        first_series=characters.add_series("Series A"); second_series=characters.add_series("Series Z")
        first=characters.add_character("Alpha",series_id=first_series.id); second=characters.add_character("Zeta",series_id=second_series.id)
        annotation=ImageAnnotation("multi.png")
        annotation.global_tags["rating"]=["safe_rating"]
        annotation.global_tags["style"]=["anime"]
        annotation.global_tags["subject_count"]=["2girls"]
        first_slot=annotation.add_character(character_id=first.id); first_slot.tags["appearance"]=["blue_eyes"]; first_slot.tags["clothing"]=["red dress"]; first_slot.tags["actions"]=["running"]
        second_slot=annotation.add_character(character_id=second.id); second_slot.tags["appearance"]=["green eyes"]
        annotation.scene["location"]=["forest"]
        annotation.sdxl_tags=["miscellaneous","blue eyes"]
        ordered=ExportProfile(include_plain_language=False).render(annotation,characters,knowledge).split(", ")
        assert ordered==[
            "general","anime","2girls","Alpha","Series A","Series Z","Zeta",
            "green eyes","blue eyes","red dress","running","forest","miscellaneous",
        ]
        assert ordered.count("blue eyes")==1

        annotation.export_excluded=["blue_eyes"]
        assert "blue eyes" not in ExportProfile(include_plain_language=False).render(annotation,characters,knowledge)
        annotation.export_excluded=[]
        preserved=ExportProfile(include_plain_language=False,apply_system_ordering=False).render(annotation,characters,knowledge).split(", ")
        assert preserved[:3]==["2girls","anime","general"]

        misc=knowledge.find("miscellaneous"); misc.ordering.group="scene"; misc.ordering.priority=1000; misc.ordering.reviewed=True
        overridden=ExportProfile(include_plain_language=False).render(annotation,characters,knowledge).split(", ")
        assert overridden.index("miscellaneous")<overridden.index("forest")
        first_unknown=ImageAnnotation("one.png",sdxl_tags=["zebra","apple"])
        second_unknown=ImageAnnotation("two.png",sdxl_tags=["apple","zebra"])
        assert ExportProfile(include_plain_language=False).render(first_unknown,None,knowledge)==ExportProfile(include_plain_language=False).render(second_unknown,None,knowledge)=="apple, zebra"


def test_category_ordering_inherits_and_caption_editors_apply_it_automatically():
    from core import CategoryRegistry,ImageAnnotation,ImageQuestionService,ORDER_GROUPS,TagEditService,default_order_group

    with TemporaryDirectory() as folder:
        root=Path(folder); defaults=root/"default_categories.json"; users=root/"user_categories.json"
        defaults.write_text(json.dumps({"schema_version":2,"categories":[
            {"id":"clothing","name":"Clothing","ordering":{"group":"outfit","priority":400,"reviewed":True}},
            {"id":"rating","name":"Rating","ordering":{"group":"rating","priority":900,"reviewed":True}},
        ]}),encoding="utf-8")
        categories=CategoryRegistry(defaults,users)
        child=categories.add("Hair accessories",parent_id="clothing",color="#1a2b3c")
        assert categories.effective_ordering(child.id)==("outfit",400,True,"clothing")
        assert child.color=="#1A2B3C" and child.color_policy=="own"
        top=categories.add("Camera metadata")
        assert categories.effective_ordering(top.id)==("other",100,False,top.id)
        categories.update(top.id,name=top.name,parent_id=None,ordering_group="image_style",ordering_priority=750,ordering_reviewed=True)
        assert categories.effective_ordering(top.id)==("image_style",750,True,top.id)
        saved_categories=json.loads(users.read_text(encoding="utf-8"))
        assert saved_categories["schema_version"]==CategoryRegistry.SCHEMA_VERSION
        assert CategoryRegistry(defaults,users).get(child.id).color=="#1A2B3C"

        shipped=CategoryRegistry(
            Path(__file__).parent/"data"/"defaults"/"categories.json",
            root/"shipped_user_categories.json",
        )
        assert all(shipped.effective_ordering(record.id)[0] in ORDER_GROUPS for record in shipped.categories.values())
        assert shipped.effective_ordering("clothing_tops")==("outfit",400,True,"clothing")
        assert shipped.effective_ordering("image_subject_count")==("subject_count",700,True,"image_subject_count")
        assert default_order_group("subject_occupation")==default_order_group("subject_relationship")=="subject_traits"

        knowledge=TagDatabase(root/"tags.json")
        knowledge.apply_category_ordering(categories)
        knowledge.add_known_tag("general",category="rating")
        accessory=knowledge.add_known_tag("hair ribbon",category=child.id)
        knowledge.save()
        assert accessory.ordering.group=="outfit" and accessory.ordering.priority==400

        image=root/"edit.png"; image.write_bytes(b"image")
        record=ImageRecord(image); record.annotation=ImageAnnotation(image.name,sdxl_tags=["hair ribbon"]); record.modified=True; record.save_sidecar(force=True)
        TagEditService(root/"history.json",knowledge).apply(image,add=["general"])
        assert image.with_suffix(".txt").read_text(encoding="utf-8").startswith("general, hair ribbon")
        ImageQuestionService.apply(image,{"action":"add_sdxl_tags","values":["general"]},knowledge)
        assert image.with_suffix(".txt").read_text(encoding="utf-8").startswith("general, hair ribbon")


if __name__ == "__main__":
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as temp:
        test_v040_suggestions(Path(temp))
    test_v050_services()
    test_user_data_consolidation()
    test_folder_organization_audit()
    test_tag_edits_preserve_plain_language()
    test_image_evidence_combines_sources()
    test_character_reference_search()
    test_image_question_applies_only_confirmed_data()
    test_image_questions_queue_without_reopening_resolved_decisions()
    test_image_attention_ranking()
    test_ai_evidence_is_separate_and_rejections_are_remembered()
    test_app_state_owns_shared_services()
    test_destination_suggestion_uses_confirmed_structure()
    test_evidence_resolver_combines_agreement_and_flags_conflicts()
    test_mixed_caption_does_not_treat_medium_tags_as_prose()
    test_dataset_index_reuses_only_unchanged_records()
    test_dataset_manager_restores_saved_snapshot_without_rescanning()
    test_capability_surface_is_preserved()
    test_review_related_pattern_scan_skips_expensive_similarity_work()
    test_ingest_batch_keeps_metadata_unconfirmed_until_requested()
    test_new_txt_and_metadata_are_cached_without_becoming_authoritative()
    test_assessed_txt_candidates_are_cached_and_source_attributed()
    test_candidate_cache_deduplicates_sources_and_obeys_rejection_rules()
    test_smart_completion_prioritizes_safe_txt_preparation()
    test_background_jobs_report_completion()
    test_ai_settings_round_trip_and_grounded_caption_prompt()
    test_outfits_are_reusable_character_knowledge()
    test_training_readiness_uses_one_shared_definition()
    test_ai_reconciliation_collapses_known_aliases_and_existing_tags()
    test_contextual_conflicts_respect_character_ownership()
    test_knowledge_curator_preserves_user_choices_and_adds_structure()
    test_missing_tag_search_exceptions_are_scoped_and_resettable()
    test_image_exception_inventory_can_be_forgotten_selectively()
    test_dependency_inventory_is_capability_based_and_model_aware()
    test_automation_preview_checkpoint_restore_and_stale_guard()
    test_automation_preview_supports_independent_rule_decisions()
    test_automation_defaults_are_layered_and_legacy_intent_is_curated()
    test_shipped_automation_defaults_support_clean_and_upgraded_profiles()
    test_legacy_ui_cleanup_contract()
    test_gallery_safety_policy_blurs_only_above_user_level()
    test_qt_bootstrap_checks_pyside_before_importing_qt()
    test_portable_runtime_contract()
    test_custom_organization_profile_routes_known_and_unknown_characters()
    test_generation_metadata_remains_reference_not_training_tags()
    test_generation_metadata_is_structured_and_round_trips()
    test_swarm_generation_metadata_keeps_generator_specific_values()
    test_raw_generation_metadata_display_does_not_change_storage()
    test_file_group_moves_are_durably_undoable()
    test_problem_image_can_restore_its_specific_move()
    test_new_vocabulary_can_be_acknowledged_before_deeper_review()
    test_vocabulary_dialog_acceptance_uses_the_qdialog_class_result()
    test_system_knowledge_priority_is_deterministic_contextual_and_migratable()
    test_category_ordering_inherits_and_caption_editors_apply_it_automatically()
    test_qt_migration_contract()
    print("Extended v0.4-v0.6 tests passed.")
