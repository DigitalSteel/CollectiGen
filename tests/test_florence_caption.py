import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import Mock,patch

from PIL import Image

from core import (
    AppSettings,DependencyService,FLORENCE2_MODEL,Florence2Backend,
    MODEL_ACQUISITIONS,configured_plain_language_backend,
)


def test_plain_language_model_setting_round_trips_and_rejects_unknown_values(tmp_path):
    path=tmp_path/"settings.json"
    settings=AppSettings(plain_language_model=FLORENCE2_MODEL)
    settings.save(path)

    assert AppSettings.load(path).plain_language_model==FLORENCE2_MODEL

    payload=json.loads(path.read_text(encoding="utf-8"))
    payload["plain_language_model"]="unreviewed/example"
    path.write_text(json.dumps(payload),encoding="utf-8")
    assert AppSettings.load(path).plain_language_model!=payload["plain_language_model"]


def test_configured_plain_language_backend_selects_pinned_florence_directory(tmp_path):
    settings=AppSettings(
        ai_models_directory=str(tmp_path/"models"),
        plain_language_model=FLORENCE2_MODEL,
    )

    backend=configured_plain_language_backend(settings,known_facts=["blue eyes"])

    assert isinstance(backend,Florence2Backend)
    assert backend.model_id==FLORENCE2_MODEL
    assert backend.model_dir==tmp_path/"models"/"florence-2-base-ft"
    assert backend.prompt=="<MORE_DETAILED_CAPTION>"
    assert backend.known_facts==["blue eyes"]


def test_configured_plain_language_backend_enforces_reviewed_length_floor(tmp_path):
    settings=AppSettings(
        ai_models_directory=str(tmp_path/"models"),
        plain_language_model=FLORENCE2_MODEL,
        joycaption_max_new_tokens=100,
    )

    backend=configured_plain_language_backend(settings)

    assert backend.max_new_tokens==256


def test_florence_download_uses_exact_reviewed_revision(tmp_path):
    calls=[]
    hub=SimpleNamespace(
        snapshot_download=lambda **kwargs:(
            calls.append(kwargs) or str(kwargs["local_dir"])
        ),
    )

    with patch.dict(sys.modules,{"huggingface_hub":hub}):
        result=Florence2Backend.download(tmp_path/"florence")

    acquisition=MODEL_ACQUISITIONS[FLORENCE2_MODEL]
    assert result==tmp_path/"florence"
    assert calls==[{
        "repo_id":FLORENCE2_MODEL,
        "revision":acquisition.revision,
        "local_dir":tmp_path/"florence",
    }]
    manifest=json.loads(
        (tmp_path/"florence"/"tag-manager-model.json").read_text(
            encoding="utf-8",
        ),
    )
    assert manifest["model_id"]==FLORENCE2_MODEL
    assert manifest["revision"]==acquisition.revision


def test_florence_native_loader_is_offline_and_never_enables_remote_code(tmp_path):
    model_dir=tmp_path/"florence"
    model_dir.mkdir()
    (model_dir/"config.json").write_text("{}",encoding="utf-8")
    processor_calls=[]
    model_calls=[]
    processor=SimpleNamespace()
    model=SimpleNamespace(device="cuda:0")
    bfloat16=object()

    class AutoProcessor:
        @staticmethod
        def from_pretrained(*args,**kwargs):
            processor_calls.append((args,kwargs))
            return processor

    class FlorenceModel:
        @staticmethod
        def from_pretrained(*args,**kwargs):
            model_calls.append((args,kwargs))
            return model

    torch=SimpleNamespace(
        bfloat16=bfloat16,
        cuda=SimpleNamespace(is_available=lambda:True,device_count=lambda:1),
    )
    transformers=SimpleNamespace(
        AutoProcessor=AutoProcessor,
        Florence2ForConditionalGeneration=FlorenceModel,
    )

    with patch.dict(sys.modules,{"torch":torch,"transformers":transformers}):
        runtime=Florence2Backend(model_dir,gpu_index=0)._load()

    assert runtime.processor is processor and runtime.model is model
    assert processor_calls[0][1]=={
        "local_files_only":True,
        "use_fast":False,
        "trust_remote_code":False,
    }
    assert model_calls[0][1]=={
        "local_files_only":True,
        "trust_remote_code":False,
        "device_map":0,
        "dtype":bfloat16,
    }
    assert processor_calls[0][1]["trust_remote_code"] is False
    assert model_calls[0][1]["trust_remote_code"] is False


def test_florence_caption_parsing_and_evidence_identity_are_model_specific(tmp_path):
    image=tmp_path/"sample.png"
    Image.new("RGB",(12,8),"navy").save(image)
    moved=[]

    class Inputs(dict):
        def to(self,*args):
            moved.append(args)
            return self

    processor=Mock()
    processor.return_value=Inputs(pixel_values="pixels",input_ids="tokens")
    processor.batch_decode.return_value=["raw generated response"]
    processor.post_process_generation.return_value={
        "<MORE_DETAILED_CAPTION>":"A navy image with a compact composition.",
    }
    model=Mock(device="cuda:0")
    model.generate.return_value=["generated"]
    backend=Florence2Backend(
        tmp_path/"florence",max_new_tokens=64,min_new_tokens=4,
        num_beams=2,gpu_index=0,known_facts=["not injected"],
    )
    backend._pipeline=SimpleNamespace(
        processor=processor,model=model,device="cuda:0",
    )
    bfloat16=object()

    with patch.dict(sys.modules,{
        "torch":SimpleNamespace(bfloat16=bfloat16),
    }):
        result=backend.analyze(image)

    assert result.model_id==FLORENCE2_MODEL
    assert result.plain_language=="A navy image with a compact composition."
    assert result.prompt=="<MORE_DETAILED_CAPTION>"
    assert result.settings["grounding_supported"] is False
    assert result.settings["quantization"]=="bf16"
    assert moved==[("cuda:0",bfloat16)]
    processor.assert_called_once_with(
        text="<MORE_DETAILED_CAPTION>",
        images=processor.call_args.kwargs["images"],
        return_tensors="pt",
    )
    model.generate.assert_called_once_with(
        pixel_values="pixels",input_ids="tokens",
        max_new_tokens=64,min_new_tokens=4,num_beams=2,
        length_penalty=1.0,do_sample=False,
        repetition_penalty=1.0,no_repeat_ngram_size=3,
    )
    identity=backend.evidence_identity()
    assert identity["model_id"]==FLORENCE2_MODEL
    assert identity["settings"]["task"]=="<MORE_DETAILED_CAPTION>"
    assert identity["settings"]["grounding_supported"] is False


def test_dependency_service_exposes_both_caption_models_with_separate_targets(tmp_path):
    service=DependencyService(AppSettings(
        ai_models_directory=str(tmp_path/"models"),
        plain_language_model=FLORENCE2_MODEL,
    ))

    assert service.plain_language_component_name(FLORENCE2_MODEL)==(
        "Florence-2 Base FT model"
    )
    assert service.model_id_for_component(
        "Florence-2 Base FT model",
    )==FLORENCE2_MODEL
    assert service.model_target(FLORENCE2_MODEL)==(
        tmp_path/"models"/"florence-2-base-ft"
    )


def test_removing_unselected_florence_keeps_current_caption_workflow_enabled(
    tmp_path,
):
    settings=AppSettings(
        ai_models_directory=str(tmp_path/"models"),
        suggest_joycaption_for_missing_descriptions=True,
        auto_run_joy_on_managed_images=True,
    )
    service=DependencyService(settings)
    target=service.model_target(FLORENCE2_MODEL)
    target.mkdir(parents=True)
    (target/"config.json").write_text("{}",encoding="utf-8")
    plan=service.removal_plan("joy",model_ids=[FLORENCE2_MODEL])

    assert "current AI Description workflow" in plan.effect
    with patch.object(settings,"save"):
        service.remove(plan)

    assert settings.suggest_joycaption_for_missing_descriptions
    assert settings.auto_run_joy_on_managed_images
    assert not target.exists()


def test_florence_evidence_uses_a_readable_source_label():
    from qt_app.image_data_editor import ImageDataEditor

    assert ImageDataEditor._source_label(FLORENCE2_MODEL)==(
        "Florence-2 Base FT"
    )


def test_florence_model_pack_round_trip_needs_no_network(tmp_path):
    source=DependencyService(AppSettings(
        ai_models_directory=str(tmp_path/"source-models"),
        plain_language_model=FLORENCE2_MODEL,
    ))

    def install(stage: Path):
        (stage/"config.json").write_text("{}",encoding="utf-8")
        (stage/"model.safetensors").write_bytes(b"florence")

    source._install_model_transactionally(FLORENCE2_MODEL,install)
    pack=tmp_path/"florence-model-pack.zip"
    source.export_model_pack(FLORENCE2_MODEL,pack)

    destination=DependencyService(AppSettings(
        ai_models_directory=str(tmp_path/"destination-models"),
        plain_language_model=FLORENCE2_MODEL,
    ))
    with patch(
        "core.dependencies.Florence2Backend.download",
        side_effect=AssertionError("network download used"),
    ):
        message=destination.import_model_pack(pack)

    installed=destination.model_target(FLORENCE2_MODEL)
    assert "offline use" in message
    assert (installed/"model.safetensors").read_bytes()==b"florence"
