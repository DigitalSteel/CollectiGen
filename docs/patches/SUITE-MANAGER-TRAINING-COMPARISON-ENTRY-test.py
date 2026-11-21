from datetime import datetime, timezone
from time import sleep
from types import SimpleNamespace

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.generation_planning import load_plan, save_plan
from core.generation_experiments import load_experiment
from core.training_evaluation import create_evaluation, evaluation_cells
from qt_app import generation_workflow, training_evaluation_dialog
from suite_core.manager.window import create_window, unconfigured
from test_training_evaluation import template


def test_manager_freezes_reviewed_generate_template_through_visible_return(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    session = SimpleNamespace(state="ready", admitted=SimpleNamespace(
        layout=SimpleNamespace(data_root=tmp_path)))
    window = create_window(unconfigured(datetime.now(timezone.utc)), normal_entry_session=session)
    window.resize(1920, 1080)
    window.show()
    applications = window.page_rows["Applications"]
    window.navigation.setCurrentRow(applications)
    app.processEvents()

    def denied(*args, **kwargs):
        raise AssertionError("Offline comparison reached generator lookup")

    monkeypatch.setattr(generation_workflow, "_saved_runtime_connection", denied)
    window.training_comparison_button.click()
    controller = window._training_comparison_controller
    dialog, = controller.dialogs
    assert dialog.queue_missing.text() == "Review Missing Samples…"
    assert "open its first sample" in dialog.queue_missing.toolTip()
    reviewed = template()
    generation_workflow.open_generation_workspace(window, initial_plan=reviewed)
    for _ in range(150):
        if getattr(window, "_generation_dialog", None) is not None:
            break
        QTest.qWait(20)
    generate = window._generation_dialog
    dialog.open_generate.click()
    assert generate.training_comparison_return_button.isVisible()
    assert not dialog.isVisible()
    window.navigation.setCurrentRow(window.page_rows["Dashboard"])
    assert window.navigation.currentRow() != applications
    generate.training_comparison_return_button.click()
    app.processEvents()
    assert dialog.isVisible()
    assert window.navigation.currentRow() == applications
    assert dialog.use_template.hasFocus()
    assert dialog.grab().save(str(tmp_path / "template-return.png"))
    dialog.use_template.click()
    assert dialog.create.isEnabled()

    output = tmp_path / "frozen-comparison.json"
    monkeypatch.setattr(training_evaluation_dialog.QFileDialog, "getSaveFileName",
                        lambda *args: (str(output), ""))
    dialog.prompts.setPlainText("A synthetic cube\nA synthetic sphere")
    dialog.seeds.setText("17")
    dialog.create.click()
    for _ in range(150):
        if dialog.session is not None:
            break
        app.processEvents()
        sleep(0.02)
    assert dialog.session is not None, dialog.status.text()
    assert dialog.session.digest == load_plan(output).digest
    cells = evaluation_cells(load_plan(output))
    assert [(cell.seed, cell.prompt) for cell in cells] == [
        (17, "A synthetic cube"), (17, "A synthetic sphere"),
    ]
    assert all(cell.plan.request.resources == reviewed.request.resources for cell in cells)
    assert not generate.runtime_allowed
    generate.save_to(generate.storage_root / "reviewed-template.json")
    existing_plan = generate.plan.digest
    dialog.queue_missing.click()
    for _ in range(150):
        if "Close the open Generate draft after saving any changes" in dialog.status.text():
            break
        QTest.qWait(20)
    assert "Close the open Generate draft after saving any changes" in dialog.status.text()
    assert window._generation_dialog is generate
    assert generate.plan.digest == existing_plan
    assert generate.close(), generate.status.text()
    group_path = dialog.service.root / "experiments" / (
        f"training-evaluation-{dialog.session.target_context['training_evaluation']['id']}-1.json"
    )
    assert dialog.queue_missing.isEnabled()
    dialog.queue_missing.click()
    for _ in range(250):
        current = getattr(window, "_generation_dialog", None)
        if current is not None and "first sample opened" in dialog.status.text():
            break
        app.processEvents()
        sleep(0.02)
    assert "first sample opened" in dialog.status.text()
    assert "Batch submission is unavailable" in dialog.status.text()
    group, digest = load_experiment(group_path)
    assert digest and len(group["candidates"]) == 2
    assert [candidate["state"] for candidate in group["candidates"]] == ["pending", "pending"]
    assert current.plan.request.seed == 17
    assert current.plan.request.positive_prompt == "A synthetic cube"
    assert current.plan.target_context["experiment"]["id"] == group["id"]
    assert current._experiment_dialog is None
    assert not current.runtime_allowed
    current.save_to(current.storage_root / "comparison-batch-plan.json")
    assert current.close(), current.status.text()
    retained_batch = group_path.read_bytes()
    dialog.items.topLevelItem(1).setSelected(True)
    assert dialog.generate.isEnabled()
    dialog.generate.click()
    for _ in range(150):
        second = getattr(window, "_generation_dialog", None)
        if second is not None:
            break
        app.processEvents()
        sleep(0.02)
    assert second is not None and second is not current
    assert second.plan.request.positive_prompt == "A synthetic sphere"
    assert second.plan.request.seed == 17 and not second.runtime_allowed
    second_path = second.storage_root / "comparison-second-sample.json"
    second.save_to(second_path)
    assert load_plan(second_path).digest == second.plan.digest
    assert second.close(), second.status.text()
    assert load_plan(output).digest == dialog.session.digest
    assert group_path.read_bytes() == retained_batch
    assert window.close(), window.statusBar().currentMessage()
    assert not controller.dialogs


def test_manager_comparison_entry_reopens_saved_spec_and_returns_to_generate(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    session = SimpleNamespace(state="ready", admitted=SimpleNamespace(
        layout=SimpleNamespace(data_root=tmp_path)))
    window = create_window(unconfigured(datetime.now(timezone.utc)), normal_entry_session=session)
    window.resize(1920, 1080)
    window.show()
    window.navigation.setCurrentRow(window.page_rows["Applications"])
    app.processEvents()
    path = tmp_path / "comparison.json"
    spec = create_evaluation(template(), prompts=["Synthetic cube"], seeds=[42])
    save_plan(path, spec)
    original = path.read_bytes()
    monkeypatch.setattr(training_evaluation_dialog.QFileDialog, "getOpenFileName",
                        lambda *args: (str(path), ""))

    def denied(*args, **kwargs):
        raise AssertionError("Offline comparison reached generator lookup")

    monkeypatch.setattr(generation_workflow, "_saved_runtime_connection", denied)
    assert window.training_comparison_button.isVisible()
    assert "Open individual samples in Generate" in window.training_comparison_button.toolTip()
    window.training_comparison_button.click()
    controller = window._training_comparison_controller
    dialog, = controller.dialogs
    assert dialog.service.root == tmp_path / "Manager" / "generation"
    dialog.open_saved.click()
    for _ in range(150):
        if dialog.session is not None:
            break
        QTest.qWait(20)
    assert dialog.session.digest == spec.digest
    dialog.items.topLevelItem(0).setSelected(True)
    assert dialog.generate.isEnabled()
    generation_workflow.open_generation_workspace(window, initial_plan=template())
    for _ in range(150):
        if getattr(window, "_generation_dialog", None) is not None:
            break
        QTest.qWait(20)
    existing = window._generation_dialog
    existing_digest = existing.plan.digest
    dialog.generate.click()
    assert "then open this sample again" in dialog.status.text()
    assert window._generation_dialog is existing
    assert existing.plan.digest == existing_digest
    assert path.read_bytes() == original
    existing.save_to(existing.storage_root / "existing-comparison-draft.json")
    assert existing.close(), existing.status.text()
    dialog.generate.click()
    for _ in range(150):
        if getattr(window, "_generation_dialog", None) is not None:
            break
        QTest.qWait(20)
    generate = window._generation_dialog
    assert not generate.runtime_allowed
    assert generate.plan.request.seed == 42
    saved_sample = generate.storage_root / "comparison-sample.json"
    generate.save_to(saved_sample)
    assert saved_sample.is_file()
    assert path.read_bytes() == original
    with monkeypatch.context() as patch:
        patch.setattr(controller, "has_active_background_work", lambda: True)
        assert not window.close()
        assert "Training comparison" in window.statusBar().currentMessage()
    for _ in range(150):
        if not controller.has_active_background_work() and not generate.has_active_background_work():
            break
        QTest.qWait(20)
    assert not controller.has_active_background_work()
    assert generate.close(), generate.status.text()
    assert window.close(), window.statusBar().currentMessage()
    assert not controller.dialogs
