from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from core import MissingTagExceptionStore,MissingTagSearch


def _payload(search: MissingTagSearch, values, **extra):
    return {
        **extra,
        "schema_version":2,
        "search_exceptions":{search.key:list(values)},
    }


def test_malformed_future_and_non_object_sources_fail_closed_without_rewrite(tmp_path):
    search=MissingTagSearch("solo")
    cases=(b"{broken",b"[]",json.dumps({
        "schema_version":999,"search_exceptions":{search.key:["library:a.png"]},
    }).encode("utf-8"))
    for number,raw in enumerate(cases):
        path=tmp_path/f"exceptions-{number}.json"; path.write_bytes(raw)
        store=MissingTagExceptionStore(path)

        assert store.source_error
        for mutate in (
            lambda:store.hide(search,[tmp_path/"a.png"],tmp_path,"library"),
            lambda:store.show(search,[tmp_path/"a.png"],tmp_path,"library"),
            lambda:store.update_keys(search,hide=("library:a.png",)),
            lambda:store.clear(search),
            lambda:store.forget_image(tmp_path/"a.png",tmp_path,library_id="library"),
            lambda:store.bind_legacy_library("library"),
            lambda:store.save(),
        ):
            with pytest.raises(RuntimeError,match="left unchanged|unsupported"):
                mutate()
            assert path.read_bytes()==raw


def test_unreadable_source_blocks_reads_and_mutations(monkeypatch,tmp_path):
    path=tmp_path/"exceptions.json"; path.write_text("{}",encoding="utf-8")
    real_read_bytes=Path.read_bytes

    def unavailable(target):
        if target==path:
            raise PermissionError("locked")
        return real_read_bytes(target)

    monkeypatch.setattr(Path,"read_bytes",unavailable)
    store=MissingTagExceptionStore(path); search=MissingTagSearch("solo")

    assert "unavailable" in store.source_error
    with pytest.raises(RuntimeError,match="unavailable"):
        store.count(search)
    with pytest.raises(RuntimeError,match="unavailable"):
        store.clear(search)


def test_unknown_fields_survive_verified_mutation_and_valid_no_ops_are_byte_exact(tmp_path):
    path=tmp_path/"exceptions.json"; search=MissingTagSearch("solo")
    path.write_text(json.dumps(_payload(
        search,["library:a.png"],future_extension={"kept":[1,2,3]},
    ),indent=2)+"\n",encoding="utf-8")
    store=MissingTagExceptionStore(path)

    store.hide(search,[tmp_path/"b.png"],tmp_path,"library")
    assert json.loads(path.read_text(encoding="utf-8"))["future_extension"]=={
        "kept":[1,2,3],
    }
    saved=path.read_bytes()
    backups=tuple(store.backup_root.iterdir())
    store.hide(search,[tmp_path/"b.png"],tmp_path,"library")
    store.show(search,[tmp_path/"absent.png"],tmp_path,"library")
    assert path.read_bytes()==saved
    assert tuple(store.backup_root.iterdir())==backups


def test_two_live_stores_detect_external_change_and_reload_newer_state(tmp_path):
    path=tmp_path/"exceptions.json"; search=MissingTagSearch("solo")
    first=MissingTagExceptionStore(path); second=MissingTagExceptionStore(path)
    first.hide(search,[tmp_path/"a.png"],tmp_path,"library")
    first_bytes=path.read_bytes()

    with pytest.raises(RuntimeError,match="changed after this action opened"):
        second.hide(search,[tmp_path/"b.png"],tmp_path,"library")

    assert path.read_bytes()==first_bytes
    assert second.hidden(search,tmp_path/"a.png",tmp_path,"library")
    assert not second.hidden(search,tmp_path/"b.png",tmp_path,"library")


@pytest.mark.parametrize("failure",("write","readback"))
def test_failed_verified_save_restores_exact_file_and_memory(monkeypatch,tmp_path,failure):
    path=tmp_path/"exceptions.json"; search=MissingTagSearch("solo")
    store=MissingTagExceptionStore(path)
    store.hide(search,[tmp_path/"a.png"],tmp_path,"library")
    original=path.read_bytes()

    if failure=="write":
        monkeypatch.setattr(
            store,"_save_atomic",
            lambda:(_ for _ in ()).throw(OSError("write failed")),
        )
    else:
        def corrupt_readback():
            path.write_text("{broken",encoding="utf-8")
        monkeypatch.setattr(store,"_save_atomic",corrupt_readback)

    with pytest.raises((OSError,json.JSONDecodeError)):
        store.hide(search,[tmp_path/"b.png"],tmp_path,"library")

    assert path.read_bytes()==original
    assert store.hidden(search,tmp_path/"a.png",tmp_path,"library")
    assert not store.hidden(search,tmp_path/"b.png",tmp_path,"library")
    manifests=[
        json.loads(item.read_text(encoding="utf-8"))
        for item in store.backup_root.glob("*/recovery.json")
    ]
    assert any(manifest["status"]=="restored" for manifest in manifests)


def test_restart_recovers_pending_exact_backup_before_loading(tmp_path):
    path=tmp_path/"exceptions.json"; search=MissingTagSearch("solo")
    original=(json.dumps(_payload(search,["library:a.png"]),indent=2)+"\n").encode()
    path.write_bytes(b"damaged write")
    recovery=path.parent/"backups"/"missing-tag-exceptions"/"transaction"
    recovery.mkdir(parents=True)
    (recovery/f"0_{path.name}").write_bytes(original)
    manifest={
        "status":"pending",
        "files":[{
            "target":str(path.resolve()),"backup":f"0_{path.name}","existed":True,
        }],
    }
    (recovery/"recovery.json").write_text(json.dumps(manifest),encoding="utf-8")

    store=MissingTagExceptionStore(path)

    assert path.read_bytes()==original
    assert store.hidden(search,tmp_path/"a.png",tmp_path,"library")
    assert json.loads((recovery/"recovery.json").read_text(encoding="utf-8"))[
        "status"
    ]=="recovered"


def test_legacy_binding_and_library_root_move_keep_stable_identity(tmp_path):
    old_root=tmp_path/"old"; new_root=tmp_path/"new"
    old_root.mkdir(); new_root.mkdir()
    path=tmp_path/"exceptions.json"; search=MissingTagSearch("solo")
    path.write_text(json.dumps({
        "schema_version":1,"search_exceptions":{search.key:["folder/image.png"]},
    }),encoding="utf-8")
    store=MissingTagExceptionStore(path)

    assert store.bind_legacy_library("stable-library")==1
    assert store.hidden(
        search,old_root/"folder"/"image.png",old_root,"stable-library",
    )
    assert store.hidden(
        search,new_root/"folder"/"image.png",new_root,"stable-library",
    )
    with pytest.raises(ValueError,match="outside its named library"):
        store.image_key(tmp_path/"elsewhere.png",new_root,"stable-library")


def test_dataset_discloses_damaged_exception_storage(monkeypatch,tmp_path):
    from PySide6.QtWidgets import QMessageBox
    from qt_app.dataset_page import DatasetPage

    path=tmp_path/"exceptions.json"; path.write_text("{broken",encoding="utf-8")
    warning=SimpleNamespace(setText=Mock(),setVisible=Mock())
    button=SimpleNamespace(setEnabled=Mock(),setToolTip=Mock())
    header=SimpleNamespace(set_status=Mock())
    page=SimpleNamespace(
        exceptions=MissingTagExceptionStore(path),
        exception_storage_warning=warning,
        manage_exceptions_button=button,
        header=header,
    )
    page._sync_exception_storage_state=lambda:DatasetPage._sync_exception_storage_state(page)
    critical=Mock(); monkeypatch.setattr(QMessageBox,"critical",critical)

    assert not DatasetPage._exception_storage_ready(page)
    warning.setVisible.assert_called_with(True)
    button.setEnabled.assert_called_with(False)
    header.set_status.assert_called()
    assert "malformed" in critical.call_args.args[2]


def test_dataset_blocks_exception_dependent_workflows_before_image_changes(monkeypatch):
    from qt_app.dataset_page import DatasetPage

    readiness=Mock(return_value=False)
    batch=SimpleNamespace(
        batch_mode="missing",batch_search=object(),
        _exception_storage_ready=readiness,
    )
    DatasetPage.apply_batch_page(batch)
    readiness.assert_called_once_with()

    start=SimpleNamespace(
        dataset=SimpleNamespace(roots=(Path("library"),)),
        batch_kind=SimpleNamespace(currentIndex=lambda:1),
        _exception_storage_ready=Mock(return_value=False),
    )
    DatasetPage.start_batch_review(start)
    start._exception_storage_ready.assert_called_once_with()

    manage=SimpleNamespace(
        current_record=SimpleNamespace(image_path=Path("library/image.png")),
        dataset=object(),_exception_storage_ready=Mock(return_value=False),
    )
    monkeypatch.setattr(DatasetPage,"_storage_scope_ready",lambda *_args,**_kwargs:True)
    DatasetPage.manage_exceptions(manage)
    manage._exception_storage_ready.assert_called_once_with()
