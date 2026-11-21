from __future__ import annotations


def _qt_app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def test_preferred_caption_dialog_shows_safe_preview_partition(monkeypatch, tmp_path):
    app = _qt_app(monkeypatch)
    from core import (
        PreferredCaptionPreparationItem,
        PreferredCaptionPreparationPreview,
    )
    import qt_app.preferred_caption_preparation_dialog as dialog_module

    monkeypatch.setattr(dialog_module.QTimer, "singleShot", lambda *_args: None)
    fill = tmp_path / "fill.png"
    upgrade = tmp_path / "upgrade.png"
    current = tmp_path / "current.png"
    held = tmp_path / "held.png"
    preview = PreferredCaptionPreparationPreview(
        preferred_model_id="fancyfeast/llama-joycaption-beta-one-hf-llava",
        preferred_model_revision="revision",
        items=[
            PreferredCaptionPreparationItem(
                fill,
                "a",
                "fill_empty",
                "No confirmed Plain Language exists.",
                preferred_model_id="fancyfeast/llama-joycaption-beta-one-hf-llava",
            ),
            PreferredCaptionPreparationItem(
                upgrade,
                "b",
                "upgrade_prior",
                "Exact prior attribution.",
                preferred_model_id="fancyfeast/llama-joycaption-beta-one-hf-llava",
                prior_model_id="florence-community/Florence-2-base-ft",
            ),
            PreferredCaptionPreparationItem(
                current,
                "c",
                "already_preferred",
                "Already current.",
                preferred_model_id="fancyfeast/llama-joycaption-beta-one-hf-llava",
            ),
            PreferredCaptionPreparationItem(
                held,
                "d",
                "needs_review",
                "Edited description.",
                preferred_model_id="fancyfeast/llama-joycaption-beta-one-hf-llava",
            ),
        ],
    )
    dialog = dialog_module.PreferredCaptionPreparationDialog(
        object(), [fill, upgrade, current, held]
    )
    dialog.show()
    app.processEvents()
    try:
        dialog._preview_ready(preview)
        app.processEvents()

        assert "JoyCaption" in dialog.heading.text()
        assert "Fill empty: 1" in dialog.summary.text()
        assert "Upgrade prior model output: 1" in dialog.summary.text()
        assert "Already preferred: 1" in dialog.summary.text()
        assert "Needs review: 1" in dialog.summary.text()
        assert dialog.apply_button.isEnabled()
        assert dialog.details.topLevelItem(1).text(2) == "Florence-2 Base FT"
        assert dialog.details.topLevelItem(1).text(3) == "JoyCaption"
        assert "Florence-2-base-ft" in dialog.details.topLevelItem(1).toolTip(2)
        assert "Exact prior attribution." == dialog.details.topLevelItem(1).toolTip(4)
        assert dialog.width() <= 900
        assert dialog.height() <= 620
    finally:
        dialog.close()
        app.processEvents()


def test_ingest_and_dataset_entries_use_only_explicit_selected_scope(
    monkeypatch, tmp_path
):
    _qt_app(monkeypatch)
    from pathlib import Path
    from types import SimpleNamespace

    import qt_app.dataset_page as dataset_module
    import qt_app.ingest_page as ingest_module

    selected = (tmp_path / "one.png", tmp_path / "two.png")
    opened = []

    class FakeService:
        def __init__(self, journal, identity, *, ignored_plain_language):
            self.journal = journal
            self.identity = identity
            self.ignored = tuple(ignored_plain_language)

    class FakeDialog:
        def __init__(self, service, paths, *, pool, parent,history_operation_factory,history_opener):
            opened.append((parent, tuple(paths), service))
            operation=history_operation_factory(tuple(paths))
            assert operation.operation_id=="exact-selected-preferred-operation"
            history_opener(tuple(paths),operation.operation_id)

        def exec(self):
            return 0

        def changed_paths(self):
            return ()

    for module, page_class in (
        (ingest_module, ingest_module.IngestPage),
        (dataset_module, dataset_module.DatasetPage),
    ):
        monkeypatch.setattr(module, "PreferredCaptionPreparationService", FakeService)
        monkeypatch.setattr(module, "PreferredCaptionPreparationDialog", FakeDialog)
        captures=[]
        monkeypatch.setattr(module,"capture_operation",lambda page,images,**kwargs:(captures.append(tuple(images)) or SimpleNamespace(operation_id="exact-selected-preferred-operation")))
        if page_class is ingest_module.IngestPage:
            monkeypatch.setattr(page_class,"_open_image_history",lambda page,images,operation_id:captures.append((tuple(images),operation_id)))
        page = SimpleNamespace(
            open_saved_history=lambda **kwargs:captures.append((kwargs['paths'],kwargs['operation_id'])),
            selected_paths=lambda: selected,
            settings=SimpleNamespace(ignored_plain_language_sentences=[]),
            pool=object(),
            current_path=None,
        )
        page_class.prepare_preferred_descriptions(page)
        assert captures==[selected,(selected,"exact-selected-preferred-operation")]

    assert [entry[1] for entry in opened] == [
        tuple(map(Path, selected)),
        tuple(map(Path, selected)),
    ]
