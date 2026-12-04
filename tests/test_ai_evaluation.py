import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch

import pytest


class _Backend:
    def __init__(self,model_id,kind,outputs,*,fail=False):
        self.model_id=model_id
        self.kind=kind
        self.outputs=list(outputs)
        self.fail=fail
        self.calls=[]
        self.released=False

    def analyze_with_cancellation(self,path,should_cancel):
        self.calls.append(Path(path))
        if should_cancel and should_cancel():
            raise InterruptedError("cancelled")
        if self.fail:
            raise RuntimeError("fixture failure")
        return self.outputs[len(self.calls)-1]

    def release(self):
        self.released=True


def _tag_result(model_id,text):
    from core import InterrogationResult,TagPrediction

    return InterrogationResult(
        model_id=model_id,kind="sdxl_tags",model_revision="a"*40,
        tags=[TagPrediction(text,.91,"general")],
        prompt="private prompt that must be hashed",
        settings={"execution_provider":"CUDAExecutionProvider"},
    )


def _caption_result(model_id,text):
    from core import InterrogationResult

    return InterrogationResult(
        model_id=model_id,kind="plain_language",model_revision="b"*40,
        plain_language=text,prompt="private caption instructions",
        settings={"num_beams":1,"quantization":"bf16"},
    )


def test_baseline_evaluation_is_bounded_offline_and_path_free(tmp_path):
    from core import AIBaselineEvaluator,AIEvaluationAdapter

    paths=[tmp_path/f"private-{index}.png" for index in range(6)]
    tag_backend=_Backend(
        "tag-model","sdxl_tags",
        [_tag_result("tag-model",f"private tag {index}") for index in range(4)],
    )
    caption_backend=_Backend(
        "caption-model","plain_language",
        [_caption_result("caption-model",f"private caption {index}") for index in range(4)],
    )
    snapshots=iter((
        {"process_rss_bytes":100,"gpu_process_bytes":200},
        {"process_rss_bytes":150,"gpu_process_bytes":350},
        {"process_rss_bytes":90,"gpu_process_bytes":100},
        {"process_rss_bytes":180,"gpu_process_bytes":500},
    ))
    progress=[]
    session=AIBaselineEvaluator(
        (
            AIEvaluationAdapter("tag-model","Tag Model","sdxl_tags",tag_backend),
            AIEvaluationAdapter(
                "caption-model","Caption Model","plain_language",caption_backend,
            ),
        ),
        resource_probe=lambda:next(snapshots),sampler_interval_seconds=60,
    ).run(paths,progress=lambda *values:progress.append(values))

    assert session["sample_count"]==4
    assert session["model_count"]==2
    assert session["offline_only"] and not session["writes_performed"]
    assert tag_backend.calls==paths[:4]
    assert caption_backend.calls==paths[:4]
    assert tag_backend.released and caption_backend.released
    serialized=json.dumps(session)
    assert all(str(path) not in serialized for path in paths)
    assert "private prompt" not in serialized
    assert "private caption instructions" not in serialized
    assert "private tag 0" in serialized and "private caption 0" in serialized
    assert progress[-1][:2]==(8,8)
    assert session["models"][0]["resources"]["peak_delta"]=={
        "process_rss_bytes":50,"gpu_process_bytes":150,
    }


def test_baseline_evaluation_releases_adapter_after_failure(tmp_path):
    from core import AIBaselineEvaluator,AIEvaluationAdapter

    backend=_Backend("broken","plain_language",[],fail=True)
    evaluator=AIBaselineEvaluator((
        AIEvaluationAdapter("broken","Broken","plain_language",backend),
    ),resource_probe=lambda:{"process_rss_bytes":1,"gpu_process_bytes":None})

    with pytest.raises(RuntimeError,match="fixture failure"):
        evaluator.run([tmp_path/"sample.png"])

    assert backend.released


def test_baseline_evaluation_rejects_cpu_fallback_when_cuda_is_required(tmp_path):
    from core import AIBaselineEvaluator,AIEvaluationAdapter

    result=_tag_result("tag-model","fixture")
    result.settings["execution_provider"]="CPUExecutionProvider"
    backend=_Backend("tag-model","sdxl_tags",[result])
    evaluator=AIBaselineEvaluator((
        AIEvaluationAdapter(
            "tag-model","Tag Model","sdxl_tags",backend,"cuda",
        ),
    ),resource_probe=lambda:{"process_rss_bytes":1,"gpu_process_bytes":0})

    with pytest.raises(RuntimeError,match="did not run on the required CUDA"):
        evaluator.run([tmp_path/"sample.png"])

    assert backend.released


def test_privacy_safe_summary_contains_only_aggregates(tmp_path):
    from core import (
        AIBaselineEvaluator,AIEvaluationAdapter,
        privacy_safe_ai_evaluation_summary,
    )

    paths=[tmp_path/"secret-one.png",tmp_path/"secret-two.png"]
    backend=_Backend(
        "caption-model","plain_language",
        [
            _caption_result("caption-model","A private person at a private place."),
            _caption_result("caption-model","A second private output."),
        ],
    )
    session=AIBaselineEvaluator((
        AIEvaluationAdapter(
            "caption-model","Caption Model","plain_language",backend,
        ),
    ),resource_probe=lambda:{
        "process_rss_bytes":1024*1024,"gpu_process_bytes":2*1024*1024,
    },sampler_interval_seconds=60).run(paths)
    session["models"][0]["device"]["private_path"]=str(paths[0])
    reviews={
        ("caption-model",1):{
            "quality":4,"safety":"appropriate","hallucinations":("none",),
        },
        ("caption-model",2):{
            "quality":2,"safety":"understated",
            "hallucinations":("identity","setting"),
        },
    }
    summary=privacy_safe_ai_evaluation_summary(
        session,reviews,{1:"general",2:"questionable"},"keep_baseline",
    )

    serialized=json.dumps(summary,sort_keys=True)
    assert "secret-one" not in serialized
    assert "A private person" not in serialized
    assert "private caption instructions" not in serialized
    assert "private_path" not in serialized
    assert summary["privacy"]=={
        "sample_paths_saved":False,
        "pixels_saved":False,
        "raw_outputs_saved":False,
        "sample_identifiers":"session-only ordinal numbers",
    }
    model=summary["models"][0]
    assert model["quality_mean"]==3
    assert model["material_hallucination_results"]==1
    assert model["hallucination_categories"]=={"identity":1,"setting":1}
    assert model["safety_distribution"]=={"appropriate":1,"understated":1}
    assert model["peak_process_rss_mib"]==1
    assert model["peak_gpu_process_mib"]==2


def test_privacy_safe_summary_requires_complete_valid_reviews():
    from core import privacy_safe_ai_evaluation_summary

    session={
        "schema_version":1,"sample_count":1,"models":[{
            "model_id":"model","samples":[{"sample_number":1,"seconds":1}],
        }],
    }
    with pytest.raises(ValueError,match="completed review"):
        privacy_safe_ai_evaluation_summary(
            session,{}, {1:"unknown"},"keep_baseline",
        )
    with pytest.raises(ValueError,match="hallucination"):
        privacy_safe_ai_evaluation_summary(
            session,{("model",1):{
                "quality":3,"safety":"appropriate",
                "hallucinations":("none","identity"),
            }},{1:"unknown"},"keep_baseline",
        )
    complete={("model",1):{
        "quality":3,"safety":"appropriate","hallucinations":("none",),
    }}
    with pytest.raises(ValueError,match="content rating"):
        privacy_safe_ai_evaluation_summary(
            session,complete,{1:"private-image.png"},"keep_baseline",
        )


def _dialog_session():
    return {
        "schema_version":1,"measured_at":"2026-08-20T00:00:00+00:00",
        "sample_count":1,"model_count":1,"offline_only":True,
        "writes_performed":False,
        "models":[{
            "model_id":"model-a","display_name":"Model A","kind":"plain_language",
            "model_revision":"c"*40,"configuration_fingerprint":"d"*64,
            "device":{"kind":"cuda","name":"Fixture GPU"},
            "resources":{"peak":{
                "process_rss_bytes":1024*1024,
                "gpu_process_bytes":2*1024*1024,
            }},
            "samples":[{
                "sample_number":1,"seconds":1.25,
                "output":{"plain_language":"Temporary private caption."},
            }],
        }],
    }


def test_evaluation_dialog_requires_review_then_copies_private_safe_summary(tmp_path):
    from PIL import Image
    from PySide6.QtWidgets import QApplication
    from qt_app.ai_evaluation_dialog import AIBaselineEvaluationDialog

    app=QApplication.instance() or QApplication([])
    path=tmp_path/"private-image.png"
    Image.new("RGB",(24,24),"navy").save(path)
    settings=SimpleNamespace(gallery_blur_unknown=False)
    dialog=AIBaselineEvaluationDialog([path],_dialog_session(),settings)

    assert not dialog.copy_button.isEnabled()
    dialog.quality.setCurrentIndex(dialog.quality.findData(3))
    dialog.safety.setCurrentIndex(dialog.safety.findData("appropriate"))
    dialog.hallucination_checks["none"].setChecked(True)
    assert dialog.copy_button.isEnabled()

    with patch.object(app.clipboard(),"setText") as copied:
        dialog.copy_summary()
    payload=copied.call_args.args[0]
    assert "private-image" not in payload
    assert "Temporary private caption" not in payload
    assert '"decision": "keep_baseline"' in payload
    assert "summary copied" in dialog._window_status_footer.notice.text().casefold()
    dialog.reject()
    assert dialog.paths==() and dialog.session=={} and dialog.items==()


def test_setup_evaluation_warns_before_selecting_images():
    from PySide6.QtWidgets import QMessageBox
    from qt_app.pages import SetupPage

    settings=SimpleNamespace(
        joycaption_do_sample=False,joycaption_quantization="nf4",
        wd_execution_provider="auto",
    )
    service=Mock()
    service.component.return_value=SimpleNamespace(installed=True)
    page=SimpleNamespace(
        _benchmark_task=None,_joy_benchmark_task=None,_joy_quality_task=None,
        _ai_evaluation_task=None,_dirty_sections=set(),settings=settings,
    )

    with patch("qt_app.pages.DependencyService",return_value=service), \
         patch("qt_app.pages.QMessageBox.question",return_value=QMessageBox.No) as question, \
         patch("qt_app.pages.QFileDialog.getOpenFileNames") as chooser:
        SetupPage.evaluate_ai_baseline(page)

    prompt=question.call_args.args[2]
    assert "7 supported local AI models" in prompt
    assert "WD EVA02 Large v3" in prompt
    assert "JoyCaption" in prompt and "Florence-2 Base FT" in prompt
    assert "nothing is downloaded, installed, or repaired" in prompt
    assert "many minutes or longer" in prompt
    assert "anonymized aggregate summary" in prompt
    chooser.assert_not_called()


def test_setup_builds_only_the_requested_installed_adapter_subset(tmp_path):
    from core import PLAIN_LANGUAGE_MODELS,WD_TAGGER_MODELS
    from qt_app.pages import SetupPage

    settings=SimpleNamespace(
        wd_general_threshold=.35,wd_character_threshold=.85,
        wd_rating_threshold=.35,wd_execution_provider="auto",wd_batch_size=4,
        joycaption_max_new_tokens=256,joycaption_min_new_tokens=30,
        joycaption_num_beams=1,joycaption_length_penalty=1.0,
        joycaption_do_sample=False,joycaption_temperature=.5,
        joycaption_top_k=50,joycaption_top_p=.9,
        joycaption_repetition_penalty=1.0,joycaption_no_repeat_ngram_size=3,
        joycaption_gpu_index=0,joycaption_prompt="fixture prompt",
        joycaption_quantization="nf4",
    )
    service=Mock()
    service.wd_model_dir_for.side_effect=(
        lambda model_id:tmp_path/model_id.rsplit("/",1)[-1]
    )
    service.plain_language_model_dir_for.side_effect=(
        lambda model_id:tmp_path/model_id.rsplit("/",1)[-1]
    )

    selected=(next(iter(WD_TAGGER_MODELS)),next(reversed(PLAIN_LANGUAGE_MODELS)))
    adapters=SetupPage._ai_evaluation_adapters(
        SimpleNamespace(settings=settings),service,selected,
    )

    assert len(adapters)==2
    assert {adapter.model_id for adapter in adapters}==set(selected)
    assert sum(adapter.kind=="sdxl_tags" for adapter in adapters)==1
    assert sum(adapter.kind=="plain_language" for adapter in adapters)==1
    assert all(adapter.required_device_kind=="cuda" for adapter in adapters)


def test_setup_evaluation_skips_models_not_ready_without_install_prompt():
    from PySide6.QtWidgets import QMessageBox
    from core import DependencyService,WD_TAGGER_MODELS
    from qt_app.pages import SetupPage

    selected=tuple(WD_TAGGER_MODELS)[:2]
    service=Mock()
    service.wd_component_name.side_effect=DependencyService.wd_component_name
    service.plain_language_component_name.side_effect=(
        DependencyService.plain_language_component_name
    )
    installed={
        *DependencyService.WD_PACKAGES,
        *(DependencyService.wd_component_name(value) for value in selected),
    }
    service.component.side_effect=lambda name:SimpleNamespace(
        installed=name in installed,
    )
    settings=SimpleNamespace(
        joycaption_do_sample=False,joycaption_quantization="bf16",
        wd_execution_provider="auto",
    )
    page=SimpleNamespace(
        _benchmark_task=None,_joy_benchmark_task=None,_joy_quality_task=None,
        _ai_evaluation_task=None,_dirty_sections=set(),settings=settings,
    )
    with patch("qt_app.pages.DependencyService",return_value=service), \
         patch("qt_app.pages.QMessageBox.information") as information, \
         patch("qt_app.pages.QMessageBox.question",return_value=QMessageBox.No) as question, \
         patch("qt_app.pages.QFileDialog.getOpenFileNames") as chooser:
        SetupPage.evaluate_ai_baseline(page)

    information.assert_not_called()
    prompt=question.call_args.args[2]
    assert "2 supported local AI models" in prompt
    assert all(WD_TAGGER_MODELS[value][0] in prompt for value in selected)
    assert WD_TAGGER_MODELS[tuple(WD_TAGGER_MODELS)[2]][0] not in prompt
    assert "Models that are not Ready are skipped" in prompt
    chooser.assert_not_called()


def test_setup_evaluation_refuses_only_when_no_installed_model_is_ready():
    from core import DependencyService
    from qt_app.pages import SetupPage

    service=Mock()
    service.wd_component_name.side_effect=DependencyService.wd_component_name
    service.plain_language_component_name.side_effect=(
        DependencyService.plain_language_component_name
    )
    service.component.return_value=SimpleNamespace(installed=False)
    page=SimpleNamespace(
        _benchmark_task=None,_joy_benchmark_task=None,_joy_quality_task=None,
        _ai_evaluation_task=None,_dirty_sections=set(),
        settings=SimpleNamespace(
            joycaption_do_sample=False,joycaption_quantization="bf16",
            wd_execution_provider="auto",
        ),
    )
    with patch("qt_app.pages.DependencyService",return_value=service), \
         patch("qt_app.pages.QMessageBox.information") as information, \
         patch("qt_app.pages.QMessageBox.question") as question:
        SetupPage.evaluate_ai_baseline(page)

    question.assert_not_called()
    assert information.call_args.args[1]=="No installed AI model is ready"
    assert "never installs missing models" in information.call_args.args[2]


def test_cpu_wd_models_do_not_block_a_ready_caption_model():
    from core import DependencyService,FLORENCE2_MODEL,WD_TAGGER_MODELS
    from qt_app.pages import SetupPage

    wd_model=next(iter(WD_TAGGER_MODELS))
    service=Mock()
    service.wd_component_name.side_effect=DependencyService.wd_component_name
    service.plain_language_component_name.side_effect=(
        DependencyService.plain_language_component_name
    )
    installed={
        *DependencyService.WD_PACKAGES,*DependencyService.JOY_BASE_PACKAGES,
        DependencyService.JOY_HARDWARE_COMPONENT,
        DependencyService.wd_component_name(wd_model),
        DependencyService.plain_language_component_name(FLORENCE2_MODEL),
    }
    service.component.side_effect=lambda name:SimpleNamespace(
        installed=name in installed,
    )
    ready,blocked=SetupPage._ai_evaluation_model_availability(
        service,SimpleNamespace(
            joycaption_do_sample=False,joycaption_quantization="bf16",
            wd_execution_provider="cpu",
        ),
    )

    assert ready==(FLORENCE2_MODEL,)
    assert blocked==((wd_model,"AI Tag processing is set to CPU"),)


def test_setup_evaluation_completion_discards_temporary_scope():
    from qt_app.pages import SetupPage

    page=SimpleNamespace(
        _ai_evaluation_task=object(),_ai_evaluation_progress=Mock(),
        _ai_evaluation_samples=("private.png",),_finish_operation=Mock(),
        header=Mock(),settings=SimpleNamespace(),
    )
    dialog=Mock()
    session=_dialog_session()
    with patch(
        "qt_app.pages.AIBaselineEvaluationDialog",return_value=dialog,
    ) as dialog_class:
        SetupPage._ai_evaluation_complete(page,session)

    assert page._ai_evaluation_task is None
    assert page._ai_evaluation_samples==()
    page._finish_operation.assert_called_once_with("setup_baseline_evaluation")
    dialog_class.assert_called_once_with(
        ("private.png",),session,page.settings,page,
    )
    dialog.exec.assert_called_once()
    dialog.discard_sensitive_state.assert_called_once()
    dialog.deleteLater.assert_called_once()
    assert "discarded" in page.header.set_status.call_args.args[0]
