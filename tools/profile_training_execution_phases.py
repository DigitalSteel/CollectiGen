"""Record aggregate timings for the approved generated four-image training flow.

This is a private qualification tool.  It reuses only the retained generated
package summary and public selected resources, creates a new workspace, and
never overwrites evidence.  Native execution is deliberately opt-in.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import time
import traceback
from types import SimpleNamespace
from typing import Callable


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.test_evidence import build_test_evidence, file_sha256
from version import VERSION


QUALIFICATION_ROOT = ROOT / ".tmp" / "trn-04-completion" / "execution-qualification"
SUMMARY = QUALIFICATION_ROOT / "generated-package-summary.json"
BASIS = QUALIFICATION_ROOT / "candidate-basis.json"
TOKENIZERS = ROOT / "tools" / "trainer-tokenizers" / "sdxl"
RUNTIME_PROFILE = ROOT / "tools" / "trainer_runtime_profile.json"
RUNTIME_CATALOG = ROOT / "tools" / "trainer_runtime_catalog.json"
RUNTIME_SOURCE = ROOT / "tools" / "trainer-sources" / "sd-scripts"
EXECUTION_PROFILE = ROOT / "tools" / "training_execution_profile.json"
WORKER = ROOT / "tools" / "training_execution_worker.py"


def _sha256(path: Path) -> str:
    return file_sha256(path)


def _json_bytes(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _load_json(path: Path) -> dict[str, object]:
    value = json.loads(path.read_bytes())
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object.")
    return value


class PhaseRecorder:
    """Collect nested inclusive timings without changing called behavior."""

    def __init__(self) -> None:
        self.seconds: dict[str, float] = {}
        self.calls: dict[str, int] = {}
        self._active: list[str] = []
        self.last_failure_label = ""

    @contextmanager
    def phase(self, label: str):
        started = time.perf_counter()
        self._active.append(label)
        try:
            yield
        except BaseException:
            if not self.last_failure_label:
                self.last_failure_label = label
            raise
        finally:
            self._active.pop()
            self.seconds[label] = self.seconds.get(label, 0.0) + time.perf_counter() - started
            self.calls[label] = self.calls.get(label, 0) + 1

    @property
    def active_label(self) -> str:
        return self._active[-1] if self._active else "initialization"

    def wrap(self, owner: object, name: str, label: str) -> Callable[[], None]:
        original = getattr(owner, name)

        def timed(*args, **kwargs):
            with self.phase(label):
                return original(*args, **kwargs)

        setattr(owner, name, timed)
        return lambda: setattr(owner, name, original)


class NativeOwnerMeter:
    """Measure resume-to-exit polling, excluding pre/post owned-input hashing.

    The process service calls ``resume`` immediately before the child owns its
    work and observes a non-None result from ``poll`` immediately after exit.
    The value is therefore labelled as native-owner time, not whole process
    service time.  All process-service and owned-verification timings remain
    separately recorded by ``PhaseRecorder``.
    """

    def __init__(self, recorder: PhaseRecorder) -> None:
        self.recorder = recorder
        self._label = ""
        self._started: dict[int, float] = {}

    @contextmanager
    def measure_as(self, label: str):
        previous = self._label
        self._label = label
        try:
            yield
        finally:
            self._label = previous

    def patch(self, backend: type) -> list[Callable[[], None]]:
        resume, poll = backend.resume, backend.poll

        def timed_resume(owner, *args, **kwargs):
            result = resume(owner, *args, **kwargs)
            if self._label:
                self._started[id(owner)] = time.perf_counter()
            return result

        def timed_poll(owner, *args, **kwargs):
            result = poll(owner, *args, **kwargs)
            started = self._started.pop(id(owner), None) if result is not None else None
            if started is not None and self._label:
                elapsed = time.perf_counter() - started
                self.recorder.seconds[self._label] = self.recorder.seconds.get(self._label, 0.0) + elapsed
                self.recorder.calls[self._label] = self.recorder.calls.get(self._label, 0) + 1
            return result

        backend.resume, backend.poll = timed_resume, timed_poll
        return [lambda: setattr(backend, "resume", resume), lambda: setattr(backend, "poll", poll)]


class ScratchBudget:
    def __init__(self, workspace: Path, maximum_bytes: int) -> None:
        self.workspace = workspace
        self.maximum_bytes = maximum_bytes
        self.peak_bytes = 0
        self._last_measurement = 0.0
        self._cached_bytes = 0

    def bytes_used(self, *, fresh: bool = False) -> int:
        now = time.monotonic()
        if not fresh and now - self._last_measurement < 1.0:
            return self._cached_bytes
        total = 0
        if self.workspace.exists():
            pending = [self.workspace]
            while pending:
                directory = pending.pop()
                self._assert_unredirected(directory)
                with os.scandir(directory) as entries:
                    for entry in entries:
                        path = Path(entry.path)
                        state = entry.stat(follow_symlinks=False)
                        if entry.is_symlink() or int(getattr(state, "st_file_attributes", 0)) & 0x400:
                            raise RuntimeError("New workspace contains a redirected path.")
                        if stat.S_ISDIR(state.st_mode):
                            pending.append(path)
                        elif stat.S_ISREG(state.st_mode):
                            total += state.st_size
                        else:
                            raise RuntimeError("New workspace contains an unsupported filesystem entry.")
        self._last_measurement = now
        self._cached_bytes = total
        self.peak_bytes = max(self.peak_bytes, total)
        return total

    def cancelled(self) -> bool:
        return self.bytes_used() > self.maximum_bytes

    def require(self) -> None:
        used = self.bytes_used(fresh=True)
        if used > self.maximum_bytes:
            raise RuntimeError("New qualification workspace exceeded --max-new-bytes.")

    @staticmethod
    def _assert_unredirected(path: Path) -> None:
        from core.training_source_io import _assert_unredirected
        _assert_unredirected(path)


def _source_identity() -> dict[str, object]:
    """Keep only aggregate identities; never emit selected-resource paths."""
    return {
        "test_evidence": build_test_evidence(ROOT, VERSION, Path(__file__).resolve()),
        "runner_sha256": _sha256(WORKER),
        "runtime_profile_sha256": _sha256(RUNTIME_PROFILE),
        "execution_profile_sha256": _sha256(EXECUTION_PROFILE),
        "generated_package_summary_sha256": _sha256(SUMMARY),
        "generated_input_basis_sha256": _sha256(BASIS),
    }


def _write_report(path: Path, payload: dict[str, object]) -> None:
    with path.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def _setup_reference(reference: object) -> dict[str, str]:
    if not isinstance(reference, dict) or set(reference) != {"review_path", "review_sha256"}:
        raise ValueError("Canonical Setup did not return an exact saved review reference.")
    if not all(isinstance(reference[key], str) and reference[key] for key in reference):
        raise ValueError("Canonical Setup returned an invalid review reference.")
    return {"review_path": reference["review_path"], "review_sha256": reference["review_sha256"]}


def _reusable_setup_report(report: object, current_identity: dict[str, object], package_fingerprint: str) -> tuple[dict[str, str], dict[str, object]]:
    """Accept only the retained failed driver receipt, never invented reuse evidence."""
    if not isinstance(report, dict) or report.get("status") != "failed" or report.get("error_phase") != "setup_save_resources":
        raise ValueError("Prior phase receipt is not the retained Setup-save failure.")
    reviews = report.get("reviews")
    previous = report.get("tested_source_identity_after")
    package = report.get("package")
    if (not isinstance(reviews, dict) or not isinstance(previous, dict) or not isinstance(package, dict)
            or not isinstance(reviews.get("setup_review_sha256"), str)):
        raise ValueError("Prior phase receipt lacks exact reusable Setup evidence.")
    if package.get("package_fingerprint") != package_fingerprint:
        raise ValueError("Prior phase receipt binds a different generated package.")
    immutable = ("runner_sha256", "runtime_profile_sha256", "execution_profile_sha256",
                 "generated_package_summary_sha256", "generated_input_basis_sha256")
    if any(previous.get(key) != current_identity.get(key) for key in immutable):
        raise ValueError("Prior generated input, worker, or profile identity changed; Setup reuse is refused.")
    previous_evidence, current_evidence = previous.get("test_evidence"), current_identity.get("test_evidence")
    if not isinstance(previous_evidence, dict) or not isinstance(current_evidence, dict):
        raise ValueError("Prior phase receipt lacks test-evidence provenance.")
    for key in ("git_head", "application_version"):
        if previous_evidence.get(key) != current_evidence.get(key):
            raise ValueError("Application source changed since the prior Setup receipt; Setup reuse is refused.")
    timing = report.get("phase_seconds_inclusive")
    if not isinstance(timing, dict) or "setup_health_inclusive" not in timing:
        raise ValueError("Prior phase receipt lacks the completed Setup timing receipt.")
    return {"review_sha256": reviews["setup_review_sha256"]}, {
        "prior_setup_seconds": {key: timing[key] for key in timing if key.startswith("setup_")},
        "prior_test_evidence": previous.get("test_evidence"),
        "current_test_evidence": current_identity.get("test_evidence"),
        "test_evidence_changed_since_prior_receipt": previous.get("test_evidence") != current_identity.get("test_evidence"),
        "prior_core_source_reconstructed": False,
        "fresh_canonical_retained_health_validation": False,
    }


def _assert_prepared_boundary(contract: dict[str, object]) -> None:
    review = contract["review"]
    result_binding = contract["result_binding"]
    continuation = contract["continuation"]
    review_images = review["images"]
    expected_images = {"count": 4, "roles": {"training": 4},
                       "manifest_sha256": review_images.get("manifest_sha256")}
    expected_estimates = {"optimizer_steps": 4, "epochs": 2, "checkpoints": 1}
    if (review_images != expected_images or review["estimates"] != expected_estimates
            or result_binding["expected_final_step"] != 4
            or continuation["contract"]["settings"]["max_train_steps"] != 4):
        raise RuntimeError("Prepared execution no longer has the retained four-image, four-step boundary.")


def _cancel_setup_and_wait(queue, operation_id: str) -> object:
    """Keep instrumentation installed until Setup reaches a recoverable terminal state."""
    queue.cancel_operation(operation_id)
    while True:
        row = next(item for item in queue.snapshot() if item.id == operation_id)
        if row.state not in {"waiting", "running"}:
            return row
        time.sleep(0.25)


def _wait_for_setup(queue, operation_id: str, timeout_seconds: float, budget: ScratchBudget) -> object:
    deadline = time.monotonic() + timeout_seconds
    while True:
        row = next(item for item in queue.snapshot() if item.id == operation_id)
        if row.state not in {"waiting", "running"}:
            return row
        if budget.cancelled():
            _cancel_setup_and_wait(queue, operation_id)
            raise InterruptedError("New workspace reached its configured size cap during Setup; cancellation reached a terminal Setup state.")
        if time.monotonic() >= deadline:
            _cancel_setup_and_wait(queue, operation_id)
            raise TimeoutError("Canonical Setup timed out; cancellation reached a terminal Setup state.")
        time.sleep(0.25)


def _validate_options(options) -> tuple[Path, Path, Path]:
    from core.training_source_io import _assert_unredirected

    workspace = options.workspace.absolute()
    software = options.software_root.absolute()
    summary = options.package_summary.absolute()
    tmp_root = (ROOT / ".tmp").resolve(strict=False)
    retained_root = (ROOT / ".tmp" / "trn-04-completion").resolve(strict=False)
    workspace_resolved = workspace.resolve(strict=False)
    software_resolved = software.resolve(strict=False)
    _assert_unredirected(tmp_root)
    _assert_unredirected(workspace)
    _assert_unredirected(software)
    if workspace.exists():
        raise ValueError("--workspace must name a new, nonexistent directory.")
    if not workspace_resolved.is_relative_to(tmp_root) or workspace_resolved.is_relative_to(retained_root):
        raise ValueError("--workspace must remain below the repository .tmp directory.")
    if options.max_new_bytes < 1_048_576:
        raise ValueError("--max-new-bytes must reserve at least 1 MiB for receipts and recovery records.")
    if summary != SUMMARY or not summary.is_file() or not BASIS.is_file():
        raise ValueError("Only the retained generated-package summary and candidate basis are accepted.")
    if not software_resolved.is_relative_to(retained_root):
        raise ValueError("--software-root must be inside the retained generated qualification boundary.")
    if not all((software / name).is_dir() for name in ("source", "environment", "python")):
        raise ValueError("--software-root does not have the expected generated qualification layout.")
    if TOKENIZERS != ROOT / "tools" / "trainer-tokenizers" / "sdxl" or not TOKENIZERS.is_dir():
        raise ValueError("The shipped selected tokenizer root is unavailable.")
    if not all(path.is_file() for path in (RUNTIME_PROFILE, RUNTIME_CATALOG, EXECUTION_PROFILE, WORKER)):
        raise ValueError("Current qualified training assets are unavailable.")
    if options.reuse_setup_workspace is not None:
        prior = options.reuse_setup_workspace.absolute()
        _assert_unredirected(prior)
        if not prior.resolve(strict=False).is_relative_to(tmp_root) or not (prior / "phase-profile.json").is_file():
            raise ValueError("--reuse-setup-workspace must name a retained .tmp phase-profile workspace.")
    return workspace, software, summary


def _self_test() -> int:
    recorder = PhaseRecorder()

    class Fake:
        def call(self, value):
            return value + 1

    fake = Fake()
    restore = recorder.wrap(fake, "call", "fake_call")
    try:
        if fake.call(41) != 42 or recorder.calls != {"fake_call": 1} or recorder.seconds["fake_call"] < 0:
            raise RuntimeError("Phase recorder self-test failed.")
    finally:
        restore()
    try:
        with recorder.phase("outer_phase"):
            with recorder.phase("inner_phase"):
                raise ValueError("fake failure")
    except ValueError:
        pass
    if recorder.last_failure_label != "inner_phase":
        raise RuntimeError("Innermost phase failure self-test failed.")
    meter = NativeOwnerMeter(recorder)

    class FakeNative:
        def resume(self):
            return None

        def poll(self):
            return 0

    restorers = meter.patch(FakeNative)
    try:
        owner = FakeNative()
        with meter.measure_as("fake_native_owner"):
            owner.resume()
            owner.poll()
        if recorder.calls.get("fake_native_owner") != 1 or recorder.seconds["fake_native_owner"] < 0:
            raise RuntimeError("Native owner timer self-test failed.")
        primary, helper = FakeNative(), FakeNative()
        with meter.measure_as("fake_primary"):
            primary.resume()
            with meter.measure_as("fake_verification_helper"):
                helper.resume()
                helper.poll()
            primary.poll()
        if recorder.calls.get("fake_primary") != 1 or recorder.calls.get("fake_verification_helper") != 1:
            raise RuntimeError("Verification helpers contaminated the primary-process timing.")
    finally:
        for restore in reversed(restorers):
            restore()
    reference = _setup_reference({"review_path": "fake-review.json", "review_sha256": "a" * 64})
    if reference["review_sha256"] != "a" * 64:
        raise RuntimeError("Canonical Setup reference self-test failed.")
    from core.training_process import TrainingProcessService
    backend = TrainingProcessService().backend
    if not isinstance(backend, type) or not callable(getattr(backend, "resume", None)) or not callable(getattr(backend, "poll", None)):
        raise RuntimeError("Current training process backend lacks the resume/poll timing boundary.")
    class FakeQueue:
        def snapshot(self):
            return (SimpleNamespace(id="fake", state="complete"),)

        def cancel_operation(self, _operation_id):
            raise RuntimeError("Completed fake Setup must not be cancelled.")

    fake_budget = ScratchBudget(ROOT / ".tmp" / "profile-phase-self-test-never-created", 1_048_576)
    if _wait_for_setup(FakeQueue(), "fake", 1.0, fake_budget).state != "complete":
        raise RuntimeError("Canonical Setup wait self-test failed.")
    contract = {"review": {"images": {"count": 4, "roles": {"training": 4}, "manifest_sha256": "a" * 64},
                            "estimates": {"optimizer_steps": 4, "epochs": 2, "checkpoints": 1}},
                "result_binding": {"expected_final_step": 4},
                "continuation": {"contract": {"settings": {"max_train_steps": 4}}}}
    _assert_prepared_boundary(contract)
    contract["result_binding"]["expected_final_step"] = 5
    try:
        _assert_prepared_boundary(contract)
    except RuntimeError:
        pass
    else:
        raise RuntimeError("Prepared boundary guard self-test failed.")
    identity = {key: "a" * 64 for key in ("runner_sha256", "runtime_profile_sha256", "execution_profile_sha256",
                                            "generated_package_summary_sha256", "generated_input_basis_sha256")}
    identity["test_evidence"] = {"git_head": "b" * 40, "application_version": "test", "runner_sha256": "prior"}
    prior = {"status": "failed", "error_phase": "setup_save_resources",
             "reviews": {"setup_review_sha256": "c" * 64}, "package": {"package_fingerprint": "d" * 64},
             "tested_source_identity_after": {**identity, "test_evidence": {"git_head": "b" * 40,
                 "application_version": "test", "runner_sha256": "old-driver"}},
             "phase_seconds_inclusive": {"setup_health_inclusive": 1.0}}
    reused, reuse = _reusable_setup_report(prior, identity, "d" * 64)
    if reused["review_sha256"] != "c" * 64 or reuse["prior_core_source_reconstructed"] is not False:
        raise RuntimeError("Setup continuation interface self-test failed.")
    print(json.dumps({"status": "passed", "phase_recorder": "fake_call", "native_meter": "fake_native_owner",
                      "setup_reference_keys": sorted(reference), "process_backend": backend.__name__,
                      "setup_wait": "completed_fake_operation", "failure_phase": recorder.last_failure_label,
                      "prepared_boundary": "four_image_four_step_guard", "setup_reuse": "retained_health_guard"}, sort_keys=True))
    return 0


def _execute(options) -> int:
    from core.background_jobs import BackgroundJobManager
    from core.events import EventBus
    from core.model_resource_registry import ModelResourceRegistry
    from core.setup_operation_queue import SetupOperationQueue
    from core.trainer_setup_executor import TrainerSetupExecutor
    from core.training_adapter_preview import SdxlLoraRecipe
    from core.training_execution import TrainingExecutionService, retain_review
    from core.training_execution_preparation import TrainingExecutionPreparationService
    from core.training_execution_readiness import TrainingExecutionReadinessService
    from core.training_execution_selection import TrainingExecutionSelectionService
    from core.training_package import TrainingPackageService
    from core.training_process import TrainingProcessService
    from core.training_run_index import TrainingRunIndex
    from core.training_setup_resources import SavedTrainingSetupResolver
    from core.training_setup_selection import TrainingSetupSelectionService
    from core.training_workflow import TrainingWorkflowService

    workspace, software, summary_path = _validate_options(options)
    source_identity_before = _source_identity()
    summary = _load_json(summary_path)
    if summary.get("base_id") != options.base_id or summary.get("roles") != ["training"] * 4:
        raise ValueError("Generated package identity or four-image role boundary changed.")
    package_path = Path(str(summary["package"])).absolute()
    registry_source = Path(str(summary["registry"])).absolute()
    if not package_path.is_relative_to(QUALIFICATION_ROOT) or not registry_source.is_relative_to(QUALIFICATION_ROOT):
        raise ValueError("Generated package or generated registry left its retained qualification boundary.")
    if not package_path.is_dir() or not registry_source.is_file():
        raise ValueError("Retained generated package inputs are unavailable.")

    workspace.mkdir(parents=True, exist_ok=False)
    report_path = workspace / "phase-profile.json"
    budget = ScratchBudget(workspace, options.max_new_bytes)
    recorder = PhaseRecorder()
    meter = NativeOwnerMeter(recorder)
    restorers: list[Callable[[], None]] = []
    reviews: dict[str, str] = {}
    setup_reuse: dict[str, object] | None = None
    outcome_summary: dict[str, object] | None = None
    package_summary: dict[str, object] | None = None
    error: BaseException | None = None
    error_phase = ""
    failure_traceback = ""
    started = time.perf_counter()
    jobs = None
    try:
        with recorder.phase("registry_clone"):
            registry_path = workspace / "generated-registry.json"
            shutil.copy2(registry_source, registry_path)
        budget.require()
        registry = ModelResourceRegistry(registry_path)
        with recorder.phase("package_verify"):
            package = TrainingPackageService().verify(package_path, should_cancel=budget.cancelled)
        if not package.valid:
            raise RuntimeError("Retained generated package no longer verifies.")
        if package.package_fingerprint != summary.get("fingerprint"):
            raise RuntimeError("Retained generated package fingerprint changed.")
        package_summary = {
            "package_fingerprint": package.package_fingerprint,
            "artifact_count": package.artifact_count,
            "source_count": len(summary["roles"]),
        }
        jobs = BackgroundJobManager()
        run_index = TrainingRunIndex(workspace / "app-state" / "training-runs.json")
        readiness = TrainingExecutionReadinessService(run_index=run_index)
        selection = TrainingExecutionSelectionService()
        preparation = TrainingExecutionPreparationService()
        workflow = TrainingWorkflowService(jobs, readiness=readiness, selection=selection,
            preparation=preparation, preparation_root=workspace / "preparation")
        execution = TrainingExecutionService(run_index=run_index)
        process_backend = TrainingProcessService().backend
        if not isinstance(process_backend, type) or not callable(getattr(process_backend, "resume", None)) or not callable(getattr(process_backend, "poll", None)):
            raise RuntimeError("Current training process backend lacks the resume/poll timing boundary.")
        restorers.extend(meter.patch(process_backend))
        original_owned_verification = TrainingProcessService._verify_owned_inputs

        def timed_owned_verification(plan, owner, phase, cancel, deadline):
            owner_label = meter._label or "unattributed_process"
            with recorder.phase(f"{owner_label}_owned_verification_{phase}"):
                with meter.measure_as(f"{owner_label}_verification_helper_{phase}"):
                    return original_owned_verification(plan, owner, phase, cancel, deadline)

        TrainingProcessService._verify_owned_inputs = staticmethod(timed_owned_verification)
        original_setup_call = TrainerSetupExecutor.__call__

        def timed_setup_call(instance, *args, **kwargs):
            with meter.measure_as("setup_health_native_owner_resume_to_exit_poll"):
                with recorder.phase("setup_health_inclusive"):
                    return original_setup_call(instance, *args, **kwargs)

        TrainerSetupExecutor.__call__ = timed_setup_call
        restorers.extend([
            recorder.wrap(TrainerSetupExecutor, "prepare", "setup_prepare"),
            lambda: setattr(TrainingProcessService, "_verify_owned_inputs", staticmethod(original_owned_verification)),
            lambda: setattr(TrainerSetupExecutor, "__call__", original_setup_call),
            recorder.wrap(TrainerSetupExecutor, "save_resources", "setup_save_resources"),
            recorder.wrap(SavedTrainingSetupResolver, "__call__", "setup_resolve_resources"),
            recorder.wrap(TrainingWorkflowService, "prepare", "workflow_prepare_inclusive"),
            recorder.wrap(TrainingExecutionReadinessService, "prepare", "readiness_prepare"),
            recorder.wrap(TrainingExecutionReadinessService, "execute", "readiness_execute_inclusive"),
            recorder.wrap(TrainingExecutionSelectionService, "select", "workflow_selection"),
            recorder.wrap(TrainingExecutionPreparationService, "prepare", "workflow_preparation"),
            recorder.wrap(TrainingExecutionService, "finish", "result_finish_inclusive"),
            recorder.wrap(execution.results, "anchor_stopped_result", "result_anchor"),
            recorder.wrap(execution.results, "verify", "result_verify"),
            recorder.wrap(execution.results, "register", "result_register"),
        ])
        original_readiness_execute = readiness.execute
        original_execution_execute = execution.execute

        def timed_readiness_execute(*args, **kwargs):
            with meter.measure_as("readiness_native_owner"):
                return original_readiness_execute(*args, **kwargs)

        def timed_execution_execute(*args, **kwargs):
            with meter.measure_as("training_native_owner_resume_to_exit_poll"):
                return original_execution_execute(*args, **kwargs)

        readiness.execute = timed_readiness_execute
        execution.execute = timed_execution_execute
        restorers.extend([lambda: setattr(readiness, "execute", original_readiness_execute),
                          lambda: setattr(execution, "execute", original_execution_execute)])

        output_root = workspace / "runs"
        output_root.mkdir(exist_ok=False)
        if options.reuse_setup_workspace is None:
            setup_root = workspace / "setup"
            executor = TrainerSetupExecutor(jobs, setup_root, profile_path=RUNTIME_PROFILE,
                catalog_path=RUNTIME_CATALOG, source_root=RUNTIME_SOURCE)
            reference, _review = executor.prepare("existing", str(software), should_cancel=budget.cancelled)
            reference = _setup_reference(reference)
            reviews["setup_review_sha256"] = str(reference["review_sha256"])
            queue = SetupOperationQueue(SimpleNamespace(), jobs, EventBus(), setup_root / "queue.json",
                trainer_executor=executor)
            submitted = queue.enqueue_confirmed("setup_trainer_runtime", "Profile generated trainer verification", reference)
            with recorder.phase("setup_queue_wait_inclusive"):
                row = _wait_for_setup(queue, submitted.operation.id, options.timeout_seconds, budget)
            if row.state != "complete":
                raise RuntimeError("Canonical Setup did not complete its existing-environment health check.")
        else:
            prior_root = options.reuse_setup_workspace.absolute()
            prior_report = _load_json(prior_root / "phase-profile.json")
            expected_reference, setup_reuse = _reusable_setup_report(
                prior_report, source_identity_before, package.package_fingerprint)
            setup_reuse["prior_report_sha256"] = _sha256(prior_root / "phase-profile.json")
            setup_root = prior_root / "setup"
            executor = TrainerSetupExecutor(jobs, setup_root, profile_path=RUNTIME_PROFILE,
                catalog_path=RUNTIME_CATALOG, source_root=RUNTIME_SOURCE)
            prior_queue = SetupOperationQueue(SimpleNamespace(), jobs, EventBus(), setup_root / "queue.json",
                trainer_executor=executor)
            rows = [row for row in prior_queue.snapshot()
                    if row.kind == "setup_trainer_runtime" and row.state == "complete"]
            row = next((item for item in reversed(rows)
                        if isinstance(item.params, dict) and item.params.get("review_sha256") == expected_reference["review_sha256"]), None)
            if row is None:
                raise RuntimeError("Prior Setup queue has no matching completed review.")
            reference = _setup_reference(dict(row.params))
            reviews["setup_review_sha256"] = reference["review_sha256"]
            setup_reuse["reused_completed_setup_review"] = True
        selection_path = workspace / "setup-selection.json"
        _, revision = TrainingSetupSelectionService(selection_path).snapshot()
        executor.save_resources(reference, selection_path, TOKENIZERS, output_root, revision,
            should_cancel=budget.cancelled)
        if setup_reuse is not None:
            setup_reuse["fresh_canonical_retained_health_validation"] = True
            setup_reuse["prior_recovery_journal_appended_resources_saved"] = True
        resolved = SavedTrainingSetupResolver(selection_path, profile_path=RUNTIME_PROFILE)(should_cancel=budget.cancelled)
        resolved.update(run_name=options.run_name, checkpoint_interval=4)
        budget.require()
        prepared = workflow.prepare(package, registry, SdxlLoraRecipe(), resolved,
            should_cancel=budget.cancelled)
        _assert_prepared_boundary(prepared.contract)
        review_path, review_sha256 = retain_review(prepared.plan, prepared.contract)
        if review_path.parent != prepared.plan.destination.parent:
            raise RuntimeError("Execution review was not retained beside the new run destination.")
        reviews["execution_review_sha256"] = review_sha256
        reviews["plan_fingerprint"] = prepared.plan.fingerprint
        budget.require()
        outcome = execution.execute(prepared.plan, prepared.contract, prepared.plan.fingerprint, jobs, registry,
            expected_registry=prepared.contract["resources"]["registry_revision"], should_cancel=budget.cancelled)
        outcome_summary = {
            "status": outcome.status,
            "failure_code": outcome.failure_code,
            "resource_id": outcome.resource_id,
            "checkpoint_anchor_sha256": outcome.checkpoint_anchor_sha256,
            "resume_choice_count": len(outcome.checkpoints),
            "verified_result_sha256": outcome.verified.receipt_sha256 if outcome.verified else None,
            "verified_checkpoint_step": outcome.verified.receipt["checkpoint"]["step"] if outcome.verified else None,
            "process_status": outcome.process.status if outcome.process else None,
            "process_exit_code": outcome.process.exit_code if outcome.process else None,
            "process_tree_stopped": outcome.process.tree_stopped if outcome.process else None,
        }
        budget.require()
        if outcome.status != "completed":
            raise RuntimeError("Canonical generated execution did not produce a completed verified result.")
    except BaseException as exc:
        error = exc
        error_phase = recorder.last_failure_label or recorder.active_label
        failure_traceback = traceback.format_exc()
    finally:
        for restore in reversed(restorers):
            restore()
        if jobs is not None:
            jobs.shutdown(wait=True)

    source_identity_after = _source_identity()
    if error is None and source_identity_after != source_identity_before:
        error = RuntimeError("Current source, profiles, runner, or generated input receipts changed during profiling.")
        error_phase = "provenance_finalization"
    if error is not None and failure_traceback:
        with (workspace / "private-failure-traceback.txt").open("x", encoding="utf-8") as handle:
            handle.write(failure_traceback)
    payload: dict[str, object] = {
        "schema_version": 1,
        "kind": "collectigen_generated_training_execution_phase_profile",
        "generated_qualification_only": True,
        "image_count": 4,
        "optimizer_steps": 4,
        "setup_measurement_scope": (
            "retained Setup health revalidated through canonical resource saving; prior timings are separate"
            if options.reuse_setup_workspace is not None else
            "fresh canonical adoption of already installed qualified public software; managed installation and downloads are excluded"
        ),
        "verification_measurement_scope": "Setup health/inventory is separate from readiness and execution owned-input revalidation",
        "selected_base_id": options.base_id,
        "selected_tokenizer_slots": 2,
        "existing_resources_read_only": True,
        "status": "passed" if error is None else "failed",
        "error_type": "" if error is None else type(error).__name__,
        "error_phase": "" if error is None else error_phase,
        "error": "" if error is None else "A profiled phase failed; inspect retained local recovery evidence.",
        "wall_seconds": time.perf_counter() - started,
        "phase_seconds_inclusive": recorder.seconds,
        "phase_calls": recorder.calls,
        "native_owner_timing_note": "resume-to-first-nonempty-exit-poll; excludes pre-launch and post-exit owned-input verification",
        "max_new_bytes": options.max_new_bytes,
        "observed_new_bytes": budget.bytes_used(),
        "peak_new_bytes": budget.peak_bytes,
        "scratch_budget_policy": "The new workspace is outside retained qualification roots. Canonical cancellation checks request cancellation once measured new bytes exceed the explicit cap; writes can overshoot until the next service cancellation check.",
        "package": package_summary,
        "reviews": reviews,
        "setup_reuse": setup_reuse,
        "outcome": outcome_summary,
        "tested_source_identity_before": source_identity_before,
        "tested_source_identity_after": source_identity_after,
    }
    _write_report(report_path, payload)
    print(json.dumps({"status": payload["status"], "report": str(report_path),
                      "wall_seconds": payload["wall_seconds"], "peak_new_bytes": payload["peak_new_bytes"]}, sort_keys=True))
    return 0 if error is None else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true", help="Run only a no-I/O fake recorder smoke test.")
    parser.add_argument("--execute", action="store_true", help="Opt in to canonical Setup and native generated training.")
    parser.add_argument("--workspace", type=Path, help="New .tmp workspace; must not already exist.")
    parser.add_argument("--software-root", type=Path, help="Explicit retained generated qualified software root.")
    parser.add_argument("--reuse-setup-workspace", type=Path,
                        help="Retained failed profile workspace whose completed Setup evidence may be reused.")
    parser.add_argument("--package-summary", type=Path, default=SUMMARY)
    parser.add_argument("--run-name", default="phase-profile-06")
    parser.add_argument("--max-new-bytes", type=int, default=0)
    parser.add_argument("--timeout-seconds", type=float, default=2400.0)
    parser.add_argument("--base-id", default="sha256:31e35c80fc4829d14f90153f4c74cd59c90b779f6afe05a74cd6120b893f7e5b")
    options = parser.parse_args(argv)
    if options.self_test:
        if options.execute or options.workspace or options.software_root or options.reuse_setup_workspace:
            parser.error("--self-test cannot be combined with execution options.")
        return _self_test()
    if not options.execute:
        parser.error("Native Setup/training is disabled; pass --execute only after review and authorization.")
    if options.workspace is None or options.software_root is None:
        parser.error("--execute requires --workspace and --software-root.")
    if not options.run_name or any(character not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for character in options.run_name):
        parser.error("--run-name must be a simple new destination name.")
    if options.timeout_seconds <= 0:
        parser.error("--timeout-seconds must be positive.")
    return _execute(options)


if __name__ == "__main__":
    raise SystemExit(main())
