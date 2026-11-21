"""Synthetic admission and exact-task authority; no models or host probes."""
from dataclasses import replace
from types import SimpleNamespace as NS

import pytest

from core.ai_runtime_residency import LocalAIRuntimeManager, RuntimeMemoryAdmissionError
from core.preparation_workflow import PreparationOptions, UnifiedPreparationService
from test_ai_runtime_residency import _settings, _spec


def manager(probe):
    result = LocalAIRuntimeManager(free_memory_probe=probe,
        hardware_probe=lambda _: pytest.fail("Host hardware observation is forbidden"))
    result.configure(_settings())
    return result


def test_unverified_admission_holds_before_loading_and_releases_request_lock():
    events = []
    free = [None]
    owner = manager(lambda _: free[0])
    spec = _spec(events=events)
    with pytest.raises(RuntimeMemoryAdmissionError, match="could not be verified"):
        owner.acquire(spec)
    assert events == []
    assert all(row.state != "In use" for row in owner.snapshot())
    free[0] = 5000
    owner.acquire(spec).close()
    owner.release_all("synthetic test cleanup")
    assert events == [("load", "model"), ("release", "model")]


def test_reviewed_override_accepts_unknown_measurement_without_skipping_cleanup():
    events = []
    owner = manager(lambda _: None)
    lease = owner.acquire(_spec(events=events), allow_memory_pressure=True)
    lease.close()
    owner.release_all("synthetic test cleanup")
    assert events == [("load", "model"), ("release", "model")]


def test_cached_inference_remeasures_and_refusal_releases_unleased_resource():
    events = []
    free = [5000]
    owner = manager(lambda _: free[0])
    spec = replace(_spec(events=events), inference_headroom_mib=2000)
    owner.acquire(spec).close()
    free[0] = 2000
    with pytest.raises(RuntimeMemoryAdmissionError, match="headroom"):
        owner.acquire(spec)
    assert owner.snapshot() == ()
    assert events == [("load", "model"), ("release", "model")]
    free[0] = 5000
    owner.acquire(spec).close()
    owner.release_all("synthetic test cleanup")
    assert events.count(("load", "model")) == 2


def test_low_memory_reclaims_only_idle_owned_resources_and_remeasures():
    events = []
    probes = []
    def probe(key):
        probes.append(key.model_id)
        if key.model_id == "target" and ("release", "idle") not in events:
            return 500
        return 5000
    owner = manager(probe)
    active = owner.acquire(_spec("active", events=events))
    owner.acquire(_spec("idle", events=events)).close()
    owner.acquire(_spec("target", events=events)).close()
    assert ("release", "idle") in events
    assert ("release", "active") not in events
    assert active.resource is not None and probes.count("target") >= 3
    active.close()
    owner.release_all("synthetic test cleanup")


def test_private_cold_runtime_is_released_after_postload_admission_failure():
    events = []
    values = iter((5000, 0, 0))
    owner = manager(lambda _: next(values))
    with pytest.raises(RuntimeMemoryAdmissionError):
        owner.acquire(_spec(events=events), bypass_cache=True)
    assert events == [("load", "model"), ("release", "model")]
    assert owner.snapshot() == ()


@pytest.mark.parametrize("bypass", [False, True])
def test_cancelled_admission_never_measures_or_loads(bypass):
    owner = manager(lambda _: pytest.fail("Cancelled task must not measure"))
    events = []
    with pytest.raises(InterruptedError):
        owner.acquire(_spec(events=events), bypass_cache=bypass,
                      should_cancel=lambda: True, allow_memory_pressure=True)
    assert events == []


class Backend:
    def __init__(self):
        self.allowed = False
        self.choices = []
    def set_runtime_memory_override(self, allowed):
        self.allowed = allowed
        self.choices.append(allowed)


@pytest.mark.parametrize("failure", [None, RuntimeError, InterruptedError])
def test_task_permission_is_revoked_on_return_failure_and_cancellation(failure):
    backend = Backend()
    service = object.__new__(UnifiedPreparationService)
    def task(*args, **kwargs):
        assert backend.allowed
        if failure:
            raise failure("Synthetic task outcome")
        return "synthetic result"
    service._run_task = task
    options = PreparationOptions(suggest_sdxl_tags=True, suggest_plain_language=True,
                                 allow_memory_pressure=True)
    if failure:
        with pytest.raises(failure, match="Synthetic task outcome"):
            service.run([], options, tag_backends=[backend, backend], description_backend=backend)
    else:
        assert service.run([], options, tag_backends=[backend, backend], description_backend=backend) == "synthetic result"
    assert not backend.allowed and backend.choices == [True, False]


def test_reusing_backend_for_later_task_never_inherits_previous_permission():
    backend = Backend()
    seen = []
    service = object.__new__(UnifiedPreparationService)
    service._run_task = lambda *a, **k: seen.append(backend.allowed)
    options = PreparationOptions(suggest_sdxl_tags=True, suggest_plain_language=False)
    service.run([], replace(options, allow_memory_pressure=True), tag_backends=[backend])
    service.run([], options, tag_backends=[backend])
    assert seen == [True, False] and not backend.allowed
    assert options.allow_memory_pressure is False


def test_partial_override_setup_failure_revokes_all_registered_choices():
    first = Backend()
    class Failing(Backend):
        def set_runtime_memory_override(self, allowed):
            super().set_runtime_memory_override(allowed)
            if allowed:
                raise ValueError("Synthetic setup failure")
    second = Failing()
    service = object.__new__(UnifiedPreparationService)
    service._run_task = lambda *a, **k: pytest.fail("Task cannot start after setup failed")
    options = PreparationOptions(suggest_sdxl_tags=True, suggest_plain_language=False,
                                 allow_memory_pressure=True)
    with pytest.raises(ValueError, match="Synthetic setup failure"):
        service.run([], options, tag_backends=[first, second])
    assert not first.allowed and not second.allowed


def test_cleanup_failure_still_attempts_revocation_for_other_backends():
    first = Backend()
    class Failing(Backend):
        def set_runtime_memory_override(self, allowed):
            super().set_runtime_memory_override(allowed)
            if not allowed:
                raise ValueError("Synthetic cleanup failure")
    second = Failing()
    service = object.__new__(UnifiedPreparationService)
    service._run_task = lambda *a, **k: None
    options = PreparationOptions(suggest_sdxl_tags=True, suggest_plain_language=False,
                                 allow_memory_pressure=True)
    with pytest.raises(ValueError, match="Synthetic cleanup failure"):
        service.run([], options, tag_backends=[first, second])
    assert not first.allowed and not second.allowed


@pytest.mark.parametrize("kind", ["wd", "joy"])
def test_backend_acquisition_receives_exact_choice_and_memory_hold_never_falls_back(tmp_path, kind):
    from core.ai_interrogation import WDEva02Backend, JoyCaptionBackend
    calls = []
    class Runtime:
        def acquire(self, spec, **kwargs):
            calls.append((spec.key.provider, kwargs["allow_memory_pressure"]))
            raise RuntimeMemoryAdmissionError("Synthetic safe hold")
    if kind == "wd":
        backend = WDEva02Backend(tmp_path, execution_provider="cuda", runtime_manager=Runtime())
        backend.runtime_spec = lambda selected_provider=None: _spec()
        invoke = backend._resident_runtime
    else:
        backend = JoyCaptionBackend(tmp_path, runtime_manager=Runtime())
        backend.runtime_spec = lambda: _spec()
        invoke = backend._load
    backend.set_runtime_memory_override(True)
    with pytest.raises(RuntimeMemoryAdmissionError, match="Synthetic safe hold"):
        invoke()
    assert calls == [("cuda", True)]


def test_memory_admission_error_is_systemic_even_without_message_matching():
    from core.ai_interrogation import AIInterrogationService
    assert AIInterrogationService._is_systemic_backend_error(RuntimeMemoryAdmissionError("synthetic"))
    assert not AIInterrogationService._is_systemic_backend_error(ValueError("synthetic image failure"))


def test_caption_headroom_preserves_requested_beams_and_decode_length(tmp_path, monkeypatch):
    import builtins
    from core.ai_interrogation import JoyCaptionBackend
    original_import = builtins.__import__
    def source_only_import(name, *args, **kwargs):
        if name.split('.')[0] in {"torch", "onnxruntime"}:
            raise ImportError("Synthetic policy check excludes native runtimes")
        return original_import(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", source_only_import)
    monkeypatch.setattr("core.ai_interrogation.joy_benchmark_environment_fingerprint", lambda: "synthetic")
    small = JoyCaptionBackend(tmp_path, max_new_tokens=100, num_beams=1)
    large = JoyCaptionBackend(tmp_path, max_new_tokens=256, num_beams=4)
    a, b = small.runtime_spec(), large.runtime_spec()
    assert b.estimated_memory_mib > a.estimated_memory_mib
    assert b.inference_headroom_mib > a.inference_headroom_mib
    assert large.max_new_tokens == 256 and large.generation["num_beams"] == 4
