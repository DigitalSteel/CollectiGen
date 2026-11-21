import json
from pathlib import Path
from types import SimpleNamespace

import pytest


def _measurement(provider,values):
    return {
        "provider":provider,
        "batches":{
            str(size):{"seconds_per_image":seconds}
            for size,seconds in values.items()
        },
    }


def test_pipeline_recommendation_uses_one_measured_configuration_for_all_models():
    from core import recommend_wd_pipeline_settings

    results={
        "model-a":{"measurements":{
            "cuda":_measurement("CUDAExecutionProvider",{4:.50,8:.48}),
            "cpu":_measurement("CPUExecutionProvider",{4:1.5,8:1.4}),
        }},
        "model-b":{"measurements":{
            "cuda":_measurement("CUDAExecutionProvider",{4:.70,8:.69}),
            "cpu":_measurement("CPUExecutionProvider",{4:1.7,8:1.6}),
        }},
    }

    recommendation=recommend_wd_pipeline_settings(results)

    assert recommendation["provider"]=="cuda"
    assert recommendation["batch_size"]==4
    assert recommendation["seconds_per_image"]==1.2


def test_pipeline_recommendation_uses_larger_batch_when_gain_exceeds_five_percent():
    from core import recommend_wd_pipeline_settings

    results={
        "model-a":{"measurements":{
            "cuda":_measurement("CUDAExecutionProvider",{4:.60,8:.50}),
            "cpu":_measurement("CPUExecutionProvider",{4:2.0,8:1.9}),
        }},
        "model-b":{"measurements":{
            "cuda":_measurement("CUDAExecutionProvider",{4:.60,8:.50}),
            "cpu":_measurement("CPUExecutionProvider",{4:2.0,8:1.9}),
        }},
    }

    recommendation=recommend_wd_pipeline_settings(results)

    assert recommendation["provider"]=="cuda"
    assert recommendation["batch_size"]==8
    assert recommendation["seconds_per_image"]==1.0


def test_wd_benchmark_uses_bounded_representative_samples_and_batch_16(monkeypatch,tmp_path):
    import core.ai_interrogation as module
    from core import InterrogationResult,TagPrediction,WDEva02Backend,WD_EVA02_MODEL

    first=tmp_path/"first.png"; second=tmp_path/"second.jpg"
    calls=[]

    def result(backend,path):
        provider="CUDAExecutionProvider" if backend.execution_provider=="cuda" else "CPUExecutionProvider"
        return InterrogationResult(
            model_id=backend.model_id,kind="sdxl_tags",
            tags=[TagPrediction(Path(path).stem,.9)],
            settings={"execution_provider":provider},
        )

    monkeypatch.setattr(WDEva02Backend,"analyze",lambda self,path:result(self,path))
    def analyze_many(self,paths):
        paths=list(paths); calls.append((self.execution_provider,tuple(paths)))
        return [result(self,path) for path in paths]
    monkeypatch.setattr(WDEva02Backend,"analyze_many",analyze_many)
    monkeypatch.setattr(WDEva02Backend,"release",lambda self:None)
    monkeypatch.setattr(module,"wd_benchmark_environment",lambda:{"fixture":True})
    monkeypatch.setattr(module,"wd_benchmark_environment_fingerprint",lambda:"f"*64)

    benchmark=WDEva02Backend(
        tmp_path/"model",model_id=WD_EVA02_MODEL,
    ).benchmark([first,second,first],batch_sizes=(1,2,16),repeats=2)

    assert benchmark["schema_version"]==2
    assert benchmark["sample_count"]==2
    assert benchmark["repetitions"]==2
    assert benchmark["batch_sizes"]==[1,2,16]
    assert benchmark["environment_fingerprint"]=="f"*64
    assert benchmark["output_agreement"]
    assert any(len(paths)==16 for _provider,paths in calls)
    assert all(len(batch["seconds_samples"])==2 for measurement in benchmark["measurements"].values()
               for batch in measurement["batches"].values())
    serialized=json.dumps(benchmark)
    assert str(first) not in serialized and str(second) not in serialized
    assert "output_fingerprint" not in serialized


def test_failed_large_batch_does_not_discard_faster_provider(monkeypatch,tmp_path):
    import core.ai_interrogation as module
    from core import InterrogationResult,WDEva02Backend,WD_EVA02_MODEL

    def result(backend):
        provider="CUDAExecutionProvider" if backend.execution_provider=="cuda" else "CPUExecutionProvider"
        return InterrogationResult(
            model_id=backend.model_id,kind="sdxl_tags",
            settings={"execution_provider":provider},
        )

    monkeypatch.setattr(WDEva02Backend,"analyze",lambda self,_path:result(self))
    def analyze_many(self,paths):
        paths=list(paths)
        if len(paths)==16:
            raise RuntimeError("out of memory")
        return [result(self) for _path in paths]
    monkeypatch.setattr(WDEva02Backend,"analyze_many",analyze_many)
    monkeypatch.setattr(WDEva02Backend,"release",lambda self:None)
    monkeypatch.setattr(module,"wd_benchmark_environment",lambda:{"fixture":True})
    monkeypatch.setattr(module,"wd_benchmark_environment_fingerprint",lambda:"f"*64)

    benchmark=WDEva02Backend(
        tmp_path/"model",model_id=WD_EVA02_MODEL,
    ).benchmark(tmp_path/"sample.png",batch_sizes=(1,8,16),repeats=1)

    assert benchmark["measurements"]["cuda"]["batches"]["16"]["error"]=="out of memory"
    assert "error" not in benchmark["measurements"]["cuda"]
    assert benchmark["recommended_batch_size"] in {1,8}


def test_wd_benchmark_cancels_before_starting_a_new_measurement(tmp_path):
    from core import WDEva02Backend,WD_EVA02_MODEL

    with pytest.raises(InterruptedError):
        WDEva02Backend(
            tmp_path/"model",model_id=WD_EVA02_MODEL,
        ).benchmark(tmp_path/"sample.png",should_cancel=lambda:True)


def test_stale_benchmark_is_excluded_from_estimate(monkeypatch,tmp_path):
    import core.ai_interrogation as module
    from core import WD_EVA02_MODEL,estimate_ai_duration,wd_benchmark_is_current

    model_dir=tmp_path/"models"/"wd-eva02-large-tagger-v3"
    model_dir.mkdir(parents=True)
    revision=module.MODEL_ACQUISITIONS[WD_EVA02_MODEL].revision
    (model_dir/module.MODEL_INSTALLATION_MANIFEST).write_text(json.dumps({
        "schema_version":1,"model_id":WD_EVA02_MODEL,"revision":revision,
    }),encoding="utf-8")
    settings=SimpleNamespace(
        ai_models_directory=str(tmp_path/"models"),
        wd_general_threshold=.35,wd_character_threshold=.85,wd_rating_threshold=.35,
        wd_execution_provider="cuda",wd_batch_size=4,ai_model_benchmarks={},
    )
    benchmark={
        "schema_version":2,
        "configuration":{
            "model_id":WD_EVA02_MODEL,"model_revision":revision,
            "thresholds":{"general":.35,"character":.85,"rating":.35},
        },
        "environment_fingerprint":"a"*64,
        "measurements":{
            "cuda":_measurement("CUDAExecutionProvider",{4:.5}),
        },
        "recommended_provider":"cuda","recommended_batch_size":4,
        "seconds_per_image":.5,
    }
    settings.ai_model_benchmarks[WD_EVA02_MODEL]=benchmark
    monkeypatch.setattr(module,"wd_benchmark_environment_fingerprint",lambda:"a"*64)

    assert wd_benchmark_is_current(settings,WD_EVA02_MODEL,benchmark)
    assert not wd_benchmark_is_current(settings,WD_EVA02_MODEL,{"schema_version":"bad"})
    estimate=estimate_ai_duration(settings,10,[WD_EVA02_MODEL])
    assert estimate.warm_seconds==5
    assert estimate.benchmarked_models==(WD_EVA02_MODEL,)

    settings.wd_general_threshold=.4
    assert not wd_benchmark_is_current(settings,WD_EVA02_MODEL,benchmark)
    estimate=estimate_ai_duration(settings,10,[WD_EVA02_MODEL])
    assert estimate.warm_seconds==0
    assert estimate.stale_models==(WD_EVA02_MODEL,)


def test_setup_benchmark_sample_selection_is_bounded_and_representative():
    from qt_app.pages import SetupPage

    selected=[f"C:/images/{index:02}.png" for index in range(20)]
    samples=SetupPage._benchmark_samples([selected[0],*selected,selected[-1]])

    assert len(samples)==8
    assert samples[0]==Path(selected[0])
    assert samples[-1]==Path(selected[-1])
    assert len(set(samples))==8


def test_setup_benchmark_warns_about_duration_before_image_selection(monkeypatch):
    from unittest.mock import Mock,patch
    from PySide6.QtWidgets import QMessageBox
    from core import WD_EVA02_MODEL
    from qt_app.pages import SetupPage

    service=Mock()
    service.wd_component_name.return_value="WD model"
    service.component.return_value=SimpleNamespace(installed=True)
    page=SimpleNamespace(
        _benchmark_task=None,
        wd_taggers={WD_EVA02_MODEL:SimpleNamespace(isChecked=lambda:True)},
        settings=SimpleNamespace(),
        _benchmark_confirmation_text=SetupPage._benchmark_confirmation_text,
    )

    with patch("qt_app.pages.DependencyService",return_value=service), \
         patch("qt_app.pages.QMessageBox.question",return_value=QMessageBox.No) as question, \
         patch("qt_app.pages.QFileDialog.getOpenFileNames") as chooser:
        SetupPage.benchmark_ai(page)

    prompt=question.call_args.args[2]
    assert "several minutes or longer" in prompt
    assert "both NVIDIA CUDA" in prompt and "CPU" in prompt
    assert "batches of 1, 2, 4, 8, and 16 images twice" in prompt
    assert "remain on this computer" in prompt
    chooser.assert_not_called()


def test_setup_marks_stale_model_speed_as_outdated():
    from core import WD_EVA02_MODEL
    from qt_app.pages import SetupPage

    status=SetupPage._model_status_html(
        WD_EVA02_MODEL,ready=True,seconds=None,stale=True,
    )

    assert "Benchmark Outdated" in status
    assert 'href="action:benchmark"' in status


def test_setup_benchmark_cancellation_is_cooperative_and_keeps_existing_results():
    from unittest.mock import Mock
    from qt_app.pages import SetupPage

    task=Mock()
    page=SimpleNamespace(
        _benchmark_task=task,state=Mock(),header=Mock(),
        _benchmark_progress=Mock(),_finish_operation=Mock(),
    )

    SetupPage._cancel_benchmark(page)
    task.cancel.assert_called_once_with()
    page.state.request_long_operation_cancel.assert_called_once_with("setup_benchmark")

    SetupPage._benchmark_cancelled(page)
    assert page._benchmark_task is None
    page._benchmark_progress.close.assert_called_once_with()
    page._finish_operation.assert_called_once_with("setup_benchmark")
    page.header.set_status.assert_called_with(
        "Hardware benchmark cancelled safely • existing results were kept"
    )
