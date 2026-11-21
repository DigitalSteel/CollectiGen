from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QApplication
from core.video_decoder import VideoDecodeError
from suite_core.manager.window import create_window, unconfigured


def test_manager_close_waits_for_exact_decoder_owners(tmp_path):
    app = QApplication.instance() or QApplication([])
    session = SimpleNamespace(state="ready", admitted=SimpleNamespace(
        layout=SimpleNamespace(data_root=tmp_path)))
    window = create_window(unconfigured(datetime.now(timezone.utc)),
                           normal_entry_session=session)
    window.show()
    state = window.generation_state()
    lifetime = state.video_decoder_lifetime
    owner = lifetime.acquire()
    child = SimpleNamespace(code=None)
    reader = SimpleNamespace(alive=True)
    owner.owners(child=SimpleNamespace(poll=lambda: child.code),
                 threads=(SimpleNamespace(is_alive=lambda: reader.alive),))
    owner.finish()
    assert not window.close()
    assert window.state is state
    assert not state.jobs.shutting_down
    assert "Video decoder work" in window.statusBar().currentMessage()
    with pytest.raises(VideoDecodeError, match="Retry after Setup finishes"):
        lifetime.acquire()
    child.code = 0
    assert not window.close()
    assert window.state is state
    reader.alive = False
    assert window.close()
    assert not hasattr(window, "state")
    app.processEvents()
