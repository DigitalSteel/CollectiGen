import json
import time
import urllib.error
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.background_jobs import BackgroundJobManager
from core.events import EventBus
from core import FLORENCE2_MODEL
from core.setup_operation_queue import (
    SETUP_OPERATION_QUEUE_SCHEMA_VERSION,SetupOperation,SetupOperationQueue,
)


def _wait_for(predicate,timeout=3.0):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        if predicate():
            return
        time.sleep(0.01)
    raise AssertionError("Timed out waiting for background Setup work.")


class _FakeDependencyService:
    WD_PACKAGES={"WD package"}
    JOY_BASE_PACKAGES={"Joy package"}
    JOY_HARDWARE_COMPONENT="NVIDIA GPU"
    log=[]
    fail_wd=False
    offline_wd=False
    packages_missing=True

    def __init__(self,settings):
        self.settings=settings

    @staticmethod
    def _profile_sha256(profile):
        return "profile-hash-"+str(profile["capability"])

    def optional_profile(self,capability):
        return capability+"-profile",{"capability":capability}

    def component(self,name):
        if name==self.JOY_HARDWARE_COMPONENT:
            return SimpleNamespace(installed=True)
        if name=="ExifTool":
            return SimpleNamespace(installed=False)
        return SimpleNamespace(installed=False)

    def missing_packages(self,_names=None):
        return ["missing"] if type(self).packages_missing else []

    def wd_model_dir_for(self,model_id):
        return Path(self.settings.ai_models_directory)/model_id.replace("/","--")

    def plain_language_model_dir_for(self,model_id):
        return Path(self.settings.ai_models_directory)/model_id.replace("/","--")

    def setup_wd(self,_packages,*,download_model,model_ids,progress):
        type(self).log.append(("wd",tuple(model_ids)))
        progress(1,0,"Checking AI Tag files…")
        if type(self).offline_wd:
            raise urllib.error.URLError("offline")
        if type(self).fail_wd:
            raise RuntimeError("AI Tag setup failed")
        return "AI Tags ready"

    def setup_joycaption(self,_packages,*,download_model,model_id,progress):
        type(self).log.append(("joy",model_id))
        progress(1,0,"Checking AI Description files…")
        return "AI Descriptions ready"

    def install_profile(self,capability,*,progress):
        type(self).log.append(("runtime",capability))
        progress(1,0,f"Installing {capability} runtime…")
        return f"{capability} runtime ready"

    def components(self,include_sizes=False):
        return []

    @staticmethod
    def format_size(value):
        return f"{value} bytes"


@pytest.fixture
def setup_queue_environment(monkeypatch,tmp_path):
    from core import setup_operation_queue as module

    _FakeDependencyService.log=[]
    _FakeDependencyService.fail_wd=False
    _FakeDependencyService.offline_wd=False
    _FakeDependencyService.packages_missing=True
    models=tmp_path/"models"; models.mkdir()
    optional=tmp_path/"optional-components"
    monkeypatch.setattr(module,"DependencyService",_FakeDependencyService)
    monkeypatch.setattr(module,"OPTIONAL_COMPONENT_ROOT",optional)
    settings=SimpleNamespace(
        ai_models_directory=str(models),wd_execution_provider="cpu",
        plain_language_model="fancyfeast/llama-joycaption-beta-one-hf-llava",
        joycaption_quantization="nf4",
    )
    return settings,tmp_path/"setup-queue.json"


def test_confirmed_setup_operations_wait_and_run_in_deterministic_order(
    setup_queue_environment,
):
    settings,path=setup_queue_environment
    manager=BackgroundJobManager(limits={"io":1})
    blocker,started=manager.try_acquire(
        "Opening the remembered library",resource="io",exclusive=True,
    )
    assert started
    queue=SetupOperationQueue(settings,manager,EventBus(),path)

    wd=queue.enqueue_confirmed(
        "setup_wd","Setting Up AI Tags",
        {"model_ids":["SmilingWolf/wd-eva02-large-tagger-v3"]},
    )
    joy=queue.enqueue_confirmed(
        "setup_joy","Setting Up AI Descriptions",
        {"model_id":settings.plain_language_model},
    )

    assert wd.accepted and joy.accepted
    assert [value.state for value in queue.snapshot()]==["waiting","waiting"]
    assert "Opening the remembered library" in queue.snapshot()[0].detail
    assert "Setting Up AI Tags" in queue.snapshot()[1].detail

    manager.release(blocker.id)
    _wait_for(lambda:all(
        value.state=="complete" for value in queue.snapshot()
    ))
    assert [value[0] for value in _FakeDependencyService.log]==["wd","joy"]


def test_duplicate_setup_is_rejected_and_waiting_cancel_is_independent(
    setup_queue_environment,
):
    settings,path=setup_queue_environment
    manager=BackgroundJobManager(limits={"io":1})
    blocker,_started=manager.try_acquire("Library scan",exclusive=True)
    queue=SetupOperationQueue(settings,manager,EventBus(),path)
    first=queue.enqueue_confirmed(
        "setup_wd","Setting Up AI Tags",
        {"model_ids":[
            "SmilingWolf/wd-eva02-large-tagger-v3",
            "SmilingWolf/wd-vit-large-tagger-v3",
        ]},
    )
    duplicate=queue.enqueue_confirmed(
        "setup_wd","Setting Up AI Tags",
        {"model_ids":[
            "SmilingWolf/wd-eva02-large-tagger-v3",
            "SmilingWolf/wd-vit-large-tagger-v3",
        ]},
    )
    second=queue.enqueue_confirmed(
        "setup_joy","Setting Up AI Descriptions",
        {"model_id":settings.plain_language_model},
    )

    assert first.accepted and not duplicate.accepted
    assert "already waiting" in duplicate.message
    covering=queue.enqueue_confirmed(
        "setup_wd","Setting Up AI Tag subset",
        {"model_ids":["SmilingWolf/wd-eva02-large-tagger-v3"]},
    )
    assert not covering.accepted
    cancelled,message=queue.cancel_waiting(second.operation.id)
    assert cancelled and "cancelled" in message
    assert queue.snapshot()[1].state=="cancelled"

    manager.release(blocker.id)
    _wait_for(lambda:queue.snapshot()[0].state=="complete")
    assert [value[0] for value in _FakeDependencyService.log]==["wd"]


def test_failed_setup_does_not_block_the_next_confirmed_operation(
    setup_queue_environment,
):
    settings,path=setup_queue_environment
    _FakeDependencyService.fail_wd=True
    manager=BackgroundJobManager(limits={"io":1})
    blocker,_started=manager.try_acquire("Library scan",exclusive=True)
    queue=SetupOperationQueue(settings,manager,EventBus(),path)
    queue.enqueue_confirmed(
        "setup_wd","Setting Up AI Tags",
        {"model_ids":["SmilingWolf/wd-eva02-large-tagger-v3"]},
    )
    queue.enqueue_confirmed(
        "setup_joy","Setting Up AI Descriptions",
        {"model_id":settings.plain_language_model},
    )
    manager.release(blocker.id)

    _wait_for(lambda:queue.snapshot()[-1].state=="complete")
    assert [value.state for value in queue.snapshot()]==["failed","complete"]
    assert "AI Tag setup failed" in queue.snapshot()[0].error


def test_running_setup_record_resumes_after_restart_without_reconfirming(
    setup_queue_environment,
):
    settings,path=setup_queue_environment
    seed=SetupOperation(
        id="confirmed-operation",kind="setup_wd",label="Setting Up AI Tags",
        params={
            "model_ids":["SmilingWolf/wd-eva02-large-tagger-v3"],
            "ai_models_directory":str(Path(settings.ai_models_directory).resolve()),
            "execution_provider":"cpu",
            "model_revisions":{
                "SmilingWolf/wd-eva02-large-tagger-v3":
                "b25b82a03f7282e41aa2f257a52c7583b710bd1c",
            },
            "profile_id":"wd-profile","profile_sha256":"profile-hash-wd",
        },
        key="confirmed-key",sequence=1,state="running",
        detail="Downloading…",attempts=1,
    )
    path.write_text(json.dumps({
        "schema_version":SETUP_OPERATION_QUEUE_SCHEMA_VERSION,
        "operations":[{**seed.__dict__,"job_id":"old-process-job"}],
    }),encoding="utf-8")

    queue=SetupOperationQueue(
        settings,BackgroundJobManager(limits={"io":1}),EventBus(),path,
    )
    assert queue.snapshot()[0].state=="waiting"
    assert "Recovered after CollectiGen closed" in queue.snapshot()[0].detail
    queue.start_pending()
    _wait_for(lambda:queue.snapshot()[0].state=="complete")
    assert queue.snapshot()[0].attempts==2
    assert [value[0] for value in _FakeDependencyService.log]==["wd"]


def test_waiting_setup_revalidates_changed_destination_before_work(
    setup_queue_environment,tmp_path,
):
    settings,path=setup_queue_environment
    manager=BackgroundJobManager(limits={"io":1})
    blocker,_started=manager.try_acquire("Library scan",exclusive=True)
    queue=SetupOperationQueue(settings,manager,EventBus(),path)
    queue.enqueue_confirmed(
        "setup_wd","Setting Up AI Tags",
        {"model_ids":["SmilingWolf/wd-eva02-large-tagger-v3"]},
    )
    changed=tmp_path/"changed-models"; changed.mkdir()
    settings.ai_models_directory=str(changed)
    manager.release(blocker.id)

    _wait_for(lambda:queue.snapshot()[0].state=="failed")
    assert "model location changed" in queue.snapshot()[0].error
    assert _FakeDependencyService.log==[]


def test_low_space_is_rejected_before_confirmed_setup_enters_queue(
    setup_queue_environment,monkeypatch,
):
    from core import setup_operation_queue as module

    settings,path=setup_queue_environment
    monkeypatch.setattr(
        module.shutil,"disk_usage",
        lambda _path:SimpleNamespace(total=100,used=100,free=0),
    )
    queue=SetupOperationQueue(
        settings,BackgroundJobManager(),EventBus(),path,
    )
    with pytest.raises(RuntimeError,match="needs at least.*free"):
        queue.enqueue_confirmed(
            "setup_wd","Setting Up AI Tags",
            {"model_ids":["SmilingWolf/wd-eva02-large-tagger-v3"]},
        )
    assert queue.snapshot()==() and not path.exists()


def test_offline_failure_can_be_retried_independently(
    setup_queue_environment,
):
    settings,path=setup_queue_environment
    _FakeDependencyService.offline_wd=True
    queue=SetupOperationQueue(
        settings,BackgroundJobManager(limits={"io":1}),EventBus(),path,
    )
    operation=queue.enqueue_confirmed(
        "setup_wd","Setting Up AI Tags",
        {"model_ids":["SmilingWolf/wd-eva02-large-tagger-v3"]},
    ).operation
    _wait_for(lambda:queue.snapshot()[0].state=="failed")
    assert "could not reach" in queue.snapshot()[0].error

    _FakeDependencyService.offline_wd=False
    accepted,message=queue.retry(operation.id)
    assert accepted and "Queued again" in message
    _wait_for(lambda:queue.snapshot()[0].state=="complete")
    assert len(_FakeDependencyService.log)==2


def test_current_completed_setup_is_not_queued_or_run_again(
    setup_queue_environment,
):
    settings,path=setup_queue_environment
    model_id="SmilingWolf/wd-eva02-large-tagger-v3"
    manager=BackgroundJobManager(limits={"io":1})
    queue=SetupOperationQueue(settings,manager,EventBus(),path)
    first=queue.enqueue_confirmed(
        "setup_wd","Setting Up AI Tags",{"model_ids":[model_id]},
    )
    _wait_for(lambda:queue.snapshot()[0].state=="complete")
    model_dir=Path(settings.ai_models_directory)/model_id.replace("/","--")
    model_dir.mkdir(parents=True)
    (model_dir/"model.onnx").write_bytes(b"model")
    (model_dir/"selected_tags.csv").write_text("name",encoding="utf-8")
    _FakeDependencyService.packages_missing=False

    repeated=queue.enqueue_confirmed(
        "setup_wd","Setting Up AI Tags",{"model_ids":[model_id]},
    )
    assert first.accepted and not repeated.accepted
    assert "already complete and still current" in repeated.message
    assert len(_FakeDependencyService.log)==1


def test_runtime_only_setup_installs_profile_without_downloading_a_model(
    setup_queue_environment,
):
    settings,path=setup_queue_environment
    queue=SetupOperationQueue(
        settings,BackgroundJobManager(limits={"io":1}),EventBus(),path,
    )

    accepted=queue.enqueue_confirmed(
        "setup_wd","Installing shared AI Tag runtime",{"runtime_only":True},
    )

    assert accepted.accepted
    _wait_for(lambda:queue.snapshot()[0].state=="complete")
    operation=queue.snapshot()[0]
    assert operation.params["runtime_only"] is True
    assert operation.params["model_ids"]==[]
    assert _FakeDependencyService.log==[("runtime","wd")]


def test_unselected_description_model_can_finish_after_selection_changes(
    setup_queue_environment,
):
    settings,path=setup_queue_environment
    manager=BackgroundJobManager(limits={"io":1})
    blocker,_started=manager.try_acquire("Library scan",exclusive=True)
    queue=SetupOperationQueue(settings,manager,EventBus(),path)
    model_id="fancyfeast/llama-joycaption-beta-one-hf-llava"
    accepted=queue.enqueue_confirmed(
        "setup_joy","Installing another AI Description model",{
            "model_id":model_id,"require_selected_model":False,
        },
    )
    settings.plain_language_model=FLORENCE2_MODEL
    manager.release(blocker.id)

    assert accepted.accepted
    _wait_for(lambda:queue.snapshot()[0].state=="complete")
    assert _FakeDependencyService.log==[("joy",model_id)]


def test_exclusive_submitted_job_waits_for_external_work():
    manager=BackgroundJobManager(limits={"io":2})
    blocker,started=manager.try_acquire("External scan",resource="io")
    assert started
    ran=[]
    job=manager.submit(
        "Component setup",lambda _job:ran.append(True),
        resource="io",exclusive=True,
    )
    time.sleep(0.05)
    assert job.state=="queued" and ran==[]
    manager.release(blocker.id)
    _wait_for(lambda:job.state=="complete")
    assert ran==[True]


def test_app_shutdown_keeps_confirmed_setup_recoverable_instead_of_cancelling_it(
    setup_queue_environment,
):
    settings,path=setup_queue_environment
    manager=BackgroundJobManager(limits={"io":1})
    blocker,started=manager.try_acquire(
        "Opening remembered library",resource="io",exclusive=True,
    )
    assert started
    queue=SetupOperationQueue(settings,manager,EventBus(),path)
    queued=queue.enqueue_confirmed(
        "setup_wd","Setting Up AI Tags",
        {"model_ids":["SmilingWolf/wd-eva02-large-tagger-v3"]},
    )
    assert queued.accepted and queue.snapshot()[0].state=="waiting"

    manager.shutdown(wait=False)

    assert queue.snapshot()[0].state=="waiting"
    saved=json.loads(path.read_text(encoding="utf-8"))
    assert saved["operations"][0]["state"]=="waiting"
    restarted=SetupOperationQueue(
        settings,BackgroundJobManager(limits={"io":1}),EventBus(),path,
    )
    restarted.start_pending()
    _wait_for(lambda:restarted.snapshot()[0].state=="complete")
    assert [value[0] for value in _FakeDependencyService.log]==["wd"]
