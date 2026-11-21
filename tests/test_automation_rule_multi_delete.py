from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from core import (
    AppSettings,
    AutomationRuleRepository,
    DatasetManager,
    EventBus,
    TagDatabase,
)
from core.automation_repository import rule_key_id


def _rules(
    *,variables=None,variable_overrides=None,disabled_rules=(),merge_rules=(),
    wildcard_rules=(),combine_rules=(),ignore_rules=(),future=None,
):
    payload={
        "variables":dict(variables or {}),
        "variable_overrides":dict(variable_overrides or {}),
        "disabled_rules":list(disabled_rules),
        "merge_rules":list(merge_rules),
        "wildcard_rules":list(wildcard_rules),
        "combine_rules":list(combine_rules),
        "ignore_rules":list(ignore_rules),
    }
    if future is not None:payload["future_payload"]=future
    return payload


_RULE_ACTIONS=(
    (
        "merge_rules",("broad tag","specific tag"),"specific tag",{},
        ("other broad","other specific"),"other specific",{},
    ),
    (
        "wildcard_rules",("broad {color}",),"",{"pattern":"{color} item"},
        ("other {color}",),"",{"pattern":"{color} object"},
    ),
    (
        "combine_rules",("left tag","right tag"),"combined tag",{},
        ("top tag","bottom tag"),"stacked tag",{},
    ),
    (
        "ignore_rules",("incoming noise",),"",{},
        ("other noise",),"",{},
    ),
)


@pytest.mark.parametrize(
    "kind,source,target,kwargs,new_source,new_target,new_kwargs",_RULE_ACTIONS,
)
def test_every_rule_family_add_edit_delete_uses_one_verified_write(
    tmp_path,monkeypatch,kind,source,target,kwargs,new_source,new_target,new_kwargs,
):
    defaults_path=tmp_path/"defaults.json"; user_path=tmp_path/"user.json"
    defaults_path.write_text(json.dumps(_rules()),encoding="utf-8")
    user_path.write_text(
        json.dumps(_rules(future={"preserve":"unknown fields"})),encoding="utf-8",
    )
    repository=AutomationRuleRepository(defaults_path,user_path)
    original_save=repository.user.save_verified; saves=[]
    monkeypatch.setattr(
        repository.user,"save_verified",
        lambda *args,**save_kwargs:(
            saves.append(True),original_save(*args,**save_kwargs)
        )[1],
    )

    repository.add_rule(kind,source,target,**kwargs)
    assert saves==[True]
    repository.replace_rule(
        "User",kind,0,kind,new_source,new_target,**new_kwargs,
    )
    assert saves==[True,True]
    repository.delete_rule("User",kind,0)

    payload=json.loads(user_path.read_text(encoding="utf-8"))
    assert saves==[True,True,True]
    assert payload[kind]==[]
    assert payload["future_payload"]=={"preserve":"unknown fields"}
    assert len(list((tmp_path/"backups"/"automation-rules").glob("*")))==3


@pytest.mark.parametrize(
    "kind,source,target,kwargs,_new_source,_new_target,_new_kwargs",_RULE_ACTIONS,
)
def test_every_built_in_rule_family_disable_uses_one_verified_write(
    tmp_path,monkeypatch,kind,source,target,kwargs,
    _new_source,_new_target,_new_kwargs,
):
    from core import AutomationRuleStore

    defaults_path=tmp_path/"defaults.json"; user_path=tmp_path/"user.json"
    record=AutomationRuleStore.rule_record(kind,source,target,**kwargs)
    defaults_path.write_text(
        json.dumps(_rules(**{kind:(record,)})),encoding="utf-8",
    )
    user_path.write_text(json.dumps(_rules()),encoding="utf-8")
    repository=AutomationRuleRepository(defaults_path,user_path)
    original_save=repository.user.save_verified; saves=[]
    monkeypatch.setattr(
        repository.user,"save_verified",
        lambda *args,**save_kwargs:(
            saves.append(True),original_save(*args,**save_kwargs)
        )[1],
    )

    repository.delete_rule("Default",kind,0)

    payload=json.loads(user_path.read_text(encoding="utf-8"))
    assert saves==[True]
    assert payload["disabled_rules"]==[rule_key_id(kind,record)]


def test_every_reusable_value_action_uses_one_verified_write_and_keeps_extras(
    tmp_path,monkeypatch,
):
    defaults_path=tmp_path/"defaults.json"; user_path=tmp_path/"user.json"
    defaults_path.write_text(
        json.dumps(_rules(variables={"built_in":["one"]})),encoding="utf-8",
    )
    user_path.write_text(
        json.dumps(_rules(future={"preserve":True})),encoding="utf-8",
    )
    repository=AutomationRuleRepository(defaults_path,user_path)
    original_save=repository.user.save_verified; saves=[]
    monkeypatch.setattr(
        repository.user,"save_verified",
        lambda *args,**save_kwargs:(
            saves.append(True),original_save(*args,**save_kwargs)
        )[1],
    )

    repository.set_variable("material",("cotton","silk"))
    assert len(saves)==1
    repository.edit_variable("User","material","fabric",("linen",))
    assert len(saves)==2
    repository.override_variable("built_in",("replacement",))
    assert len(saves)==3
    repository.delete_variable("User override","built_in")
    assert len(saves)==4
    repository.delete_variable("User override","fabric")

    payload=json.loads(user_path.read_text(encoding="utf-8"))
    assert len(saves)==5
    assert payload["variables"]=={}
    assert payload["variable_overrides"]=={}
    assert payload["future_payload"]=={"preserve":True}
    assert len(list((tmp_path/"backups"/"automation-rules").glob("*")))==5


@pytest.mark.parametrize(
    "action",
    (
        "add_rule","edit_rule","delete_rule","disable_rule",
        "add_variable","edit_variable","override_variable","delete_variable",
    ),
)
def test_all_ordinary_actions_reject_a_newer_repository_and_reload_it(
    tmp_path,action,
):
    defaults_path=tmp_path/"defaults.json"; user_path=tmp_path/"user.json"
    default_rule={"tag":"built in","intent":"reject_incoming_evidence"}
    defaults_path.write_text(
        json.dumps(_rules(
            variables={"built_in":["one"]},ignore_rules=(default_rule,),
        )),encoding="utf-8",
    )
    user_path.write_text(
        json.dumps(_rules(
            variables={"existing":["old"]},
            variable_overrides={"built_in":["old override"]},
            ignore_rules=({"tag":"user rule","intent":"reject_incoming_evidence"},),
        )),encoding="utf-8",
    )
    stale=AutomationRuleRepository(defaults_path,user_path)
    newer=AutomationRuleRepository(defaults_path,user_path)
    newer.set_variable("from_newer",("kept",)); external=user_path.read_bytes()

    operations={
        "add_rule":lambda:stale.add_rule("ignore_rules",("added",),""),
        "edit_rule":lambda:stale.replace_rule(
            "User","ignore_rules",0,"ignore_rules",("edited",),"",
        ),
        "delete_rule":lambda:stale.delete_rule("User","ignore_rules",0),
        "disable_rule":lambda:stale.delete_rule("Default","ignore_rules",0),
        "add_variable":lambda:stale.set_variable("added",("value",)),
        "edit_variable":lambda:stale.edit_variable(
            "User","existing","renamed",("value",),
        ),
        "override_variable":lambda:stale.override_variable("built_in",("new",)),
        "delete_variable":lambda:stale.delete_variable("User override","built_in"),
    }

    with pytest.raises(RuntimeError,match="newer saved rules were left unchanged"):
        operations[action]()

    assert user_path.read_bytes()==external
    assert stale.user.data["variables"]["from_newer"]==["kept"]


@pytest.mark.parametrize(
    "raw,message",
    (
        (b"{not json","malformed"),
        (b"[]","top level is not an object"),
        (json.dumps({"schema_version":2,"variables":{}}).encode(),"unsupported schema"),
    ),
)
def test_malformed_and_future_rule_sources_are_held_byte_exact(
    tmp_path,raw,message,
):
    defaults_path=tmp_path/"defaults.json"; user_path=tmp_path/"user.json"
    defaults_path.write_text(json.dumps(_rules()),encoding="utf-8")
    user_path.write_bytes(raw)
    repository=AutomationRuleRepository(defaults_path,user_path)

    with pytest.raises(RuntimeError,match=message):
        repository.set_variable("must_not_save",("value",))

    assert user_path.read_bytes()==raw
    assert not (tmp_path/"backups"/"automation-rules").exists()


def test_unavailable_rule_source_is_held_and_reloaded_for_review(
    tmp_path,monkeypatch,
):
    from pathlib import Path

    defaults_path=tmp_path/"defaults.json"; user_path=tmp_path/"user.json"
    defaults_path.write_text(json.dumps(_rules()),encoding="utf-8")
    user_path.write_text(json.dumps(_rules()),encoding="utf-8")
    repository=AutomationRuleRepository(defaults_path,user_path)
    original_read=Path.read_bytes
    def unavailable(path):
        if path==user_path:raise OSError("synthetic unavailable source")
        return original_read(path)
    monkeypatch.setattr(Path,"read_bytes",unavailable)

    with pytest.raises(RuntimeError,match="became unavailable"):
        repository.set_variable("must_not_save",("value",))

    assert json.loads(user_path.read_text(encoding="utf-8"))==_rules()
    assert "unavailable" in repository.user._source_error


@pytest.mark.parametrize("failure",("write","read-back"))
def test_ordinary_write_and_readback_failures_restore_file_and_memory(
    tmp_path,monkeypatch,failure,
):
    defaults_path=tmp_path/"defaults.json"; user_path=tmp_path/"user.json"
    defaults_path.write_text(json.dumps(_rules()),encoding="utf-8")
    user_path.write_text(
        json.dumps(_rules(variables={"kept":["old"]})),encoding="utf-8",
    )
    repository=AutomationRuleRepository(defaults_path,user_path)
    before=user_path.read_bytes(); original_save=repository.user.save
    if failure=="write":
        def fail_save():
            user_path.write_bytes(b"partial synthetic write")
            raise OSError("synthetic write failure")
    else:
        def fail_save():
            original_save()
            payload=json.loads(user_path.read_text(encoding="utf-8"))
            payload["variables"]={"corrupted":["read-back mismatch"]}
            user_path.write_text(json.dumps(payload),encoding="utf-8")
    monkeypatch.setattr(repository.user,"save",fail_save)

    with pytest.raises((OSError,RuntimeError)):
        repository.set_variable("new",("value",))

    assert user_path.read_bytes()==before
    assert repository.user.data["variables"]=={"kept":["old"]}


def test_repository_deletes_user_and_disables_default_rules_in_one_verified_write(
    tmp_path,monkeypatch,
):
    defaults_path=tmp_path/"defaults.json"; user_path=tmp_path/"user.json"
    default_ignore={"tag":"watermark","intent":"reject_incoming_evidence"}
    defaults_path.write_text(
        json.dumps(_rules(ignore_rules=(default_ignore,))),encoding="utf-8",
    )
    user_path.write_text(
        json.dumps(_rules(
            ignore_rules=(
                {"tag":"first user rule","intent":"reject_incoming_evidence"},
                {"tag":"keep middle","intent":"reject_incoming_evidence"},
                {"tag":"third user rule","intent":"reject_incoming_evidence"},
            ),
            future={"keep":True},
        )),
        encoding="utf-8",
    )
    repository=AutomationRuleRepository(defaults_path,user_path)
    original_save=repository.user.save_verified; saves=[]
    monkeypatch.setattr(
        repository.user,"save_verified",
        lambda *args,**kwargs:(saves.append(True),original_save(*args,**kwargs))[1],
    )

    result=repository.delete_rules_verified((
        ("Default","ignore_rules",0),
        ("User","ignore_rules",0),
        ("User","ignore_rules",2),
    ))

    payload=json.loads(user_path.read_text(encoding="utf-8"))
    assert result=={"deleted":2,"disabled":1}
    assert saves==[True]
    assert [rule["tag"] for rule in payload["ignore_rules"]]==["keep middle"]
    assert payload["disabled_rules"]==[rule_key_id("ignore_rules",default_ignore)]
    assert payload["future_payload"]=={"keep":True}
    assert len(list((tmp_path/"backups"/"automation-rules").glob("*")))==1


def test_repository_batch_delete_rejects_stale_rules_without_overwrite(tmp_path):
    defaults_path=tmp_path/"defaults.json"; user_path=tmp_path/"user.json"
    defaults_path.write_text(json.dumps(_rules()),encoding="utf-8")
    user_path.write_text(
        json.dumps(_rules(ignore_rules=(
            {"tag":"selected","intent":"reject_incoming_evidence"},
        ))),
        encoding="utf-8",
    )
    repository=AutomationRuleRepository(defaults_path,user_path)
    external=_rules(ignore_rules=(
        {"tag":"selected","intent":"reject_incoming_evidence"},
        {"tag":"newer external rule","intent":"reject_incoming_evidence"},
    ))
    user_path.write_text(json.dumps(external),encoding="utf-8")

    with pytest.raises(RuntimeError,match="changed after this action opened"):
        repository.delete_rules_verified((("User","ignore_rules",0),))

    assert json.loads(user_path.read_text(encoding="utf-8"))==external
    assert repository.user.data["ignore_rules"][0]["tag"]=="selected"


def test_repository_batch_delete_rejects_changed_built_in_rule_identity(tmp_path):
    defaults_path=tmp_path/"defaults.json"; user_path=tmp_path/"user.json"
    defaults_path.write_text(
        json.dumps(_rules(ignore_rules=(
            {"tag":"selected default","intent":"reject_incoming_evidence"},
        ))),
        encoding="utf-8",
    )
    user_path.write_text(json.dumps(_rules()),encoding="utf-8")
    repository=AutomationRuleRepository(defaults_path,user_path)
    defaults_path.write_text(
        json.dumps(_rules(ignore_rules=(
            {"tag":"new built in","intent":"reject_incoming_evidence"},
        ))),
        encoding="utf-8",
    )

    with pytest.raises(RuntimeError,match="Built-in Rules & Automation knowledge changed"):
        repository.delete_rules_verified((("Default","ignore_rules",0),))

    assert json.loads(user_path.read_text(encoding="utf-8"))["disabled_rules"]==[]


def test_repository_deletes_three_hundred_legacy_rules_in_one_save(
    tmp_path,monkeypatch,
):
    defaults_path=tmp_path/"defaults.json"; user_path=tmp_path/"user.json"
    defaults_path.write_text(json.dumps(_rules()),encoding="utf-8")
    legacy=tuple(
        {"tag":f"legacy rule {index:03}","source":"legacy_upgrade"}
        for index in range(300)
    )
    user_path.write_text(
        json.dumps(_rules(ignore_rules=legacy)),encoding="utf-8",
    )
    repository=AutomationRuleRepository(defaults_path,user_path)
    original_save=repository.user.save_verified; saves=[]
    monkeypatch.setattr(
        repository.user,"save_verified",
        lambda *args,**kwargs:(saves.append(True),original_save(*args,**kwargs))[1],
    )

    result=repository.delete_rules_verified(
        ("User","ignore_rules",index) for index in range(300)
    )

    assert result=={"deleted":300,"disabled":0}
    assert saves==[True]
    assert json.loads(user_path.read_text(encoding="utf-8"))["ignore_rules"]==[]


def _page(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.automation_page as automation_module

    app=QApplication.instance() or QApplication([])
    user=tmp_path/"user"; defaults=tmp_path/"defaults.json"
    defaults.write_text(json.dumps(_rules()),encoding="utf-8")
    monkeypatch.setattr(automation_module,"USER_DATA_DIR",user)
    monkeypatch.setattr(automation_module,"DEFAULTS_DIR",tmp_path)
    knowledge=TagDatabase(user/"tags.json")
    knowledge.add_known_tag("example",category="image"); knowledge.save()
    state=SimpleNamespace(
        knowledge=knowledge,
        dataset=DatasetManager(knowledge=knowledge),
        events=EventBus(),
        settings=AppSettings(),
        begin_long_operation=Mock(return_value=(True,"")),
        update_long_operation=Mock(),finish_long_operation=Mock(),
        request_long_operation_cancel=Mock(return_value=True),
    )
    page=automation_module.AutomationPage(state)
    page.show(); app.processEvents()
    page.rule_goal_buttons["all"].click(); app.processEvents()
    return app,page,state,automation_module


def _items(page,storage):
    from PySide6.QtCore import Qt

    return [
        page.rule_tree.topLevelItem(index)
        for index in range(page.rule_tree.topLevelItemCount())
        if page.rule_tree.topLevelItem(index).data(0,Qt.UserRole)[0]==storage
    ]


def _variable_item(page,name):
    from PySide6.QtCore import Qt

    for index in range(page.value_tree.topLevelItemCount()):
        item=page.value_tree.topLevelItem(index)
        if item.data(0,Qt.UserRole)[2]==name:return item
    raise AssertionError(f"Reusable value row {name!r} was not found")


def test_rule_edit_replaces_the_old_user_rule_in_one_verified_write(
    monkeypatch,tmp_path,
):
    from PySide6.QtWidgets import QDialog

    app,page,_state,module=_page(monkeypatch,tmp_path)
    try:
        page.repository.add_rule("ignore_rules",("old noise",),"")
        page.refresh(); app.processEvents()
        item=_items(page,"repository")[0]
        page.rule_tree.setCurrentItem(item); app.processEvents()
        class Dialog:
            def __init__(self,*_args,save_callback=None,**_kwargs):
                self.save_callback=save_callback
            def exec(self):
                assert self.save_callback(*self.values())
                return QDialog.Accepted
            def values(self):
                return "Always ignore SDXL Tag",["new noise"],""
        monkeypatch.setattr(module,"RuleEditorDialog",Dialog)
        original_save=page.repository.user.save_verified; saves=[]
        monkeypatch.setattr(
            page.repository.user,"save_verified",
            lambda *args,**kwargs:(
                saves.append(True),original_save(*args,**kwargs)
            )[1],
        )

        page.edit_rule(); app.processEvents()

        payload=json.loads(page.repository.user.path.read_text(encoding="utf-8"))
        assert saves==[True]
        assert [record["tag"] for record in payload["ignore_rules"]]==["new noise"]
    finally:
        page.close(); app.processEvents()


@pytest.mark.parametrize("source",("repository","modern"))
def test_rule_type_conversion_is_held_before_either_store_changes(monkeypatch,tmp_path,source):
    from PySide6.QtWidgets import QDialog
    from core import MergeRule

    app,page,state,module=_page(monkeypatch,tmp_path)
    try:
        for tag in ("broad","specific","result"):
            state.knowledge.add_known_tag(tag,category="image")
        if source=="repository":
            page.repository.add_rule("ignore_rules",("broad",),"")
            proposed=("Merge SDXL Tags",["broad","specific"],"result")
        else:
            state.knowledge.merge_rules["stable"] = MergeRule(
                "stable",["broad","specific"],"result",
            )
            proposed=("Always ignore SDXL Tag",["broad"],"")
        state.knowledge.save(); page.refresh(); page.rule_goal_buttons["all"].click(); app.processEvents()
        row=_items(page,source)[0]
        page.rule_tree.setCurrentItem(row); app.processEvents()
        before_rules=page.repository.user.path.read_bytes() if page.repository.user.path.exists() else None
        before_knowledge=state.knowledge.path.read_bytes()
        warnings=[]
        monkeypatch.setattr(module.QMessageBox,"warning",lambda _parent,_title,message:warnings.append(message))
        class Dialog:
            def __init__(self,*_args,save_callback=None,**_kwargs):
                self.save_callback=save_callback
            def values(self):return proposed
            def exec(self):
                assert not self.save_callback(*self.values())
                return QDialog.Rejected
        monkeypatch.setattr(module,"RuleEditorDialog",Dialog)

        page.edit_rule(); app.processEvents()

        current_rules=page.repository.user.path.read_bytes() if page.repository.user.path.exists() else None
        assert current_rules==before_rules
        assert state.knowledge.path.read_bytes()==before_knowledge
        assert warnings and "two-store conversion cannot be saved safely yet" in warnings[-1]
    finally:
        page.close(); app.processEvents()


def test_modern_rule_edit_keeps_stable_identity_through_editor_save(monkeypatch,tmp_path):
    from PySide6.QtWidgets import QDialog
    from core import MergeRule

    app,page,state,module=_page(monkeypatch,tmp_path)
    try:
        for tag in ("broad","specific","result","new broad","new specific","new result"):
            state.knowledge.add_known_tag(tag,category="image")
        original=MergeRule(
            "stable",["broad","specific"],"result",
            require_review=False,extras={"future_field":{"kept":True}},
        )
        state.knowledge.merge_rules[original.id]=original
        state.knowledge.save(); page.refresh(); page.rule_goal_buttons["all"].click(); app.processEvents()
        page.rule_tree.setCurrentItem(_items(page,"modern")[0]); app.processEvents()
        class Dialog:
            def __init__(self,*_args,save_callback=None,**_kwargs):
                self.save_callback=save_callback
            def values(self):return "Merge SDXL Tags",["new broad","new specific"],"new result"
            def exec(self):
                assert self.save_callback(*self.values())
                return QDialog.Accepted
        monkeypatch.setattr(module,"RuleEditorDialog",Dialog)

        page.edit_rule(); app.processEvents()

        saved=TagDatabase(state.knowledge.path).merge_rules[original.id]
        assert saved.source_tags==["new broad","new specific"]
        assert saved.target_tag=="new result"
        assert saved.extras==original.extras and not saved.require_review
    finally:
        page.close(); app.processEvents()


def test_template_rule_holds_missing_companion_tag_before_repository_write(monkeypatch,tmp_path):
    from PySide6.QtWidgets import QDialog

    app,page,state,module=_page(monkeypatch,tmp_path)
    try:
        state.knowledge.add_known_tag("specific",category="image"); state.knowledge.save()
        page.repository.set_variable("color",("blue",))
        page.refresh(); page.rule_goal_buttons["all"].click(); app.processEvents()
        before_rules=page.repository.user.path.read_bytes()
        before_knowledge=state.knowledge.path.read_bytes(); warnings=[]
        monkeypatch.setattr(module.QMessageBox,"warning",lambda _parent,_title,message:warnings.append(message))
        class Dialog:
            def __init__(self,*_args,save_callback=None,**_kwargs):
                self.save_callback=save_callback
            def values(self):
                return "Merge SDXL Tags",["broad {color}","specific"],"unknown result"
            def exec(self):
                assert not self.save_callback(*self.values())
                return QDialog.Rejected
        monkeypatch.setattr(module,"RuleEditorDialog",Dialog)

        page.edit_rule(new=True); app.processEvents()

        assert page.repository.user.path.read_bytes()==before_rules
        assert state.knowledge.path.read_bytes()==before_knowledge
        assert warnings and "Create Selected Tag" in warnings[-1]
        assert "unknown result" in warnings[-1]
    finally:
        page.close(); app.processEvents()


@pytest.mark.parametrize("target_layer",("default","user","override","empty_override","case_variant"))
def test_variable_rename_refuses_another_existing_lexical_list(tmp_path,target_layer):
    defaults_path=tmp_path/"defaults.json"
    user_path=tmp_path/"user.json"
    defaults_path.write_text(json.dumps(_rules(variables={
        "finish_test":["matte"]} if target_layer=="default" else {})),encoding="utf-8")
    target_name="FINISH_TEST" if target_layer=="case_variant" else "finish_test"
    user_values={"fabric_test":["linen"]}
    if target_layer in {"user","case_variant"}:user_values[target_name]=["matte"]
    overrides={target_name:[] if target_layer=="empty_override" else ["matte"]} if target_layer in {"override","empty_override"} else {}
    user_path.write_text(json.dumps(_rules(
        variables=user_values,variable_overrides=overrides,
    )),encoding="utf-8")
    repository=AutomationRuleRepository(defaults_path,user_path)
    original=user_path.read_bytes()

    with pytest.raises(ValueError,match="already exist"):
        repository.edit_variable("User","fabric_test","finish_test",("silk",),expected_values=("linen",))

    assert user_path.read_bytes()==original
    assert repository.combined()["variables"][target_name if target_layer=="case_variant" else "finish_test"]==(
        [] if target_layer=="empty_override" else ["matte"]
    )


def test_variable_edit_retry_refuses_changed_original_list(tmp_path):
    defaults_path=tmp_path/"defaults.json"
    user_path=tmp_path/"user.json"
    defaults_path.write_text(json.dumps(_rules()),encoding="utf-8")
    user_path.write_text(json.dumps(_rules(variables={"fabric_test":["linen"]})),encoding="utf-8")
    stale=AutomationRuleRepository(defaults_path,user_path)
    newer=AutomationRuleRepository(defaults_path,user_path)
    newer.edit_variable("User","fabric_test","fabric_test",("cotton",))
    external=user_path.read_bytes()

    with pytest.raises(RuntimeError,match="newer saved rules were left unchanged"):
        stale.edit_variable("User","fabric_test","fabric_renamed",("silk",),expected_values=("linen",))
    with pytest.raises(ValueError,match="changed"):
        stale.edit_variable("User","fabric_test","fabric_renamed",("silk",),expected_values=("linen",))
    assert user_path.read_bytes()==external
    assert stale.combined()["variables"]["fabric_test"]==["cotton"]


def test_renaming_default_plus_user_list_does_not_leave_old_user_values(tmp_path):
    defaults_path=tmp_path/"defaults.json"
    user_path=tmp_path/"user.json"
    defaults_path.write_text(json.dumps(_rules(variables={"fabric_test":["linen"]})),encoding="utf-8")
    user_path.write_text(json.dumps(_rules(variables={"fabric_test":["cotton"]})),encoding="utf-8")
    repository=AutomationRuleRepository(defaults_path,user_path)

    repository.edit_variable("Default + User","fabric_test","fabric_renamed",("silk",),
        expected_values=("linen","cotton"))

    payload=json.loads(user_path.read_text(encoding="utf-8"))
    assert payload["variables"]=={}
    assert payload["variable_overrides"]=={"fabric_test":[],"fabric_renamed":["silk"]}
    assert repository.combined()["variables"]=={"fabric_test":[],"fabric_renamed":["silk"]}


def test_variable_edit_stale_error_reloads_newer_rows_and_retry_succeeds(
    monkeypatch,tmp_path,
):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    app,page,_state,_module=_page(monkeypatch,tmp_path)
    try:
        page.repository.set_variable("old_name",("old value",))
        page.refresh(); app.processEvents()
        page.value_tree.setCurrentItem(_variable_item(page,"old_name"))
        newer=AutomationRuleRepository(
            page.repository.defaults.path,page.repository.user.path,
        )
        newer.set_variable("from_newer",("kept",))
        external=page.repository.user.path.read_bytes()
        def edit_retained_draft():
            dialog=QApplication.activeModalWidget()
            assert isinstance(dialog,_module.ReusableValueEditorDialog)
            dialog.name_input.setText("renamed")
            dialog.values_input.setText("first retry")
            dialog.save_button.click()
            assert dialog.isVisible()
            assert "newer saved rules were left unchanged" in dialog.error.text()
            assert dialog.name_input.text()=="renamed"
            assert dialog.values_input.text()=="first retry"
            assert page.repository.user.path.read_bytes()==external
            dialog.values_input.setText("retry succeeds")
            dialog.save_button.click()
        QTimer.singleShot(0,edit_retained_draft)
        page.edit_variable(); app.processEvents()

        assert page.repository.user.path.read_bytes()!=external
        assert _variable_item(page,"from_newer").text(1)=="kept"

        payload=json.loads(page.repository.user.path.read_text(encoding="utf-8"))
        assert payload["variables"]=={"from_newer":["kept"]}
        assert payload["variable_overrides"]=={"renamed":["retry succeeds"]}
        assert _variable_item(page,"renamed").text(1)=="retry succeeds"
    finally:
        page.close(); app.processEvents()


def test_cancelling_an_ordinary_value_dialog_performs_no_write(
    monkeypatch,tmp_path,
):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication,QDialogButtonBox

    app,page,_state,_module=_page(monkeypatch,tmp_path)
    try:
        before=page.repository.user.path.exists(); saves=[]
        monkeypatch.setattr(
            page.repository.user,"save_verified",lambda *args,**kwargs:saves.append(True),
        )
        def cancel_draft():
            dialog=QApplication.activeModalWidget()
            assert isinstance(dialog,_module.ReusableValueEditorDialog)
            dialog.name_input.setText("cancelled")
            dialog.values_input.setText("uncommitted")
            dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel).click()
        QTimer.singleShot(0,cancel_draft)
        page.edit_variable(new=True); app.processEvents()

        assert page.repository.user.path.exists()==before
        assert saves==[]
    finally:
        page.close(); app.processEvents()


def test_rules_table_ctrl_selects_exact_rows_and_deletes_them_in_one_batch(
    monkeypatch,tmp_path,
):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QAbstractItemView,QMessageBox

    app,page,state,_module=_page(monkeypatch,tmp_path)
    try:
        page.resize(1280,800)
        page.activateWindow()
        page.rule_tree.setFocus(Qt.MouseFocusReason)
        QTest.qWait(25)
        page.repository.user.data["ignore_rules"]=[
            {"tag":value,"intent":"reject_incoming_evidence"}
            for value in ("batch first","batch keep middle","batch third")
        ]
        page.repository.user.save(); page.refresh(); app.processEvents()
        page.rule_search.setText("batch"); QTest.qWait(25); app.processEvents()
        rows=_items(page,"repository")
        assert page.rule_tree.selectionMode()==QAbstractItemView.ExtendedSelection
        assert len(rows)==3 and all(not row.isHidden() for row in rows)

        def click_row(row,modifier):
            page.rule_tree.scrollToItem(row); QTest.qWait(10); app.processEvents()
            rectangle=page.rule_tree.visualItemRect(row)
            assert rectangle.isValid()
            assert page.rule_tree.viewport().rect().contains(rectangle.center())
            QTest.mouseClick(
                page.rule_tree.viewport(),Qt.LeftButton,modifier,
                rectangle.center(),
            )
            QTest.qWait(10); app.processEvents()

        click_row(rows[0],Qt.NoModifier)
        assert len(page.selected_rules())==1
        click_row(rows[2],Qt.ShiftModifier)
        app.processEvents()
        assert len(page.selected_rules())==3
        page.rule_search.setText("batch first"); app.processEvents()
        assert len(page.selected_rules())==1
        assert page.rule_selection_status.text()=="1 Automation rule selected: 1 My rule"
        page.rule_search.setText("batch"); app.processEvents()

        page.rule_tree.clearSelection()
        click_row(rows[0],Qt.NoModifier)
        click_row(rows[2],Qt.ControlModifier)
        app.processEvents()

        assert len(page.selected_rules())==2
        assert page.rule_selection_status.text()=="2 Automation rules selected: 2 My rules"
        assert page.delete_rule_button.text()=="Delete 2 Rules…"
        assert page.delete_rule_button.isEnabled()
        assert not page.edit_rule_button.isEnabled()

        before=page.repository.user.path.read_bytes(); knowledge_before=state.knowledge.path.read_bytes()
        monkeypatch.setattr(QMessageBox,"question",lambda *args:QMessageBox.No)
        page.delete_rule(); app.processEvents()
        assert page.repository.user.path.read_bytes()==before
        assert len(page.selected_rules())==2

        saves=[]; original_save=page.repository.user.save_verified
        monkeypatch.setattr(
            page.repository.user,"save_verified",
            lambda *args,**kwargs:(saves.append(True),original_save(*args,**kwargs))[1],
        )
        questions=[]
        monkeypatch.setattr(
            QMessageBox,"question",
            lambda *args:(questions.append(args),QMessageBox.Yes)[1],
        )
        page.delete_rule(); app.processEvents()

        payload=json.loads(page.repository.user.path.read_text(encoding="utf-8"))
        assert [rule["tag"] for rule in payload["ignore_rules"]]==["batch keep middle"]
        assert saves==[True]
        assert "Delete 2 selected Automation rules?" in questions[0][2]
        assert state.knowledge.path.read_bytes()==knowledge_before
        assert page.rule_search.text()=="batch"
        assert page.rule_selection_status.text()=="No rules selected"
        assert "Deleted 2 selected rules" in page.header.status.text()
        assert any(
            event["event"]=="knowledge_changed"
            for event in state.events.recent()
        )
    finally:
        page.close(); app.processEvents()


def test_system_knowledge_multi_delete_rejects_stale_authority(tmp_path):
    from core import MergeRule

    path=tmp_path/"tags.json"; knowledge=TagDatabase(path)
    knowledge.merge_rules["selected"]=MergeRule(
        "selected",["shirt","blue shirt"],"blue shirt",require_review=False,
    )
    knowledge.save()
    newer=TagDatabase(path)
    newer.add_known_tag("newer external tag",category="image")
    newer.save(); external=path.read_bytes()

    with pytest.raises(RuntimeError,match="System Knowledge changed"):
        knowledge.delete_merge_rules_verified(("selected",))

    assert path.read_bytes()==external
    assert "selected" in knowledge.merge_rules


def test_modern_rule_replacement_is_one_verified_in_place_write(monkeypatch,tmp_path):
    from copy import deepcopy
    from core import MergeRule

    path=tmp_path/"tags.json"; knowledge=TagDatabase(path)
    original=MergeRule(
        "stable_rule",["broad tag","specific tag"],"result tag",
        require_review=False,extras={"intent":"training_projection","future_field":{"kept":True}},
    )
    knowledge.merge_rules[original.id]=deepcopy(original); knowledge.save()
    saves=[]; save_verified=knowledge.save_verified
    monkeypatch.setattr(
        knowledge,"save_verified",
        lambda *args,**kwargs:(saves.append(True),save_verified(*args,**kwargs))[1],
    )

    updated=knowledge.replace_merge_rule_verified(
        original.id,deepcopy(original),["other broad","other specific"],"other result",
    )

    assert saves==[True]
    assert updated.id==original.id and updated.extras==original.extras
    assert updated.require_review is False
    assert updated.source_tags==["other broad","other specific"]
    reloaded=TagDatabase(path).merge_rules[original.id]
    assert reloaded.to_dict()==updated.to_dict()


def test_modern_rule_replacement_failure_keeps_saved_original(monkeypatch,tmp_path):
    from copy import deepcopy
    from core import MergeRule

    path=tmp_path/"tags.json"; knowledge=TagDatabase(path)
    original=MergeRule("stable_rule",["broad","specific"],"result",extras={"future":7})
    knowledge.merge_rules[original.id]=deepcopy(original); knowledge.save()
    before=path.read_bytes()
    monkeypatch.setattr(knowledge,"save_verified",lambda **_kwargs:(_ for _ in ()).throw(OSError("synthetic write failure")))

    with pytest.raises(OSError,match="synthetic write failure"):
        knowledge.replace_merge_rule_verified(
            original.id,deepcopy(original),["other broad","other specific"],"other result",
        )

    assert path.read_bytes()==before
    assert knowledge.merge_rules[original.id].to_dict()==original.to_dict()


@pytest.mark.parametrize("operation",("add","replace"))
def test_modern_rule_save_and_reload_failure_restores_live_state(monkeypatch,tmp_path,operation):
    from copy import deepcopy
    from core import MergeRule

    path=tmp_path/"tags.json"; knowledge=TagDatabase(path)
    original=MergeRule("stable_rule",["broad","specific"],"result")
    knowledge.merge_rules[original.id]=deepcopy(original); knowledge.save()
    before=path.read_bytes()
    monkeypatch.setattr(
        knowledge,"save_verified",
        lambda **_kwargs:(_ for _ in ()).throw(OSError("synthetic write failure")),
    )
    monkeypatch.setattr(
        knowledge,"load",
        lambda:(_ for _ in ()).throw(OSError("synthetic reload failure")),
    )

    with pytest.raises(OSError,match="synthetic write failure"):
        if operation=="add":
            knowledge.add_merge_rule_verified(
                ["new broad","new specific"],"new result",
            )
        else:
            knowledge.replace_merge_rule_verified(
                original.id,deepcopy(original),
                ["new broad","new specific"],"new result",
            )

    assert path.read_bytes()==before
    assert list(knowledge.merge_rules)==[original.id]
    assert knowledge.merge_rules[original.id].to_dict()==original.to_dict()
    assert all(
        knowledge.find(name) is None
        for name in ("new broad","new specific","new result")
    )


def test_modern_rule_replacement_rejects_stale_bytes_and_reloads(tmp_path):
    from copy import deepcopy
    from core import MergeRule

    path=tmp_path/"tags.json"; knowledge=TagDatabase(path)
    original=MergeRule("stable_rule",["broad","specific"],"result")
    knowledge.merge_rules[original.id]=deepcopy(original); knowledge.save()
    newer=TagDatabase(path)
    newer.add_known_tag("external tag",category="image"); newer.save()
    external=path.read_bytes()

    with pytest.raises(RuntimeError,match="System Knowledge changed"):
        knowledge.replace_merge_rule_verified(
            original.id,deepcopy(original),["other broad","other specific"],"other result",
        )

    assert path.read_bytes()==external
    assert knowledge.find("external tag") is not None
    assert knowledge.merge_rules[original.id].to_dict()==original.to_dict()


def test_rules_table_holds_mixed_authority_selection_without_partial_delete(
    monkeypatch,tmp_path,
):
    from PySide6.QtWidgets import QMessageBox
    from core import MergeRule

    app,page,state,_module=_page(monkeypatch,tmp_path)
    try:
        page.repository.user.data["ignore_rules"]=[
            {"tag":"user selected","intent":"reject_incoming_evidence"},
        ]
        page.repository.user.save()
        state.knowledge.merge_rules["system_selected"]=MergeRule(
            "system_selected",["shirt","blue shirt"],"blue shirt",
            require_review=False,
        )
        state.knowledge.save(); page.refresh(); app.processEvents()
        automation=_items(page,"repository")[0]; system=_items(page,"modern")[0]
        automation.setSelected(True); system.setSelected(True); app.processEvents()
        before_automation=page.repository.user.path.read_bytes()
        before_system=state.knowledge.path.read_bytes(); questions=[]
        monkeypatch.setattr(QMessageBox,"question",lambda *args:questions.append(args))

        assert not page.delete_rule_button.isEnabled()
        assert "across Automation rules and System Knowledge" in page.rule_selection_status.text()
        page.delete_rule(); app.processEvents()

        assert not questions
        assert page.repository.user.path.read_bytes()==before_automation
        assert state.knowledge.path.read_bytes()==before_system
    finally:
        page.close(); app.processEvents()


def test_system_knowledge_multi_delete_uses_one_verified_save(monkeypatch,tmp_path):
    from PySide6.QtWidgets import QMessageBox
    from core import MergeRule

    app,page,state,_module=_page(monkeypatch,tmp_path)
    try:
        for index in range(2):
            rule_id=f"system_{index}"
            state.knowledge.merge_rules[rule_id]=MergeRule(
                rule_id,["shirt",f"variant {index}"],f"variant {index}",
                require_review=False,
            )
        state.knowledge.save(); page.refresh(); app.processEvents()
        for item in _items(page,"modern"):item.setSelected(True)
        app.processEvents()
        saves=[]; original_save=state.knowledge.save_verified
        monkeypatch.setattr(
            state.knowledge,"save_verified",
            lambda *args,**kwargs:(saves.append(True),original_save(*args,**kwargs))[1],
        )
        monkeypatch.setattr(QMessageBox,"question",lambda *args:QMessageBox.Yes)

        page.delete_rule(); app.processEvents()

        assert not state.knowledge.merge_rules
        assert saves==[True]
        assert len(list((state.knowledge.path.parent/"backups"/"tag-autosave").glob("*")))==1
    finally:
        page.close(); app.processEvents()
