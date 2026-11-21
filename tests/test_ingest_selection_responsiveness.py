from pathlib import Path
from time import monotonic,sleep
from types import MethodType,SimpleNamespace
from unittest.mock import Mock


class _HoldingPool:
    def __init__(self):
        self.task=None

    def start(self,task,_priority=0):
        self.task=task


def _control():
    return SimpleNamespace(
        show=Mock(),hide=Mock(),clear=Mock(),setText=Mock(),setVisible=Mock(),
        setEnabled=Mock(),
    )


def test_ingest_selection_returns_before_image_record_io(monkeypatch):
    from qt_app import ingest_page as module

    path=Path("synthetic-ingest")/"slow.png"; opened=[]

    class SlowRecord:
        def __init__(self,_path):
            opened.append(_path); sleep(0.30)

    pool=_HoldingPool()
    page=SimpleNamespace(
        current_path=None,review_panel=_control(),image_name=_control(),
        editor_hint=_control(),update_responsive_layout=Mock(),
        _queue_responsive_layout=Mock(),cards={},
        current_pixmap=None,current_record=None,current_report=None,
        _current_editor_preview=None,found=_control(),rows=[],
        inline_suggestions=_control(),additional_label=_control(),
        _pending_imports=[],_set_quick_review_count=Mock(),
        _set_summary_action=Mock(),recommended_action="",
        recommended_button=_control(),recommendation=_control(),batch_summary=_control(),
        update_summary=Mock(),state=SimpleNamespace(knowledge=object()),characters=object(),pool=pool,
        _inspection_complete=Mock(),_inspection_failed=Mock(),
        _reopen_editor_after_inspection=False,
        _image_selection_generation=0,_image_inspection_task=None,
        _pending_image_inspection=None,
    )
    page._editor_source_signature=module.IngestPage._editor_source_signature
    page._editor_context_token=MethodType(module.IngestPage._editor_context_token,page)
    page._start_pending_image_inspection=MethodType(
        module.IngestPage._start_pending_image_inspection,page,
    )
    monkeypatch.setattr(module,"ImageRecord",SlowRecord)
    monkeypatch.setattr(module,"QPixmap",lambda:object())
    monkeypatch.setattr(module.QTimer,"singleShot",lambda *_args:None)

    started=monotonic()
    module.IngestPage.select_image(page,str(path))
    elapsed=monotonic()-started

    assert elapsed<0.10
    assert opened==[]
    assert isinstance(pool.task,module._InspectionTask)
    assert page.current_record is None
    assert "Gathering TXT" in page.batch_summary.setText.call_args.args[0]
    page.recommendation.setText.assert_not_called()


def test_retired_whole_image_review_writer_is_not_available():
    from qt_app.dataset_page import DatasetPage
    from qt_app.ingest_page import IngestPage

    assert not hasattr(IngestPage,"_mark_current_reviewed")
    assert not hasattr(IngestPage,"confirm_and_next")
    assert not hasattr(DatasetPage,"_mark_current_reviewed")
