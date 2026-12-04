from __future__ import annotations

import json
import time
from types import SimpleNamespace

import pytest

from PySide6.QtCore import QItemSelectionModel

from core import CategoryRegistry,CategoryWorkspaceSession,TagDatabase


def test_retired_image_choices_require_selection_and_leave_global_state_unchanged(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from core import TagRecord
    from core.confirmed_tag_identity import ConfirmedTagIdentityEntry
    from qt_app.tag_identity_review import RetiredImageTagDialog

    app=QApplication.instance() or QApplication([])
    knowledge,old_id=_removed_knowledge(tmp_path)
    target=knowledge.add_known_tag("yellow shoes",category="uncategorized")
    retired=TagRecord(old_id,"retired exact tag",extras={"retirement_guidance":{
        "schema_version":1,"reviewed":True,"reason":"Shipped reason",
        "alternatives":[{"label":"yellow shoes","tag_id":target.id},{"label":"yellow boots","tag_id":""}],
    }})
    entry=ConfirmedTagIdentityEntry("retired exact tag","retired exact tag","tombstone",stable_id=old_id)
    before=knowledge.path.read_bytes()
    dialog=RetiredImageTagDialog(knowledge,None,entry,recovery_record=retired)
    assert dialog.reason.toPlainText()=="Recorded removal: Deliberate vocabulary cleanup\nReviewed retirement: Shipped reason"
    assert not dialog.replace_button.isEnabled()
    assert dialog.choices.topLevelItem(1).data(0,Qt.UserRole)==""
    dialog.choices.topLevelItem(0).setCheckState(0,Qt.Checked)
    assert dialog.replace_button.isEnabled()
    dialog.replace_button.click()
    assert dialog.action=="replace" and dialog.replacement_ids==(target.id,)
    assert knowledge.path.read_bytes()==before and old_id in knowledge.removed_tag_ids

    dialog=RetiredImageTagDialog(knowledge,None,entry,recovery_record=None)
    assert not dialog.restore_button.isEnabled()
    dialog.reject()
    assert dialog.action=="" and knowledge.path.read_bytes()==before
    app.processEvents()


def test_retired_image_picker_uses_explicit_creation_boundary(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication,QDialog
    from core import TagRecord
    from core.confirmed_tag_identity import ConfirmedTagIdentityEntry
    from qt_app.tag_identity_review import RetiredImageTagDialog

    app=QApplication.instance() or QApplication([])
    knowledge,old_id=_removed_knowledge(tmp_path)
    target=knowledge.add_known_tag("yellow shoes",category="uncategorized")
    entry=ConfirmedTagIdentityEntry("old","old","tombstone",stable_id=old_id)
    retired=TagRecord(old_id,"old")
    seen={}
    class Picker:
        def __init__(self,*_args,**kwargs):
            seen.update(kwargs)
            self.search=SimpleNamespace(setText=lambda value:seen.update(search=value))
        def exec(self):return QDialog.Accepted
        def selected_tag_id(self):return target.id
    monkeypatch.setattr("qt_app.tag_relationship_editor.TagReferencePickerDialog",Picker)
    dialog=RetiredImageTagDialog(knowledge,None,entry,recovery_record=retired)
    dialog._add_choice("","yellow shoes")
    dialog.choices.setCurrentItem(dialog.choices.topLevelItem(0))
    dialog._choose_replacement()
    assert seen["allow_identity_creation"] is True
    assert seen["exclude_ids"]==(old_id,)
    assert seen["search"]=="yellow shoes"
    assert dialog.choices.topLevelItemCount()==1
    assert dialog.choices.topLevelItem(0).checkState(0)==Qt.Checked
    assert dialog.replacement_ids==(target.id,)
    assert old_id in knowledge.removed_tag_ids
    dialog.reject(); app.processEvents()


def _removed_knowledge(tmp_path):
    root=tmp_path/"app"; defaults=root/"data"/"defaults"; user=root/"data"/"user"
    defaults.mkdir(parents=True); user.mkdir(parents=True)
    (defaults/"categories.json").write_text(json.dumps({
        "schema_version":5,
        "categories":[{"id":"uncategorized","name":"Uncategorized"}],
    }),encoding="utf-8")
    (defaults/"relationships.json").write_text(json.dumps({
        "schema_version":1,"relationships":[],
    }),encoding="utf-8")
    categories=CategoryRegistry(defaults/"categories.json",user/"categories.json")
    knowledge=TagDatabase(user/"tags.json"); knowledge.apply_category_ordering(categories)
    record=knowledge.add_known_tag("retired exact tag",category="uncategorized")
    record.aliases=["retired alias"]; record.notes="Complete reviewed record"
    knowledge.save()
    removal=CategoryWorkspaceSession(knowledge,categories)
    removal.remove_tags((record.id,),reason="Deliberate vocabulary cleanup")
    removal.save()
    return knowledge,record.id


def test_removed_vocabulary_dialog_searches_details_and_restores(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app import tag_identity_review as module

    app=QApplication.instance() or QApplication([])
    knowledge,stable_id=_removed_knowledge(tmp_path)
    monkeypatch.setattr(
        module,"confirm_removed_identity_restoration",
        lambda *_args,**_kwargs:True,
    )
    dialog=module.RemovedVocabularyDialog(knowledge)
    dialog.show(); app.processEvents()

    assert dialog.model.total_count==1
    assert dialog.model.loaded_count==1
    assert dialog.model.index(0,0).data()=="retired exact tag"
    dialog.search.setText("retired alias"); app.processEvents()
    assert dialog.model.total_count==1
    index=dialog.model.index(0,0)
    dialog.table.selectionModel().select(
        index,QItemSelectionModel.Select|QItemSelectionModel.Rows,
    )
    app.processEvents()
    assert "Deliberate vocabulary cleanup" in dialog.details.text()
    assert "Archived full record" in dialog.details.text()
    assert dialog.restore_button.isEnabled()
    restored=[]; dialog.restored.connect(lambda values:restored.extend(values))

    dialog._restore(); app.processEvents()

    assert stable_id in restored
    assert knowledge.find("retired alias").id==stable_id
    assert dialog.model.total_count==0
    dialog.close()


def test_removed_vocabulary_dialog_pages_twenty_thousand_archives(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import RemovedTagArchive,TagRecord
    from qt_app.tag_identity_review import RemovedVocabularyDialog

    app=QApplication.instance() or QApplication([])
    knowledge=TagDatabase(tmp_path/"tags.json")
    for index in range(20_000):
        stable_id=f"removed_{index:05d}"
        record=TagRecord(stable_id,f"Removed {index:05d}")
        archive=RemovedTagArchive(
            id=f"archive_{index:05d}",removed_at="2026-08-07T12:00:00+00:00",
            source="scale_fixture",reason="Scale fixture",
            removed_tags=[record.to_dict()],
            recovery_kinds={stable_id:"archived_user"},
        )
        knowledge.removed_tag_ids.add(stable_id)
        knowledge.removed_tag_archives[archive.id]=archive
    started=time.perf_counter(); dialog=RemovedVocabularyDialog(knowledge)
    elapsed=time.perf_counter()-started

    assert dialog.model.total_count==20_000
    assert dialog.model.loaded_count==200
    assert elapsed<10.0
    assert dialog.model.has_more
    dialog.search.setText("Removed 19999"); app.processEvents()
    assert dialog.model.total_count==1
    assert dialog.model.index(0,1).data()=="removed_19999"
    dialog.close()


def test_removed_vocabulary_hides_legacy_markers_until_history_is_open(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.tag_identity_review import RemovedVocabularyDialog

    app=QApplication.instance() or QApplication([])
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.removed_tag_ids.add("legacy_removed_identity")
    dialog=RemovedVocabularyDialog(
        knowledge,allow_recovery_handoff=True,
    )
    dialog.show(); app.processEvents()

    assert dialog.model.total_count==0
    assert not dialog.table.isVisible()
    assert "Nothing can be restored here" in dialog.empty_state.text()
    assert "1 legacy removal marker remains" in dialog.empty_state.text()
    assert dialog.history_button.text()=="Show Legacy History (1)"
    assert dialog.recovery_source_button.isVisible()
    assert not dialog.restore_button.isEnabled()

    dialog.history_button.click(); app.processEvents()

    assert dialog.history_button.text()=="Hide Legacy History (1)"
    assert dialog.model.total_count==1
    assert dialog.model.index(0,0).data()=="Recovery details unavailable"
    assert "cannot be restored by themselves" in dialog.mode_summary.text()
    index=dialog.model.index(0,0)
    dialog.table.selectionModel().select(
        index,QItemSelectionModel.Select|QItemSelectionModel.Rows,
    )
    app.processEvents()
    assert not dialog.restore_button.isEnabled()
    assert "approved System Knowledge backup" in dialog.details.text()
    assert "will remain active" in dialog.details.text()
    dialog.close()


def test_removed_vocabulary_separates_restorable_and_legacy_records(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.tag_identity_review import RemovedVocabularyDialog

    app=QApplication.instance() or QApplication([])
    knowledge,stable_id=_removed_knowledge(tmp_path)
    knowledge.removed_tag_ids.add("legacy_only_identity")
    dialog=RemovedVocabularyDialog(knowledge)
    dialog.show(); app.processEvents()

    assert dialog.model.total_count==1
    assert dialog.model.index(0,1).data()==stable_id
    assert "1 complete removed record is ready" in dialog.mode_summary.text()
    assert "ignored Tag remains live and reusable" in dialog.mode_summary.text()
    assert dialog.history_button.text()=="Show Legacy History (1)"

    dialog.history_button.click(); app.processEvents()

    assert dialog.model.total_count==1
    assert dialog.model.index(0,1).data()=="legacy_only_identity"
    assert not dialog.restore_button.isEnabled()
    dialog.history_button.click(); app.processEvents()
    assert dialog.model.total_count==1
    assert dialog.model.index(0,1).data()==stable_id
    dialog.close()


def test_removed_vocabulary_does_not_offer_redirect_donors_as_independent_records(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.tag_identity_review import RemovedVocabularyDialog

    app=QApplication.instance() or QApplication([])
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.removed_tag_ids.add("old_layer_id")
    knowledge.merged_tag_ids["old_layer_id"]="canonical_identity"
    dialog=RemovedVocabularyDialog(knowledge)
    dialog.show(); app.processEvents()

    assert dialog.model.total_count==0
    assert not dialog.history_button.isVisible()
    assert "no active removed Tag records" in dialog.empty_state.text()
    dialog.close()


def test_removed_vocabulary_exact_legacy_handoff_opens_history_and_pack_route(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.tag_identity_review import RemovedVocabularyDialog

    app=QApplication.instance() or QApplication([])
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.removed_tag_ids.add("blocked_exact_identity")
    dialog=RemovedVocabularyDialog(
        knowledge,initial_ids=("blocked_exact_identity",),
        allow_recovery_handoff=True,
    )
    dialog.show(); app.processEvents()

    assert dialog.history_button.isChecked()
    assert dialog.model.total_count==1
    assert dialog._selected_ids()==("blocked_exact_identity",)
    requested=[]
    dialog.recovery_source_requested.connect(lambda:requested.append(True))
    dialog.recovery_source_button.click(); app.processEvents()
    assert requested==[True]
    assert dialog.result()


def test_removed_vocabulary_empty_state_has_no_fake_recovery_actions(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.tag_identity_review import RemovedVocabularyDialog

    app=QApplication.instance() or QApplication([])
    dialog=RemovedVocabularyDialog(TagDatabase(tmp_path/"tags.json"))
    dialog.show(); app.processEvents()

    assert dialog.model.total_count==0
    assert "no active removed Tag records" in dialog.empty_state.text()
    assert not dialog.history_button.isVisible()
    assert not dialog.recovery_source_button.isVisible()
    assert not dialog.restore_button.isEnabled()
    dialog.close()


def test_removed_vocabulary_pack_handoff_opens_automation_pack_import(monkeypatch):
    from qt_app import main_window as module

    events=[]
    navigation=SimpleNamespace(
        setCurrentRow=lambda index:events.append(("navigate",index)),
    )
    host=SimpleNamespace(
        navigation=navigation,
        automation_page=SimpleNamespace(
            open_function=lambda function:events.append(("function",function)),
            import_knowledge_pack=lambda:events.append(("import",None)),
        ),
        _ensure_page=lambda index:events.append(("ensure",index)),
    )
    monkeypatch.setattr(
        module.QTimer,"singleShot",lambda _delay,callback:callback(),
    )

    module.TagManagerWindow.open_knowledge_pack_import(host)

    assert events==[
        ("navigate",5),("ensure",5),("function","knowledge_packs"),("import",None),
    ]


def test_removed_vocabulary_uses_the_current_relative_shipped_default(monkeypatch,tmp_path):
    from core.default_sync import shipped_tag_record
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.tag_identity_review import removed_identity_record

    app=QApplication.instance() or QApplication([])

    root=tmp_path/"app"; defaults=root/"data"/"defaults"; user=root/"data"/"user"
    defaults.mkdir(parents=True); user.mkdir(parents=True)
    (defaults/"categories.json").write_text(json.dumps({
        "schema_version":5,
        "categories":[{"id":"uncategorized","name":"Uncategorized"}],
    }),encoding="utf-8")
    (defaults/"relationships.json").write_text(json.dumps({
        "schema_version":1,"relationships":[],
    }),encoding="utf-8")
    (defaults/"community_tags.json").write_text(json.dumps({
        "schema_version":1,"tags":[{
            "id":"shipped_removed","display":"Original shipped",
            "category":"uncategorized",
        }],
    }),encoding="utf-8")
    categories=CategoryRegistry(defaults/"categories.json",user/"categories.json")
    knowledge=TagDatabase(user/"tags.json"); knowledge.apply_category_ordering(categories)
    shipped=shipped_tag_record(defaults,"shipped_removed")
    assert shipped is not None
    knowledge.tags["shipped_removed"]=shipped
    knowledge._rebuild_lookup(); knowledge.save()
    removal=CategoryWorkspaceSession(knowledge,categories)
    removal.remove_tags(("shipped_removed",)); removal.save()
    (defaults/"community_tags.json").write_text(json.dumps({
        "schema_version":2,"tags":[{
            "id":"shipped_removed","display":"Current shipped",
            "aliases":["Original shipped"],"category":"uncategorized",
        }],
    }),encoding="utf-8")

    record=removed_identity_record(knowledge,"shipped_removed")

    assert record.display=="Current shipped"
    assert record.aliases==["Original shipped"]

    # A pre-archive ID marker is still an ordinary recovery candidate when its
    # exact current shipped record is available.
    knowledge.removed_tag_archives.clear()
    from qt_app.tag_identity_review import RemovedVocabularyDialog
    dialog=RemovedVocabularyDialog(knowledge)
    assert dialog.model.total_count==1
    assert dialog.model.index(0,0).data()=="Current shipped"
    assert not dialog.history_button.isVisible()
    dialog.close()


@pytest.mark.parametrize("default_retired", [True, False])
def test_removed_vocabulary_restores_an_exact_shipped_retirement(monkeypatch,tmp_path,default_retired):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app import tag_identity_review as module

    app=QApplication.instance() or QApplication([])
    root=tmp_path/"app"; defaults=root/"data"/"defaults"; user=root/"data"/"user"
    defaults.mkdir(parents=True); user.mkdir(parents=True)
    (defaults/"categories.json").write_text(json.dumps({
        "schema_version":5,
        "categories":[{"id":"uncategorized","name":"Uncategorized"}],
    }),encoding="utf-8")
    (defaults/"promoted_tags.json").write_text(json.dumps({
        "schema_version":1,
        "tags":[{
            "id":"retired_router","display":"retired router",
            "aliases":["historical router"],"category":"uncategorized",
            "notes":"A complete reviewed historical recovery record.",
        }],
        "removed_tag_ids":["retired_router"] if default_retired else [],"merged_tag_ids":{},
    }),encoding="utf-8")
    knowledge=TagDatabase(user/"tags.json")
    knowledge.removed_tag_ids.add("retired_router")
    knowledge.save()
    monkeypatch.setattr(
        module,"confirm_removed_identity_restoration",
        lambda *_args,**_kwargs:True,
    )
    dialog=module.RemovedVocabularyDialog(knowledge)
    dialog.show(); app.processEvents()

    assert dialog.model.total_count==1
    assert dialog.model.index(0,0).data()=="retired router"
    assert dialog.model.index(0,1).data()=="retired_router"
    index=dialog.model.index(0,0)
    dialog.table.selectionModel().select(
        index,QItemSelectionModel.Select|QItemSelectionModel.Rows,
    )
    dialog._restore(); app.processEvents()

    restored=knowledge.find("historical router")
    assert restored is not None
    assert restored.id=="retired_router"
    assert "retired_router" not in knowledge.removed_tag_ids
    dialog.close()


def test_shipped_retirement_recovery_uses_the_latest_reviewed_layer(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.tag_identity_review import RemovedVocabularyDialog

    app=QApplication.instance() or QApplication([])
    root=tmp_path/"app"; defaults=root/"data"/"defaults"; user=root/"data"/"user"
    defaults.mkdir(parents=True); user.mkdir(parents=True)
    (defaults/"foundation_tags.json").write_text(json.dumps({
        "schema_version":1,
        "tags":[{
            "id":"canonical_router","display":"retired router",
            "category":"uncategorized","notes":"Older lower-layer record.",
        }],
    }),encoding="utf-8")
    (defaults/"promoted_tags.json").write_text(json.dumps({
        "schema_version":1,
        "tags":[{
            "id":"retired-router","display":"retired router",
            "aliases":["reviewed historical router"],"category":"objects",
            "notes":"Latest complete reviewed retirement record.",
        }],
        "removed_tag_ids":["canonical_router","retired-router"],
        "merged_tag_ids":{"retired-router":"canonical_router"},
    }),encoding="utf-8")
    knowledge=TagDatabase(user/"tags.json")
    knowledge.removed_tag_ids.update(("canonical_router","retired-router"))
    knowledge.merged_tag_ids["retired-router"]="canonical_router"
    knowledge.save()
    dialog=RemovedVocabularyDialog(knowledge)
    dialog.show(); app.processEvents()

    assert dialog.model.total_count==1
    assert dialog.model.index(0,0).data()=="retired router"
    assert dialog.model.index(0,1).data()=="canonical_router"
    record=dialog._records["canonical_router"]["recovery_record"]
    assert record.category=="objects"
    assert record.notes=="Latest complete reviewed retirement record."
    assert record.aliases==["reviewed historical router"]
    dialog.close()


def test_removed_vocabulary_holds_stale_default_recovery_in_legacy_history(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import RemovedTagArchive,TagRecord
    from qt_app.tag_identity_review import RemovedVocabularyDialog

    app=QApplication.instance() or QApplication([])
    knowledge=TagDatabase(tmp_path/"tags.json")
    record=TagRecord("missing_shipped_revision","Prior shipped display")
    archive=RemovedTagArchive(
        id="stale_default_archive",removed_at="2026-08-10T12:00:00+00:00",
        source="test",reason="Prior default removal",
        removed_tags=[record.to_dict()],
        recovery_kinds={record.id:"current_default"},
    )
    knowledge.removed_tag_ids.add(record.id)
    knowledge.removed_tag_archives[archive.id]=archive
    dialog=RemovedVocabularyDialog(knowledge)
    dialog.show(); app.processEvents()

    assert dialog.model.total_count==0
    assert dialog.history_button.text()=="Show Legacy History (1)"
    dialog.history_button.click(); app.processEvents()
    assert dialog.model.total_count==1
    assert dialog.model.index(0,0).data()=="Prior shipped display"
    assert dialog.model.index(0,4).data()=="Backup or pack required"
    assert not dialog.restore_button.isVisible()
    dialog.close()


def test_shared_removed_identity_handoff_expands_and_restores_the_original_batch(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from core import ConfirmedTagIdentityService
    from qt_app.tag_identity_review import review_removed_identities

    root=tmp_path/"app"; defaults=root/"data"/"defaults"; user=root/"data"/"user"
    defaults.mkdir(parents=True); user.mkdir(parents=True)
    (defaults/"categories.json").write_text(json.dumps({
        "schema_version":5,
        "categories":[{"id":"uncategorized","name":"Uncategorized"}],
    }),encoding="utf-8")
    (defaults/"relationships.json").write_text(json.dumps({
        "schema_version":1,"relationships":[],
    }),encoding="utf-8")
    categories=CategoryRegistry(defaults/"categories.json",user/"categories.json")
    knowledge=TagDatabase(user/"tags.json"); knowledge.apply_category_ordering(categories)
    first=knowledge.add_known_tag("removed together one",category="uncategorized")
    second=knowledge.add_known_tag("removed together two",category="uncategorized")
    knowledge.save()
    removal=CategoryWorkspaceSession(knowledge,categories)
    removal.remove_tags((first.id,second.id)); removal.save()
    service=ConfirmedTagIdentityService(knowledge)
    plan=service.plan((first.display,))
    reviewed=[]

    outcome=review_removed_identities(
        None,service,plan,source="test_batch_handoff",
        continuation="Continue the original operation.",
        confirmation_callback=lambda entries,_records:(reviewed.extend(entries) or True),
    )

    assert {entry.stable_id for entry in reviewed}=={first.id,second.id}
    assert set(outcome.restored_ids)=={first.id,second.id}
    restored=TagDatabase(user/"tags.json")
    assert {first.id,second.id}.issubset(restored.tags)
