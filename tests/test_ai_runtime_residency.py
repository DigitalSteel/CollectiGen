from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
import builtins
import threading
import time

import pytest

from core.ai_interrogation import (
    AIInterrogationService,BatchInterrogationResult,JoyCaptionBackend,
    WDEva02Backend,configured_runtime_specs,
)
from core.ai_runtime_residency import (
    LocalAIRuntimeKey,LocalAIRuntimeManager,LocalAIRuntimeSpec,
)


@pytest.fixture(autouse=True)
def isolated_free_memory(monkeypatch):
    # Object runtimes must not depend on the host GPU or concurrent applications.
    monkeypatch.setattr("core.ai_runtime_residency._default_free_memory_probe",lambda _key:100000)


def _settings(**changes):
    values={
        "ai_runtime_mode":"keep_warm","ai_runtime_idle_minutes":10,
        "ai_runtime_memory_budget_mb":4096,"joycaption_gpu_index":0,
        "ai_models_directory":"", "enabled_wd_taggers":[],
        "wd_general_threshold":.35,"wd_character_threshold":.85,
        "wd_rating_threshold":.35,"wd_execution_provider":"cpu","wd_batch_size":1,
        "plain_language_model":"fancyfeast/llama-joycaption-beta-one-hf-llava",
        "joycaption_prompt":"Describe the image.","joycaption_max_new_tokens":256,
        "joycaption_min_new_tokens":30,"joycaption_num_beams":4,
        "joycaption_length_penalty":1.0,"joycaption_do_sample":False,
        "joycaption_temperature":.5,"joycaption_top_k":50,"joycaption_top_p":.9,
        "joycaption_repetition_penalty":1.0,"joycaption_no_repeat_ngram_size":3,
        "joycaption_quantization":"bf16",
    }
    values.update(changes)
    return SimpleNamespace(**values)


def _key(name="model",*,mode="none",device=0,provider="cuda"):
    return LocalAIRuntimeKey(
        name,"revision","model-files","profile",provider,device,"bf16",mode,
        "load-settings",
    )


def _spec(name="model",*,size=100,events=None,loader=None):
    events=events if events is not None else []
    def load():
        events.append(("load",name))
        return SimpleNamespace(model=object(),name=name)
    def release(resource):
        events.append(("release",resource.name))
    return LocalAIRuntimeSpec(
        _key(name),name,"joy",size,loader or load,release,
        lambda resource:getattr(resource,"model",None) is not None,
    )


def test_keep_warm_reuses_one_load_and_manual_release_is_idempotent():
    events=[]; manager=LocalAIRuntimeManager()
    manager.configure(_settings())
    spec=_spec(events=events)
    first=manager.acquire(spec)
    resource=first.resource
    first.close(); first.close()
    assert first.resource is None
    assert manager.snapshot()[0].state=="Ready in memory"
    second=manager.acquire(spec)
    assert second.resource is resource
    second.close()
    assert events==[("load","model")]
    assert manager.release_all("manual")
    assert events==[("load","model"),("release","model")]
    assert manager.snapshot()==()


def test_on_demand_and_bypass_cache_release_each_private_runtime():
    events=[]; manager=LocalAIRuntimeManager()
    manager.configure(_settings(ai_runtime_mode="on_demand"))
    spec=_spec(events=events)
    manager.acquire(spec).close(); manager.acquire(spec).close()
    manager.configure(_settings())
    manager.acquire(spec,bypass_cache=True).close()
    assert [event[0] for event in events]==[
        "load","release","load","release","load","release",
    ]
    assert manager.snapshot()==()


def test_idle_expiry_and_budget_use_deterministic_lru():
    now=[10.0]; events=[]
    manager=LocalAIRuntimeManager(clock=lambda:now[0])
    manager.configure(_settings(ai_runtime_idle_minutes=1,ai_runtime_memory_budget_mb=256))
    first=_spec("a",size=200,events=events); second=_spec("b",size=200,events=events)
    manager.acquire(first).close(); now[0]=20
    manager.acquire(second).close()
    assert [status.key.model_id for status in manager.snapshot()]==["b"]
    assert ("release","a") in events
    now[0]=81
    assert manager.needs_maintenance()
    assert manager.reap_expired()==1
    assert not manager.needs_maintenance()
    assert manager.snapshot()==()


def test_same_runtime_is_serialized_and_wait_is_cancellable():
    manager=LocalAIRuntimeManager(); manager.configure(_settings())
    spec=_spec(); first=manager.acquire(spec)
    cancelled=threading.Event(); outcome=[]
    def wait():
        try:
            manager.acquire(spec,should_cancel=cancelled.is_set)
        except InterruptedError:
            outcome.append("cancelled")
    thread=threading.Thread(target=wait); thread.start()
    time.sleep(.08); cancelled.set(); thread.join(1)
    assert outcome==["cancelled"]
    first.close()


def test_nonblocking_release_marks_active_then_releases_on_return():
    events=[]; manager=LocalAIRuntimeManager(); manager.configure(_settings())
    lease=manager.acquire(_spec(events=events))
    assert not manager.release_all("training",wait=False)
    assert manager.snapshot()[0].state=="In use"
    lease.close()
    assert manager.snapshot()==()
    assert events[-1]==("release","model")


def test_nonblocking_release_detaches_idle_runtime_before_slow_cleanup():
    entered=threading.Event(); finish=threading.Event()
    def release(_resource):
        entered.set(); assert finish.wait(1)
    original=_spec()
    spec=LocalAIRuntimeSpec(
        original.key,original.display_name,original.capability,
        original.estimated_memory_mib,original.loader,release,
        original.health_check,
    )
    manager=LocalAIRuntimeManager(); manager.configure(_settings())
    manager.acquire(spec).close()
    assert not manager.release_all("manual",wait=False)
    assert entered.wait(1) and manager.snapshot()==()
    assert manager.needs_maintenance()
    finish.set()
    deadline=time.monotonic()+1
    while manager.needs_maintenance() and time.monotonic()<deadline:
        time.sleep(.01)
    assert not manager.needs_maintenance()


def test_waiting_release_all_does_not_finish_before_active_cleanup():
    entered=threading.Event(); finish=threading.Event(); outcome=[]
    def release(_resource):
        entered.set(); assert finish.wait(1)
    original=_spec()
    spec=LocalAIRuntimeSpec(
        original.key,original.display_name,original.capability,
        original.estimated_memory_mib,original.loader,release,
        original.health_check,
    )
    manager=LocalAIRuntimeManager(); manager.configure(_settings())
    lease=manager.acquire(spec)
    waiter=threading.Thread(target=lambda:outcome.append(
        manager.release_all("training",wait=True)
    ))
    waiter.start()
    deadline=time.monotonic()+1
    while not manager.needs_maintenance() and time.monotonic()<deadline:
        time.sleep(.01)
    closer=threading.Thread(target=lease.close); closer.start()
    assert entered.wait(1)
    time.sleep(.03)
    assert waiter.is_alive() and outcome==[]
    finish.set(); closer.join(1); waiter.join(1)
    assert outcome==[True]


def test_expiry_cleanup_blocks_same_key_reload_until_release_finishes():
    now=[0.0]; entered=threading.Event(); finish=threading.Event(); loads=[]
    def load():
        loads.append(True)
        return SimpleNamespace(model=object(),name="model")
    def release(_resource):
        entered.set(); assert finish.wait(1)
    original=_spec(loader=load)
    spec=LocalAIRuntimeSpec(
        original.key,original.display_name,original.capability,
        original.estimated_memory_mib,original.loader,release,
        original.health_check,
    )
    manager=LocalAIRuntimeManager(clock=lambda:now[0])
    manager.configure(_settings(ai_runtime_idle_minutes=1))
    manager.acquire(spec).close(); now[0]=61
    reaper=threading.Thread(target=manager.reap_expired); reaper.start()
    assert entered.wait(1)
    acquired=[]
    def acquire():
        lease=manager.acquire(spec); acquired.append(lease); lease.close()
    waiter=threading.Thread(target=acquire); waiter.start()
    time.sleep(.03)
    assert len(loads)==1 and acquired==[]
    finish.set(); reaper.join(1); waiter.join(1)
    assert len(loads)==2 and len(acquired)==1


def test_preload_cancellation_does_not_start_or_retain_a_runtime():
    events=[]; manager=LocalAIRuntimeManager(); manager.configure(_settings(ai_runtime_mode="preload"))
    with pytest.raises(InterruptedError):
        manager.preload([_spec(events=events)],should_cancel=lambda:True)
    assert events==[] and manager.snapshot()==()


def test_allocation_failure_evicts_idle_entries_and_retries_once():
    events=[]; manager=LocalAIRuntimeManager(); manager.configure(_settings())
    manager.acquire(_spec("old",events=events)).close()
    attempts=[]
    def load():
        attempts.append(True)
        if len(attempts)==1:
            raise MemoryError("CUDA out of memory")
        events.append(("load","new"))
        return SimpleNamespace(model=object(),name="new")
    lease=manager.acquire(_spec("new",events=events,loader=load))
    lease.close()
    assert len(attempts)==2
    assert ("release","old") in events


def test_budget_is_per_device_and_oversized_runtime_is_not_retained():
    events=[]; manager=LocalAIRuntimeManager()
    manager.configure(_settings(ai_runtime_memory_budget_mb=256))
    gpu=_spec("gpu",size=200,events=events)
    cpu=_spec("cpu",size=200,events=events)
    cpu=LocalAIRuntimeSpec(
        _key("cpu",provider="cpu"),cpu.display_name,cpu.capability,
        cpu.estimated_memory_mib,cpu.loader,cpu.releaser,cpu.health_check,
    )
    manager.acquire(gpu).close(); manager.acquire(cpu).close()
    assert {status.key.model_id for status in manager.snapshot()}=={"gpu","cpu"}
    manager.acquire(_spec("large",size=300,events=events)).close()
    assert {status.key.model_id for status in manager.snapshot()}=={"cpu"}


def test_runtime_keys_exclude_semantic_adapter_state_and_include_load_state(
    tmp_path,monkeypatch,
):
    monkeypatch.setattr(
        "core.ai_interrogation.wd_benchmark_environment_fingerprint",lambda:"wd-env",
    )
    monkeypatch.setattr(
        "core.ai_interrogation.joy_benchmark_environment_fingerprint",lambda:"joy-env",
    )
    wd=tmp_path/"wd"; wd.mkdir()
    (wd/"model.onnx").write_bytes(b"model")
    (wd/"selected_tags.csv").write_text("name,category\ntag,0\n",encoding="utf-8")
    low=WDEva02Backend(wd,general_threshold=.1,execution_provider="cpu")
    high=WDEva02Backend(wd,general_threshold=.9,execution_provider="cpu")
    before=low.runtime_spec().key
    assert before==high.runtime_spec().key
    (wd/"selected_tags.csv").write_text("name,category\nother,0\n",encoding="utf-8")
    assert before!=high.runtime_spec().key

    joy=tmp_path/"joy"; joy.mkdir(); (joy/"config.json").write_text("{}",encoding="utf-8")
    first=JoyCaptionBackend(joy,prompt="first",known_facts=["one"],gpu_index=0)
    second=JoyCaptionBackend(
        joy,prompt="second",known_facts=["two"],max_new_tokens=100,gpu_index=0,
    )
    assert first.runtime_spec().key==second.runtime_spec().key
    assert first.runtime_spec().key!=JoyCaptionBackend(
        joy,prompt="first",gpu_index=1,
    ).runtime_spec().key
    assert first.runtime_spec().key!=JoyCaptionBackend(
        joy,prompt="first",gpu_index=0,quantization="nf4",
    ).runtime_spec().key


def test_fresh_caption_adapters_share_only_the_loaded_pipeline(tmp_path,monkeypatch):
    model=tmp_path/"joy"; model.mkdir()
    (model/"config.json").write_text("{}",encoding="utf-8")
    monkeypatch.setattr(
        "core.ai_interrogation.joy_benchmark_environment_fingerprint",lambda:"joy-env",
    )
    loads=[]; released=[]
    class SyntheticJoy(JoyCaptionBackend):
        @classmethod
        def _load_pipeline_resource(cls,_model_dir,_gpu_index,_mode):
            loads.append(True)
            return SimpleNamespace(model=object())
        @staticmethod
        def _release_pipeline_resource(resource):
            released.append(resource)
    manager=LocalAIRuntimeManager(); manager.configure(_settings(
        ai_runtime_memory_budget_mb=32768,
    ))
    first=SyntheticJoy(
        model,prompt="first prompt",known_facts=["first fact"],
        runtime_manager=manager,gpu_index=0,
    )
    pipeline=first._load(); first_identity=first.evidence_identity(); first.release()
    second=SyntheticJoy(
        model,prompt="second prompt",known_facts=["second fact"],
        runtime_manager=manager,gpu_index=0,
    )
    assert second._load() is pipeline
    assert second.evidence_identity()!=first_identity
    second.release()
    assert loads==[True]
    assert released==[]
    manager.release_all("manual")
    assert released==[pipeline]


def test_configured_specs_filter_readiness_without_loading(tmp_path,monkeypatch):
    root=tmp_path/"models"
    wd=root/"wd-eva02-large-tagger-v3"; wd.mkdir(parents=True)
    (wd/"model.onnx").write_bytes(b"model")
    (wd/"selected_tags.csv").write_text("name,category\ntag,0\n",encoding="utf-8")
    joy=root/"joycaption"; joy.mkdir()
    (joy/"config.json").write_text("{}",encoding="utf-8")
    monkeypatch.setattr(
        "core.ai_interrogation.wd_benchmark_environment_fingerprint",lambda:"wd-env",
    )
    monkeypatch.setattr(
        "core.ai_interrogation.joy_benchmark_environment_fingerprint",lambda:"joy-env",
    )
    seen=[]
    specs=configured_runtime_specs(
        _settings(ai_models_directory=str(root)),
        readiness=lambda capability,model_id,path:
            seen.append((capability,model_id,path)) or capability=="wd",
    )
    assert len(specs)==1 and specs[0].capability=="wd"
    assert {item[0] for item in seen}=={"wd","joy"}


def test_manager_cache_has_no_semantic_or_image_fields():
    fields=set(LocalAIRuntimeKey.__dataclass_fields__)
    assert not fields & {
        "image","image_path","prompt","known_facts","thresholds","evidence",
        "result","cancellation",
    }


def test_automatic_budget_probe_is_lazy(monkeypatch):
    calls=[]
    monkeypatch.setattr(
        "core.dependencies.nvidia_gpu_profile",
        lambda index:calls.append(index) or SimpleNamespace(total_memory_mib=16*1024),
    )
    manager=LocalAIRuntimeManager()
    manager.configure(_settings(ai_runtime_memory_budget_mb=0))
    assert calls==[] and manager.budget_mib==0
    lease=manager.acquire(_spec(size=200)); lease.close()
    assert calls==[0] and manager.budget_mib==12*1024


def test_load_configuration_change_retires_ready_runtime():
    released=threading.Event()
    original=_spec(loader=lambda:SimpleNamespace(model=object(),name="model"))
    spec=LocalAIRuntimeSpec(
        original.key,original.display_name,original.capability,
        original.estimated_memory_mib,original.loader,
        lambda _resource:released.set(),original.health_check,
    )
    manager=LocalAIRuntimeManager(); manager.configure(_settings())
    manager.acquire(spec).close()
    manager.configure(_settings(joycaption_gpu_index=1))
    assert released.wait(1) and manager.snapshot()==()
    assert not manager.needs_maintenance()


def test_status_observer_failure_cannot_break_runtime_ownership():
    def fail(*_args,**_kwargs):
        raise RuntimeError("observer failed")
    manager=LocalAIRuntimeManager(events=SimpleNamespace(publish=fail))
    manager.configure(_settings())
    lease=manager.acquire(_spec()); lease.close()
    assert manager.release_all("manual")


def test_wd_cuda_construction_fallback_uses_a_cpu_cache_key(tmp_path):
    manager=LocalAIRuntimeManager(); manager.configure(_settings())
    attempted=[]
    class Backend(WDEva02Backend):
        def runtime_spec(self,selected_provider=None):
            provider=selected_provider or "CUDAExecutionProvider"
            attempted.append(provider)
            def load():
                if provider=="CUDAExecutionProvider":
                    raise RuntimeError("CUDA provider could not initialize")
                return SimpleNamespace(
                    session=object(),rows=[{"name":"tag"}],provider=provider,
                )
            return LocalAIRuntimeSpec(
                _key("wd",provider=provider),"WD","wd",100,load,
                lambda resource:setattr(resource,"session",None),
                lambda resource:resource.session is not None,
            )
    backend=Backend(tmp_path,execution_provider="cuda",runtime_manager=manager)
    assert backend._resident_runtime().provider=="CPUExecutionProvider"
    backend.release()
    assert attempted==["CUDAExecutionProvider","CPUExecutionProvider"]
    assert [status.key.provider for status in manager.snapshot()]==[
        "CPUExecutionProvider",
    ]


def test_wd_runtime_spec_loader_uses_the_selected_provider(tmp_path,monkeypatch):
    seen=[]
    def load(_cls,_model_dir,provider):
        seen.append(provider)
        return SimpleNamespace(session=object(),rows=[{}],provider=provider)
    monkeypatch.setattr(WDEva02Backend,"_load_runtime",classmethod(load))
    monkeypatch.setattr(
        "core.ai_interrogation.wd_benchmark_environment_fingerprint",lambda:"wd-env",
    )
    backend=WDEva02Backend(tmp_path,execution_provider="cuda")
    spec=backend.runtime_spec("CPUExecutionProvider")
    assert spec.key.provider=="CPUExecutionProvider"
    assert spec.loader().provider=="CPUExecutionProvider"
    assert seen==["CPUExecutionProvider"]


def test_wd_evidence_identity_does_not_load_optional_onnx_runtime(tmp_path,monkeypatch):
    original_import=builtins.__import__
    def reject_onnx(name,*args,**kwargs):
        if name=="onnxruntime":
            raise ImportError("synthetic ONNX DLL load failure")
        return original_import(name,*args,**kwargs)
    monkeypatch.setattr(builtins,"__import__",reject_onnx)
    identity=WDEva02Backend(tmp_path,execution_provider="cpu").evidence_identity()
    assert identity["settings"]["execution_provider"]=="cpu"


def test_wd_native_runtime_import_failure_names_repair_path(tmp_path,monkeypatch):
    original_import=builtins.__import__
    def reject_onnx(name,*args,**kwargs):
        if name=="onnxruntime":
            raise ImportError("DLL load failed while importing onnxruntime_pybind11_state")
        return original_import(name,*args,**kwargs)
    monkeypatch.setattr(builtins,"__import__",reject_onnx)
    with pytest.raises(RuntimeError,match="repair the shared AI Tag runtime"):
        WDEva02Backend._load_runtime(tmp_path,"CPUExecutionProvider")


def test_unmanaged_outer_lifecycle_releases_each_resident_tagger_pass(monkeypatch):
    service=AIInterrogationService(LocalAIRuntimeManager())
    releases=[]
    class Backend:
        model_id="synthetic/wd"
        _runtime_lease=None
        def release(self):
            releases.append(self.model_id); self._runtime_lease=None
    backends=[Backend(),Backend()]
    def analyze_batch(_images,backend,*_args,**_kwargs):
        backend._runtime_lease=object()
        return BatchInterrogationResult()
    monkeypatch.setattr(service,"analyze_batch",analyze_batch)
    service.analyze_taggers([],backends,_manage_lifecycle=False)
    assert releases==["synthetic/wd","synthetic/wd"]
