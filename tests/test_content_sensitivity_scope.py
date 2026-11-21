from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from core import TagDatabase,sensitivity_dependency_groups
from core.category_registry import CategoryRecord,CategoryRegistry
from core.knowledge_relationships import (
    IDENTITY_ALIAS,KnowledgeRelationship,RelationshipEndpoint,
)
from core.relationship_store import RelationshipStore
from core.tag_alias_relationships import TagAliasRelationshipService


def _categories():
    registry=CategoryRegistry.__new__(CategoryRegistry)
    registry.categories={
        "root":CategoryRecord(id="root",name="Root"),
        "child":CategoryRecord(id="child",name="Child",parent_id="root"),
        "grandchild":CategoryRecord(id="grandchild",name="Grandchild",parent_id="child"),
        "sibling":CategoryRecord(id="sibling",name="Sibling"),
    }
    return registry


def test_sensitivity_dependency_groups_resolve_direct_redirect_and_old_identity(tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json")
    direct=knowledge.add_known_tag("Blue Hair",category="sibling")
    direct.aliases=["Azure Hair"]
    knowledge.merged_tag_ids["retired_blue_hair"]=direct.id
    knowledge._rebuild_lookup()

    groups=sensitivity_dependency_groups(
        knowledge,_categories(),tag_ids=("retired_blue_hair",),
        identity_groups=(("Former Name","former_name"),),
    )

    assert set(groups)=={
        ("azure hair","blue hair"),
        ("former name",),
    }


def test_sensitivity_dependency_groups_include_only_selected_category_subtree(tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json")
    root=knowledge.add_known_tag("Root Tag",category="root")
    child=knowledge.add_known_tag("Child Tag",category="child")
    grandchild=knowledge.add_known_tag("Grandchild Tag",category="grandchild")
    sibling=knowledge.add_known_tag("Sibling Tag",category="sibling")

    groups=sensitivity_dependency_groups(
        knowledge,_categories(),category_ids=("child",),
    )

    assert set(groups)=={("child tag",),("grandchild tag",)}
    assert (root.display.casefold(),) not in groups
    assert (sibling.display.casefold(),) not in groups


def test_sensitivity_scope_uses_effective_alias_authority(tmp_path):
    knowledge=TagDatabase(tmp_path/"user"/"tags.json")
    record=knowledge.add_known_tag("Blue Hair",category="sibling")
    record.aliases=["Retired Hair"]; knowledge.save()
    default=tmp_path/"defaults"/"relationships.json"
    user=tmp_path/"user"/"relationships.json"
    default.parent.mkdir(parents=True)
    RelationshipStore(default).save_verified()
    store=RelationshipStore(user)
    store.replace((
        KnowledgeRelationship(
            id="alias.retired",kind=IDENTITY_ALIAS,disabled=True,
            endpoints=(
                RelationshipEndpoint("alias_text","retired hair","Retired Hair"),
                RelationshipEndpoint("tag",record.id,record.display),
            ),
        ),
        KnowledgeRelationship(
            id="alias.current",kind=IDENTITY_ALIAS,
            endpoints=(
                RelationshipEndpoint("alias_text","current hair","Current Hair"),
                RelationshipEndpoint("tag",record.id,record.display),
            ),
        ),
    )); store.save_verified()
    TagAliasRelationshipService(knowledge,default_path=default,user_path=user)

    groups=sensitivity_dependency_groups(
        knowledge,_categories(),tag_ids=(record.id,),
    )

    assert groups==(("blue hair","current hair"),)


def test_unrelated_knowledge_reload_preserves_content_rating_cache():
    from qt_app.main_window import TagManagerWindow

    policy=Mock(); policy.categories=Mock()
    shell=SimpleNamespace(
        state=SimpleNamespace(knowledge=Mock()),content_safety=policy,
        dataset_page=SimpleNamespace(categories=Mock()),
        findChildren=Mock(return_value=[]),
        _refresh_protected_previews=Mock(),_update_recommended=Mock(),
    )

    TagManagerWindow.knowledge_data_changed(shell,invalidate_ratings=False)

    shell.state.knowledge.load.assert_called_once_with()
    policy.categories.load.assert_called_once_with()
    shell.dataset_page.categories.load.assert_called_once_with()
    policy.clear_cache.assert_not_called()
    shell._refresh_protected_previews.assert_not_called()


def test_sensitivity_scope_requests_only_matching_paths_for_reclassification(tmp_path):
    from qt_app.main_window import TagManagerWindow

    task=object(); first=tmp_path/"first.png"; second=tmp_path/"second.png"
    shell=SimpleNamespace(
        _content_sensitivity_scope_task=task,content_safety=Mock(),
        request_content_safety=Mock(),_refresh_content_safety_views=Mock(),
        _schedule_pending_content_sensitivity_refresh=Mock(),
    )

    TagManagerWindow._content_sensitivity_scope_complete(
        shell,task,(str(first),str(first),str(second)),
    )

    paths=(Path(first),Path(second))
    shell.content_safety.invalidate.assert_called_once_with(paths)
    shell.request_content_safety.assert_called_once_with(paths,force=True)
    shell._refresh_content_safety_views.assert_called_once_with(paths)


def test_repeated_sensitivity_edits_coalesce_before_background_lookup(monkeypatch):
    import qt_app.main_window as module
    from qt_app.main_window import TagManagerWindow

    callbacks=[]
    monkeypatch.setattr(
        module,"QTimer",SimpleNamespace(
            singleShot=lambda _delay,callback:callbacks.append(callback)
        ),
    )
    shell=SimpleNamespace(
        _pending_content_sensitivity_tag_ids=set(),
        _pending_content_sensitivity_category_ids=set(),
        _pending_content_sensitivity_identity_groups=set(),
        _content_sensitivity_scope_task=None,
        _content_sensitivity_refresh_scheduled=False,
        state=SimpleNamespace(jobs=SimpleNamespace(shutting_down=False)),
        _resume_content_sensitivity_refresh=Mock(),
    )

    TagManagerWindow.queue_content_sensitivity_refresh(
        shell,{"tag_ids":("first",),"identity_groups":(("Old Name",),)},
    )
    TagManagerWindow.queue_content_sensitivity_refresh(
        shell,{"tag_ids":("second","first"),"category_ids":("category",)},
    )

    assert len(callbacks)==1
    assert shell._pending_content_sensitivity_tag_ids=={"first","second"}
    assert shell._pending_content_sensitivity_category_ids=={"category"}
    assert shell._pending_content_sensitivity_identity_groups=={("Old Name",)}


def test_knowledge_safe_fix_emits_only_reviewed_sensitivity_tag_scope():
    from qt_app.system_knowledge_maintenance_widget import (
        SystemKnowledgeMaintenanceWidget,
    )

    report=SimpleNamespace(
        changes=(),discoveries_reconciled=0,
        sensitivity_change_ids=["first","second"],
        backup=Path("verified-recovery"),
    )
    shell=SimpleNamespace(
        state=SimpleNamespace(
            finish_long_operation=Mock(),knowledge=Mock(),events=Mock(),
        ),
        _task=object(),_report=object(),
        _shutdown_requested=False,
        _set_busy=Mock(),status=Mock(),
        _notify_background_work_finished=Mock(),
        background_work_finished=SimpleNamespace(emit=Mock()),
        knowledge_changed=SimpleNamespace(emit=Mock()),
        content_sensitivity_changed=SimpleNamespace(emit=Mock()),
    )

    SystemKnowledgeMaintenanceWidget._apply_ready(shell,report)

    shell.knowledge_changed.emit.assert_called_once_with()
    shell.content_sensitivity_changed.emit.assert_called_once_with({
        "tag_ids":("first","second"),
    })
