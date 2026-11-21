from types import SimpleNamespace

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from suite_core.manager.krea_training_review import KreaTrainingReviewDialog


def test_krea_review_keeps_readiness_and_bounds_dataset_and_captions(monkeypatch, tmp_path):
    app = QApplication.instance() or QApplication([])
    rows = [
        dict(role="training", effective_exposures=2, image_path=f"images/{n}.png",
             caption_path=f"captions/{n}.txt")
        for n in range(101)
    ]
    verified = SimpleNamespace(destination=tmp_path, package_fingerprint="fixture-package", manifest={
        "counts": dict(included_images=101, excluded_images=1, training=101, validation=0, holdout=0),
        "excluded": [{"stable_id": "excluded-sample", "reason": "Excluded from training"}],
        "package_plan": {"items": rows},
        "training_configuration": {"model_guidance": {"bindings": [
            {"slot": "vae", "role": "vae", "resource_id": "fixture-vae"},
        ]}},
    })
    report = SimpleNamespace(
        base_status="identity_verified", base_resource_id="fixture-base",
        package_fingerprint="fixture-package", requirements=(), settings=(),
        images=[SimpleNamespace(stable_id=f"sample-{n}", role="training", effective_exposures=2,
                                caption=f"synthetic caption number {n}!")
                for n in range(101)],
    )
    configuration = SimpleNamespace(target_model_family="Krea 2", output_kind="lora")
    monkeypatch.setattr(KreaTrainingReviewDialog, "_review",
                        lambda self, *args: (verified, configuration, report))
    dialog = KreaTrainingReviewDialog(tmp_path, tmp_path / "models.json", None)
    dialog.show()
    try:
        for _ in range(100):
            if dialog.tabs.isEnabled():
                break
            QTest.qWait(10)
        assert dialog.tabs.isEnabled()
        assert "Training readiness is unverified" in dialog.status.text()
        assert dialog.dataset_button.isHidden()
        assert "fixture-base" in dialog.sections[0].toPlainText()
        assert "vae (vae): fixture-vae" in dialog.sections[1].toPlainText()
        assert dialog.tabs.tabText(3) == "Dataset"
        QTest.mouseClick(dialog.tabs.tabBar(), Qt.LeftButton,
                         pos=dialog.tabs.tabBar().tabRect(3).center())
        assert dialog.tabs.currentIndex() == 3
        dataset = dialog.tabs.currentWidget()
        assert dataset.isReadOnly()
        assert "Training: 101" in dataset.toPlainText()
        assert "excluded-sample: Excluded from training" in dataset.toPlainText()
        assert "images/99.png" in dataset.toPlainText()
        assert "images/100.png" not in dataset.toPlainText()
        assert "Showing 100 of 101 items" in dataset.toPlainText()
        assert "synthetic caption number 99!" in dialog.sections[2].toPlainText()
        assert "synthetic caption number 100!" not in dialog.sections[2].toPlainText()
        assert "Showing 100 of 101 captions" in dialog.sections[2].toPlainText()
    finally:
        dialog.close()
        app.processEvents()
