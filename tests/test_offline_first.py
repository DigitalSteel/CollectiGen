from __future__ import annotations

import socket
import urllib.request


def test_complete_qt_workspace_constructs_with_network_strictly_blocked(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")

    def forbidden(*_args,**_kwargs):
        raise AssertionError("ordinary CollectiGen startup attempted network access")

    monkeypatch.setattr(socket,"create_connection",forbidden)
    monkeypatch.setattr(socket.socket,"connect",forbidden)
    monkeypatch.setattr(urllib.request,"urlopen",forbidden)
    monkeypatch.setattr(urllib.request,"urlretrieve",forbidden)

    from PySide6.QtWidgets import QApplication
    from qt_app.main_window import TagManagerWindow

    app=QApplication.instance() or QApplication([])
    window=TagManagerWindow()
    window.show(); app.processEvents()
    assert window.PAGE_NAMES==(
        "Dashboard","Ingest","Dataset","Review Center",
        "Tag Encyclopedia","Rules & Automation","Setup","Generate","Training",
    )
    assert not window.settings.check_updates_on_startup
    window.close(); app.processEvents()


def test_runtime_model_loading_contract_forbids_hidden_fetches():
    from core.ai_interrogation import Florence2Backend,JoyCaptionBackend,WDEva02Backend
    import inspect

    wd_source=inspect.getsource(WDEva02Backend.analyze_many)
    joy_source=inspect.getsource(JoyCaptionBackend._load_pipeline_resource)
    florence_source=inspect.getsource(Florence2Backend._load_pipeline_resource)
    assert "snapshot_download" not in wd_source
    assert '"local_files_only":True' in joy_source
    assert "trust_remote_code=False" in joy_source
    assert florence_source.count("local_files_only=True")==2
    assert florence_source.count("trust_remote_code=False")==2
