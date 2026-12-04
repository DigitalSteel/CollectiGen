from __future__ import annotations

from types import SimpleNamespace

import pytest


class _Signal:
    def __init__(self): self.callbacks=[]
    def connect(self, callback): self.callbacks.append(callback)
    def emit(self, *args):
        for callback in tuple(self.callbacks): callback(*args)


class _Job:
    def checkpoint(self): return True
    def update(self, *_args): pass


class _Task:
    instances=[]
    def __init__(self, _jobs, _name, work, **_kwargs):
        self.work=work; self.job_id="automatic"
        self.signals=SimpleNamespace(complete=_Signal(),failed=_Signal(),cancelled=_Signal())
        self.cancelled=False; _Task.instances.append(self)
    def start(self):
        self.signals.complete.emit(self.work(_Job()))
    def cancel(self): self.cancelled=True


class _DeferredTask(_Task):
    def start(self): pass
    def finish(self): self.signals.complete.emit(self.work(_Job()))


@pytest.fixture
def dialog_module(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QWidget
    QApplication.instance() or QApplication([])
    import qt_app.resolution_dialog as module
    monkeypatch.setattr(module, "_guard", lambda *_args, **_kwargs: None)
    return module, QWidget


def _host(widget_type):
    host=widget_type()
    host.state=SimpleNamespace(jobs=SimpleNamespace(prepare_ai_exclusive_work=lambda: None))
    host._shutdown_requested=False
    host.resolution_filter=SimpleNamespace(status_changed=_Signal())
    return host


def _record(path, state="Below Preferred"):
    return SimpleNamespace(path=path,width=100,height=100,state=SimpleNamespace(value=state))


def _settings(*, enabled=True, method="lanczos", spec=None):
    return {
        "policy":{"lower_enabled":True,"lower_mp":3,"upscale_target_mp":4,"upper_enabled":True,"upper_mp":9,"downscale_target_mp":6},
        "automatic_upscale":enabled,"automatic_downscale":False,
        "upscale_output_root":"synthetic-versions","downscale_output_root":"",
        "automatic_upscale_method":method,"ai_model_path":"synthetic.safetensors",
        "automatic_ai_model_spec":spec,
    }


def test_automatic_resize_opt_in_off_does_not_create_job(dialog_module, monkeypatch, tmp_path):
    module, widget=dialog_module; host=_host(widget); _Task.instances=[]
    monkeypatch.setattr(module,"load_resolution_settings",lambda:_settings(enabled=False))
    monkeypatch.setattr(module,"CoordinatedCallTask",_Task)

    module.schedule_automatic_resizing(host,[_record(tmp_path/"source.png")])

    assert not _Task.instances
    assert not hasattr(host,"_automatic_resize_task")


def test_automatic_resize_withholds_queued_work_after_permission_revocation(dialog_module, monkeypatch, tmp_path):
    module, widget=dialog_module; host=_host(widget); _Task.instances=[]
    values=iter((_settings(),_settings(enabled=False)))
    monkeypatch.setattr(module,"load_resolution_settings",lambda:next(values))
    monkeypatch.setattr(module,"CoordinatedCallTask",_Task)
    calls=[]
    monkeypatch.setattr(module,"preview_resize",lambda *args,**kwargs:calls.append(args))

    module.schedule_automatic_resizing(host,[_record(tmp_path/"source.png")])

    assert calls == []
    assert host._automatic_resize_results[0]["state"] == "skipped"


def test_automatic_ai_forwards_only_exact_saved_verified_spec(dialog_module, monkeypatch, tmp_path):
    module, widget=dialog_module; host=_host(widget); _Task.instances=[]
    spec={"path":"synthetic.safetensors","sha256":"abc","runtime":"synthetic"}
    monkeypatch.setattr(module,"load_resolution_settings",lambda:_settings(method="esrgan",spec=spec))
    monkeypatch.setattr(module,"CoordinatedCallTask",_Task)
    import core.resolution_ai as ai
    monkeypatch.setattr(ai,"inspect_ai_model",lambda _path:spec)
    plans=[]
    monkeypatch.setattr(module,"preview_resize",lambda *args,**kwargs:plans.append(kwargs["model_spec"]) or {"source":str(args[0])})
    class Store:
        def __init__(self,_root): pass
        def execute(self,_plan,**_kwargs): return {"state":"verified","reused":True}
    monkeypatch.setattr(module,"DerivativeStore",Store)

    module.schedule_automatic_resizing(host,[_record(tmp_path/"source.png")])

    assert plans == [spec]


def test_automatic_ai_ignores_changed_model_spec(dialog_module, monkeypatch, tmp_path):
    module, widget=dialog_module; host=_host(widget); _Task.instances=[]
    monkeypatch.setattr(module,"load_resolution_settings",lambda:_settings(method="esrgan",spec={"path":"synthetic.safetensors","sha256":"saved"}))
    monkeypatch.setattr(module,"CoordinatedCallTask",_Task)
    import core.resolution_ai as ai
    monkeypatch.setattr(ai,"inspect_ai_model",lambda _path:{"path":"synthetic.safetensors","sha256":"changed"})
    monkeypatch.setattr(module,"preview_resize",lambda *_args,**_kwargs:pytest.fail("changed model must not preview"))

    module.schedule_automatic_resizing(host,[_record(tmp_path/"source.png")])

    assert host._automatic_resize_results[0]["state"] == "skipped"


def test_automatic_completion_after_shutdown_never_opens_dialog_and_reports_skips(dialog_module, monkeypatch, tmp_path):
    module, widget=dialog_module; host=_host(widget); _Task.instances=[]
    monkeypatch.setattr(module,"load_resolution_settings",lambda:_settings())
    monkeypatch.setattr(module,"CoordinatedCallTask",_DeferredTask)
    monkeypatch.setattr(module,"preview_resize",lambda *_args,**_kwargs:{"source":"synthetic"})
    class Store:
        def __init__(self,_root): pass
        def execute(self,_plan,**_kwargs): return {"state":"skipped","error":"synthetic"}
    monkeypatch.setattr(module,"DerivativeStore",Store)
    opened=[]
    monkeypatch.setattr(module,"open_resolution_workspace",lambda *_args:opened.append(True))

    module.schedule_automatic_resizing(host,[_record(tmp_path/"source.png")])
    host._shutdown_requested=True
    _Task.instances[-1].finish()

    assert opened == []
    assert host._automatic_resize_results[0]["state"] == "skipped"
