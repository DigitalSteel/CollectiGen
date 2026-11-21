from pathlib import Path
from types import SimpleNamespace
from threading import get_ident
import time

from PIL import Image
import pytest

from core.annotation import GenerationRecord
from core.background_jobs import BackgroundJobManager
from core.generation_execution import GenerationIngestHandoff, digest
from core.image_record import ImageRecord


def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("scoped", [False, True])
def test_generate_entry_resolves_storage_registry_and_connection_from_one_host(monkeypatch, tmp_path, scoped):
    from PySide6.QtWidgets import QWidget
    from qt_app import generation_workflow as workflow

    qt = app()
    jobs = BackgroundJobManager()
    host = QWidget()
    host.state = SimpleNamespace(jobs=jobs, settings=None)
    fallback = tmp_path / "default"
    root = tmp_path / "Manager" if scoped else fallback
    if scoped:
        host.state.generation_data_root = root
    monkeypatch.setattr(workflow, "USER_DATA_DIR", fallback)
    monkeypatch.setattr(workflow, "MODEL_RESOURCES_PATH", fallback / "models.json")
    seen = []
    monkeypatch.setattr(workflow, "_saved_runtime_connection",
                        lambda _setup, data_root: (seen.append(data_root) or "", ""))
    try:
        workflow.open_generation_workspace(host)
        dialog = host._generation_dialog
        assert dialog.storage_root == root / "generation"
        assert dialog.registry.path == root / "models.json"
        assert seen == [root]
        deadline = time.monotonic() + 5
        while dialog.has_active_background_work() and time.monotonic() < deadline:
            qt.processEvents()
            time.sleep(0.01)
        assert not dialog.has_active_background_work()
        dialog.save_to(dialog.storage_root / "synthetic-plan.json")
        assert dialog.close()
    finally:
        jobs.shutdown()
        host.close()
        qt.processEvents()


def test_planning_host_saves_and_reopens_without_generator_access(monkeypatch, tmp_path):
    from PySide6.QtWidgets import QWidget
    from core.generation_planning import load_plan_with_digest
    from qt_app import generation_workflow as workflow

    qt = app()
    host = QWidget()
    jobs = BackgroundJobManager()
    host.state = SimpleNamespace(jobs=jobs, settings=None,
                                 generation_data_root=tmp_path, generation_runtime_allowed=False)

    def denied(*args, **kwargs):
        pytest.fail("A planning host must never access generator Setup or its saved connection.")

    setup_calls = []
    host.open_swarm_setup = lambda: setup_calls.append("opened")
    monkeypatch.setattr(workflow, "_saved_runtime_connection", denied)
    try:
        workflow.open_generation_workspace(host)
        dialog = host._generation_dialog
        assert not dialog.check_button.isEnabled()
        assert not dialog.setup_button.isEnabled() and dialog.setup_button.isHidden()
        dialog.setup_requested.emit()
        assert not setup_calls
        assert not dialog.tabs.isTabVisible(3) and not dialog.tabs.isTabVisible(4)
        assert dialog.submit_button.isHidden()
        assert "Planning only" in dialog.workflow_context.labels["readiness"].text()
        assert dialog.positive.placeholderText() == "Describe the image you want to plan."
        assert "exported request stays generator-neutral" in dialog.readiness.toPlainText()
        assert "cannot verify a connection, resources, or exact replay" in dialog.readiness.toPlainText()
        dialog.positive.setPlainText("Blue silk in soft morning light")
        assert dialog.submit_button.isHidden()
        assert "before saving or exporting" in dialog.status.text()
        dialog.check_connection()
        dialog.submit_reviewed()
        dialog.open_experiment()
        dialog.recover_selected()
        assert not dialog._pending
        assert "Generator access is unavailable" in dialog.status.text()
        target = tmp_path / "generation" / "plan.json"
        dialog.save_to(target)
        plan, token = load_plan_with_digest(target)
        assert dialog.close()
        workflow.open_generation_workspace(host, force_new=True, preloaded_draft=(plan, target, token))
        assert host._generation_dialog.plan.to_dict() == plan.to_dict()
    finally:
        if getattr(host, "_generation_dialog", None) is not None:
            host._generation_dialog.close()
        jobs.shutdown()
        qt.processEvents()


@pytest.mark.parametrize(
    ("goal", "prompt", "label"),
    [
        ("  Evening\nsketch  ", "A blue boat", "Draft · Evening sketch"),
        ("", "A blue\nboat", "Draft · A blue boat"),
        ("", "", "Image Draft"),
    ],
)
def test_resumed_workspace_names_the_draft_from_its_saved_content(tmp_path, goal, prompt, label):
    from PySide6.QtWidgets import QListWidget, QWidget
    from core.generation_planning import GenerationPlan, save_plan
    from qt_app import generation_workflow as workflow
    from qt_app.generation_page import GenerationPage

    qt = app()
    jobs = BackgroundJobManager()
    host = QWidget()
    host.state = SimpleNamespace(jobs=jobs, settings=None, generation_data_root=tmp_path,
                                 generation_runtime_allowed=False)
    host.open_swarm_setup = lambda: pytest.fail("Resuming a planning draft cannot open generator Setup")
    host.navigation = QListWidget(host)
    host.navigation.addItems([str(index) for index in range(8)])
    host.generation_page = GenerationPage(host)
    path = tmp_path / "generation" / "drafts" / "87b33270e9d04e988bcef34ae7f1b702.json"
    plan = GenerationPlan.create(None, goal=goal).revise({"positive_prompt": prompt}, source="Fixture")
    path.parent.mkdir(parents=True)
    token = save_plan(path, plan)
    before = path.read_bytes()
    try:
        workflow.open_generation_workspace(host, force_new=True, preloaded_draft=(plan, path, token))
        assert host.generation_page.draft_choice.currentText() == label
        assert host._generation_dialog.draft_status.text() == "Draft loaded. Edits are saved locally."
        assert host._generation_dialog.status.text() == host._generation_dialog.connection_issue
        assert host._generation_dialog.plan.to_dict() == plan.to_dict()
        assert path.read_bytes() == before
    finally:
        if getattr(host, "_generation_dialog", None) is not None:
            host._generation_dialog.close()
        jobs.shutdown()
        host.close()
        qt.processEvents()


def test_selected_winner_refinement_keeps_native_canvas_and_source(tmp_path):
    from io import BytesIO
    import hashlib
    from qt_app.generation_dialog import GenerationDialog
    from qt_app.generation_workflow import _apply_finishing_draft
    from core.generation_planning import GenerationPlan
    qt = app(); jobs = BackgroundJobManager()
    stream = BytesIO(); Image.new("RGB", (128, 128), "blue").save(stream, format="PNG")
    raw = stream.getvalue(); sha = hashlib.sha256(raw).hexdigest()
    identity = {"collection": [{"image_sha256": sha}], "protected": False}
    target = GenerationDialog(jobs, storage_root=tmp_path, source_identity=identity,
        source_image_bytes=raw, source_image_provider=lambda: {"bytes": raw, "sha256": sha},
        source_current_provider=lambda: identity)
    try:
        target.configure_remix()
        source = GenerationPlan.create(None).revise({"positive_prompt": "Blue sculpture", "seed": 19,
            "width": 128, "height": 128, "steps": 25, "cfg_scale": 5.0})
        goal = {"schema_id": "collectigen.output-goal.v1", "final_width": 256, "final_height": 256,
                "detail_preference": "generative"}
        _apply_finishing_draft(target, {"finish_source_plan": source,
            "finish_strength": .25, "finish_context": {"output_goal": goal}})
        assert (target.plan.request.width, target.plan.request.height) == (128, 128)
        assert target.plan.source_identity == identity
        assert target.plan.request.positive_prompt == "Blue sculpture"
        assert target.plan.request.seed == 19
        assert target.plan.request.denoising_strength == .25
        assert target.plan.request.stages[0].extras["image_task"] == "remix"
        assert target.plan.request.stages[0].inputs[0].strength == .25
        assert target.plan.target_context["output_goal"] == goal
        assert "output_plan" not in target.plan.target_context
        assert target.prepared is None
    finally:
        target.close(); jobs.shutdown(); qt.processEvents()


@pytest.mark.parametrize("configured", [True, False])
@pytest.mark.parametrize("host_scoped", [True, False])
def test_setup_round_trip_returns_exact_dialog_and_origin_without_execution(monkeypatch, tmp_path, configured, host_scoped):
    qt = app()
    from PySide6.QtWidgets import QWidget, QListWidget
    from qt_app import generation_workflow as workflow
    from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
    host = QWidget(); jobs = BackgroundJobManager()
    host.state = SimpleNamespace(jobs=jobs, settings=SimpleNamespace(library_registry=lambda: None))
    host.navigation = QListWidget(); host.navigation.addItems([str(i) for i in range(7)])
    host.navigation.setCurrentRow(2)
    from core.swarm_runtime import SwarmSnapshot
    snapshot = SwarmSnapshot("offline", "Offline", "Synthetic", configured,
                             endpoint="http://127.0.0.1:7901", ownership="adopted" if configured else "")
    panel = SwarmRuntimeWidget(host.state.settings, manager=SimpleNamespace(snapshot=lambda: snapshot))
    host.setup_page = SimpleNamespace(swarm_runtime=panel)
    routed = []
    def open_setup():
        routed.append(True); host.navigation.setCurrentRow(6)
    host.open_swarm_setup = open_setup
    monkeypatch.setattr(workflow, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(workflow, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    if host_scoped:
        host.state.generation_data_root = tmp_path / "Manager"
    workflow.open_generation_workspace(host)
    dialog = host._generation_dialog
    expected_root = tmp_path / "Manager" if host_scoped else tmp_path
    assert dialog.storage_root == expected_root / "generation"
    assert dialog.registry.path == expected_root / "models.json"
    deadline = time.monotonic() + 5
    while dialog._pending and time.monotonic() < deadline:
        qt.processEvents(); time.sleep(.005)
    assert not dialog._pending
    assert dialog.endpoint.text() == (snapshot.endpoint if configured else "http://127.0.0.1:7801")
    assert dialog.tabs.currentIndex() == 0
    assert dialog.adapter is None and dialog.binding is None and dialog.prepared is None
    dialog.positive.setPlainText("Synthetic exact prompt")
    before = dialog.plan.to_dict()
    try:
        host._model_import_setup_return = object()
        dialog.setup_requested.emit()
        assert not routed and "Another workflow is waiting in Setup" in dialog.status.text()
        host._model_import_setup_return = None
        dialog.setup_requested.emit()
        assert routed == [True] and not dialog.isVisible()
        assert not panel.request_return_context.isHidden()
        assert panel.task_nav.currentRow() == (1 if configured else 0)
        panel.select_task("maintenance")
        assert not panel.request_return_context.isHidden()
        assert host.navigation.currentRow() == 6
        panel.return_to_request_button.click(); qt.processEvents()
        assert dialog.isVisible() and not dialog._closed
        assert dialog.plan.to_dict() == before and not dialog._pending
        assert dialog.endpoint.text() == (snapshot.endpoint if configured else "http://127.0.0.1:7801")
        assert host.navigation.currentRow() == 2
        assert panel.request_return_context.isHidden()
        assert host._generation_setup_return is None
        # A repeated visit gets exactly one callback; a new entry resumes the retained plan.
        dialog.setup_requested.emit()
        workflow.open_generation_workspace(host)
        assert host._generation_dialog is dialog and host._generation_setup_return is None
        assert dialog.plan.to_dict() == before
        # A new scoped request must return to the existing draft first, even
        # on a shell that normally supports multiple Generate workspaces.
        host.generation_page = SimpleNamespace(add_workspace=lambda *_a, **_k: pytest.fail("Unexpected new workspace"))
        opened = []
        dialog.setup_requested.emit()
        workflow.open_generation_workspace(host, force_new=True, on_opened=opened.append)
        assert host._generation_dialog is dialog and host._generation_setup_return is None
        assert not opened and dialog.plan.to_dict() == before
        assert "was not applied" in dialog.status.text()
        dialog.setup_requested.emit()
        dialog.close(); qt.processEvents()
        deadline = time.monotonic() + 5
        while dialog._pending and time.monotonic() < deadline:
            qt.processEvents(); time.sleep(.005)
        assert host._generation_setup_return is None and panel.request_return_context.isHidden()
    finally:
        dialog.close(); panel.close(); host.navigation.close(); host.close(); jobs.shutdown(); qt.processEvents()


def test_saved_generator_connection_holds_pending_lifecycle():
    from dataclasses import replace

    from core.swarm_runtime import SwarmSnapshot
    from qt_app import generation_workflow as workflow

    saved = SwarmSnapshot(
        "needs_attention", "Needs attention", "", True, endpoint="http://localhost:7801",
        ownership="adopted", lifecycle_pending="restart",
    )
    manager = SimpleNamespace(snapshot=lambda: saved)
    setup = SimpleNamespace(setup_page=SimpleNamespace(
        swarm_runtime=SimpleNamespace(manager=manager),
    ))
    endpoint, issue = workflow._saved_runtime_connection(setup)
    assert not endpoint and "pending" in issue and "Setup" in issue

    manager.snapshot = lambda: replace(saved, lifecycle_pending="")
    endpoint, issue = workflow._saved_runtime_connection(setup)
    assert endpoint == "http://127.0.0.1:7801" and not issue


def test_bad_saved_generator_record_never_becomes_default_connection_authority(tmp_path):
    qt = app()
    from PySide6.QtWidgets import QWidget
    from core.swarm_runtime import SwarmSnapshot
    from qt_app import generation_workflow as workflow
    from qt_app.generation_dialog import GenerationDialog

    bad = SwarmSnapshot("needs_attention", "Needs attention", "Invalid saved record", True)
    setup = SimpleNamespace(setup_page=SimpleNamespace(
        swarm_runtime=SimpleNamespace(manager=SimpleNamespace(snapshot=lambda: bad))))
    endpoint, issue = workflow._saved_runtime_connection(setup)
    assert endpoint == "" and "Setup" in issue
    jobs = BackgroundJobManager()
    host = QWidget()
    dialog = GenerationDialog(jobs, storage_root=tmp_path, setup_available=True,
                              initial_endpoint=endpoint, connection_issue=issue, parent=host)
    try:
        dialog.check_connection()
        assert "Setup" in dialog.status.text()
        assert dialog.adapter is None and dialog.binding is None and dialog.prepared is None
        assert not dialog._pending
        assert dialog.tabs.currentIndex() == 0
    finally:
        dialog.close(); host.close(); jobs.shutdown(); qt.processEvents()


def test_unavailable_setup_keeps_saved_dialog_open(tmp_path):
    qt = app()
    from PySide6.QtWidgets import QWidget, QListWidget
    from qt_app.generation_dialog import GenerationDialog
    from qt_app.generation_workflow import _connect_setup_return
    host = QWidget(); jobs = BackgroundJobManager()
    host.navigation = QListWidget(); host.navigation.addItems(["home", "dataset"]); host.navigation.setCurrentRow(1)
    host.open_swarm_setup = lambda: (_ for _ in ()).throw(RuntimeError("Synthetic unavailable Setup"))
    dialog = GenerationDialog(jobs, storage_root=tmp_path, setup_available=True, parent=host)
    _connect_setup_return(host, dialog); dialog.show()
    try:
        dialog.setup_requested.emit(); qt.processEvents()
        assert dialog.isVisible() and host.navigation.currentRow() == 1
        assert "Setup could not open" in dialog.status.text()
        assert not getattr(host, "_generation_setup_return", None)
    finally:
        dialog.close(); host.navigation.close(); host.close(); jobs.shutdown(); qt.processEvents()


def test_generation_handoff_requires_source_preserving_ingest_and_shares_history(monkeypatch, tmp_path):
    qt = app()
    from PySide6.QtWidgets import QWidget, QListWidget
    from qt_app import generation_workflow as workflow
    host = QWidget(); jobs = BackgroundJobManager()
    moves = object(); previews = []
    host.state = SimpleNamespace(jobs=jobs, moves=moves, settings=SimpleNamespace())
    host.navigation = QListWidget(); host.navigation.addItems(["Dashboard", "Ingest"])
    host.ingest_page = SimpleNamespace(_start_ingest_import_preview=lambda *args, **kwargs: (previews.append((args, kwargs)) or True))
    monkeypatch.setattr(workflow, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(workflow, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    try:
        workflow.open_generation_workspace(host)
        dialog = host._generation_dialog
        deadline = time.monotonic() + 5
        while dialog._pending and time.monotonic() < deadline:
            qt.processEvents(); time.sleep(.005)
        assert dialog.ingest_history is moves
        result = tmp_path / "synthetic-result.png"
        receipt = {"job_id": "gen-" + "a" * 32, "state": "verified"}
        dialog.receipt = receipt
        dialog.ingest_requested.emit([str(result)]); qt.processEvents()
        handoff = GenerationIngestHandoff(dialog.storage_root, receipt["job_id"], digest(receipt), result)
        assert previews == [(("files", [result]), {"preserve_source": True, "verified_versions": (handoff,)})]
        assert host.navigation.currentRow() == 1
        assert dialog._closed
    finally:
        jobs.shutdown(); host.close(); qt.processEvents()


def test_generation_result_keeps_workspace_until_ingest_admits_once(monkeypatch, tmp_path):
    qt = app()
    from PySide6.QtWidgets import QWidget, QListWidget
    from qt_app import generation_workflow as workflow

    host = QWidget(); jobs = BackgroundJobManager()
    host.state = SimpleNamespace(jobs=jobs, settings=SimpleNamespace())
    host.navigation = QListWidget()
    host.navigation.addItems(["Dashboard", "Ingest", "Generate"])
    host.navigation.setCurrentRow(2)
    attempts = []
    admitted = [False, True]
    def preview(*args, **kwargs):
        attempts.append((args, kwargs))
        if len(attempts) == 1:
            host._generation_dialog.ingest_requested.emit([str(tmp_path / "verified-result.png")])
        return admitted.pop(0)
    host.ingest_page = SimpleNamespace(_start_ingest_import_preview=preview)
    monkeypatch.setattr(workflow, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(workflow, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    try:
        workflow.open_generation_workspace(host)
        dialog = host._generation_dialog
        result = tmp_path / "verified-result.png"
        receipt = {"job_id": "gen-" + "a" * 32, "state": "verified"}
        dialog.receipt = receipt
        dialog.ingest_requested.emit([str(result)])
        dialog.ingest_requested.emit([str(result)])  # one pending admission only
        qt.processEvents()
        assert len(attempts) == 1 and not dialog._closed
        assert host._generation_dialog is dialog and host.navigation.currentRow() == 2
        assert "retry Send Verified Results" in dialog.result_notice.text()
        dialog.ingest_requested.emit([str(result)])
        dialog.receipt = {"state": "another verified selection"}
        qt.processEvents()
        assert len(attempts) == 1 and not dialog._closed
        assert host.navigation.currentRow() == 2
        assert "selected verified result changed" in dialog.result_notice.text()
        dialog.receipt = receipt
        dialog.ingest_requested.emit([str(result)])
        qt.processEvents()
        assert len(attempts) == 2 and dialog._closed
        assert host.navigation.currentRow() == 1
        dialog.ingest_requested.emit([str(result)])
        qt.processEvents()
        assert len(attempts) == 2
    finally:
        jobs.shutdown(); host.close(); qt.processEvents()


def test_generation_missing_ingest_folder_has_visible_repair_and_deliberate_resend(monkeypatch, tmp_path):
    qt = app()
    from PySide6.QtWidgets import QWidget, QListWidget
    from core.generation_execution import GenerationExecutionService
    from qt_app import folder_locations, generation_workflow as workflow

    host = QWidget(); jobs = BackgroundJobManager()
    settings = SimpleNamespace(ingest_directory="")
    host.state = SimpleNamespace(jobs=jobs, settings=settings)
    host.navigation = QListWidget()
    host.navigation.addItems(["Dashboard", "Ingest", "Generate"])
    host.navigation.setCurrentRow(2)
    result = tmp_path / "verified-result.png"
    result.write_bytes(b"synthetic result")
    attempts = []
    def preview(*args, **kwargs):
        attempts.append((args, kwargs))
        return len(attempts) == 2
    host.ingest_page = SimpleNamespace(
        _start_ingest_import_preview=preview,
        choose_ingest_folder_button=SimpleNamespace(isVisible=lambda: not settings.ingest_directory),
        settings=settings,
    )
    monkeypatch.setattr(workflow, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(workflow, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    checks = []
    monkeypatch.setattr(GenerationExecutionService, "verified_output_paths",
        lambda _service, receipt: checks.append(receipt["job_id"]) or [result])
    def save_folder(*_args, **_kwargs):
        settings.ingest_directory = str(tmp_path)
    monkeypatch.setattr(folder_locations, "open_folder_locations", save_folder)
    try:
        workflow.open_generation_workspace(host)
        dialog = host._generation_dialog
        deadline = time.monotonic() + 5
        while dialog._pending and time.monotonic() < deadline:
            qt.processEvents(); time.sleep(.005)
        dialog.receipt = {"job_id": "verified-job", "state": "verified"}
        dialog.tabs.setCurrentIndex(3)
        dialog._update_actions()
        assert dialog.ingest_button.isEnabled()
        dialog.ingest_button.click()
        deadline = time.monotonic() + 5
        while (len(attempts) < 1 or dialog._pending) and time.monotonic() < deadline:
            qt.processEvents(); time.sleep(.005)
        qt.processEvents()
        assert len(attempts) == 1 and checks == ["verified-job"]
        assert not dialog._closed and host.navigation.currentRow() == 2
        assert dialog.ingest_folder_button.isVisible()
        dialog.ingest_folder_button.click()
        assert settings.ingest_directory == str(tmp_path)
        assert len(attempts) == 1 and not dialog._closed
        assert not dialog.ingest_folder_button.isVisible()
        assert "Send Verified Results to Ingest again" in dialog.result_notice.text()
        dialog.ingest_button.click()
        deadline = time.monotonic() + 5
        while (len(attempts) < 2 or not dialog._closed) and time.monotonic() < deadline:
            qt.processEvents(); time.sleep(.005)
        assert len(attempts) == 2 and checks == ["verified-job", "verified-job"]
        assert host.navigation.currentRow() == 1
    finally:
        jobs.shutdown(); host.close(); qt.processEvents()


def test_entrypoint_blank_and_registered_model_share_one_workspace(monkeypatch, tmp_path):
    qt = app()
    from PySide6.QtWidgets import QWidget
    from qt_app import generation_workflow as workflow
    host = QWidget()
    jobs = BackgroundJobManager()
    host.state = SimpleNamespace(jobs=jobs, settings=SimpleNamespace(library_registry=lambda:None))
    monkeypatch.setattr(workflow, 'USER_DATA_DIR', tmp_path)
    monkeypatch.setattr(workflow, 'MODEL_RESOURCES_PATH', tmp_path/'registry.json')
    resource_id='sha256:'+'c'*64
    main=get_ident();reads=[]
    def snapshot():
        reads.append(get_ident())
        return {"resources":{resource_id:{
            "identity":{"resource_id":resource_id}, "locations":[],
            "declarations":[{"role":"lora","family":"SDXL","authority":"user_declared"}],
            "lineage":[{"operation":"training","package_fingerprint":"d"*64}],
        }}},'e'*64
    registry=SimpleNamespace(snapshot=snapshot)
    monkeypatch.setattr(workflow,'ModelResourceRegistry',lambda _:registry)
    opened = []
    workflow.open_generation_workspace(host, resource_id=resource_id, on_opened=opened.append)
    assert opened == []  # Queuing is not a successful handoff.
    deadline=time.monotonic()+5
    while not hasattr(host,'_generation_dialog') and time.monotonic()<deadline:
        qt.processEvents(); time.sleep(.005)
    dialog = host._generation_dialog
    assert opened == [dialog]
    assert dialog.plan.intent == 'new'
    assert dialog.plan.request.model_hash == ''
    resource=dialog.plan.request.resources[0]
    assert resource.role == 'lora' and resource.hashes == {'sha256':'c'*64}
    assert resource.source_id == resource_id
    assert resource.compatibility == ['SDXL']
    assert resource.provenance['lineage'] == [{"operation":"training","package_fingerprint":"d"*64}]
    assert reads and reads[0] != main
    assert dialog.jobs is jobs
    assert not dialog._pending
    dialog.close(); host.close(); jobs.shutdown(); qt.processEvents()


@pytest.mark.parametrize("selected_role", ["checkpoint", "lora"])
def test_registered_declaration_keeps_selected_role_from_entrypoint(monkeypatch,tmp_path,selected_role):
    qt=app()
    from PySide6.QtWidgets import QWidget
    from qt_app import generation_workflow as workflow
    resource_id='sha256:'+'a'*64
    registry=SimpleNamespace(snapshot=lambda:({"resources":{resource_id:{
        "identity":{"resource_id":resource_id},"locations":[],"lineage":[],
        "declarations":[{"role":"checkpoint","family":"SDXL"}, {"role":"lora","family":"SDXL"}],
    }}},'b'*64))
    host=QWidget();jobs=BackgroundJobManager()
    host.state=SimpleNamespace(jobs=jobs,settings=SimpleNamespace(library_registry=lambda:None))
    monkeypatch.setattr(workflow,'ModelResourceRegistry',lambda _:registry)
    monkeypatch.setattr(workflow,'USER_DATA_DIR',tmp_path)
    workflow.open_generation_workspace(host,resource_id=resource_id,selected_role=selected_role,selected_family="SDXL")
    deadline=time.monotonic()+5
    while not hasattr(host,'_generation_dialog') and time.monotonic()<deadline:
        qt.processEvents();time.sleep(.005)
    assert host._generation_dialog.plan.request.model_hash==('a'*64 if selected_role=='checkpoint' else '')
    assert host._generation_dialog.plan.request.resources[0].role==selected_role
    host._generation_dialog.close();host.close();jobs.shutdown();qt.processEvents()


@pytest.mark.parametrize("detail", [{"path":r"D:\private\run.json"},{"/tmp":"future"},{"path":"/tmp"}])
def test_registered_resource_refuses_path_bearing_provenance_without_mutating_registry(detail):
    from copy import deepcopy
    from qt_app.generation_workflow import _registered_resource
    resource_id='sha256:'+'c'*64
    value={"resources":{resource_id:{
        "identity":{"resource_id":resource_id},"locations":[],
        "declarations":[{"role":"lora","family":"SDXL"}],
        "lineage":[{"operation":"training","future_detail":detail}],
    }}}
    before=deepcopy(value)
    registry=SimpleNamespace(snapshot=lambda:(value,'d'*64))
    with pytest.raises(ValueError,match="machine-local path"):
        _registered_resource(registry,resource_id)
    assert value==before


@pytest.mark.parametrize("custom,expected", [
    ("", "first-checkpoint.safetensors"),
    ("My SDXL base", "My SDXL base"),
    (r"D:\private\model.safetensors", "first-checkpoint.safetensors"),
])
def test_registered_model_label_is_portable_presentation_only(tmp_path, custom, expected):
    from copy import deepcopy
    from core.generation_planning import GenerationPlan
    from qt_app.generation_workflow import (_registered_resource_with_label,
        _resource_display_label, _updated_resource_labels)
    identity = "sha256:" + "a" * 64
    value = {"resources": {identity: {
        "identity": {"resource_id": identity},
        "locations": [{"path": str(tmp_path / "first-checkpoint.safetensors")}],
        "declarations": [{"role": "checkpoint", "family": "SDXL"}],
        "lineage": [], "user": {"display_name": custom},
    }}}
    before = deepcopy(value)
    resource, label = _registered_resource_with_label(
        SimpleNamespace(snapshot=lambda: (value, "d" * 64)), identity,
        selected_role="checkpoint", selected_family="SDXL")
    assert label == expected
    assert resource.name == "Registered Checkpoint"
    assert resource.hashes["sha256"] == "a" * 64
    context = _updated_resource_labels({}, [resource.to_dict()],
        selected=resource.to_dict(), label=label)
    assert _resource_display_label(resource, context) == expected
    assert str(tmp_path) not in str(context)
    other = deepcopy(resource)
    other.id = "sha256:" + "b" * 64
    assert _resource_display_label(other, context) == "Registered Checkpoint"
    plan = GenerationPlan.create(None)
    shown = plan.revise({"target_context": context}, source="display_label",
        consequence="Presentation only")
    assert shown.request_fingerprint == plan.request_fingerprint
    assert value == before


@pytest.mark.parametrize("blurred", [False, True])
@pytest.mark.parametrize("entry", ["selection", "record"])
@pytest.mark.parametrize("role", ["shared", "local_only", None])
def test_image_source_preserves_evidence_and_current_identity_detects_changes(monkeypatch, tmp_path, blurred, entry, role):
    qt = app()
    from PySide6.QtWidgets import QWidget
    from qt_app import generation_workflow as workflow
    image = tmp_path/'source.png'; Image.new('RGB',(16,16)).save(image)
    record = ImageRecord(image, auto_load=False); record.loaded=True
    record.annotation.generation_records = [GenerationRecord(raw='synthetic raw payload',positive_prompt='original')]
    record.annotation.sdxl_tags=['blue']; record.modified=True; record.save_sidecar()
    record = ImageRecord(image)
    host = QWidget(); jobs=BackgroundJobManager()
    registry = SimpleNamespace(profile_for_path=lambda _:SimpleNamespace(role=role) if role else None)
    host.state = SimpleNamespace(jobs=jobs, settings=SimpleNamespace(library_registry=lambda:registry))
    from qt_app import gallery
    display_policy = SimpleNamespace(should_blur=lambda _:blurred)
    monkeypatch.setattr(gallery, '_content_safety_policy', display_policy)
    monkeypatch.setattr(workflow,'USER_DATA_DIR',tmp_path/'profile')
    monkeypatch.setattr(workflow,'MODEL_RESOURCES_PATH',tmp_path/'registry.json')
    workflow.open_generation_workspace(host, **({'paths': [image]} if entry == 'selection' else {'record': record}))
    deadline=time.monotonic()+5
    while not hasattr(host,'_generation_dialog') and time.monotonic()<deadline:
        qt.processEvents(); time.sleep(.005)
    dialog=host._generation_dialog
    assert dialog.plan.source.raw=='synthetic raw payload'
    assert dialog.plan.source_identity==dialog.source_current_provider()
    assert dialog.plan.knowledge_fragments[0]['included'] is False
    assert not dialog.safety_ack.isChecked() and not dialog.submit_button.isEnabled()
    assert display_policy.should_blur(image) is blurred
    Image.new('RGB',(16,16),'red').save(image)
    assert dialog.plan.source_identity!=dialog.source_current_provider()
    # Storage classification changes must not invalidate local work.
    current = dialog.source_current_provider()
    registry.profile_for_path = lambda _:SimpleNamespace(role='local_only')
    assert dialog.source_current_provider() == current
    registry.profile_for_path = lambda _:None
    assert dialog.source_current_provider() == current
    dialog.close(); host.close(); jobs.shutdown(); qt.processEvents()


def test_window_owned_workspace_resumes_across_pages_without_discarding_explicit_scope(monkeypatch, tmp_path):
    qt = app()
    from PySide6.QtWidgets import QWidget
    from qt_app import generation_workflow as workflow
    from qt_app.generation_dialog import GenerationDialog

    window = QWidget(); page = QWidget(window); editor = QWidget(page)
    jobs = BackgroundJobManager()
    window.state = SimpleNamespace(jobs=jobs, settings=SimpleNamespace(library_registry=lambda: None))
    # A page can expose its own state; the outer window still owns the workspace.
    page.state = window.state
    monkeypatch.setattr(workflow, 'USER_DATA_DIR', tmp_path)
    monkeypatch.setattr(workflow, 'MODEL_RESOURCES_PATH', tmp_path / 'models.json')
    monkeypatch.setattr(GenerationDialog, 'load_history', lambda self, **_kwargs: None)
    try:
        workflow.open_generation_workspace(page)
        dialog = window._generation_dialog
        assert dialog.parent() is window and not hasattr(page, '_generation_dialog')
        dialog.positive.setPlainText('Retained synthetic prompt')
        before = dialog.plan.to_dict()
        workflow.open_generation_workspace(editor)
        assert window._generation_dialog is dialog and dialog.plan.to_dict() == before
        workflow.open_generation_workspace(editor, resource_id='sha256:' + 'a' * 64)
        assert window._generation_dialog is dialog and dialog.plan.to_dict() == before
        assert 'was not applied' in dialog.status.text()
        workflow.open_generation_workspace(editor, paths=[tmp_path / 'another-source.png'])
        assert window._generation_dialog is dialog and dialog.plan.to_dict() == before
        assert 'was not applied' in dialog.status.text()
        dialog.close(); qt.processEvents()
        deadline = time.monotonic() + 5
        while dialog._pending and time.monotonic() < deadline:
            qt.processEvents(); time.sleep(.005)
        assert window._generation_dialog is None
    finally:
        window.close(); jobs.shutdown(); qt.processEvents()


def test_fresh_no_source_open_loads_local_history_without_recovery_or_network(monkeypatch, tmp_path):
    qt = app()
    from PySide6.QtWidgets import QWidget
    from qt_app import generation_workflow as workflow
    from core.generation_execution import GenerationExecutionService, SwarmLocalAdapter

    host = QWidget(); jobs = BackgroundJobManager()
    host.state = SimpleNamespace(jobs=jobs, settings=SimpleNamespace(library_registry=lambda: None))
    monkeypatch.setattr(workflow, 'USER_DATA_DIR', tmp_path)
    monkeypatch.setattr(workflow, 'MODEL_RESOURCES_PATH', tmp_path / 'models.json')
    calls = []
    monkeypatch.setattr(GenerationExecutionService, 'history', lambda self: (calls.append('history') or [{'job_id': 'gen-' + 'a' * 32, 'state': 'verified'}]))
    monkeypatch.setattr(GenerationExecutionService, 'recover', lambda *args, **kwargs: pytest.fail('No automatic recovery'))
    monkeypatch.setattr(SwarmLocalAdapter, 'probe', lambda *args, **kwargs: pytest.fail('No automatic API call'))
    try:
        workflow.open_generation_workspace(host)
        dialog = host._generation_dialog
        deadline = time.monotonic() + 5
        while dialog._pending and time.monotonic() < deadline:
            qt.processEvents(); time.sleep(.005)
        assert not dialog._pending and calls == ['history']
        assert dialog.tabs.currentIndex() == 3 and dialog.history_choice.count() == 1
        assert dialog.history_choice.hasFocus()
        assert dialog.receipt is None and dialog._submitted_job_id == ''
        assert 'The selected recent job is not open' in dialog.workflow_context.labels['readiness'].text()
        dialog._show_next_step()
        assert qt.focusWidget() is dialog.recover_button and calls == ['history']
        dialog.tabs.setCurrentIndex(0)
        assert 'Describe the image before generation' in dialog.workflow_context.labels['readiness'].text()
        dialog.close()
        assert host._generation_dialog is None
        workflow.open_generation_workspace(host)
        next_dialog = host._generation_dialog
        deadline = time.monotonic() + 5
        while next_dialog._pending and time.monotonic() < deadline:
            qt.processEvents(); time.sleep(.005)
        assert next_dialog is not dialog and calls == ['history', 'history']
        next_dialog.close()
    finally:
        host.close(); jobs.shutdown(); qt.processEvents()


def test_duplicate_source_open_waits_for_one_preparation_and_failed_task_clears(monkeypatch, tmp_path):
    qt = app()
    from PySide6.QtWidgets import QWidget
    from qt_app import generation_workflow as workflow
    from qt_app.generation_dialog import GenerationDialog

    class Signal:
        def __init__(self): self.callbacks = []
        def connect(self, callback): self.callbacks.append(callback)
        def emit(self, *args):
            for callback in self.callbacks: callback(*args)
    class Task:
        def __init__(self, *_args, **_kwargs):
            self.signals = SimpleNamespace(complete=Signal(), failed=Signal(), cancelled=Signal())
            tasks.append(self)
        def start(self): pass
    tasks = []; messages = []
    host = QWidget(); jobs = BackgroundJobManager()
    library = SimpleNamespace(profile_for_path=lambda _path: SimpleNamespace(role='ordinary'))
    host.state = SimpleNamespace(jobs=jobs, settings=SimpleNamespace(library_registry=lambda: library))
    monkeypatch.setattr(workflow, 'CoordinatedCallTask', Task, raising=False)
    monkeypatch.setattr('qt_app.workers.CoordinatedCallTask', Task)
    monkeypatch.setattr(workflow.QMessageBox, 'information', lambda *_args: messages.append(_args[1]))
    monkeypatch.setattr(workflow, 'USER_DATA_DIR', tmp_path)
    monkeypatch.setattr(GenerationDialog, 'load_history', lambda self, **_kwargs: None)
    try:
        workflow.open_generation_workspace(host, paths=[tmp_path / 'synthetic-source.png'])
        assert len(tasks) == 1 and host._generation_source_task is tasks[0]
        workflow.open_generation_workspace(host)
        workflow.open_generation_workspace(host, paths=[tmp_path / 'other-source.png'])
        assert len(tasks) == 1 and messages == ['Generation source is being prepared'] * 2
        tasks[0].signals.failed.emit('Synthetic preparation failed')
        assert host._generation_source_task is None and messages[-1] == 'Generation planning unavailable'
        workflow.open_generation_workspace(host)
        assert host._generation_dialog is not None
        host._generation_dialog.close()
    finally:
        host.close(); jobs.shutdown(); qt.processEvents()
