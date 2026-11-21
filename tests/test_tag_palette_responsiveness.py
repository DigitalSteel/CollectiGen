import os
from pathlib import Path
import subprocess
import sys
from time import monotonic
from unittest.mock import Mock

import pytest


def test_large_tag_palette_coalesces_typeahead_to_one_rebuild(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from core import CategoryRegistry,TagDatabase,TagRecord
    from core.paths import DEFAULTS_DIR
    from qt_app.tag_editor import TagPalette

    app=QApplication.instance() or QApplication([])
    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",tmp_path/"categories.json",
    )
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.tags={
        f"palette_perf_{index:05d}":TagRecord(
            id=f"palette_perf_{index:05d}",
            display=f"palette performance tag {index:05d}",
            category="appearance_body",
        )
        for index in range(20_000)
    }
    knowledge._rebuild_lookup()
    palette=TagPalette(knowledge,categories)
    palette.show(); app.processEvents()
    original=palette.refresh; rebuilt=Mock(wraps=original)
    palette.refresh=rebuilt
    palette._search_timer.timeout.disconnect()
    palette._search_timer.timeout.connect(rebuilt)
    try:
        started=monotonic()
        QTest.keyClicks(palette.search,"19999")
        elapsed=monotonic()-started

        assert elapsed<0.20
        assert rebuilt.call_count==0
        QTest.qWait(220); app.processEvents()
        assert rebuilt.call_count==1
        assert palette.count.text()=="Showing 1 of 1"

        palette.search.clear(); app.processEvents()
        assert rebuilt.call_count==2
    finally:
        palette.close(); app.processEvents()


def test_deferred_tag_scroll_restore_is_owned_coalesced_and_safe_on_teardown(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QApplication
    from core import CategoryRegistry,TagDatabase,TagRecord
    from core.paths import DEFAULTS_DIR
    from qt_app.tag_editor import TagChipEditor,TagPalette

    app=QApplication.instance() or QApplication([])
    categories=CategoryRegistry(DEFAULTS_DIR/"categories.json",tmp_path/"categories.json")
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.tags={
        f"tag_{index:03d}":TagRecord(
            id=f"tag_{index:03d}",display=f"tag {index:03d}",
            category="appearance_body",
        )
        for index in range(240)
    }
    knowledge._rebuild_lookup()
    palette=TagPalette(knowledge,categories); palette.resize(360,240); palette.show()
    editor=TagChipEditor(); editor.resize(360,180); editor.show(); app.processEvents()
    try:
        palette_scroll=palette.scroll.verticalScrollBar()
        palette_scroll.setValue(palette_scroll.maximum()); palette.refresh()
        palette_scroll.setValue(0); palette.refresh()
        editor.set_tags([f"tag {index:03d}" for index in range(120)],knowledge,categories)
        editor.set_tags([f"tag {index:03d}" for index in range(80,200)],knowledge,categories)
        app.processEvents()

        assert palette_scroll.value()==0
        assert [chip.value for chip in editor._chips]==[
            f"tag {index:03d}" for index in range(80,200)
        ]

        palette.search.setText("tag 199")
        palette._search_timer.stop(); palette._refresh_filters()
        assert [chip.value for chip in palette._buttons]==["tag 199"]
        palette.search.clear(); palette._refresh_filters()
        assert len(palette._buttons)==palette.PAGE_SIZE

        palette.refresh(); editor.set_tags([],knowledge,categories)
        palette.deleteLater(); editor.deleteLater()
        QApplication.sendPostedEvents(None,QEvent.DeferredDelete)
        app.processEvents()
    finally:
        for widget in (palette,editor):
            try: widget.close()
            except RuntimeError: pass


def test_tag_accessible_text_updates_publish_description_events(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtGui import QAccessible,QAccessibleEvent
    from PySide6.QtWidgets import QApplication
    from core import CategoryRegistry,TagDatabase,TagRecord
    from core.paths import DEFAULTS_DIR
    import qt_app.tag_editor as tag_editor

    app=QApplication.instance() or QApplication([])
    categories=CategoryRegistry(DEFAULTS_DIR/"categories.json",tmp_path/"categories.json")
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.tags={
        "tag_accessible":TagRecord(
            id="tag_accessible",display="accessible tag",
            category="appearance_body",
        )
    }
    knowledge._rebuild_lookup()
    events=[]

    class RecordingAccessible:
        Event=QAccessible.Event

        @staticmethod
        def updateAccessibility(event):
            events.append(event)

    monkeypatch.setattr(tag_editor,"QAccessible",RecordingAccessible)
    palette=tag_editor.TagPalette(knowledge,categories)
    editor=tag_editor.TagChipEditor()
    try:
        editor.set_tags(["accessible tag"],knowledge,categories)
        descriptions=[
            event for event in events
            if isinstance(event,QAccessibleEvent)
            and event.type()==QAccessible.Event.DescriptionChanged
        ]
        assert any(event.object()==palette.count for event in descriptions)
        assert any(event.object()==editor.scroll for event in descriptions)
        assert all(
            event.type()!=QAccessible.Event.ValueChanged for event in events
        )
    finally:
        palette.close();editor.close();app.processEvents()


@pytest.mark.skipif(sys.platform!="win32",reason="Windows accessibility bridge regression")
def test_tag_widgets_open_with_native_accessibility_active():
    root=Path(__file__).resolve().parents[1]
    script="""
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtGui import QAccessible
from PySide6.QtWidgets import QApplication
from core import CategoryRegistry,TagDatabase
from core.paths import DEFAULTS_DIR
from qt_app.tag_editor import TagChipEditor,TagPalette

app=QApplication.instance() or QApplication([])
QAccessible.setActive(True)
assert QAccessible.isActive()
with TemporaryDirectory() as value:
    temporary=Path(value)
    knowledge=TagDatabase(temporary/"tags.json")
    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",temporary/"categories.json",
    )
    palette=TagPalette(knowledge,categories)
    editor=TagChipEditor()
    palette.show()
    editor.show()
    app.processEvents()
    palette.refresh()
    editor.set_tags([],knowledge,categories)
    app.processEvents()
    palette.close()
    editor.close()
    app.processEvents()
"""
    environment=os.environ.copy()
    environment.pop("QT_QPA_PLATFORM",None)
    completed=subprocess.run(
        [sys.executable,"-c",script],cwd=root,env=environment,
        capture_output=True,text=True,timeout=20,
    )
    assert completed.returncode==0,(
        f"native accessibility subprocess failed with {completed.returncode}:\n"
        f"stdout:\n{completed.stdout}\nstderr:\n{completed.stderr}"
    )
