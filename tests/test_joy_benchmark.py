import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import Mock,patch

import pytest


def _joy_settings(tmp_path):
    return SimpleNamespace(
        ai_models_directory=str(tmp_path/"models"),
        joycaption_prompt="Describe the image clearly.",
        joycaption_max_new_tokens=128,
        joycaption_min_new_tokens=20,
        joycaption_num_beams=2,
        joycaption_length_penalty=1.0,
        joycaption_do_sample=False,
        joycaption_temperature=.5,
        joycaption_top_k=50,
        joycaption_top_p=.9,
        joycaption_repetition_penalty=1.0,
        joycaption_no_repeat_ngram_size=3,
        joycaption_gpu_index=0,
        joycaption_quantization="bf16",
        ai_model_benchmarks={},
        wd_execution_provider="auto",
        wd_batch_size=1,
    )


def test_saved_benchmark_configuration_uses_reviewed_length_floor(tmp_path):
    from core.ai_interrogation import joy_benchmark_configuration

    configuration=joy_benchmark_configuration(_joy_settings(tmp_path))

    assert configuration["generation"]["max_new_tokens"]==256


def test_joy_benchmark_is_bounded_and_does_not_retain_captions_or_paths(monkeypatch,tmp_path):
    import core.ai_interrogation as module
    from core import InterrogationResult,JOYCAPTION_MODEL,JoyCaptionBackend

    paths=[tmp_path/f"private-{index}.png" for index in range(7)]
    release_calls=[]
    progress=[]
    monkeypatch.setattr(
        JoyCaptionBackend,"analyze_with_cancellation",
        lambda self,_path,_cancel:InterrogationResult(
            model_id=JOYCAPTION_MODEL,kind="plain_language",
            plain_language="A private generated caption.",
        ),
    )
    monkeypatch.setattr(JoyCaptionBackend,"_benchmark_token_count",lambda self,_text:5)
    monkeypatch.setattr(
        JoyCaptionBackend,"_benchmark_device",
        lambda self:{
            "kind":"cuda","index":0,"name":"Fixture GPU",
            "precision":"bfloat16","quantization":"bf16",
        },
    )
    monkeypatch.setattr(JoyCaptionBackend,"release",lambda self:release_calls.append(True))
    monkeypatch.setattr(module,"joy_benchmark_environment",lambda:{"fixture":True})
    monkeypatch.setattr(module,"joy_benchmark_environment_fingerprint",lambda:"b"*64)

    benchmark=JoyCaptionBackend(
        tmp_path/"models"/"joycaption",prompt="Describe the image clearly.",
        max_new_tokens=128,min_new_tokens=20,num_beams=2,gpu_index=0,
    ).benchmark(paths,repeats=2,progress=lambda *values:progress.append(values))

    assert benchmark["schema_version"]==3
    assert benchmark["sample_count"]==4
    assert benchmark["repetitions"]==2
    assert benchmark["warm_measurement_count"]==8
    assert benchmark["tokens_per_second"]>0
    assert benchmark["environment_fingerprint"]=="b"*64
    assert release_calls==[True]
    assert progress[-1][:2]==(9,9)
    serialized=json.dumps(benchmark)
    assert "private-" not in serialized
    assert "generated caption" not in serialized
    assert "pixels" not in serialized


def test_joy_benchmark_cancellation_releases_model(monkeypatch,tmp_path):
    from core import JoyCaptionBackend

    released=[]
    monkeypatch.setattr(JoyCaptionBackend,"release",lambda self:released.append(True))
    with pytest.raises(InterruptedError):
        JoyCaptionBackend(
            tmp_path/"models"/"joycaption",
        ).benchmark(tmp_path/"sample.png",should_cancel=lambda:True)

    assert released==[True]


def test_current_joy_benchmark_contributes_to_estimate(monkeypatch,tmp_path):
    import core.ai_interrogation as module
    from core import JOYCAPTION_MODEL,estimate_ai_duration,joy_benchmark_is_current

    settings=_joy_settings(tmp_path)
    model_dir=tmp_path/"models"/"joycaption"
    model_dir.mkdir(parents=True)
    revision=module.MODEL_ACQUISITIONS[JOYCAPTION_MODEL].revision
    (model_dir/module.MODEL_INSTALLATION_MANIFEST).write_text(json.dumps({
        "schema_version":1,"model_id":JOYCAPTION_MODEL,"revision":revision,
    }),encoding="utf-8")
    monkeypatch.setattr(module,"joy_benchmark_environment_fingerprint",lambda:"b"*64)
    benchmark={
        "schema_version":3,
        "configuration":module.joy_benchmark_configuration(settings),
        "environment_fingerprint":"b"*64,
        "seconds_per_image":3.0,
        "cold_seconds":8.0,
    }
    settings.ai_model_benchmarks[JOYCAPTION_MODEL]=benchmark

    assert joy_benchmark_is_current(settings,benchmark)
    estimate=estimate_ai_duration(settings,10,[JOYCAPTION_MODEL])
    assert estimate.warm_seconds==30
    assert estimate.first_run_seconds==35
    assert estimate.benchmarked_models==(JOYCAPTION_MODEL,)

    settings.joycaption_num_beams=4
    assert not joy_benchmark_is_current(settings,benchmark)
    estimate=estimate_ai_duration(settings,10,[JOYCAPTION_MODEL])
    assert estimate.warm_seconds==0
    assert estimate.stale_models==(JOYCAPTION_MODEL,)


def test_setup_plain_language_benchmark_warns_before_image_selection(tmp_path):
    from unittest.mock import Mock,patch
    from PySide6.QtWidgets import QMessageBox
    from qt_app.pages import SetupPage

    settings=_joy_settings(tmp_path)
    service=Mock()
    service.capability_ready.return_value=True
    page=SimpleNamespace(
        _benchmark_task=None,_joy_benchmark_task=None,
        settings=settings,_dirty_sections=set(),
        _joy_benchmark_confirmation_text=SetupPage._joy_benchmark_confirmation_text,
    )

    with patch("qt_app.pages.DependencyService",return_value=service), \
         patch("qt_app.pages.QMessageBox.question",return_value=QMessageBox.No) as question, \
         patch("qt_app.pages.QFileDialog.getOpenFileNames") as chooser:
        SetupPage.benchmark_joy(page)

    prompt=question.call_args.args[2]
    assert "many minutes or longer" in prompt
    assert "one cold first image" in prompt
    assert "two warm passes" in prompt
    assert "remain on this computer" in prompt
    assert "not score caption accuracy" in prompt
    chooser.assert_not_called()


def test_setup_plain_language_benchmark_status_distinguishes_missing_and_stale(tmp_path):
    from core import JOYCAPTION_MODEL
    from qt_app.pages import SetupPage

    settings=_joy_settings(tmp_path)
    missing,_tooltip=SetupPage._joy_benchmark_status_text(settings,False)
    assert "Setup needed" in missing

    settings.ai_model_benchmarks[JOYCAPTION_MODEL]={"schema_version":2}
    stale,_tooltip=SetupPage._joy_benchmark_status_text(settings,True)
    assert "Benchmark outdated" in stale


def test_setup_plain_language_status_names_measured_configuration(tmp_path):
    from core import JOYCAPTION_MODEL
    from qt_app.pages import SetupPage

    settings=_joy_settings(tmp_path)
    settings.ai_model_benchmarks[JOYCAPTION_MODEL]={
        "schema_version":3,
        "seconds_per_image":118.8,
        "tokens_per_second":1.0,
        "cold_seconds":140,
        "warm_seconds_min":110,
        "warm_seconds_max":125,
        "warm_measurement_count":8,
        "device":{
            "kind":"cuda","name":"Fixture GPU","index":0,
            "precision":"bfloat16","quantization":"bf16",
        },
        "configuration":{
            "generation":{
                "num_beams":4,"max_new_tokens":256,
                "quantization":"bf16",
            },
        },
    }
    with patch("qt_app.pages.joy_benchmark_is_current",return_value=True):
        status,tooltip=SetupPage._joy_benchmark_status_text(settings,True)

    assert "Fixture GPU" in status
    assert "Full BF16" in status
    assert "4 beams" in status
    assert "up to 256 tokens" in status
    assert "BFLOAT16" in tooltip
    assert "110.0–125.0s/image" in tooltip


def test_joy_device_report_uses_actual_pipeline_placement_not_cuda_availability(
    tmp_path,
):
    from core import JoyCaptionBackend

    backend=JoyCaptionBackend(tmp_path/"model")
    backend._pipeline=SimpleNamespace(
        device="cpu",
        model=SimpleNamespace(device="cpu",dtype="float32"),
    )
    torch=SimpleNamespace(
        cuda=SimpleNamespace(
            is_available=lambda:True,
            get_device_name=lambda _index:"Fixture GPU",
        ),
    )
    with patch.dict(sys.modules,{"torch":torch}):
        device=backend._benchmark_device()

    assert device=={
        "kind":"cpu","precision":"float32","quantization":"bf16",
    }


def test_joy_device_report_rejects_partially_offloaded_model(tmp_path):
    from core import JoyCaptionBackend

    backend=JoyCaptionBackend(tmp_path/"model")
    backend._pipeline=SimpleNamespace(
        model=SimpleNamespace(
            hf_device_map={"vision_tower":0,"language_model":"cpu"},
            dtype="bfloat16",
        ),
    )

    assert backend._benchmark_device()["kind"]=="mixed"


def test_joy_benchmark_rejects_cpu_placement_instead_of_saving_slow_result(
    monkeypatch,tmp_path,
):
    from core import InterrogationResult,JOYCAPTION_MODEL,JoyCaptionBackend

    monkeypatch.setattr(
        JoyCaptionBackend,"analyze_with_cancellation",
        lambda self,_path,_cancel:InterrogationResult(
            model_id=JOYCAPTION_MODEL,kind="plain_language",
            plain_language="caption",
        ),
    )
    monkeypatch.setattr(
        JoyCaptionBackend,"_benchmark_device",
        lambda self:{
            "kind":"cpu","precision":"float32","quantization":"bf16",
        },
    )
    monkeypatch.setattr(JoyCaptionBackend,"release",lambda self:None)

    with pytest.raises(RuntimeError,match="did not execute entirely"):
        JoyCaptionBackend(tmp_path/"model").benchmark(tmp_path/"sample.png")


def test_joy_load_requires_cuda_and_uses_native_bfloat16(tmp_path):
    from core import JoyCaptionBackend

    model_dir=tmp_path/"model"
    model_dir.mkdir()
    (model_dir/"config.json").write_text("{}",encoding="utf-8")
    calls=[]
    bfloat16=object()
    torch=SimpleNamespace(
        bfloat16=bfloat16,
        cuda=SimpleNamespace(
            is_available=lambda:True,
            device_count=lambda:1,
        ),
    )
    transformers=SimpleNamespace(
        pipeline=lambda *args,**kwargs:calls.append((args,kwargs)) or object(),
    )

    with patch.dict(sys.modules,{"torch":torch,"transformers":transformers}):
        JoyCaptionBackend(model_dir,gpu_index=0)._load()

    assert calls[0][1]["device_map"]==0
    assert calls[0][1]["torch_dtype"] is bfloat16
    assert calls[0][1]["model_kwargs"]=={"local_files_only":True}
    assert calls[0][1]["trust_remote_code"] is False


def test_joy_nf4_load_uses_reviewed_tagui_quantization_configuration(tmp_path):
    from core import JoyCaptionBackend

    model_dir=tmp_path/"model"
    model_dir.mkdir()
    (model_dir/"config.json").write_text("{}",encoding="utf-8")
    calls=[]
    bfloat16=object()

    class Linear4bit:
        pass

    class Linear:
        def __init__(self,**kwargs):
            self.options=kwargs
            self.evaluated=False

        def eval(self):
            self.evaluated=True
            return self

    class BitsAndBytesConfig:
        def __init__(self,**kwargs):
            self.options=kwargs

    attention=SimpleNamespace(embed_dim=1152,out_proj=Linear4bit())
    model=SimpleNamespace(
        device="cuda:0",
        vision_tower=SimpleNamespace(
            vision_model=SimpleNamespace(
                head=SimpleNamespace(attention=attention),
            ),
        ),
    )
    torch=SimpleNamespace(
        bfloat16=bfloat16,
        nn=SimpleNamespace(Linear=Linear),
        cuda=SimpleNamespace(
            is_available=lambda:True,
            device_count=lambda:1,
        ),
    )
    transformers=SimpleNamespace(
        BitsAndBytesConfig=BitsAndBytesConfig,
        pipeline=lambda *args,**kwargs:(
            calls.append((args,kwargs)) or SimpleNamespace(model=model)
        ),
    )

    with patch.dict(sys.modules,{
        "torch":torch,
        "transformers":transformers,
        "bitsandbytes":SimpleNamespace(
            nn=SimpleNamespace(Linear4bit=Linear4bit),
        ),
    }):
        JoyCaptionBackend(
            model_dir,gpu_index=0,quantization="nf4",
        )._load()

    options=calls[0][1]
    quantization=options["model_kwargs"]["quantization_config"].options
    assert options["device_map"]==0
    assert options["torch_dtype"] is bfloat16
    assert options["model_kwargs"]["local_files_only"] is True
    assert options["trust_remote_code"] is False
    assert quantization=={
        "load_in_4bit":True,
        "bnb_4bit_quant_type":"nf4",
        "bnb_4bit_compute_dtype":bfloat16,
        "bnb_4bit_quant_storage":bfloat16,
        "bnb_4bit_use_double_quant":True,
    }
    assert isinstance(attention.out_proj,Linear)
    assert attention.out_proj.options=={
        "in_features":1152,
        "out_features":1152,
        "device":"cuda:0",
        "dtype":bfloat16,
    }
    assert attention.out_proj.evaluated


def test_joy_nf4_load_explains_missing_reviewed_component(tmp_path):
    from core import JoyCaptionBackend

    model_dir=tmp_path/"model"
    model_dir.mkdir()
    (model_dir/"config.json").write_text("{}",encoding="utf-8")
    pipeline=Mock()
    torch=SimpleNamespace(
        bfloat16=object(),
        cuda=SimpleNamespace(
            is_available=lambda:True,
            device_count=lambda:1,
        ),
    )
    transformers=SimpleNamespace(
        BitsAndBytesConfig=object,
        pipeline=pipeline,
    )

    with patch.dict(sys.modules,{
        "torch":torch,
        "transformers":transformers,
        "bitsandbytes":None,
    }), pytest.raises(RuntimeError,match="Update Plain Language components"):
        JoyCaptionBackend(
            model_dir,gpu_index=0,quantization="nf4",
        )._load()

    pipeline.assert_not_called()


def test_joy_load_retains_recoverable_cpu_fallback_for_normal_analysis(tmp_path):
    from core import JoyCaptionBackend

    model_dir=tmp_path/"model"
    model_dir.mkdir()
    (model_dir/"config.json").write_text("{}",encoding="utf-8")
    calls=[]
    torch=SimpleNamespace(
        bfloat16=object(),
        cuda=SimpleNamespace(is_available=lambda:False,device_count=lambda:0),
    )
    transformers=SimpleNamespace(
        pipeline=lambda *args,**kwargs:calls.append((args,kwargs)) or object(),
    )

    with patch.dict(sys.modules,{"torch":torch,"transformers":transformers}):
        JoyCaptionBackend(model_dir,gpu_index=0)._load()

    assert calls[0][1]["device_map"]=={"":"cpu"}
    assert calls[0][1]["torch_dtype"]=="auto"
    assert calls[0][1]["model_kwargs"]=={"local_files_only":True}
    assert calls[0][1]["trust_remote_code"] is False


def test_joy_benchmark_rejects_a_result_from_another_memory_mode(
    monkeypatch,tmp_path,
):
    from core import InterrogationResult,JOYCAPTION_MODEL,JoyCaptionBackend

    monkeypatch.setattr(
        JoyCaptionBackend,"analyze_with_cancellation",
        lambda self,_path,_cancel:InterrogationResult(
            model_id=JOYCAPTION_MODEL,kind="plain_language",
            plain_language="caption",
        ),
    )
    monkeypatch.setattr(
        JoyCaptionBackend,"_benchmark_device",
        lambda self:{
            "kind":"cuda","precision":"bfloat16","quantization":"bf16",
        },
    )
    monkeypatch.setattr(JoyCaptionBackend,"release",lambda self:None)

    with pytest.raises(RuntimeError,match="did not use the selected memory mode"):
        JoyCaptionBackend(
            tmp_path/"model",quantization="nf4",
        ).benchmark(tmp_path/"sample.png")


def test_joy_quality_comparison_is_bounded_controlled_and_not_path_identified(
    monkeypatch,tmp_path,
):
    from core import InterrogationResult,JOYCAPTION_MODEL,JoyCaptionBackend

    calls=[]
    releases=[]
    progress=[]

    def analyze(backend,_path,_cancel):
        mode=backend._quantization_mode()
        calls.append(mode)
        return InterrogationResult(
            model_id=JOYCAPTION_MODEL,kind="plain_language",
            plain_language=(
                "A detailed full precision caption."
                if mode=="bf16" else
                "A detailed quantized caption."
            ),
        )

    monkeypatch.setattr(
        JoyCaptionBackend,"analyze_with_cancellation",analyze,
    )
    monkeypatch.setattr(
        JoyCaptionBackend,"_benchmark_device",
        lambda backend:{
            "kind":"cuda","index":0,"name":"Fixture GPU",
            "precision":"bfloat16",
            "quantization":backend._quantization_mode(),
        },
    )
    monkeypatch.setattr(
        JoyCaptionBackend,"release",
        lambda backend:releases.append(backend._quantization_mode()),
    )

    paths=[tmp_path/f"private-{index}.png" for index in range(7)]
    result=JoyCaptionBackend(
        tmp_path/"model",prompt="Describe the image clearly.",
        max_new_tokens=128,min_new_tokens=20,num_beams=2,
        do_sample=False,gpu_index=0,quantization="nf4",
    ).compare_memory_modes(
        paths,progress=lambda *values:progress.append(values),
    )

    assert result["schema_version"]==1
    assert result["sample_count"]==4
    assert result["configuration"]["compared_modes"]==["bf16","nf4"]
    assert "quantization" not in result["configuration"]["generation"]
    assert calls==["bf16"]*4+["nf4"]*4
    assert releases==["bf16","nf4"]
    assert progress[-1][:2]==(8,8)
    assert all(
        set(sample["captions"])=={"bf16","nf4"}
        for sample in result["samples"]
    )
    serialized=json.dumps(result)
    assert "private-" not in serialized
    assert str(tmp_path) not in serialized
    assert "raw_output" not in serialized


def test_joy_quality_comparison_rejects_sampling_before_loading(
    monkeypatch,tmp_path,
):
    from core import JoyCaptionBackend

    analyze=Mock()
    monkeypatch.setattr(
        JoyCaptionBackend,"analyze_with_cancellation",analyze,
    )

    with pytest.raises(ValueError,match="varied/random wording"):
        JoyCaptionBackend(
            tmp_path/"model",do_sample=True,
        ).compare_memory_modes(tmp_path/"sample.png")

    analyze.assert_not_called()


def test_joy_quality_comparison_rejects_actual_mode_mismatch_and_releases(
    monkeypatch,tmp_path,
):
    from core import InterrogationResult,JOYCAPTION_MODEL,JoyCaptionBackend

    released=[]
    monkeypatch.setattr(
        JoyCaptionBackend,"analyze_with_cancellation",
        lambda self,_path,_cancel:InterrogationResult(
            model_id=JOYCAPTION_MODEL,kind="plain_language",
            plain_language="caption",
        ),
    )
    monkeypatch.setattr(
        JoyCaptionBackend,"_benchmark_device",
        lambda _self:{
            "kind":"cuda","precision":"bfloat16","quantization":"bf16",
        },
    )
    monkeypatch.setattr(
        JoyCaptionBackend,"release",
        lambda backend:released.append(backend._quantization_mode()),
    )

    with pytest.raises(RuntimeError,match="requested 4-bit NF4"):
        JoyCaptionBackend(
            tmp_path/"model",do_sample=False,
        ).compare_memory_modes(tmp_path/"sample.png")

    assert released==["bf16","nf4"]


def test_joy_token_limit_comparison_is_controlled_nf4_and_not_path_identified(
    monkeypatch,tmp_path,
):
    import json

    from core import InterrogationResult,JOYCAPTION_MODEL,JoyCaptionBackend

    calls=[]
    releases=[]
    progress=[]

    def analyze(backend,_path,_cancel):
        calls.append((backend._quantization_mode(),backend.max_new_tokens))
        return InterrogationResult(
            model_id=JOYCAPTION_MODEL,kind="plain_language",
            plain_language=f"Caption limited to {backend.max_new_tokens} tokens.",
        )

    monkeypatch.setattr(
        JoyCaptionBackend,"analyze_with_cancellation",analyze,
    )
    monkeypatch.setattr(
        JoyCaptionBackend,"_benchmark_device",
        lambda backend:{
            "kind":"cuda","index":0,"name":"Fixture GPU",
            "precision":"bfloat16",
            "quantization":backend._quantization_mode(),
        },
    )
    monkeypatch.setattr(
        JoyCaptionBackend,"release",
        lambda backend:releases.append(backend._quantization_mode()),
    )

    paths=[tmp_path/f"private-{index}.png" for index in range(7)]
    result=JoyCaptionBackend(
        tmp_path/"model",prompt="Describe the image clearly.",
        max_new_tokens=256,min_new_tokens=20,num_beams=4,
        do_sample=False,gpu_index=0,quantization="bf16",
    ).compare_token_limits(
        paths,progress=lambda *values:progress.append(values),
    )

    assert result["schema_version"]==1
    assert result["comparison_kind"]=="token_limit"
    assert result["sample_count"]==4
    assert result["variants"]==["tokens_256","tokens_100"]
    assert result["configuration"]["compared_token_limits"]==[256,100]
    assert result["configuration"]["generation"]["quantization"]=="nf4"
    assert "max_new_tokens" not in result["configuration"]["generation"]
    assert calls==[("nf4",256)]*4+[("nf4",100)]*4
    assert releases==["nf4"]
    assert progress[-1][:2]==(8,8)
    assert all(
        set(sample["captions"])=={"tokens_256","tokens_100"}
        for sample in result["samples"]
    )
    serialized=json.dumps(result)
    assert "private-" not in serialized
    assert str(tmp_path) not in serialized
    assert "raw_output" not in serialized


def test_joy_token_limit_comparison_rejects_confounded_lengths_before_loading(
    monkeypatch,tmp_path,
):
    from core import JoyCaptionBackend

    analyze=Mock()
    monkeypatch.setattr(
        JoyCaptionBackend,"analyze_with_cancellation",analyze,
    )

    with pytest.raises(ValueError,match="above 100 tokens"):
        JoyCaptionBackend(
            tmp_path/"model",max_new_tokens=100,do_sample=False,
        ).compare_token_limits(tmp_path/"sample.png")
    with pytest.raises(ValueError,match="minimum.*100 tokens or fewer"):
        JoyCaptionBackend(
            tmp_path/"model",max_new_tokens=256,min_new_tokens=101,
            do_sample=False,
        ).compare_token_limits(tmp_path/"sample.png")

    analyze.assert_not_called()


def test_joy_token_limit_comparison_rejects_non_nf4_execution_and_releases(
    monkeypatch,tmp_path,
):
    from core import InterrogationResult,JOYCAPTION_MODEL,JoyCaptionBackend

    released=[]
    monkeypatch.setattr(
        JoyCaptionBackend,"analyze_with_cancellation",
        lambda self,_path,_cancel:InterrogationResult(
            model_id=JOYCAPTION_MODEL,kind="plain_language",
            plain_language="caption",
        ),
    )
    monkeypatch.setattr(
        JoyCaptionBackend,"_benchmark_device",
        lambda _self:{
            "kind":"cuda","precision":"bfloat16","quantization":"bf16",
        },
    )
    monkeypatch.setattr(
        JoyCaptionBackend,"release",
        lambda backend:released.append(backend._quantization_mode()),
    )

    with pytest.raises(RuntimeError,match="required 4-bit NF4"):
        JoyCaptionBackend(
            tmp_path/"model",max_new_tokens=256,do_sample=False,
        ).compare_token_limits(tmp_path/"sample.png")

    assert released==["nf4"]
