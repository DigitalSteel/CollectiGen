from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtWidgets import QApplication

from core.settings import AppSettings
from qt_app.ai_runtime_controls import AIRuntimeMemoryPanel, runtime_policy_text

pytestmark = pytest.mark.usefixtures("qt_test_scope")


def test_memory_settings_preserve_legacy_default_and_roundtrip(tmp_path):
    legacy=AppSettings._from_payload({})
    assert legacy.ai_runtime_mode=="on_demand"
    settings=AppSettings._from_payload({"ai_runtime_mode":"keep_warm", "ai_runtime_idle_minutes":17,
                                        "ai_runtime_memory_budget_mb":4096})
    target=tmp_path/"settings.json"
    settings.save(target)
    restored=AppSettings.load(target)
    assert (restored.ai_runtime_mode,restored.ai_runtime_idle_minutes,restored.ai_runtime_memory_budget_mb)==("keep_warm",17,4096)
    assert AppSettings._from_payload({"ai_runtime_mode":"unknown"}).ai_runtime_mode=="on_demand"


def test_memory_panel_stages_policy_and_requests_release_without_loading(qt_test_scope):
    app=QApplication.instance() or QApplication([])
    settings=AppSettings()
    state=SimpleNamespace(ai_runtimes=SimpleNamespace(snapshot=Mock(return_value=())),free_ai_memory=Mock())
    panel=AIRuntimeMemoryPanel(settings,state)
    qt_test_scope.show(panel)
    panel.mode.setCurrentIndex(panel.mode.findData("keep_warm"))
    panel.idle.setValue(14)
    assert settings.ai_runtime_mode=="on_demand"
    assert panel.values()["ai_runtime_idle_minutes"]==14
    assert panel.idle.isEnabled() and panel.budget.isEnabled()
    state.ai_runtimes.snapshot.return_value=(SimpleNamespace(key=SimpleNamespace(model_id="synthetic/tagger"),
        state="Ready in memory",device_label="CPU",memory_mode="float32",last_error=""),)
    panel.refresh_status()
    assert "synthetic/tagger: Ready in memory (CPU, float32)" in panel.status.text()
    panel.free.click()
    state.free_ai_memory.assert_called_once_with()
    assert "requested" in panel.status.text()
    panel.close(); app.processEvents()


def test_job_memory_disclosure_keeps_result_reuse_distinct():
    settings=AppSettings(ai_runtime_mode="preload",ai_runtime_idle_minutes=12)
    text=runtime_policy_text(settings)
    assert "Preload after startup" in text and "12 idle minutes" in text
    assert "saved AI results are unchanged" in text
