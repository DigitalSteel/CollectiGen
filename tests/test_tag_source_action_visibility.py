import pytest

from test_source_correction_ui import _app, _source_editor
from core.source_inspection import EvidenceSource


@pytest.mark.parametrize("pending", [False, True])
def test_tag_source_actions_follow_selection_and_source(monkeypatch, tmp_path, pending):
    app = _app(monkeypatch)
    editor = _source_editor(monkeypatch, tmp_path)
    value = "blue eyes" if pending else "red hair"
    prefix = "remove_pending" if pending else "remove_confirmed"
    txt = getattr(editor, prefix + "_from_training_txt_button")
    metadata = getattr(editor, prefix + "_from_metadata_button")

    def select(values):
        if pending:
            editor._pending_tag_selection_changed(values)
        else:
            editor.tag_chips.select_values(values)
            editor._update_confirmed_tag_actions()
        app.processEvents()

    try:
        editor.resize(1180, 760)
        editor.show()
        for has_txt, has_metadata in ((False, False), (True, False), (False, True), (True, True)):
            editor.report.sources = [
                EvidenceSource("TXT caption", available=True, tags=[value] if has_txt else []),
                EvidenceSource("Image metadata", available=True,
                               tag_fields={"Subject": [value] if has_metadata else []}),
            ]
            select((value,))
            assert txt.isHidden() == (not has_txt)
            assert metadata.isHidden() == (not has_metadata)
            if pending:
                assert editor.pending_source_actions_panel.isHidden() == (not (has_txt or has_metadata))
            select(())
            assert txt.isHidden() and metadata.isHidden()
        editor.source_correction_available = False
        select((value,))
        assert txt.isHidden() and metadata.isHidden()
    finally:
        editor.close()
        app.processEvents()
