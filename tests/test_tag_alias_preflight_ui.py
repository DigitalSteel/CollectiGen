from __future__ import annotations

import json
from types import SimpleNamespace

from core import (
    TagAliasChange,TagAliasPreflight,TagAliasPreflightEntry,TagAliasProposal,
    TagAliasRelationshipService,TagDatabase,
)


def _service(tmp_path):
    defaults=tmp_path/"defaults"/"relationships.json"
    defaults.parent.mkdir(parents=True)
    defaults.write_text(
        json.dumps({"schema_version":1,"relationships":[]})+"\n",
        encoding="utf-8",
    )
    tags=TagDatabase(tmp_path/"tags.json")
    first=tags.add_known_tag("first tag",category="test")
    second=tags.add_known_tag("second tag",category="test")
    tags.save()
    return (
        TagAliasRelationshipService(
            tags,default_path=defaults,user_path=tmp_path/"relationships.json",
        ),tags,first,second,
    )


def _button(dialog,text):
    from PySide6.QtWidgets import QPushButton

    return next(button for button in dialog.findChildren(QPushButton) if button.text()==text)


def test_other_name_preflight_dialog_shows_identity_and_source_counts(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.tag_alias_preflight_dialog import TagAliasPreflightDialog

    app=QApplication.instance() or QApplication([])
    service,tags,first,_second=_service(tmp_path)
    plan=service.preflight(
        (TagAliasProposal("alternate spelling",first.id),),
        records=(SimpleNamespace(
            tags=["alternate spelling"],
            tag_sources={
                "alternate spelling":[
                    "Confirmed Image Knowledge","Adjacent TXT",
                    "Embedded XMP Metadata","AI analysis",
                ],
            },
        ),),
    )
    dialog=TagAliasPreflightDialog(plan,tags)
    dialog.show(); app.processEvents()
    try:
        row=dialog.table.topLevelItem(0)
        assert [row.text(column) for column in range(7)]==[
            "alternate spelling","first tag","Ready to attach","1","1","1","1",
        ]
        assert dialog.continue_button.isEnabled()
        assert dialog.minimumWidth()<=900 and dialog.minimumHeight()<=500
    finally:
        dialog.close(); app.processEvents()


def test_other_name_preflight_dialog_routes_live_collision_to_duplicate_merge(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.tag_alias_preflight_dialog import TagAliasPreflightDialog

    app=QApplication.instance() or QApplication([])
    service,tags,first,second=_service(tmp_path)
    plan=service.preflight((TagAliasProposal(first.display,second.id),),records=())
    dialog=TagAliasPreflightDialog(plan,tags)
    dialog.show(); app.processEvents()
    try:
        assert not dialog.continue_button.isEnabled()
        assert dialog.merge_tag_ids()==(second.id,first.id)
        _button(dialog,"Merge Duplicate Tags…").click(); app.processEvents()
        assert dialog.choice=="merge"
    finally:
        dialog.close(); app.processEvents()


def test_other_name_preflight_dialog_routes_ambiguous_live_owners_to_merge(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.tag_alias_preflight_dialog import TagAliasPreflightDialog

    app=QApplication.instance() or QApplication([])
    _service_instance,tags,first,second=_service(tmp_path)
    plan=TagAliasPreflight("attach",(TagAliasPreflightEntry(
        "shared spelling",second.id,second.display,"ambiguous",
        owner_ids=(first.id,second.id),
    ),))
    dialog=TagAliasPreflightDialog(plan,tags)
    dialog.show(); app.processEvents()
    try:
        assert dialog.merge_tag_ids()==(second.id,first.id)
        assert _button(dialog,"Merge Duplicate Tags…").isVisible()
    finally:
        dialog.close(); app.processEvents()


def test_other_name_removal_dialog_routes_confirmed_uses_to_matching_review(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.tag_alias_preflight_dialog import TagAliasPreflightDialog

    app=QApplication.instance() or QApplication([])
    service,tags,first,_second=_service(tmp_path)
    service.apply((TagAliasChange(first.id,("old spelling",)),))
    plan=service.preflight(
        (TagAliasProposal("old spelling",first.id),),action="remove",
        records=(SimpleNamespace(
            tags=["old spelling"],
            tag_sources={"old spelling":["Confirmed Image Knowledge"]},
        ),),
    )
    dialog=TagAliasPreflightDialog(plan,tags)
    dialog.show(); app.processEvents()
    try:
        assert not dialog.continue_button.isEnabled()
        assert dialog.table.topLevelItem(0).text(2)=="Review matching images first"
        _button(dialog,"Review Matching Images…").click(); app.processEvents()
        assert dialog.choice=="matching"
        assert dialog.matching_scope()["source_names"]==("old spelling",)
    finally:
        dialog.close(); app.processEvents()
