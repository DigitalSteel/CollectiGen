from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import core.application_migrations as migrations
import core.settings as settings_module
from core import AppSettings
from core.settings import (
    DEFAULT_UPDATE_CHANNEL,SETTINGS_HISTORY_LIMIT,SETTINGS_RECOVERY_LIMIT,
    SettingsRecoveryRequiredError,SettingsRecoveryState,
)
from core.application_migrations import (
    ApplicationMigrationError,
    MigrationStep,
    run_application_migrations,
)
from core.application_update import (
    ApplicationUpdateService,
    ReleaseAssetSource,
    UpdateServiceError,
    mark_active_update_healthy,
    mark_active_update_starting,
    request_update_rollback,
)
from release_contract import (
    ReleaseArtifact,
    ReleaseContractError,
    SemVer,
    VerifiedReleaseManifest,
    verify_portable_package,
    verify_release_manifest,
)


FIXTURES = Path(__file__).parent / "fixtures" / "legacy"
MANIFEST_NAME = "collectigen-release.json"
SIGNATURE_NAME = "collectigen-release.json.sig"
_TEST_N = base64.b64decode(
    "nLxMQ31uC9BpIh+7LdytYPYhIvR5N1fiHk+RUb4Hr6DEItFbqG9HCmUq1cWHnT13kRdkprl6zdw+D3xYe8pflND1jD74uwDKWZLHpMXaLq6hzEZvv7DW5Gg5CWlDLIf/tOxjVvzqVImhhTTcdeSSywJyPeNAhcihQfAafhVnJoE2QK21Kh8eVD6KupA7JG9ELpCroEAlvDe0MQqDPJbNL3tAOIs0HcQ6Ji2CudPRLVyddyqF/BWoV5SZly3oOkw1t6idXoi/M/VkS+dpVk5iITn57hDgP1qEOEhNSIvFIPfZArTE1i2tVz7rkBgyPdsUaEUudXttD2rSz9YoK+UoRQ=="
)
_TEST_D = base64.b64decode(
    "Aa3Kq1ZmnV3IIoNwf9dDTCyWwkcYHU2lsGltxxBgCLOSJkVT1AQNIMFgqhWJlFeaNkWn4FlQRXA8gfH1CK5sQ63RU4VBKM+jWz5FQTCVW7anKQcAH2+Hfb7YDY/BFnMGfCukDMR8xhcLUd/1FJY0NFR8YMlUYZp6j7hAsGUOS81GOsWba1zL2TqjYT7IWuQWpqDQCqPrbh9EAEcOE+0XuLbLFgcSX5qAIFdmahz5acsui3bot0vDv4frAJdi2CW9NokfyQC4BJwOF0sFkbfajvfLBlKOCTE5KK3yshLJop7+mFYPu/deUETOxnV9fwf66p8FLbGMd4fPks43PkLw6Q=="
)
_DIGEST_INFO = bytes.fromhex("3031300d060960864801650304020105000420")


def _b64url(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _trust_store() -> dict:
    return {
        "schema_version": 1,
        "keys": [{
            "key_id": "test-release-key",
            "algorithm": "rsa-pkcs1v15-sha256",
            "status": "active",
            "modulus": _b64url(_TEST_N),
            "exponent": 65537,
        }],
    }


def _sign(raw: bytes) -> bytes:
    size = len(_TEST_N)
    digest_info = _DIGEST_INFO + hashlib.sha256(raw).digest()
    encoded = b"\x00\x01" + b"\xff" * (size - len(digest_info) - 3) + b"\x00" + digest_info
    signature = pow(int.from_bytes(encoded, "big"), int.from_bytes(_TEST_D, "big"), int.from_bytes(_TEST_N, "big"))
    return json.dumps({
        "schema_version": 1,
        "key_id": "test-release-key",
        "algorithm": "rsa-pkcs1v15-sha256",
        "manifest_sha256": hashlib.sha256(raw).hexdigest(),
        "signature": base64.b64encode(signature.to_bytes(size, "big")).decode("ascii"),
    }).encode("utf-8")


def _write_portable_archive(folder: Path, version: str = "0.11.0") -> tuple[Path, str]:
    package = folder / f"CollectiGen-{version}-windows-x64"
    (package / "data" / "defaults").mkdir(parents=True)
    (package / "app.bin").write_bytes(b"verified application")
    (package / "data" / "defaults" / "defaults.json").write_text('{"safe":true}\n',encoding="utf-8")
    files = []
    for path in sorted(value for value in package.rglob("*") if value.is_file()):
        files.append({
            "path": path.relative_to(package).as_posix(),
            "size_bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        })
    portable = {
        "schema_version": 2,
        "artifact": "collectigen-portable-windows-x64",
        "product_name": "CollectiGen",
        "application_version": version,
        "runtime_manifest_sha256": "0" * 64,
        "payload_file_count": len(files),
        "payload_size_bytes": sum(value["size_bytes"] for value in files),
        "files": files,
    }
    portable_path = package / "portable-package.json"
    portable_path.write_text(json.dumps(portable,indent=2)+"\n",encoding="utf-8")
    portable_digest = hashlib.sha256(portable_path.read_bytes()).hexdigest()
    archive_path = folder / f"CollectiGen-{version}-windows-x64.zip"
    with zipfile.ZipFile(archive_path,"w",zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(value for value in package.rglob("*") if value.is_file()):
            archive.write(path,path.relative_to(folder).as_posix())
    return archive_path,portable_digest


def _write_offline_bundle(
    folder: Path,
    *,
    version: str = "0.11.0",
    channel: str = "stable",
    damage_artifact: bool = False,
) -> tuple[Path,dict]:
    artifact,portable_digest=_write_portable_archive(folder,version)
    artifact_bytes=artifact.read_bytes()
    manifest = {
        "schema_version": 1,
        "product": "collectigen",
        "version": version,
        "channel": channel,
        "published_at": "2026-07-18T00:00:00Z",
        "supported_from": "0.4.0",
        "release_notes": "Sanitized upgrade fixture.",
        "artifacts": [{
            "name": artifact.name,
            "kind": "portable-windows-x64",
            "sha256": hashlib.sha256(artifact_bytes).hexdigest(),
            "size_bytes": len(artifact_bytes),
            "portable_manifest_sha256": portable_digest,
        }],
    }
    manifest_bytes=(json.dumps(manifest,indent=2)+"\n").encode("utf-8")
    signature_bytes=_sign(manifest_bytes)
    if damage_artifact:
        artifact.write_bytes(artifact_bytes+b"damage")
    bundle=folder/f"CollectiGen-{version}-offline-update.zip"
    with zipfile.ZipFile(bundle,"w",zipfile.ZIP_STORED) as archive:
        archive.writestr(MANIFEST_NAME,manifest_bytes)
        archive.writestr(SIGNATURE_NAME,signature_bytes)
        archive.write(artifact,artifact.name)
    return bundle,manifest


def test_public_source_download_verifier_checks_signature_archive_and_inventory(tmp_path):
    source=tmp_path/"release"; source.mkdir()
    bundle,manifest=_write_offline_bundle(source)
    manifest_path=source/MANIFEST_NAME
    signature_path=source/SIGNATURE_NAME
    with zipfile.ZipFile(bundle) as archive:
        manifest_path.write_bytes(archive.read(manifest_path.name))
        signature_path.write_bytes(archive.read(signature_path.name))
    trust_path=source/"release-trust.json"
    trust_path.write_text(json.dumps(_trust_store()),encoding="utf-8")
    portable=source/manifest["artifacts"][0]["name"]
    script=Path(__file__).resolve().parents[1]/"tools"/"Verify-ReleaseDownload.ps1"
    command=[
        "powershell","-NoProfile","-ExecutionPolicy","Bypass","-File",str(script),
        "-PortableArchive",str(portable),"-ManifestPath",str(manifest_path),
        "-SignaturePath",str(signature_path),"-TrustStorePath",str(trust_path),
    ]
    verified=subprocess.run(command,capture_output=True,text=True,check=False)
    assert verified.returncode==0,verified.stdout+verified.stderr
    assert "CollectiGen release verification passed" in verified.stdout

    original_signature=signature_path.read_bytes()
    signature=json.loads(original_signature)
    signature["signature"]=("A" if signature["signature"][0]!="A" else "B")+signature["signature"][1:]
    signature_path.write_text(json.dumps(signature),encoding="utf-8")
    bad_signature=subprocess.run(command,capture_output=True,text=True,check=False)
    assert bad_signature.returncode!=0
    assert "signature is invalid" in bad_signature.stdout+bad_signature.stderr
    signature_path.write_bytes(original_signature)

    portable.write_bytes(portable.read_bytes()+b"damage")
    rejected=subprocess.run(command,capture_output=True,text=True,check=False)
    assert rejected.returncode!=0
    assert "byte size is invalid" in rejected.stdout+rejected.stderr


class _Response(io.BytesIO):
    def __init__(self,value: bytes,status: int=200):
        super().__init__(value); self.status=status
    def getcode(self): return self.status


@pytest.mark.parametrize(("channel","version"),(("stable","0.11.0"),("beta","0.12.0-beta.1")))
def test_github_stable_and_beta_channels_accept_collectigen_signed_assets(tmp_path,channel,version):
    source=tmp_path/channel; source.mkdir(); bundle,manifest=_write_offline_bundle(
        source,version=version,channel=channel
    )
    with zipfile.ZipFile(bundle) as archive:
        manifest_bytes=archive.read(MANIFEST_NAME)
        signature_bytes=archive.read(SIGNATURE_NAME)
    artifact=manifest["artifacts"][0]
    urls={
        "manifest":f"https://github.com/DigitalSteel7/CollectiGen/releases/download/test/{MANIFEST_NAME}",
        "signature":f"https://github.com/DigitalSteel7/CollectiGen/releases/download/test/{SIGNATURE_NAME}",
        "artifact":f"https://github.com/DigitalSteel7/CollectiGen/releases/download/test/{artifact['name']}",
    }
    release_payload={
        "tag_name":f"v{version}","draft":False,"prerelease":channel=="beta","html_url":"https://github.com/DigitalSteel7/CollectiGen/releases/test",
        "assets":[
            {"name":MANIFEST_NAME,"browser_download_url":urls["manifest"],"size":len(manifest_bytes)},
            {"name":SIGNATURE_NAME,"browser_download_url":urls["signature"],"size":len(signature_bytes)},
            {"name":artifact["name"],"browser_download_url":urls["artifact"],"size":artifact["size_bytes"],"digest":f"sha256:{artifact['sha256']}"},
        ],
    }
    api="https://api.github.com/repos/DigitalSteel7/CollectiGen"
    mapping={
        f"{api}/releases/latest":json.dumps(release_payload).encode(),
        f"{api}/releases?per_page=20":json.dumps([{"draft":False,"prerelease":False},release_payload]).encode(),
        urls["manifest"]:manifest_bytes,
        urls["signature"]:signature_bytes,
    }
    def opener(request,timeout=0): return _Response(mapping[request.full_url])
    trust=tmp_path/f"{channel}-trust.json"; trust.write_text(json.dumps(_trust_store()),encoding="utf-8")
    candidate=ApplicationUpdateService(tmp_path,"0.10.0",trust_store=trust,opener=opener).check(channel)
    assert candidate and candidate.release.version==version and candidate.release.channel==channel


def test_beta_channel_selects_highest_semver_prerelease_from_unordered_github_list(tmp_path):
    service=ApplicationUpdateService(tmp_path,"0.87.0")
    payloads=[
        {"tag_name":"v0.88.0-alpha.2","draft":False,"prerelease":True},
        {"tag_name":"v0.88.0-beta.1","draft":False,"prerelease":True},
        {"tag_name":"v0.88.0-alpha.10","draft":False,"prerelease":True},
        {"tag_name":"not-semver","draft":False,"prerelease":True},
        {"tag_name":"v0.89.0","draft":False,"prerelease":True},
    ]
    service._request=lambda _url,**_kwargs: json.dumps(payloads).encode()

    selected=service._release_payload("beta")

    assert selected["tag_name"]=="v0.88.0-beta.1"


def test_unavailable_network_is_a_no_write_result(tmp_path):
    trust=tmp_path/"trust.json"; trust.write_text(json.dumps(_trust_store()),encoding="utf-8")
    def unavailable(*_args,**_kwargs): raise OSError("offline fixture")
    service=ApplicationUpdateService(tmp_path,"0.10.0",trust_store=trust,opener=unavailable)
    with pytest.raises(UpdateServiceError,match="unavailable"):
        service.check("stable")
    assert not service.state_root.exists()


def test_interrupted_download_resumes_from_the_partial_byte(tmp_path):
    payload=b"complete verified download"
    artifact=ReleaseArtifact("application.zip","portable-windows-x64",hashlib.sha256(payload).hexdigest(),len(payload),"0"*64)
    source=ReleaseAssetSource(artifact.name,"https://github.com/DigitalSteel7/CollectiGen/releases/download/test/application.zip",len(payload))
    service=ApplicationUpdateService(tmp_path,"0.10.0",opener=lambda *_args,**_kwargs:None)
    part=service.state_root/"downloads"/(artifact.name+".part"); part.parent.mkdir(parents=True); part.write_bytes(payload[:9])
    seen=[]
    def opener(request,timeout=0):
        seen.append(request.headers.get("Range")); return _Response(payload[9:],206)
    service.opener=opener
    result=service._download(source,artifact)
    assert result.read_bytes()==payload and seen==["bytes=9-"]


def test_cancelled_update_download_retains_only_resumable_partial_state(tmp_path):
    payload=b"a"*(2*1024*1024+17)
    artifact=ReleaseArtifact(
        "application.zip","portable-windows-x64",
        hashlib.sha256(payload).hexdigest(),len(payload),"0"*64,
    )
    source=ReleaseAssetSource(
        artifact.name,
        "https://github.com/DigitalSteel7/CollectiGen/releases/download/test/application.zip",
        len(payload),
    )
    service=ApplicationUpdateService(
        tmp_path,"0.10.0",opener=lambda *_args,**_kwargs:_Response(payload),
    )
    checks=0
    def should_cancel():
        nonlocal checks
        checks+=1
        return checks>=3
    with pytest.raises(InterruptedError,match="cancelled safely"):
        service._download(source,artifact,should_cancel=should_cancel)
    part=service.state_root/"downloads"/(artifact.name+".part")
    assert part.is_file() and part.stat().st_size==1024*1024
    assert not (service.state_root/"pending-update.json").exists()


def test_cancelled_pending_copy_never_queues_update(tmp_path):
    (tmp_path/"portable-package.json").write_text(json.dumps({
        "schema_version":2,"artifact":"collectigen-portable-windows-x64",
    }),encoding="utf-8")
    payload=b"a"*(2*1024*1024+17); source=tmp_path/"application.zip"
    source.write_bytes(payload)
    artifact=ReleaseArtifact(
        source.name,"portable-windows-x64",hashlib.sha256(payload).hexdigest(),
        len(payload),"0"*64,
    )
    release=VerifiedReleaseManifest(
        "0.11.0","stable","2026-07-18T00:00:00Z","Notes.","0.10.0",
        (artifact,),"test-release-key","1"*64,{},
    )
    checks=0
    def should_cancel():
        nonlocal checks
        checks+=1
        return checks>=3
    service=ApplicationUpdateService(tmp_path,"0.10.0")
    with pytest.raises(InterruptedError,match="cancelled safely"):
        service._queue(release,b"manifest",b"signature",source,should_cancel)
    assert not (service.state_root/"pending-update.json").exists()
    pending=service.state_root/"pending"/release.version
    assert not (pending/source.name).exists()
    assert not (pending/"collectigen-release.json").exists()
    assert not (pending/"collectigen-release.json.sig").exists()
    assert not list(pending.glob("*.tmp"))


def test_semver_and_detached_release_signature_contract():
    assert SemVer.parse("0.11.0").compare(SemVer.parse("0.11.0-beta.2")) > 0
    assert SemVer.parse("0.11.0-beta.10").compare(SemVer.parse("0.11.0-beta.2")) > 0
    manifest={
        "schema_version":1,"product":"collectigen","version":"0.11.0","channel":"stable",
        "published_at":"2026-07-18T00:00:00Z","supported_from":"0.4.0","release_notes":"Verified notes.",
        "artifacts":[{"name":"TagManager-0.11.0.zip","kind":"portable-windows-x64","sha256":"1"*64,"size_bytes":10,"portable_manifest_sha256":"2"*64}],
    }
    raw=(json.dumps(manifest,sort_keys=True)+"\n").encode()
    verified=verify_release_manifest(raw,_sign(raw),_trust_store(),expected_channel="stable")
    assert verified.version=="0.11.0" and verified.key_id=="test-release-key"
    with pytest.raises(ReleaseContractError,match="signature"):
        verify_release_manifest(raw+b" ",_sign(raw),_trust_store())
    with pytest.raises(ReleaseContractError, match="semantic version"):
        SemVer.parse("0.11.0-beta.01")
    with pytest.raises(ReleaseContractError, match="trust store schema"):
        verify_release_manifest(raw, _sign(raw), {**_trust_store(), "schema_version": 2})


def test_settings_update_preserves_unknown_future_fields_and_retires_alias(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({
        "inbox_directory": "D:/Sanitized/Incoming",
        "future_release_setting": {"exact": [1, 2, 3]},
    }), encoding="utf-8")
    settings = AppSettings.load(path)
    settings.update_channel = "beta"
    settings.check_updates_on_startup = True
    settings.save(path)
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["ingest_directory"] == "D:/Sanitized/Incoming"
    assert payload["update_channel"] == "beta"
    assert payload["check_updates_on_startup"] is True
    assert payload["future_release_setting"] == {"exact": [1, 2, 3]}
    assert "inbox_directory" not in payload


def test_alpha_defaults_to_prerelease_without_overwriting_saved_channel(tmp_path):
    assert DEFAULT_UPDATE_CHANNEL=="beta"
    assert AppSettings().update_channel=="beta"

    missing_channel=tmp_path/"missing-channel.json"
    missing_channel.write_text("{}",encoding="utf-8")
    assert AppSettings.load(missing_channel).update_channel=="beta"

    saved_stable=tmp_path/"saved-stable.json"
    saved_stable.write_text(
        json.dumps({"update_channel":"stable"}),encoding="utf-8",
    )
    assert AppSettings.load(saved_stable).update_channel=="stable"

    invalid_saved=tmp_path/"invalid-channel.json"
    invalid_saved.write_text(
        json.dumps({"update_channel":"future-nightly"}),encoding="utf-8",
    )
    assert AppSettings.load(invalid_saved).update_channel=="stable"


def test_startup_update_check_is_opt_in_and_uses_selected_channel(monkeypatch):
    import qt_app.main_window as module

    candidate=SimpleNamespace(release=SimpleNamespace(version="0.88.0-alpha.2"))
    service=SimpleNamespace(installed_package=True,check=Mock(return_value=candidate))
    monkeypatch.setattr(
        "core.application_update.ApplicationUpdateService",
        lambda *_args,**_kwargs:service,
    )

    class Signal:
        def __init__(self):self.callback=None
        def connect(self,callback):self.callback=callback

    class Task:
        created=None
        def __init__(self,_jobs,_name,worker,**_kwargs):
            self.worker=worker
            self.signals=SimpleNamespace(
                complete=Signal(),failed=Signal(),cancelled=Signal(),
            )
            self.started=False
            Task.created=self
        def start(self):self.started=True

    monkeypatch.setattr(module,"CoordinatedCallTask",Task)
    status=Mock()
    window=SimpleNamespace(
        _startup_update_task=None,
        settings=SimpleNamespace(
            check_updates_on_startup=True,update_channel="beta",
        ),
        state=SimpleNamespace(jobs=SimpleNamespace(shutting_down=False)),
        statusBar=Mock(return_value=status),
        _startup_update_check_complete=Mock(),
        _startup_update_check_failed=Mock(),
    )

    module.TagManagerWindow.check_startup_updates(window)

    assert Task.created is window._startup_update_task
    assert Task.created.started
    assert Task.created.worker(None) is candidate
    service.check.assert_called_once_with("beta")


def test_startup_update_candidate_shows_notes_before_preparing(monkeypatch):
    import qt_app.main_window as module

    release=SimpleNamespace(
        version="0.88.0-alpha.2",channel="beta",release_notes="# Changes\n\nSafe update.",
    )
    candidate=SimpleNamespace(release=release)
    confirm=Mock(return_value=True)
    monkeypatch.setattr(module,"confirm_update_candidate",confirm)
    status=Mock()
    setup=SimpleNamespace(show_section=Mock(),prepare_update=Mock())
    window=SimpleNamespace(
        _startup_update_task=object(),statusBar=Mock(return_value=status),
        navigation=Mock(),setup_page=setup,
        _pending_startup_update_candidate=None,
        _offer_startup_update_candidate=Mock(),
    )

    module.TagManagerWindow._startup_update_check_complete(window,candidate)

    assert window._pending_startup_update_candidate is candidate
    window._offer_startup_update_candidate.assert_called_once_with()

    window._offer_startup_update_candidate=module.TagManagerWindow._offer_startup_update_candidate.__get__(window)
    monkeypatch.setattr(
        module,"QApplication",
        SimpleNamespace(activeModalWidget=lambda:None),
    )
    window._offer_startup_update_candidate()

    confirm.assert_called_once_with(candidate,window)
    window.navigation.setCurrentRow.assert_called_once_with(6)
    setup.show_section.assert_called_once_with("maintenance","updates")
    setup.prepare_update.assert_called_once_with(candidate)


def test_pytest_profile_is_isolated_from_live_development_settings():
    from core.paths import APP_ROOT, CACHE_DIR, USER_DATA_DIR

    assert os.environ.get("TAG_MANAGER_PYTEST") == "1"
    assert os.environ.get("QT_QPA_PLATFORM") == "offscreen"
    assert USER_DATA_DIR != (APP_ROOT / "data" / "user").resolve()
    assert CACHE_DIR != (APP_ROOT / "data" / "cache").resolve()
    assert "isolated-profile-" in USER_DATA_DIR.as_posix()


def test_settings_save_keeps_verified_bounded_recovery_history(tmp_path):
    path=tmp_path/"settings.json"
    settings=AppSettings(working_directory="D:/Sanitized/Original")
    settings.save(path)
    original=path.read_bytes()

    settings.working_directory="D:/Sanitized/Changed"
    settings.save(path)

    snapshots=list((tmp_path/"settings-history").glob("*.json"))
    assert len(snapshots)==1
    assert snapshots[0].read_bytes()==original
    for index in range(SETTINGS_HISTORY_LIMIT+3):
        settings.gallery_page_size=24+index
        settings.save(path)
    assert len(list((tmp_path/"settings-history").glob("*.json")))==SETTINGS_HISTORY_LIMIT


def test_invalid_settings_restore_latest_completely_valid_history_and_preserve_exact_bytes(tmp_path):
    path=tmp_path/"settings.json"
    original_payload={
        "working_directory":"D:/Sanitized/Original",
        "future_release_setting":{"exact":[1,2,3]},
    }
    path.write_text(json.dumps(original_payload),encoding="utf-8")
    changed=AppSettings.load(path)
    changed.working_directory="D:/Sanitized/Changed"
    changed.save(path)
    valid_history=next((tmp_path/"settings-history").glob("*.json"))
    valid_history_bytes=valid_history.read_bytes()
    invalid_bytes=b'{"working_directory": "D:/Sanitized/Broken",'
    path.write_bytes(invalid_bytes)

    recovered=AppSettings.load(path)

    assert recovered.load_report.state is SettingsRecoveryState.RECOVERED
    assert Path(recovered.working_directory)==Path("D:/Sanitized/Original")
    assert recovered._extra["future_release_setting"]=={"exact":[1,2,3]}
    assert path.read_bytes()==valid_history_bytes
    quarantine=Path(recovered.load_report.quarantine_path)
    assert quarantine.read_bytes()==invalid_bytes
    record=json.loads(quarantine.with_name(
        quarantine.name.replace(".invalid.json",".recovery.json")
    ).read_text(encoding="utf-8"))
    assert record["status"]=="recovered_from_history"
    assert record["invalid_sha256"]==hashlib.sha256(invalid_bytes).hexdigest()
    assert record["recovered_sha256"]==hashlib.sha256(valid_history_bytes).hexdigest()


def test_invalid_settings_skip_damaged_newer_history_snapshot(tmp_path):
    path=tmp_path/"settings.json"; history=tmp_path/"settings-history"; history.mkdir()
    older=history/"older.json"
    older.write_text('{"gallery_page_size": 48, "future": "preserved"}',encoding="utf-8")
    newer=history/"newer.json"
    newer.write_text('{"gallery_page_size": "not-a-number"}',encoding="utf-8")
    os.utime(older,(1,1)); os.utime(newer,(2,2))
    path.write_text("[]",encoding="utf-8")

    recovered=AppSettings.load(path)

    assert recovered.load_report.state is SettingsRecoveryState.RECOVERED
    assert recovered.gallery_page_size==48
    assert recovered._extra["future"]=="preserved"
    assert Path(recovered.load_report.recovered_from)==older


@pytest.mark.parametrize(
    "invalid_bytes",
    [
        b"[]",b'{"gallery_page_size":"not-a-number"}',
        b'{"library_profiles":["not-a-record"]}',b"{not-json",
        b'{"show_tooltips":"false"}',b'{"wd_general_threshold":NaN}',
        b'{"recent_directories":[{"not":"a path"}]}',
        b'{"library_profiles":[{"name":[],"root":"D:/Sanitized"}]}',
    ],
)
def test_invalid_settings_without_history_block_saves_until_explicit_safe_defaults(
    tmp_path,invalid_bytes,
):
    path=tmp_path/"settings.json"; path.write_bytes(invalid_bytes)
    settings=AppSettings.load(path)

    assert settings.load_report.state is SettingsRecoveryState.DECISION_REQUIRED
    with pytest.raises(SettingsRecoveryRequiredError,match="Resolve the startup recovery"):
        settings.save(path)
    assert path.read_bytes()==invalid_bytes

    report=settings.use_safe_defaults(path)

    assert report.state is SettingsRecoveryState.SAFE_DEFAULTS
    assert Path(report.quarantine_path).read_bytes()==invalid_bytes
    assert not (tmp_path/"settings-history").exists()
    restored=AppSettings.load(path)
    assert restored.load_report.state is SettingsRecoveryState.CLEAN
    assert restored==AppSettings()
    recovery_records=list((tmp_path/"settings-recovery").glob("*.recovery.json"))
    assert len(recovery_records)==1
    assert json.loads(recovery_records[0].read_text(encoding="utf-8"))["status"]=="safe_defaults"


def test_safe_default_decision_rejects_a_settings_file_that_changed_again(tmp_path):
    path=tmp_path/"settings.json"; path.write_text("[]",encoding="utf-8")
    settings=AppSettings.load(path)
    replacement=b'{"gallery_page_size": 36}'
    path.write_bytes(replacement)

    with pytest.raises(SettingsRecoveryRequiredError,match="changed again"):
        settings.use_safe_defaults(path)

    assert path.read_bytes()==replacement
    assert not (tmp_path/"settings-recovery").exists()


def test_invalid_settings_recovery_scans_only_the_bounded_history(tmp_path):
    path=tmp_path/"settings.json"; history=tmp_path/"settings-history"; history.mkdir()
    valid=history/"old-valid.json"
    valid.write_text('{"gallery_page_size": 48}',encoding="utf-8")
    os.utime(valid,(1,1))
    for index in range(SETTINGS_HISTORY_LIMIT):
        candidate=history/f"invalid-{index:02d}.json"
        candidate.write_text("[]",encoding="utf-8")
        os.utime(candidate,(index+2,index+2))
    invalid=b'{"gallery_page_size":'
    path.write_bytes(invalid)

    settings=AppSettings.load(path)

    assert settings.load_report.state is SettingsRecoveryState.DECISION_REQUIRED
    assert path.read_bytes()==invalid
    assert not (tmp_path/"settings-recovery").exists()


def test_unavailable_settings_block_replacement_without_quarantine_identity(
    tmp_path,monkeypatch,
):
    path=tmp_path/"settings.json"; path.write_text('{"gallery_page_size": 36}',encoding="utf-8")
    original_read_bytes=Path.read_bytes
    monkeypatch.setattr(
        Path,"read_bytes",
        lambda self: (
            (_ for _ in ()).throw(PermissionError("synthetic unavailable settings"))
            if self==path else original_read_bytes(self)
        ),
    )

    settings=AppSettings.load(path)

    assert settings.load_report.state is SettingsRecoveryState.UNAVAILABLE
    assert not settings.load_report.can_use_safe_defaults
    with pytest.raises(SettingsRecoveryRequiredError,match="unavailable"):
        settings.use_safe_defaults(path)
    assert not (tmp_path/"settings-recovery").exists()


def test_failed_settings_recovery_restores_the_exact_invalid_authority(
    tmp_path,monkeypatch,
):
    path=tmp_path/"settings.json"; history=tmp_path/"settings-history"; history.mkdir()
    (history/"valid.json").write_text('{"gallery_page_size": 48}',encoding="utf-8")
    invalid_bytes=b'{"gallery_page_size":'
    path.write_bytes(invalid_bytes)
    monkeypatch.setattr(
        settings_module,"_finalize_settings_recovery_record",
        lambda *_args,**_kwargs:(_ for _ in ()).throw(OSError("synthetic finalize failure")),
    )

    settings=AppSettings.load(path)

    assert settings.load_report.state is SettingsRecoveryState.DECISION_REQUIRED
    assert path.read_bytes()==invalid_bytes
    with pytest.raises(SettingsRecoveryRequiredError):
        settings.save(path)


def test_settings_recovery_retention_is_bounded_without_removing_unknown_records(tmp_path):
    path=tmp_path/"settings.json"
    for index in range(SETTINGS_RECOVERY_LIMIT+3):
        path.write_bytes(f"invalid-{index}".encode())
        settings=AppSettings.load(path)
        assert settings.load_report.state is SettingsRecoveryState.DECISION_REQUIRED
        settings.use_safe_defaults(path)
    recovery=tmp_path/"settings-recovery"
    assert len(list(recovery.glob("*.recovery.json")))==SETTINGS_RECOVERY_LIMIT
    assert len(list(recovery.glob("*.invalid.json")))==SETTINGS_RECOVERY_LIMIT


def test_settings_recovery_preflight_defaults_to_close_and_discloses_unchanged_authority(
    tmp_path,monkeypatch,
):
    from PySide6.QtWidgets import QApplication,QMessageBox
    from qt_app.main_window import (
        run_settings_recovery_preflight,settings_recovery_dialog_content,
    )

    app=QApplication.instance() or QApplication([])
    path=tmp_path/"settings.json"; invalid=b"[invalid-settings]"; path.write_bytes(invalid)
    settings=AppSettings.load(path)
    title,message,details=settings_recovery_dialog_content(settings)
    assert title=="Settings need recovery"
    assert "no library will be opened" in message
    for protected in (
        "Image Knowledge","System Knowledge","TXT","Metadata","images","models",
        "optional components",
    ):
        assert protected in message
    assert "invalid-settings" not in message+details
    inspected=[]

    def choose_defaults(box):
        buttons={button.text():button for button in box.buttons()}
        inspected.append((
            box.defaultButton().text(),box.escapeButton().text(),
            buttons["Use Safe Defaults"].accessibleName(),
        ))
        buttons["Use Safe Defaults"].click()
        return 0

    monkeypatch.setattr(QMessageBox,"exec",choose_defaults)
    monkeypatch.setattr(QMessageBox,"information",lambda *_args,**_kwargs:QMessageBox.Ok)

    assert run_settings_recovery_preflight(settings,None,settings_path=path)
    assert inspected[0][0]=="Close CollectiGen"
    assert inspected[0][1]=="Close CollectiGen"
    assert inspected[0][2]=="Use Safe Defaults"
    assert path.read_bytes()!=invalid
    assert Path(settings.load_report.quarantine_path).read_bytes()==invalid
    app.processEvents()


def test_settings_recovery_preflight_close_keeps_invalid_settings_and_stops_startup(
    tmp_path,monkeypatch,
):
    from PySide6.QtWidgets import QApplication,QMessageBox
    from qt_app.main_window import run_settings_recovery_preflight

    app=QApplication.instance() or QApplication([])
    path=tmp_path/"settings.json"; invalid=b"[]"; path.write_bytes(invalid)
    settings=AppSettings.load(path)

    def choose_close(box):
        next(button for button in box.buttons() if button.text()=="Close CollectiGen").click()
        return 0

    monkeypatch.setattr(QMessageBox,"exec",choose_close)

    assert not run_settings_recovery_preflight(settings,None,settings_path=path)
    assert path.read_bytes()==invalid
    assert not (tmp_path/"settings-recovery").exists()
    app.processEvents()


def test_cancelled_settings_preflight_opens_no_persistent_application_state(
    tmp_path,monkeypatch,
):
    from PySide6.QtWidgets import QApplication
    import qt_app.main_window as main_window_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.delenv("TAG_MANAGER_UI_TEST",raising=False)
    path=tmp_path/"settings.json"; path.write_text("[]",encoding="utf-8")
    settings=AppSettings.load(path)
    monkeypatch.setattr(
        main_window_module,"run_settings_recovery_preflight",
        lambda *_args,**_kwargs:False,
    )
    monkeypatch.setattr(
        main_window_module,"AppState",
        lambda *_args,**_kwargs:(_ for _ in ()).throw(
            AssertionError("persistent application state opened before settings recovery")
        ),
    )

    window=main_window_module.TagManagerWindow(settings=settings)

    assert window.startup_cancelled
    assert not hasattr(window,"state")
    window.deleteLater(); app.processEvents()


def test_portable_inventory_and_offline_update_are_fully_verified(tmp_path):
    installed=tmp_path/"installed"; installed.mkdir()
    (installed/"portable-package.json").write_text(
        '{"schema_version":2,"artifact":"collectigen-portable-windows-x64","application_version":"0.10.0"}',
        encoding="utf-8",
    )
    trust=installed/"data"/"defaults"/"release-trust.json"; trust.parent.mkdir(parents=True); trust.write_text(json.dumps(_trust_store()),encoding="utf-8")
    source=tmp_path/"source"; source.mkdir(); bundle,_=_write_offline_bundle(source)
    prepared=ApplicationUpdateService(installed,"0.10.0",trust_store=trust).prepare_offline_bundle(bundle)
    assert prepared.version=="0.11.0" and prepared.artifact.is_file()
    pending=json.loads(prepared.pending_state.read_text(encoding="utf-8"))
    assert pending["status"]=="ready" and pending["source_version"]=="0.10.0"

    extra_bundle = tmp_path / "extra-offline-update.zip"
    shutil.copy2(bundle, extra_bundle)
    with zipfile.ZipFile(extra_bundle, "a") as archive:
        archive.writestr("unexpected.txt", "not part of the signed transport")
    with pytest.raises(UpdateServiceError, match="exactly"):
        ApplicationUpdateService(installed, "0.10.0", trust_store=trust).prepare_offline_bundle(extra_bundle)

    damaged=tmp_path/"damaged"; damaged.mkdir(); bad_bundle,_=_write_offline_bundle(damaged,version="0.12.0",damage_artifact=True)
    with pytest.raises(UpdateServiceError,match="size|SHA-256"):
        ApplicationUpdateService(installed,"0.10.0",trust_store=trust).prepare_offline_bundle(bad_bundle)


@pytest.mark.parametrize("relative",["data/user/private.json","data/optional-components/profile.bin"])
def test_portable_inventory_rejects_mutable_or_unlisted_state(tmp_path,relative):
    archive,_=_write_portable_archive(tmp_path)
    with zipfile.ZipFile(archive) as source:
        extract=tmp_path/"extract"; source.extractall(extract)
    package=next(extract.iterdir())
    verify_portable_package(package,expected_version="0.11.0")
    added=package/relative; added.parent.mkdir(parents=True,exist_ok=True)
    added.write_text("{}",encoding="utf-8")
    with pytest.raises(ReleaseContractError,match="inventory mismatch"):
        verify_portable_package(package,expected_version="0.11.0")


@pytest.mark.skipif(os.name!="nt",reason="The restart-time updater targets supported Windows packages.")
@pytest.mark.parametrize("recovery_kind", ["interrupted_apply", "failed_startup", "manual_rollback"])
def test_restart_helper_applies_then_recovers_exact_snapshot(tmp_path, recovery_kind):
    installed=tmp_path/"installed"; (installed/"data"/"defaults").mkdir(parents=True)
    (installed/"data"/"user").mkdir(parents=True)
    optional=installed/"data"/"optional-components"; optional.mkdir(parents=True)
    optional_marker=optional/"installed-components.json"
    optional_marker.write_text('{"profile_ids":["wd-cpu"]}',encoding="utf-8")
    (installed/"app.bin").write_bytes(b"previous application")
    (installed/"obsolete.bin").write_bytes(b"retired application file")
    settings_payload={
        "value":"before",
        "working_directory":"D:/Sanitized/Working",
        "dataset_directory":"D:/Sanitized/Dataset",
        "problems_directory":"D:/Sanitized/Problems",
        "ai_models_directory":"D:/Sanitized/Models",
        "future_location_policy":{"retain":True},
    }
    (installed/"data"/"user"/"settings.json").write_text(
        json.dumps(settings_payload),encoding="utf-8",
    )
    (installed/"portable-package.json").write_text(
        json.dumps({
            "schema_version": 2,
            "artifact": "collectigen-portable-windows-x64",
            "application_version": "0.10.0",
            "files": [{"path": "app.bin"}, {"path": "obsolete.bin"}],
        }),
        encoding="utf-8",
    )
    trust=installed/"data"/"defaults"/"release-trust.json"; trust.write_text(json.dumps(_trust_store()),encoding="utf-8")
    source=tmp_path/"source"; source.mkdir(); bundle,_=_write_offline_bundle(source)
    ApplicationUpdateService(installed,"0.10.0",trust_store=trust).prepare_offline_bundle(bundle)
    helper=Path(__file__).resolve().parents[1]/"tools"/"Apply-PendingUpdate.ps1"
    command=["powershell","-NoProfile","-ExecutionPolicy","Bypass","-File",str(helper),"-ApplicationRoot",str(installed)]
    first=subprocess.run(command,capture_output=True,text=True,timeout=30)
    assert first.returncode==0,first.stderr
    assert (installed/"app.bin").read_bytes()==b"verified application"
    assert not (installed/"obsolete.bin").exists()
    assert optional_marker.read_text(encoding="utf-8")=='{"profile_ids":["wd-cpu"]}'
    assert json.loads((installed/"data"/"user"/"settings.json").read_text(encoding="utf-8"))==settings_payload
    active=json.loads((installed/"data"/"update-state"/"active-update.json").read_text(encoding="utf-8-sig"))
    assert active["status"]=="launch_ready"
    if recovery_kind == "interrupted_apply":
        active["status"] = "applying"
        (installed/"data"/"update-state"/"active-update.json").write_text(
            json.dumps(active),
            encoding="utf-8",
        )
    elif recovery_kind == "failed_startup":
        concurrent=subprocess.run(command,capture_output=True,text=True,timeout=30)
        assert concurrent.returncode==0 and (installed/"app.bin").read_bytes()==b"verified application"
        assert mark_active_update_starting(installed, "0.11.0", process_id=os.getpid())
        still_starting=subprocess.run(command,capture_output=True,text=True,timeout=30)
        assert still_starting.returncode==0 and (installed/"app.bin").read_bytes()==b"verified application"
        active=json.loads((installed/"data"/"update-state"/"active-update.json").read_text(encoding="utf-8-sig"))
        active["application_process_id"] = 2_147_483_647
        (installed/"data"/"update-state"/"active-update.json").write_text(
            json.dumps(active),
            encoding="utf-8",
        )
    else:
        assert mark_active_update_starting(installed, "0.11.0", process_id=os.getpid())
        assert mark_active_update_healthy(installed, "0.11.0")
        assert request_update_rollback(installed, "0.11.0") == "0.10.0"
    (installed/"data"/"user"/"settings.json").write_text('{"value":"partial"}',encoding="utf-8")
    second=subprocess.run(command,capture_output=True,text=True,timeout=30)
    assert second.returncode==0,second.stderr
    assert (installed/"app.bin").read_bytes()==b"previous application"
    assert (installed/"obsolete.bin").read_bytes()==b"retired application file"
    assert json.loads((installed/"data"/"user"/"settings.json").read_text(encoding="utf-8"))==settings_payload
    assert optional_marker.read_text(encoding="utf-8")=='{"profile_ids":["wd-cpu"]}'
    active=json.loads((installed/"data"/"update-state"/"active-update.json").read_text(encoding="utf-8-sig"))
    assert active["status"]=="rolled_back"


@pytest.mark.skipif(os.name!="nt",reason="The restart-time updater targets supported Windows packages.")
def test_restart_helper_write_denial_preserves_current_application(tmp_path):
    installed=tmp_path/"installed"; (installed/"data"/"defaults").mkdir(parents=True)
    (installed/"data"/"user").mkdir(parents=True)
    application=installed/"app.bin"; application.write_bytes(b"previous application")
    settings=installed/"data"/"user"/"settings.json"; settings.write_text('{"value":"before"}',encoding="utf-8")
    (installed/"portable-package.json").write_text(
        json.dumps({
            "schema_version":2,"artifact":"collectigen-portable-windows-x64",
            "application_version":"0.10.0","files":[{"path":"app.bin"}],
        }),encoding="utf-8",
    )
    trust=installed/"data"/"defaults"/"release-trust.json"; trust.write_text(json.dumps(_trust_store()),encoding="utf-8")
    source=tmp_path/"source"; source.mkdir(); bundle,_=_write_offline_bundle(source)
    ApplicationUpdateService(installed,"0.10.0",trust_store=trust).prepare_offline_bundle(bundle)
    helper=Path(__file__).resolve().parents[1]/"tools"/"Apply-PendingUpdate.ps1"
    command=["powershell","-NoProfile","-ExecutionPolicy","Bypass","-File",str(helper),"-ApplicationRoot",str(installed)]
    identity=subprocess.run(
        ["powershell","-NoProfile","-Command","[System.Security.Principal.WindowsIdentity]::GetCurrent().Name"],
        check=True,capture_output=True,text=True,timeout=15,
    ).stdout.strip()
    denied=subprocess.run(
        ["icacls",str(application),"/deny",f"{identity}:(W)"],
        capture_output=True,text=True,timeout=15,
    )
    assert denied.returncode==0,denied.stderr
    try:
        blocked=subprocess.run(command,capture_output=True,text=True,timeout=30)
        assert blocked.returncode!=0
    finally:
        restored=subprocess.run(
            ["icacls",str(application),"/remove:d",identity],
            capture_output=True,text=True,timeout=15,
        )
        assert restored.returncode==0,restored.stderr
    assert application.read_bytes()==b"previous application"
    assert json.loads(settings.read_text(encoding="utf-8"))["value"]=="before"
    recovered=subprocess.run(command,capture_output=True,text=True,timeout=30)
    assert recovered.returncode==0,recovered.stderr
    active=json.loads((installed/"data"/"update-state"/"active-update.json").read_text(encoding="utf-8-sig"))
    assert active["status"]=="launch_ready"
    assert application.read_bytes()==b"verified application"
    assert json.loads(settings.read_text(encoding="utf-8"))["value"]=="before"


def test_sanitized_skipped_version_upgrade_is_sequential_and_idempotent(tmp_path):
    root=tmp_path/"legacy-profile"; shutil.copytree(FIXTURES/"pre_v040",root)
    fixture=root/"legacy_saved_rules.fixture.json"
    (root/"saved_rules.json").write_bytes(fixture.read_bytes())
    fixture.unlink()
    report=run_application_migrations(root,"0.10.0")
    assert report.applied==[
        "legacy-knowledge-v040","consolidate-user-data-v050","legacy-automation-v1",
    ]
    assert report.backup_directory and report.recovery_manifest
    recovery=json.loads(report.recovery_manifest.read_text(encoding="utf-8"))
    assert recovery["status"]=="verified"
    tags=json.loads((root/"data"/"user"/"tags.json").read_text(encoding="utf-8"))
    by_id={value["id"]:value for value in tags["tags"]}
    assert by_id["shared"]["category"]=="clothing_accessories_neckwear"
    assert by_id["shared"]["notes"]=="reviewed local note"
    assert by_id["shared"]["properties"]["foundation"]=="available"
    assert "foundation" in by_id
    discovered=json.loads((root/"data"/"user"/"discovered_tags.json").read_text(encoding="utf-8"))
    assert "candidate tag" in {value["display"] for value in discovered["discovered_tags"]}
    settings=json.loads((root/"data"/"user"/"settings.json").read_text(encoding="utf-8"))
    assert settings["ingest_directory"]=="D:/Sanitized/Incoming" and settings["local_only_setting"] is True
    rules=json.loads((root/"data"/"user"/"automation_rules.json").read_text(encoding="utf-8"))
    assert rules["merge_rules"][0]["requires_review"] is True and rules["merge_rules"][0]["source"]=="legacy_upgrade"
    assert (root/"saved_rules.json").is_file()
    state=root/"data"/"user"/"application-migrations.json"; before=state.stat().st_mtime_ns
    assert run_application_migrations(root,"0.10.0").applied==[] and state.stat().st_mtime_ns==before
    with pytest.raises(ApplicationMigrationError,match="unsafe downgrade"):
        run_application_migrations(root,"0.9.0")


def test_interrupted_migration_recovers_before_any_new_step(tmp_path):
    root=tmp_path/"profile"; settings=root/"data"/"user"/"settings.json"; settings.parent.mkdir(parents=True)
    settings.write_text('{"value":"damaged"}',encoding="utf-8")
    backup=root/"backups"/"application-migrations"/"interrupted"; saved=backup/"files"/"data"/"user"/"settings.json"; saved.parent.mkdir(parents=True)
    saved.write_text('{"value":"before"}',encoding="utf-8")
    recovery={
        "schema_version":1,"status":"prepared","root":str(root.resolve()),
        "files":[{"path":"data/user/settings.json","existed":True,"backup":"files/data/user/settings.json"}],
    }
    (backup/"recovery.json").write_text(json.dumps(recovery),encoding="utf-8")
    report=run_application_migrations(root,"0.10.0")
    assert json.loads(settings.read_text(encoding="utf-8"))["value"]=="before"
    assert "interrupted_recovery" in report.details
    assert json.loads((backup/"recovery.json").read_text(encoding="utf-8"))["status"]=="recovered_after_interruption"
    state=json.loads((root/"data"/"user"/"application-migrations.json").read_text(encoding="utf-8"))
    assert state["last_recovery_manifest"]==str(backup/"recovery.json")


def test_existing_consolidation_marker_never_remerges_stale_root_snapshots(tmp_path):
    root=tmp_path/"current-profile"; user=root/"data"/"user"; user.mkdir(parents=True)
    (user/".consolidated_v1").write_text("20260715_153115\n",encoding="utf-8")
    current={"schema_version":4,"tags":[{"id":"shared","display":"current","notes":"keep current"}],"merge_rules":[]}
    stale={"schema_version":1,"tags":[{"id":"shared","display":"stale","status":"pending"}],"merge_rules":[]}
    (user/"tags.json").write_text(json.dumps(current),encoding="utf-8")
    (root/"data"/"tags.json").write_text(json.dumps(stale),encoding="utf-8")
    report=run_application_migrations(root,"0.10.0")
    assert "legacy-knowledge-v040" not in report.applied and "consolidate-user-data-v050" not in report.applied
    assert json.loads((user/"tags.json").read_text(encoding="utf-8"))==current


def test_failed_application_migration_rolls_back_exact_inputs(tmp_path,monkeypatch):
    root=tmp_path/"profile"; source=root/"data"/"settings.json"; source.parent.mkdir(parents=True)
    source.write_text('{"value":"before"}\n',encoding="utf-8")
    def fail(value: Path):
        (value/"data"/"settings.json").write_text('{"value":"partial"}\n',encoding="utf-8")
        raise RuntimeError("synthetic interruption")
    monkeypatch.setattr(migrations,"MIGRATIONS",(
        MigrationStep("failing-step","fixture","fixture",lambda _root:True,fail),
    ))
    with pytest.raises(ApplicationMigrationError,match="rolled back"):
        run_application_migrations(root,"0.10.0")
    assert json.loads(source.read_text(encoding="utf-8"))["value"]=="before"
    manifests=list((root/"backups"/"application-migrations").glob("*/recovery.json"))
    assert len(manifests)==1 and json.loads(manifests[0].read_text(encoding="utf-8"))["status"]=="rolled_back"


def test_migration_ledger_write_failure_rolls_back_data_and_partial_state(tmp_path, monkeypatch):
    root = tmp_path / "profile"
    source = root / "data" / "settings.json"
    source.parent.mkdir(parents=True)
    source.write_text('{"value":"before"}\n', encoding="utf-8")
    original_atomic_json = migrations._atomic_json

    def fail_after_ledger_write(path: Path, payload: dict):
        original_atomic_json(path, payload)
        if path.name == "application-migrations.json":
            raise OSError("synthetic ledger interruption")

    monkeypatch.setattr(migrations, "_atomic_json", fail_after_ledger_write)
    with pytest.raises(ApplicationMigrationError, match="rolled back"):
        run_application_migrations(root, "0.10.0")
    assert json.loads(source.read_text(encoding="utf-8"))["value"] == "before"
    assert not (root / "data" / "user" / "application-migrations.json").exists()


def test_startup_shell_remains_responsive_while_application_state_builds(tmp_path):
    script = r'''
import json
import logging
import threading
import time

from PySide6 import QtCore, QtWidgets

ticks = []
state_threads = []
events = []
label_texts = []
first_run_values = []
real_dialog = QtWidgets.QDialog
real_label = QtWidgets.QLabel

def note(value):
    events.append(value)
    print("STARTUP_EVENT=" + value, flush=True)

class TrackingDialog(real_dialog):
    def show(self):
        super().show()
        note("startup-shown")
        self.tracker = QtCore.QTimer(self)
        self.tracker.timeout.connect(lambda: ticks.append(time.perf_counter()))
        self.tracker.start(20)
        QtCore.QTimer.singleShot(3000, QtWidgets.QApplication.instance().quit)

QtWidgets.QDialog = TrackingDialog

class TrackingLabel(real_label):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        label_texts.append(self.text())

    def setText(self, value):
        label_texts.append(value)
        super().setText(value)

QtWidgets.QLabel = TrackingLabel

import core
import core.application_migrations
import core.application_update
import qt_app
import qt_app.main_window
import qt_main

core.configure_logging = lambda _root: logging.getLogger("startup-shell-test")
core.application_migrations.run_application_migrations = lambda *_args, **_kwargs: None
core.application_update.mark_active_update_healthy = lambda *_args, **_kwargs: note("healthy")
qt_app.main_window.run_settings_recovery_preflight = lambda *_args, **_kwargs: True

class SlowState:
    def __init__(self, settings):
        note("state-started")
        state_threads.append(threading.current_thread().name)
        self.settings = settings
        core.USER_DATA_DIR.mkdir(parents=True, exist_ok=True)
        (core.USER_DATA_DIR / "created-during-state.json").write_text(
            "{}", encoding="utf-8"
        )
        time.sleep(0.45)
        note("state-finished")

class DummyWindow(QtWidgets.QMainWindow):
    startup_cancelled = False

    def __init__(self, settings, state, genuinely_new_profile=None):
        super().__init__()
        note("window-created")
        self.settings = settings
        self.state = state
        first_run_values.append(genuinely_new_profile)

    def showEvent(self, event):
        super().showEvent(event)
        note("window-shown")
        def stop_application():
            note("quit-requested")
            QtWidgets.QApplication.instance().exit(0)
        QtCore.QTimer.singleShot(100, stop_application)

core.AppState = SlowState
qt_app.TagManagerWindow = DummyWindow
exit_code = qt_main._start_application()
print("STARTUP_RESULT=" + json.dumps({
    "exit_code": exit_code,
    "ticks": len(ticks),
    "state_thread": state_threads[0] if state_threads else "",
    "events": events,
    "label_texts": label_texts,
    "first_run_values": first_run_values,
    "pool_max": QtCore.QThreadPool.globalInstance().maxThreadCount(),
}))
'''
    environment = dict(os.environ)
    environment["QT_QPA_PLATFORM"] = "offscreen"
    environment["TAG_MANAGER_UI_TEST"] = "1"
    environment["TAG_MANAGER_UI_TEST_USER_DATA_DIR"] = str(tmp_path / "state")
    try:
        completed = subprocess.run(
            [sys.executable, "-u", "-c", script],
            cwd=Path(__file__).parents[1],
            env=environment,
            capture_output=True,
            text=True,
            timeout=20,
            check=True,
        )
    except subprocess.TimeoutExpired as exc:
        pytest.fail(f"startup process timed out; stdout={exc.stdout!r}; stderr={exc.stderr!r}")
    line = next(
        value for value in completed.stdout.splitlines()
        if value.startswith("STARTUP_RESULT=")
    )
    result = json.loads(line.removeprefix("STARTUP_RESULT="))
    assert result["exit_code"] == 0
    expected_events = [
        "startup-shown", "state-started", "state-finished",
        "window-created", "window-shown", "healthy", "quit-requested",
    ]
    assert [value for value in result["events"] if value in expected_events] == expected_events
    assert result["ticks"] >= 5
    assert result["state_thread"] != "MainThread"
    assert result["first_run_values"] == [True]
    assert result["pool_max"] in {1,2,3,4}
    assert "Preparing CollectiGen for first use…" in result["label_texts"]
    assert not any("remains responsive" in value for value in result["label_texts"])
