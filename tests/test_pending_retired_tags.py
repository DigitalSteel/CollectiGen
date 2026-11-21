from unittest.mock import Mock

import pytest
from PySide6.QtWidgets import QDialog

from core import ImageRecord
from test_editor_queue_performance import _editor


def pending_editor(monkeypatch,tmp_path):
    def evidence(record):
        record.annotation.source["candidate_findings"]=[
            {"kind":"tag","value":value,"sources":["Synthetic evidence"]}
            for value in ("blue footwear","pink footwear")
        ]
    app,module,editor=_editor(monkeypatch,tmp_path,tags=("blue eyes",),before_open=evidence)
    for value in ("blue sneakers","pink sneakers"):
        editor.knowledge.add_known_tag(value,category="clothing_footwear")
    # Model a user retirement explicitly. Shipped vocabulary may later restore
    # these concepts and must not supply this fixture's reviewed guidance.
    from core.tag_database import RemovedTagArchive,TagRecord
    for color in ("blue","pink"):
        stable_id=f"{color}_footwear"
        record=TagRecord(id=stable_id,display=f"{color} footwear",category="clothing_footwear")
        record.extras["retirement_guidance"]={
            "schema_version":1,"reviewed":True,"reason":"Synthetic retirement review",
            "alternatives":[{"label":f"{color} sneakers"}],
        }
        archive=RemovedTagArchive(id=f"synthetic-{stable_id}",removed_at="2026-09-09",
            source="synthetic fixture",reason="Synthetic retirement review",
            removed_tags=[record.to_dict()],recovery_kinds={stable_id:"archived_user"})
        editor.knowledge.removed_tag_archives[archive.id]=archive
        editor.knowledge.removed_tag_ids.add(stable_id)
        editor.knowledge.tags.pop(stable_id,None)
    editor.knowledge._rebuild_lookup()
    editor.image_knowledge_only=True
    editor._refresh_suggestions()
    return app,module,editor


@pytest.mark.parametrize("action",("replace","remove","cancel"))
def test_pending_retirement_review_stages_without_restoring_and_undoes(monkeypatch,tmp_path,action):
    app,module,editor=pending_editor(monkeypatch,tmp_path)
    before=editor.record.sidecar_path.read_bytes()
    source=editor.record.annotation.source.copy()
    target=editor.knowledge.find("blue sneakers")
    dialogs=[]
    def dialog(*args,**kwargs):
        dialogs.append(kwargs)
        return Mock(action=action,replacement_ids=(target.id,),
                    exec=Mock(return_value=QDialog.Rejected if action=="cancel" else QDialog.Accepted))
    monkeypatch.setattr(module,"RetiredImageTagDialog",dialog)
    monkeypatch.setattr(editor._identity_service,"restore_tombstones",Mock(side_effect=AssertionError("global restoration")))
    try:
        assert not editor.identity_repair_panel.isHidden()
        assert editor._retired_tag_count==2
        editor._add_selected_review_tags(pending=("blue footwear",),related=())
        assert dialogs[0]["pending"]
        assert editor.record.sidecar_path.read_bytes()==before
        assert editor.record.annotation.source==source
        assert "blue_footwear" in editor.knowledge.removed_tag_ids
        assert "blue footwear" not in editor.current_tags
        if action=="cancel":
            assert not editor.pending_ignored_tags
            assert "blue sneakers" not in editor.current_tags
        else:
            assert "blue footwear" in editor.pending_ignored_tags
            assert ("blue sneakers" in editor.current_tags)==(action=="replace")
            assert ("tag","blue footwear") not in editor._suggested
            editor._undo_tag_change()
            assert not editor.pending_ignored_tags
            assert "blue sneakers" not in editor.current_tags
            assert ("tag","blue footwear") in editor._suggested
    finally:
        QDialog.done(editor,QDialog.Rejected); app.processEvents()


def test_pending_retirement_mixed_batch_save_and_reopen(monkeypatch,tmp_path):
    app,module,editor=pending_editor(monkeypatch,tmp_path)
    source=editor.record.annotation.source.copy()
    def dialog(_knowledge,_categories,entry,**kwargs):
        target=editor.knowledge.find(entry.raw_value.replace("footwear","sneakers"))
        return Mock(action="replace",replacement_ids=(target.id,),exec=Mock(return_value=QDialog.Accepted))
    monkeypatch.setattr(module,"RetiredImageTagDialog",dialog)
    try:
        editor._add_selected_review_tags(pending=("blue footwear","pink footwear"),related=())
        assert editor._tag_history[-1][0]=="add_review_batch"
        assert {"blue sneakers","pink sneakers"} <= set(editor.current_tags)
        editor._undo_tag_change()
        assert set(editor.current_tags)=={"blue eyes"}
        assert not editor.pending_ignored_tags
        editor._add_selected_review_tags(pending=("blue footwear","pink footwear"),related=())
        editor.knowledge.save()
        assert editor._save_record()
        loaded=ImageRecord(editor.record.image_path)
        assert {"blue sneakers","pink sneakers"} <= set(loaded.annotation.all_structured_tags())
        assert loaded.annotation.source["candidate_findings"]==source["candidate_findings"]
        assert {"blue footwear","pink footwear"} <= set(editor._ignored_tags())
        assert {"blue footwear","pink footwear"} <= set(loaded.annotation.source["rejected_tags"])
    finally:
        QDialog.done(editor,QDialog.Rejected); app.processEvents()


@pytest.mark.parametrize("color",("blue","pink"))
def test_pending_dialog_offers_sneakers_without_confirming_or_creating(monkeypatch,tmp_path,color):
    import hashlib
    import json
    import subprocess
    from pathlib import Path
    from PySide6.QtCore import Qt
    from qt_app.tag_identity_review import RetiredImageTagDialog,removed_identity_record

    app,module,editor=pending_editor(monkeypatch,tmp_path)
    from PySide6.QtGui import QFont,QFontDatabase
    font_path=Path("C:/Windows/Fonts/segoeui.ttf")
    if font_path.exists():
        assert QFontDatabase.addApplicationFont(str(font_path))>=0
        app.setFont(QFont("Segoe UI",10))
    from qt_app.theme import apply_theme
    apply_theme(app,"dark" if color=="blue" else "light")
    entry=next(item for item in editor._retired_review_plan().blockers if item.raw_value==f"{color} footwear")
    # A missing reusable sneaker Tag remains an explicit create-or-select choice.
    target=editor.knowledge.find(f"{color} sneakers")
    editor.knowledge.tags.pop(target.id); editor.knowledge._rebuild_lookup()
    dialog=RetiredImageTagDialog(editor.knowledge,editor.categories,entry,
        recovery_record=removed_identity_record(editor.knowledge,entry.stable_id),pending=True,parent=editor)
    try:
        dialog.show(); dialog.resize(820,560); app.processEvents()
        item=dialog.choices.topLevelItem(0)
        assert item.text(0)==f"{color} sneakers"
        assert not item.data(0,Qt.UserRole)
        assert not dialog.replace_button.isEnabled()
        assert dialog.remove_button.text()=="Ignore on This Image"
        assert dialog.width()<=1920 and dialog.height()<=1040
        for button in (dialog.choose_button,dialog.remove_button,dialog.restore_button,dialog.replace_button):
            assert button.isVisible()
            assert dialog.rect().contains(button.mapTo(dialog,button.rect().bottomRight()))
        assert editor.knowledge.find(f"{color} sneakers") is None
        # Synthetic, run-specific screenshots and exact source provenance for review.
        root=Path(__file__).resolve().parents[1]
        paths=(Path(__file__),root/"qt_app/image_data_editor.py",root/"qt_app/tag_identity_review.py",root/"version.py")
        report={"git_revision":subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip(),
                "files":{str(path.relative_to(root)):hashlib.sha256(path.read_bytes()).hexdigest() for path in paths},
                "runner_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "synthetic":True,"viewport":[1920,1040]}
        from version import VERSION
        report["application_version"]=VERSION
        assert dialog.grab().save(str(tmp_path/f"{color}-pending-retirement.png"))
        (tmp_path/"visual-report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        print(f"Visual evidence: {tmp_path}")
    finally:
        dialog.reject(); QDialog.done(editor,QDialog.Rejected); app.processEvents()
