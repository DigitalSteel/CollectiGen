from __future__ import annotations

import json
import zipfile
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from core import (
    AppSettings,DependencyService,PLAIN_LANGUAGE_MODELS,WD_EVA02_MODEL,
    WD_TAGGER_MODELS,
)
from core.ai_interrogation import MODEL_INSTALLATION_MANIFEST,installed_model_revision
from core.ai_interrogation import Florence2Backend,JoyCaptionBackend,WDEva02Backend
from core.dependencies import MODEL_PACK_MANIFEST


def _install_verified_wd(service: DependencyService, content: bytes = b"verified-model") -> Path:
    def install(stage: Path):
        (stage / "model.onnx").write_bytes(content)
        (stage / "selected_tags.csv").write_text("name\n",encoding="utf-8")
    return service._install_model_transactionally(WD_EVA02_MODEL,install)


def _install_verified_model(service: DependencyService,model_id: str) -> Path:
    def install(stage: Path):
        if model_id in WD_TAGGER_MODELS:
            (stage/"model.onnx").write_bytes(b"verified-model")
            (stage/"selected_tags.csv").write_text("name,category\nfixture,0\n",encoding="utf-8")
        else:
            (stage/"config.json").write_text("{}\n",encoding="utf-8")
    return service._install_model_transactionally(model_id,install)


def _damage_pack(source: Path, target: Path) -> None:
    with zipfile.ZipFile(source) as package, zipfile.ZipFile(target,"w",zipfile.ZIP_DEFLATED) as damaged:
        for info in package.infolist():
            payload=package.read(info.filename)
            if info.filename!=MODEL_PACK_MANIFEST and not info.is_dir():
                payload=b"x"*max(1,len(payload))
            damaged.writestr(info.filename,payload)


def test_verified_model_pack_round_trip_is_offline_and_records_exact_revision(tmp_path):
    source=DependencyService(AppSettings(ai_models_directory=str(tmp_path/"source-models")))
    model=_install_verified_wd(source)
    pack=tmp_path/"wd-offline.zip"

    message=source.export_model_pack(WD_EVA02_MODEL,pack)
    info=source.inspect_model_pack(pack)
    assert "Exported verified" in message
    assert info.model_id==WD_EVA02_MODEL and info.file_count>=3
    assert info.size_bytes>=sum(path.stat().st_size for path in model.iterdir() if path.is_file())

    destination=DependencyService(AppSettings(ai_models_directory=str(tmp_path/"destination-models")))
    with ExitStack() as guards:
        guards.enter_context(patch("core.dependencies.urllib.request.urlopen",side_effect=AssertionError("network used")))
        guards.enter_context(patch("core.dependencies.subprocess.run",side_effect=AssertionError("network used")))
        guards.enter_context(patch.object(WDEva02Backend,"download",side_effect=AssertionError("WD download used")))
        guards.enter_context(patch.object(JoyCaptionBackend,"download",side_effect=AssertionError("JoyCaption download used")))
        guards.enter_context(patch.object(Florence2Backend,"download",side_effect=AssertionError("Florence download used")))
        result=destination.import_model_pack(pack)

    installed=destination.wd_model_dir
    assert "offline use" in result
    assert (installed/"model.onnx").read_bytes()==b"verified-model"
    assert (installed/MODEL_INSTALLATION_MANIFEST).is_file()
    assert installed_model_revision(installed,WD_EVA02_MODEL)==info.revision
    assert not list(installed.parent.glob("*.tagmanager-install-*"))
    assert not list(installed.parent.glob("*.tagmanager-previous"))


@pytest.mark.parametrize("model_id",(*WD_TAGGER_MODELS,*PLAIN_LANGUAGE_MODELS))
def test_every_supported_local_ai_model_round_trips_through_offline_pack(tmp_path,model_id):
    source=DependencyService(AppSettings(ai_models_directory=str(tmp_path/"source-models")))
    _install_verified_model(source,model_id)
    pack=tmp_path/(model_id.rsplit("/",1)[-1]+".zip")
    source.export_model_pack(model_id,pack)

    destination=DependencyService(AppSettings(ai_models_directory=str(tmp_path/"destination-models")))
    with ExitStack() as guards:
        guards.enter_context(patch("core.dependencies.urllib.request.urlopen",side_effect=AssertionError("network used")))
        guards.enter_context(patch("core.dependencies.subprocess.run",side_effect=AssertionError("network used")))
        guards.enter_context(patch.object(WDEva02Backend,"download",side_effect=AssertionError("WD download used")))
        guards.enter_context(patch.object(JoyCaptionBackend,"download",side_effect=AssertionError("JoyCaption download used")))
        guards.enter_context(patch.object(Florence2Backend,"download",side_effect=AssertionError("Florence download used")))
        destination.import_model_pack(pack)
    target=destination.model_target(model_id)
    assert installed_model_revision(target,model_id)
    assert all((target/name).is_file() for name in destination._required_model_files(model_id))


@pytest.mark.parametrize("model_id",(*WD_TAGGER_MODELS,*PLAIN_LANGUAGE_MODELS))
def test_damaged_or_space_blocked_pack_preserves_existing_model(tmp_path,model_id):
    source=DependencyService(AppSettings(ai_models_directory=str(tmp_path/"source-models")))
    _install_verified_model(source,model_id); pack=tmp_path/(model_id.rsplit("/",1)[-1]+".zip")
    source.export_model_pack(model_id,pack)
    damaged=tmp_path/"damaged.zip"; _damage_pack(pack,damaged)

    destination=DependencyService(AppSettings(ai_models_directory=str(tmp_path/"destination-models")))
    installed=_install_verified_model(destination,model_id)
    preserved=(installed/destination._required_model_files(model_id)[0]).read_bytes()
    with pytest.raises(RuntimeError,match="verification failed"):
        destination.import_model_pack(damaged)
    assert (installed/destination._required_model_files(model_id)[0]).read_bytes()==preserved

    with patch("core.dependencies.shutil.disk_usage",return_value=SimpleNamespace(free=0)):
        with pytest.raises(RuntimeError,match="only 0 B is available"):
            destination.import_model_pack(pack)
    assert (installed/destination._required_model_files(model_id)[0]).read_bytes()==preserved
    assert not list(installed.parent.glob("*.tagmanager-install-*"))


def test_model_download_failure_and_restart_recover_without_partial_replacement(tmp_path):
    settings=AppSettings(ai_models_directory=str(tmp_path/"models"))
    service=DependencyService(settings); target=service.wd_model_dir
    target.mkdir(parents=True); (target/"existing.marker").write_text("keep",encoding="utf-8")

    def interrupted(stage: Path, _model_id: str):
        (stage/"model.onnx").write_bytes(b"partial")
        raise RuntimeError("connection lost")

    with patch("core.dependencies.WDEva02Backend.download",side_effect=interrupted):
        with pytest.raises(RuntimeError,match="connection lost"):
            service.setup_wd([],download_model=True,model_ids=[WD_EVA02_MODEL])
    assert (target/"existing.marker").read_text(encoding="utf-8")=="keep"
    assert not list(target.parent.glob("*.tagmanager-install-*"))

    backup=target.with_name(target.name+".tagmanager-previous"); target.rename(backup)
    stage=target.with_name(target.name+".tagmanager-install-interrupted"); stage.mkdir()
    (stage/"model.onnx").write_bytes(b"partial")
    recovered=DependencyService(settings)
    assert recovered.recovered_installs==(target,)
    assert (target/"existing.marker").read_text(encoding="utf-8")=="keep"
    assert not backup.exists() and not stage.exists()


def test_model_pack_rejects_unreviewed_identity_and_unlisted_files(tmp_path):
    source=DependencyService(AppSettings(ai_models_directory=str(tmp_path/"models")))
    _install_verified_wd(source); pack=tmp_path/"pack.zip"
    source.export_model_pack(WD_EVA02_MODEL,pack)
    invalid=tmp_path/"invalid.zip"
    with zipfile.ZipFile(pack) as package,zipfile.ZipFile(invalid,"w",zipfile.ZIP_DEFLATED) as output:
        manifest=json.loads(package.read(MODEL_PACK_MANIFEST))
        manifest["revision"]="unreviewed"
        output.writestr(MODEL_PACK_MANIFEST,json.dumps(manifest))
        for info in package.infolist():
            if info.filename!=MODEL_PACK_MANIFEST: output.writestr(info.filename,package.read(info.filename))
        output.writestr("surprise.bin",b"unlisted")
    with pytest.raises(RuntimeError,match="exact reviewed revision"):
        source.inspect_model_pack(invalid)

    unlisted=tmp_path/"unlisted.zip"
    with zipfile.ZipFile(pack) as package,zipfile.ZipFile(unlisted,"w",zipfile.ZIP_DEFLATED) as output:
        for info in package.infolist(): output.writestr(info.filename,package.read(info.filename))
        output.writestr("surprise.bin",b"unlisted")
    with pytest.raises(RuntimeError,match="unlisted or missing"):
        source.inspect_model_pack(unlisted)

    with pytest.raises(RuntimeError,match="outside the installed model folder"):
        source.export_model_pack(WD_EVA02_MODEL,source.wd_model_dir/"nested-pack.zip")


def test_components_exposes_keyboard_named_offline_model_actions(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.dependency_dialog import DependencyDialog

    app=QApplication.instance() or QApplication([])
    panel=DependencyDialog(
        AppSettings(ai_models_directory=str(tmp_path/"models")),embedded=True,
    )
    panel.show(); app.processEvents()
    assert panel.task_tabs.currentIndex()==panel.task_indexes["install"]
    assert not panel.import_pack_button.isVisible()
    panel.select_task("offline")
    assert panel.import_pack_button.isVisible() and panel.import_pack_button.isEnabled()
    assert panel.import_pack_button.accessibleName()=="Import offline model pack"
    assert "without accessing the network" in panel.import_pack_button.accessibleDescription()
    assert panel.export_pack_button.accessibleName()=="Export installed model as offline pack"
    assert panel.import_components_button.isVisible() and panel.import_components_button.isEnabled()
    assert panel.import_components_button.accessibleName()=="Import offline AI component pack"
    assert "without accessing the network" in panel.import_components_button.accessibleDescription()
    assert panel.export_components_button.accessibleName()=="Export installed AI components as offline pack"
    assert panel.local_exiftool_button.isVisible() and panel.local_exiftool_button.isEnabled()
    assert "offline Metadata support" in panel.local_exiftool_button.accessibleName()
    panel.close(); app.processEvents()


def test_setup_offline_transfer_cancel_then_import_uses_exact_pack(
        qt_test_scope, monkeypatch, tmp_path):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from qt_app import dependency_dialog
    from qt_app.pages import SetupPage

    source = DependencyService(AppSettings(
        ai_models_directory=str(tmp_path / "source-models")))
    _install_verified_wd(source)
    pack = tmp_path / "reviewed-model.zip"
    source.export_model_pack(WD_EVA02_MODEL, pack)
    damaged = tmp_path / "damaged-model.zip"
    _damage_pack(pack, damaged)

    settings = AppSettings(ai_models_directory=str(tmp_path / "destination-models"))
    page = qt_test_scope.show(SetupPage(settings), size=(1760, 900))
    page.navigator.search.setText("Import offline model pack")
    qt_test_scope.app.processEvents()
    page.navigator.search.setFocus()
    QTest.keyClick(page.navigator.search, Qt.Key_Return)
    qt_test_scope.app.processEvents()
    panel = page.dependency_panel
    assert panel.task_tabs.currentIndex() == panel.task_indexes["offline"]
    assert panel.import_pack_button.isVisible()
    selection = [pack]
    monkeypatch.setattr(dependency_dialog.QFileDialog, "getOpenFileName",
                        lambda *_args: (str(selection[0]), "CollectiGen model pack"))
    confirmations = []
    errors = []
    answers = iter((dependency_dialog.QMessageBox.No,
                    dependency_dialog.QMessageBox.Yes,
                    dependency_dialog.QMessageBox.Yes))
    def confirm(_parent, title, details):
        confirmations.append((title, details))
        return next(answers)
    monkeypatch.setattr(dependency_dialog.QMessageBox, "question", confirm)
    monkeypatch.setattr(dependency_dialog.QMessageBox, "critical",
                        lambda _parent, title, detail: errors.append((title, detail)))
    import time
    def wait_for(condition):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and not condition():
            qt_test_scope.settle(2)
            time.sleep(.005)
        assert condition()
    with ExitStack() as guards:
        guards.enter_context(patch("core.dependencies.urllib.request.urlopen",
                                   side_effect=AssertionError("network used")))
        QTest.mouseClick(panel.import_pack_button, Qt.LeftButton)
        assert not panel.service.wd_model_dir.exists()
        assert panel.status.text() != "WD EVA02 imported"
        selection[0] = damaged
        QTest.mouseClick(panel.import_pack_button, Qt.LeftButton)
        wait_for(lambda: bool(errors))
        assert errors and errors[-1][0] == "Offline Model Pack Import Failed"
        assert "existing model was preserved" in errors[-1][1]
        assert not panel.service.wd_model_dir.exists()
        assert panel.task_tabs.currentIndex() == panel.task_indexes["offline"]
        selection[0] = pack
        QTest.mouseClick(panel.import_pack_button, Qt.LeftButton)
        wait_for(lambda: "imported" in panel.status.text())
    assert len(confirmations) == 3
    assert all("Install to:" in details for _title, details in confirmations)
    assert "imported" in panel.status.text()
    assert (panel.service.wd_model_dir / "model.onnx").read_bytes() == b"verified-model"
    assert panel.task_tabs.currentIndex() == panel.task_indexes["offline"]
