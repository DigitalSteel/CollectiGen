from pathlib import Path
import json
import os
import time
from types import SimpleNamespace
from unittest.mock import Mock,patch

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication,QMessageBox

from core import (
    AIInterrogationService,AppSettings,InterrogationResult,OperationJournal,
    PreparationImageOutcome,PreparationRunResult,TagPrediction,
)
from qt_app.ai_run_dialog import RunAIDialog


def test_dependency_admission_reports_setup_opened_before_return(tmp_path,monkeypatch):
    from qt_app import dependency_dialog
    app=QApplication.instance() or QApplication([])
    checks=[]
    class Service:
        def __init__(self,settings): pass
        def components(self,*,include_sizes):
            checks.append(include_sizes)
            return [SimpleNamespace(name="Synthetic WD",installed=len(checks)>1)]
    monkeypatch.setattr(dependency_dialog,"DependencyService",Service)
    monkeypatch.setattr(dependency_dialog,"capability_components",lambda capability,service:{"Synthetic WD"})
    monkeypatch.setattr(dependency_dialog.QMessageBox,"question",lambda *args:QMessageBox.Yes)
    monkeypatch.setattr(dependency_dialog,"DependencyDialog",lambda *args,**kwargs:SimpleNamespace(exec=lambda:0))
    opened=[]

    assert dependency_dialog.ensure_capability(
        None,object(),"wd","AI Tags",on_setup_opened=lambda:opened.append(True),
    )
    assert opened==[True] and checks==[False,False]
    app.processEvents()


def test_focused_description_setup_keeps_full_options_available_and_ready_focus(
    monkeypatch,qt_test_scope,
):
    from core.dependencies import DependencyComponent,DependencyService
    from qt_app import dependency_dialog

    ready=[False]
    class SyntheticDependencyService(DependencyService):
        def __init__(self,settings):
            self.settings=settings
            self.recovered_removals=[]
            self.recovered_installs=[]
        def components(self,*,include_sizes=True):
            names=set().union(*(dependency_dialog.capability_components(key,self)
                                for key in ("application","metadata","wd","joy")))
            return [DependencyComponent(
                name,"Synthetic components","UI journey fixture",
                ready[0] or name not in dependency_dialog.capability_components("joy",self),
                "Synthetic fixture",
            ) for name in sorted(names)]
        def component(self,name):
            return next((item for item in self.components(include_sizes=False)
                         if item.name==name),None)
        def component_pack_available(self): return False
    monkeypatch.setattr(dependency_dialog,"DependencyService",SyntheticDependencyService)

    dialog=qt_test_scope.show(dependency_dialog.DependencyDialog(
        AppSettings(),focus_capability="joy",
    ))
    assert dialog.capability_rows["joy"].isVisible()
    assert dialog.joy_button.hasFocus()
    assert not dialog.capability_rows["wd"].isVisible()
    assert not dialog.offline_group.isVisible()
    dialog.show_all_setup_button.click()
    assert dialog.capability_rows["wd"].isVisible()
    dialog.select_task("offline")
    assert dialog.offline_group.isVisible()
    dialog.select_task("install")
    ready[0]=True
    dialog.joy_button.setFocus()
    dialog.refresh()
    assert dialog.joy_manage_button.hasFocus()
    assert dialog.task_tabs.tabBar().isVisible()
    dialog.select_task("offline")
    assert dialog.offline_group.isVisible()
    dialog.select_task("install")
    dialog.show_all_setup_button.click()
    assert dialog.capability_rows["joy"].isVisible()
    assert not dialog.offline_group.isVisible()
    dialog.resize(800,420)
    qt_test_scope.app.processEvents()
    assert dialog.capability_rows["joy"].rect().contains(
        dialog.capability_actions["joy"].geometry(),
    )


def _dialog(tmp_path,images,**kwargs):
    app=QApplication.instance() or QApplication([])
    settings=AppSettings()
    state=SimpleNamespace(
        knowledge=Mock(),ai=Mock(),begin_long_operation=Mock(),
        update_long_operation=Mock(),finish_long_operation=Mock(),
        request_long_operation_cancel=Mock(),
    )
    tag_backend=SimpleNamespace(model_id="test/tagger")
    description_backend=SimpleNamespace(model_id="test/captioner")
    patches=(
        patch("qt_app.ai_run_dialog.configured_wd_backends",return_value=[tag_backend]),
        patch(
            "qt_app.ai_run_dialog.configured_plain_language_backend",
            return_value=description_backend,
        ),
    )
    for active in patches:
        active.start()
    try:
        dialog=RunAIDialog(
            state,settings,images,owner="dataset",parent=None,**kwargs,
        )
    finally:
        for active in reversed(patches):
            active.stop()
    return app,dialog


def test_run_ai_dialog_names_active_and_explicit_selection_scopes(tmp_path):
    active=tmp_path/"active.png"
    app,dialog=_dialog(
        tmp_path,[active],scope="active",active_image=active,preselect="tags",
    )
    assert dialog.scope_label.text()=="Active image: active.png"
    assert dialog.tags.isChecked() and not dialog.descriptions.isChecked()
    assert dialog._options().suggest_sdxl_tags
    assert not dialog._options().suggest_plain_language
    dialog.close()

    images=[tmp_path/"one.png",tmp_path/"two.png"]
    _app,selected=_dialog(tmp_path,images,scope="selection")
    try:
        selected.show()
        app.processEvents()
        assert selected.scope_label.text()=="2 selected images"
        assert selected.scope_label.accessibleName()==selected.scope_label.text()
        assert selected.tags.isChecked() and selected.descriptions.isChecked()
        assert not selected.force.isVisible() and not selected.estimate.isVisible()
        assert selected.run_button.isVisible() and selected.height()<=350
        assert "remain review findings" in selected.policy.text()
        selected.details_button.click()
        assert selected.force.isVisible() and selected.estimate.isVisible()
        assert selected.width()<=760
        selected.age_value.setValue(1)
        assert "1 day old" in selected.policy.text()
        selected.force.setChecked(True)
        selected.details_button.click()
        assert not selected.force.isVisible()
        assert "fresh run" in selected.policy.text()
        assert selected._options().force_all_ai
        selected.details_button.click()
        assert selected.force.isChecked() and selected.age_value.value()==1
    finally:
        selected.close(); app.processEvents()


def test_initial_run_returns_from_model_setup_without_starting_or_retaining_history(tmp_path,monkeypatch):
    image=tmp_path/"selected.png"
    history=[]
    app,dialog=_dialog(
        tmp_path,[image],scope="selection",preselect="tags",
        history_operation_factory=lambda paths:history.append(tuple(paths)),
        scope_admission=lambda paths,parent:True,
    )
    dialog.age_value.setValue(19)
    dialog.force.setChecked(True)
    original=dialog._options()

    def setup(_parent,_settings,_capability,_name,*,on_setup_opened):
        on_setup_opened()
        return True

    monkeypatch.setattr("qt_app.ai_run_dialog.ensure_capability",setup)
    dialog._start()

    assert dialog._task is None and history==[(image,)]
    assert dialog._history_operation is None
    assert not dialog.state.begin_long_operation.called
    assert dialog._options()==original and dialog.images==(image,)
    assert "No AI run started" in dialog.summary.text()
    assert "choose Run AI again" in dialog.summary.text()

    monkeypatch.setattr("qt_app.ai_run_dialog.ensure_capability",lambda *args,**kwargs:True)
    dialog.state.begin_long_operation.return_value=(False,"another task")
    dialog._start()
    assert history==[(image,),(image,)]
    assert dialog.state.begin_long_operation.call_count==1
    dialog.close(); app.processEvents()


def test_initial_run_rechecks_changed_scope_after_setup_before_history(tmp_path,monkeypatch):
    image=tmp_path/"selected.png"
    admissions=[]
    history=[]
    def admit(paths,parent):
        admissions.append(tuple(paths))
        return len(admissions)==1
    app,dialog=_dialog(
        tmp_path,[image],scope="selection",preselect="tags",
        history_operation_factory=lambda paths:history.append(tuple(paths)),
        scope_admission=admit,
    )
    def setup(_parent,_settings,_capability,_name,*,on_setup_opened):
        on_setup_opened()
        return True
    monkeypatch.setattr("qt_app.ai_run_dialog.ensure_capability",setup)

    dialog._start()

    assert admissions==[(image,),(image,)]
    assert history==[(image,)] and dialog._task is None
    assert dialog._history_operation is None
    assert not dialog.state.begin_long_operation.called
    assert "scope changed during model setup" in dialog.summary.text()
    dialog.close(); app.processEvents()


def test_initial_run_cancelled_model_setup_retains_choices_and_skips_history(tmp_path,monkeypatch):
    image=tmp_path/"selected.png"
    history=[]
    app,dialog=_dialog(
        tmp_path,[image],scope="selection",preselect="tags",
        history_operation_factory=lambda paths:history.append(tuple(paths)),
    )
    dialog.confirm_tags.setChecked(True)
    choices=dialog._options()
    monkeypatch.setattr("qt_app.ai_run_dialog.ensure_capability",lambda *args,**kwargs:False)

    dialog._start()

    assert history==[(image,)] and dialog._task is None
    assert dialog._history_operation is None
    assert not dialog.state.begin_long_operation.called
    assert dialog._options()==choices
    assert "setup is still needed" in dialog.summary.text()
    dialog.close(); app.processEvents()


def test_run_ai_dialog_bounds_ten_thousand_per_image_results(tmp_path):
    images=[tmp_path/f"image-{index:05d}.png" for index in range(10_000)]
    app,dialog=_dialog(tmp_path,images,scope="selection",preselect="tags")
    result=PreparationRunResult(
        images=len(images),
        outcomes=[PreparationImageOutcome(image) for image in images],
    )

    started=time.perf_counter()
    dialog._show_result(result)
    elapsed=time.perf_counter()-started

    assert dialog.result_model.total_count==10_000
    assert dialog.result_model.loaded_count==200
    dialog.show(); app.processEvents()
    assert dialog.more_button.isVisible()
    dialog.result_model.fetch_more()
    assert dialog.result_model.loaded_count==400
    assert elapsed<5.0
    dialog.close(); app.processEvents()


def test_run_ai_retry_uses_only_exact_failed_images_and_preserves_submitted_choices(tmp_path,monkeypatch):
    images=[tmp_path/f"image-{index}.png" for index in range(5)]
    admitted=[]
    app,dialog=_dialog(
        tmp_path,images,scope="selection",preselect="tags",
        scope_admission=lambda paths,parent: admitted.append(tuple(paths)) or True,
    )
    outcomes=[
        PreparationImageOutcome(images[0],errors=["backend unavailable"]),
        PreparationImageOutcome(images[1],expected_ai_passes=1,tag_model_passes=1),
        PreparationImageOutcome(images[2],expected_ai_passes=2,tag_model_passes=1,errors=["one pass failed"]),
        PreparationImageOutcome(images[3],conflicts_held=1,errors=["held"]),
        PreparationImageOutcome(images[4],ai_passes_skipped=1,expected_ai_passes=1),
    ]
    result=PreparationRunResult(images=5,outcomes=outcomes,review_paths=[images[1]])
    assert dialog._failed_retry_paths(result)==(images[0],)
    assert dialog._failed_retry_paths(PreparationRunResult(images=5,outcomes=outcomes,cancelled=True))==()
    assert dialog._failed_retry_paths(PreparationRunResult(images=5,outcomes=outcomes,history_interrupted=True))==()
    assert dialog._failed_retry_paths(PreparationRunResult(images=5,outcomes=outcomes[:-1]))==()
    dialog.result_data=result
    dialog._submitted_options=dialog._options()
    dialog._show_result(result)
    dialog.descriptions.setChecked(True)  # A post-run edit cannot silently change the retry draft.
    seen=[]

    def review_child(child):
        seen.append(child)
        assert child.images==(images[0],)
        assert child.scope=="retry"
        assert child.tags.isChecked() and not child.descriptions.isChecked()
        assert child.result_data is None
        child.result_data=PreparationRunResult(
            images=1,outcomes=[PreparationImageOutcome(images[0],tag_model_passes=1)],
            review_paths=[images[0]],
        )
        child.review_requested=True
        return 0

    monkeypatch.setattr(RunAIDialog,"exec",review_child)
    dialog.retry_button.click()
    assert len(seen)==1
    assert admitted==[(images[0],)]
    assert dialog.result_data is result
    assert dialog.latest_retry_result is seen[0].result_data
    assert dialog.review_requested
    assert dialog.review_paths_requested==(images[0],)
    dialog.close(); app.processEvents()


def test_run_ai_retry_busy_admission_keeps_failed_scope_and_explains_no_run(tmp_path,monkeypatch):
    image=tmp_path/"failed.png"
    app,dialog=_dialog(tmp_path,[image],scope="retry",preselect="tags")
    dialog.state.begin_long_operation.return_value=(False,"Checking image status")
    monkeypatch.setattr(dialog,"_ensure_capabilities",lambda:True)
    dialog.show(); app.processEvents()

    dialog._start()

    assert dialog.images==(image,)
    assert dialog._task is None and dialog.result_data is None
    assert dialog.summary.isVisible()
    assert "Checking image status" in dialog.summary.text()
    assert "No retry started" in dialog.summary.text()
    assert "choose Run AI again" in dialog.summary.text()
    dialog.close(); app.processEvents()


def test_run_ai_visible_failed_only_retry_starts_separate_run(tmp_path,monkeypatch):
    class _ImmediatePool:
        def start(self,task):
            task.run()

    images=[tmp_path/"first.png",tmp_path/"second.png"]
    for image in images:
        image.write_bytes(b"synthetic")
    app=QApplication.instance() or QApplication([])
    settings=AppSettings()
    state=SimpleNamespace(
        knowledge=Mock(),ai=Mock(),
        begin_long_operation=Mock(return_value=(True,"")),
        update_long_operation=Mock(),finish_long_operation=Mock(),
        request_long_operation_cancel=Mock(),
    )
    calls=[]

    def run(paths,options,**kwargs):
        calls.append(tuple(paths))
        if len(calls)==1:
            return PreparationRunResult(images=2,outcomes=[
                PreparationImageOutcome(images[0],errors=["synthetic failure"]),
                PreparationImageOutcome(images[1],tag_model_passes=1),
            ])
        return PreparationRunResult(images=1,outcomes=[
            PreparationImageOutcome(images[0],tag_model_passes=1),
        ],review_paths=[images[0]])

    service=Mock()
    service.run.side_effect=run
    history_calls=[]
    def new_history(paths):
        history_calls.append(tuple(paths))
        return SimpleNamespace(operation_id=f"history-{len(history_calls)}")
    monkeypatch.setattr("qt_app.ai_run_dialog.UnifiedPreparationService",lambda *a,**k:service)
    monkeypatch.setattr("qt_app.ai_run_dialog.ensure_capability",lambda *a,**k:True)
    dialog=RunAIDialog(
        state,settings,images,owner="dataset",scope="selection",preselect="tags",
        pool=_ImmediatePool(),journal=OperationJournal(tmp_path/"journal.jsonl"),
        history_operation_factory=new_history,
    )
    capture_dir=os.environ.get("COLLECTIGEN_RUN_AI_RETRY_CAPTURE_DIR")
    captures=[]
    if capture_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont,QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        if os.name=="nt":
            font_root=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
            for name in ("segoeui.ttf","segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root/name))>=0
            app.setFont(QFont("Segoe UI",10))
        apply_theme(app,"dark",False)
        output=claim_output_directory(Path(capture_dir))
        visual.OUTPUT=output

    def capture(widget,name):
        if capture_dir:
            captures.append(visual.capture(app,widget,name,980,700))

    dialog.show(); app.processEvents()
    capture(dialog,"run_ai_start")
    dialog.run_button.click(); app.processEvents()
    assert dialog.retry_button.isVisible()
    capture(dialog,"mixed_result")
    QTimer.singleShot(0,lambda:dialog._latest_retry_dialog.cancel_button.click())
    dialog.retry_button.click()
    assert history_calls==[tuple(images)]
    assert dialog.latest_retry_result is None and dialog.retry_button.isVisible()
    capture(dialog,"cancelled_retry_return")

    def run_child():
        child=dialog._latest_retry_dialog
        assert child.scope_label.text()=="Retry 1 failed image"
        assert "nothing starts" in child.retry_context.text()
        assert history_calls==[tuple(images)]
        capture(child,"failed_only_review")
        child.run_button.click()
        assert child.result_data is not None
        capture(child,"retry_result")
        child.cancel_button.click()

    QTimer.singleShot(0,run_child)
    dialog.retry_button.click()
    assert calls==[tuple(images),(images[0],)]
    assert history_calls==calls
    assert dialog._history_target==(tuple(images),"history-1")
    assert dialog._latest_retry_dialog._history_target==((images[0],),"history-2")
    assert dialog.result_data.outcome_counts()["failed"]==1
    assert dialog.latest_retry_result.outcome_counts()["completed"]==1
    assert dialog._latest_retry_dialog.result_data.review_paths==[images[0]]
    capture(dialog,"original_and_retry_result")
    if capture_dir:
        assert len(captures)==6 and all(not row["issues"] for row in captures)
        (output/"report.json").write_text(json.dumps({"captures":captures},indent=2),encoding="utf-8")
    dialog.close(); app.processEvents()


def test_run_ai_dialog_executes_the_shared_cancellable_service(tmp_path):
    app=QApplication.instance() or QApplication([])
    image=tmp_path/"run.png"
    image.write_bytes(b"synthetic image")

    class _Backend:
        model_id="test/dialog-tagger"
        batch_size=1

        def evidence_identity(self):
            return {
                "model_id":self.model_id,"model_revision":"v1",
                "kind":"sdxl_tags","prompt":"","settings":{},
            }

        def analyze(self,_image):
            return InterrogationResult(
                self.model_id,"sdxl_tags",[TagPrediction("blue eyes",0.9)],
                model_revision="v1",
            )

    class _ImmediatePool:
        def start(self,task):
            task.run()

    settings=AppSettings(auto_merge_ai_tags=False)
    state=SimpleNamespace(
        knowledge=None,ai=AIInterrogationService(),
        begin_long_operation=Mock(return_value=(True,"")),
        update_long_operation=Mock(),finish_long_operation=Mock(),
        request_long_operation_cancel=Mock(),
    )
    backend=_Backend()
    with patch(
        "qt_app.ai_run_dialog.configured_wd_backends",return_value=[backend],
    ), patch(
        "qt_app.ai_run_dialog.ensure_capability",return_value=True,
    ):
        dialog=RunAIDialog(
            state,settings,[image],owner="dataset",scope="active",
            active_image=image,pool=_ImmediatePool(),preselect="tags",
            journal=OperationJournal(tmp_path/"journal.jsonl"),
        )
        dialog._start()

    assert dialog.result_data is not None
    assert dialog.result_data.outcome_counts()["completed"]==1
    assert dialog.result_data.review_paths==[image]
    assert dialog.result_model.total_count==1
    state.finish_long_operation.assert_called_once_with("dataset")
    dialog.close(); app.processEvents()
