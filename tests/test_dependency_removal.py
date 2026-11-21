from __future__ import annotations

import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock,patch

import pytest

from core import (
    AppSettings,DependencyRemovalPlan,DependencyService,JOYCAPTION_MODEL,
    PLAIN_LANGUAGE_MODELS,WD_EVA02_MODEL,WD_TAGGER_MODELS,
)


@pytest.fixture(autouse=True)
def _isolate_optional_component_state(monkeypatch,tmp_path):
    from core import dependencies

    monkeypatch.setattr(
        dependencies,"OPTIONAL_COMPONENT_ROOT",tmp_path/"optional-components",
    )
    monkeypatch.setattr(
        dependencies,"LEGACY_OPTIONAL_COMPONENT_INVENTORY",
        tmp_path/"legacy-installed-components.json",
    )
    monkeypatch.setattr(
        sys,"path",[
            value for value in sys.path
            if "optional-components" not in str(value).replace("\\","/").casefold()
        ],
    )


def _ready_wd_model(service: DependencyService,model_id: str,content: bytes=b"model") -> Path:
    target=service.wd_model_dir_for(model_id); target.mkdir(parents=True)
    (target/"model.onnx").write_bytes(content); (target/"selected_tags.csv").write_text("name",encoding="utf-8")
    return target


def _ready_joy_model(service: DependencyService) -> Path:
    target=service.joy_model_dir; target.mkdir(parents=True)
    (target/"config.json").write_text("{}",encoding="utf-8")
    (target/"weights.bin").write_bytes(b"joycaption")
    return target


def test_model_only_joy_removal_preserves_evidence_and_disables_new_work():
    with TemporaryDirectory() as folder:
        settings=AppSettings(
            ai_models_directory=str(Path(folder)/"models"),
            suggest_joycaption_for_missing_descriptions=True,
            auto_run_joy_on_managed_images=True,
        )
        service=DependencyService(settings); model=_ready_joy_model(service)
        evidence=Path(folder)/"image.tags.json"; evidence.write_text("preserved",encoding="utf-8")
        plan=service.removal_plan("joy")

        assert plan.model_paths==(model,) and not plan.distributions
        assert plan.size_bytes>0 and "evidence is preserved" in plan.effect
        with patch.object(settings,"save") as save, patch.object(service,"uninstall_packages") as uninstall:
            result=service.remove(plan)

        assert not model.exists() and evidence.read_text(encoding="utf-8")=="preserved"
        assert not settings.suggest_joycaption_for_missing_descriptions
        assert not settings.auto_run_joy_on_managed_images
        assert result.removed_distributions==() and save.call_count==1
        uninstall.assert_not_called()


def test_individual_wd_removal_keeps_ready_enabled_alternative_active():
    with TemporaryDirectory() as folder:
        model_ids=list(WD_TAGGER_MODELS)[:2]
        settings=AppSettings(
            ai_models_directory=str(Path(folder)/"models"),enabled_wd_taggers=model_ids,
            suggest_wd_for_missing_tags=True,auto_run_wd_on_managed_images=True,
        )
        service=DependencyService(settings)
        removed=_ready_wd_model(service,model_ids[0]); retained=_ready_wd_model(service,model_ids[1])
        plan=service.removal_plan("wd",model_ids=[model_ids[0]])

        with patch.object(settings,"save"), patch.object(service,"uninstall_packages"):
            service.remove(plan)

        assert not removed.exists() and retained.exists()
        assert settings.enabled_wd_taggers==[model_ids[1]]
        assert settings.suggest_wd_for_missing_tags and settings.auto_run_wd_on_managed_images


def test_runtime_only_removal_keeps_models_and_model_selection():
    with TemporaryDirectory() as folder:
        model_id=WD_EVA02_MODEL
        settings=AppSettings(
            ai_models_directory=str(Path(folder)/"models"),
            enabled_wd_taggers=[model_id],
            suggest_wd_for_missing_tags=True,
            auto_run_wd_on_managed_images=True,
        )
        service=DependencyService(settings); model=_ready_wd_model(service,model_id)
        with patch.object(
            service,"_distribution_version",return_value="1",
        ), patch.object(service,"_distribution_size",return_value=100):
            plan=service.runtime_removal_plan("wd")

        assert plan.runtime_only and plan.model_paths==() and plan.model_ids==()
        assert plan.distributions==DependencyService.WD_REMOVABLE_DISTRIBUTIONS
        with patch.object(settings,"save") as save, \
             patch.object(service,"uninstall_packages") as uninstall:
            service.remove(plan)

        assert model.exists()
        assert settings.enabled_wd_taggers==[model_id]
        assert not settings.suggest_wd_for_missing_tags
        assert not settings.auto_run_wd_on_managed_images
        uninstall.assert_called_once_with(plan.distributions)
        assert save.call_count==1


def test_runtime_removal_failure_restores_settings_and_keeps_models():
    with TemporaryDirectory() as folder:
        settings=AppSettings(
            ai_models_directory=str(Path(folder)/"models"),
            suggest_joycaption_for_missing_descriptions=True,
            auto_run_joy_on_managed_images=True,
        )
        service=DependencyService(settings); model=_ready_joy_model(service)
        with patch.object(service,"_distribution_version",return_value="1"), \
             patch.object(service,"_distribution_size",return_value=1):
            plan=service.runtime_removal_plan("joy")
        with patch.object(settings,"save") as save, \
             patch.object(service,"uninstall_packages",side_effect=RuntimeError("pip failed")):
            with pytest.raises(RuntimeError,match="pip failed"):
                service.remove(plan)

        assert model.exists() and (model/"config.json").is_file()
        assert settings.suggest_joycaption_for_missing_descriptions
        assert settings.auto_run_joy_on_managed_images
        assert save.call_count==2


def test_inventory_restores_recognized_interrupted_removal_quarantine():
    with TemporaryDirectory() as folder:
        settings=AppSettings(ai_models_directory=str(Path(folder)/"models"))
        service=DependencyService(settings); model=_ready_joy_model(service)
        quarantine=model.with_name(model.name+".tagmanager-remove-interrupted"); model.rename(quarantine)
        unknown=model.parent/"other.tagmanager-remove-interrupted"; unknown.mkdir()

        recovered=DependencyService(settings)

        assert recovered.recovered_removals==(model,)
        assert model.exists() and not quarantine.exists()
        assert unknown.exists()


def test_removal_rejects_unowned_paths_and_protected_packages_before_changes():
    with TemporaryDirectory() as folder:
        settings=AppSettings(ai_models_directory=str(Path(folder)/"models"))
        service=DependencyService(settings); outside=Path(folder)/"other-model"; outside.mkdir()
        unsafe_path=DependencyRemovalPlan("joy","unsafe",(outside,),(),(),0,"unsafe")
        unsafe_package=DependencyRemovalPlan("joy","unsafe",(),("Pillow",),(),0,"unsafe")

        with patch.object(settings,"save") as save:
            with pytest.raises(RuntimeError,match="unrecognized model"):
                service.remove(unsafe_path)
            with pytest.raises(RuntimeError,match="not exclusively owned"):
                service.remove(unsafe_package)
        save.assert_not_called()

        with patch("core.dependencies.subprocess.run") as run:
            with pytest.raises(RuntimeError,match="core application package"):
                DependencyService.uninstall_packages(("Pillow",))
        run.assert_not_called()


def test_external_exiftool_inventory_measures_only_the_executable():
    with TemporaryDirectory() as folder:
        root=Path(folder); executable=root/"exiftool.exe"; executable.write_bytes(b"tool")
        unrelated=root/"unrelated.bin"; unrelated.write_bytes(b"x"*1000)
        assert DependencyService._exiftool_size(executable)==4


def test_setup_exposes_installed_details_and_exact_removal_preview(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication,QMessageBox
    from qt_app.dependency_dialog import DependencyDialog

    app=QApplication.instance() or QApplication([])
    with TemporaryDirectory() as folder:
        settings=AppSettings(ai_models_directory=str(Path(folder)/"models"))
        service=DependencyService(settings); model=_ready_joy_model(service)
        panel=DependencyDialog(settings,embedded=True); panel.show(); app.processEvents()
        panel.refresh()
        headers=[panel.table.headerItem().text(index) for index in range(panel.table.columnCount())]
        assert {"Version or model","Location"}.issubset(headers)
        assert "Disk use" not in headers
        assert panel.joy_manage_button.isVisible()

        joy_item=next(
            panel.table.topLevelItem(index) for index in range(panel.table.topLevelItemCount())
            if panel.table.topLevelItem(index).data(0,0x0100)=="JoyCaption model"
        )
        panel.table.setCurrentItem(joy_item)
        assert not hasattr(panel,"selected_action")
        assert str(model)==joy_item.text(5)

        previews=[]
        installed={"torch","transformers","accelerate"}
        def capture_preview(box):
            previews.append(box.informativeText()+"\n"+box.detailedText()); return 0
        with patch.object(panel.service,"_distribution_version",side_effect=lambda name,*_rest: "1" if name in installed else ""), \
             patch.object(panel.service,"_distribution_size",return_value=100), \
             patch.object(QMessageBox,"exec",new=capture_preview):
            panel._start_removal_inventory("joy",model_ids=[JOYCAPTION_MODEL])
            assert previews==[]
            for _attempt in range(100):
                if previews:
                    break
                app.processEvents(); QTest.qWait(10)
        panel.close()

    assert len(previews)==1 and str(model) in previews[0]
    assert "No capability-exclusive Python packages" in previews[0]
    assert "Existing Image Knowledge" in previews[0]


def test_capability_manager_lists_each_model_with_one_plain_language_action(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog,QPushButton
    from qt_app.capability_manager_dialog import CapabilityManagerDialog

    app=QApplication.instance() or QApplication([])
    settings=AppSettings(ai_models_directory=str(tmp_path/"models"))
    service=DependencyService(settings)
    installed_model=next(iter(WD_TAGGER_MODELS))
    installed_name=service.wd_component_name(installed_model)
    runtime_name=next(iter(DependencyService.WD_PACKAGES))

    def component(name):
        installed=name in {installed_name,runtime_name}
        return SimpleNamespace(
            installed=installed,version="1.0" if installed else "",
            location=str(tmp_path/name.replace("/","-")) if installed else "",
        )

    service.component=component
    dialog=CapabilityManagerDialog(service,"wd"); dialog.show(); app.processEvents()

    assert dialog.table.topLevelItemCount()==len(WD_TAGGER_MODELS)+1
    rows={
        dialog.table.topLevelItem(index).text(0):dialog.table.topLevelItem(index)
        for index in range(dialog.table.topLevelItemCount())
    }
    assert rows["Shared AI Tag runtime"].text(1)=="Needs repair"
    installed_row=rows[WD_TAGGER_MODELS[installed_model][0]]
    missing_id=next(value for value in WD_TAGGER_MODELS if value!=installed_model)
    missing_row=rows[WD_TAGGER_MODELS[missing_id][0]]
    assert installed_row.text(1)=="Installed"
    assert missing_row.text(1)=="Not installed"
    assert dialog.table.itemWidget(installed_row,3).text()=="Uninstall…"
    install_button=dialog.table.itemWidget(missing_row,3)
    assert isinstance(install_button,QPushButton) and install_button.text()=="Install…"
    visible_text=" ".join(
        dialog.table.topLevelItem(row).text(column)
        for row in range(dialog.table.topLevelItemCount())
        for column in range(dialog.table.columnCount())
    )
    assert runtime_name not in visible_text
    assert runtime_name in dialog.technical_text.toPlainText()
    assert not dialog.technical_text.isVisible()

    install_button.click(); app.processEvents()
    assert dialog.requested_action==("install_model",missing_id)
    assert dialog.result()==QDialog.Accepted
    dialog.close(); app.processEvents()


def test_focused_component_manager_selects_the_requested_model(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.capability_manager_dialog import CapabilityManagerDialog

    app=QApplication.instance() or QApplication([])
    service=DependencyService(AppSettings(ai_models_directory=str(tmp_path/"models")))
    model_id=list(WD_TAGGER_MODELS)[-1]
    dialog=CapabilityManagerDialog(
        service,"wd",focus_model_id=model_id,
    ); dialog.show(); app.processEvents()

    assert dialog.table.currentItem().text(0)==WD_TAGGER_MODELS[model_id][0]
    dialog.close(); app.processEvents()


def test_installed_ai_tag_runtime_offers_visible_repair_without_losing_uninstall(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QPushButton
    from qt_app.capability_manager_dialog import CapabilityManagerDialog

    app=QApplication.instance() or QApplication([])
    service=DependencyService(AppSettings(ai_models_directory=str(tmp_path/"models")))
    service.component=lambda name:SimpleNamespace(
        installed=name in DependencyService.WD_PACKAGES,
        version="1.0",location="",
    )
    dialog=CapabilityManagerDialog(service,"wd"); dialog.show(); app.processEvents()
    runtime=dialog.table.topLevelItem(0)
    assert runtime.text(1)=="Installed"
    actions=dialog.table.itemWidget(runtime,3).findChildren(QPushButton)
    assert [button.text() for button in actions]==["Repair…","Uninstall…"]
    actions[0].click(); app.processEvents()
    assert dialog.requested_action==("install_runtime","")
    dialog.close(); app.processEvents()


def test_ai_tag_runtime_check_reports_native_failure_beside_repair(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QElapsedTimer
    from PySide6.QtWidgets import QApplication,QPushButton
    from core.dependencies import OptionalRuntimeImportCheck
    from qt_app.capability_manager_dialog import CapabilityManagerDialog

    app=QApplication.instance() or QApplication([])
    service=DependencyService(AppSettings(ai_models_directory=str(tmp_path/"models")))
    service.component=lambda name:SimpleNamespace(
        installed=name in DependencyService.WD_PACKAGES,
        version="1.0",location="",
    )
    service.check_wd_runtime_import=lambda:OptionalRuntimeImportCheck(
        False,"ONNX Runtime is installed, but a native DLL could not load. "
        "Repair the shared AI Tag runtime, restart CollectiGen, then check again.",
    )
    dialog=CapabilityManagerDialog(service,"wd"); dialog.show()
    app.processEvents()
    assert dialog.runtime_check_button.isVisibleTo(dialog)
    dialog.runtime_check_button.click()
    timer=QElapsedTimer(); timer.start()
    while dialog.runtime_check is None and timer.elapsed()<5000:
        app.processEvents()
    assert dialog.runtime_check is not None
    assert not dialog.runtime_check.loaded
    assert dialog.runtime_row.text(1)=="Needs repair"
    assert "native DLL" in dialog.runtime_check_status.text()
    actions=dialog.table.itemWidget(dialog.runtime_row,3).findChildren(QPushButton)
    assert [button.text() for button in actions]==["Repair…","Uninstall…"]
    dialog.close(); app.processEvents()


def test_manage_dialog_opens_during_scan_without_requesting_inventory_gate(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog
    from qt_app.dependency_dialog import DependencyDialog

    class BusyState:
        def begin_long_operation(self,*_args,**_kwargs):
            raise AssertionError("Viewing installed components requested the scan gate")

    app=QApplication.instance() or QApplication([])
    panel=DependencyDialog(
        AppSettings(ai_models_directory=str(tmp_path/"models")),
        state=BusyState(),embedded=True,
    )
    with patch(
        "qt_app.dependency_dialog.CapabilityManagerDialog.exec",
        return_value=QDialog.Rejected,
    ) as opened:
        panel.manage_capability("wd")

    opened.assert_called_once()
    panel.close(); app.processEvents()


def test_check_again_discards_the_cached_dependency_inventory(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.dependency_dialog import DependencyDialog

    app=QApplication.instance() or QApplication([])
    panel=DependencyDialog(
        AppSettings(ai_models_directory=str(tmp_path/"models")),embedded=True,
    )
    replacement=Mock()
    with patch(
        "qt_app.dependency_dialog.DependencyService",return_value=replacement,
    ), patch.object(panel,"refresh") as refresh:
        panel.refresh_button.click()

    assert panel.service is replacement
    refresh.assert_called_once_with()
    panel.close(); app.processEvents()


def test_description_manager_keeps_installed_runtime_removable_without_gpu(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.capability_manager_dialog import CapabilityManagerDialog

    app=QApplication.instance() or QApplication([])
    service=DependencyService(AppSettings(
        ai_models_directory=str(tmp_path/"models"),
        joycaption_quantization="bf16",
    ))

    def component(name):
        installed=name in DependencyService.JOY_BASE_PACKAGES
        return SimpleNamespace(
            installed=installed,version="1.0" if installed else "",location="",
        )

    service.component=component
    dialog=CapabilityManagerDialog(service,"joy"); dialog.show(); app.processEvents()
    runtime=dialog.table.topLevelItem(0)
    model=dialog.table.topLevelItem(1)

    assert runtime.text(1)=="Installed"
    assert dialog.table.itemWidget(runtime,3).isEnabled()
    assert dialog.table.itemWidget(runtime,3).text()=="Uninstall…"
    assert model.text(1)=="Unavailable"
    assert not dialog.table.itemWidget(model,3).isEnabled()
    assert "NVIDIA GPU" in model.text(2)
    dialog.close(); app.processEvents()


def test_requested_joy_model_uses_its_own_runtime_requirements(tmp_path):
    from qt_app.dependency_dialog import capability_components

    other_model=next(
        model_id for model_id in PLAIN_LANGUAGE_MODELS
        if model_id!=JOYCAPTION_MODEL
    )
    settings=AppSettings(
        ai_models_directory=str(tmp_path/"models"),
        plain_language_model=other_model,
        joycaption_quantization="nf4",
    )
    service=DependencyService(settings)

    assert "BitsAndBytes" not in capability_components("joy",service)
    assert "BitsAndBytes" in capability_components(
        "joy",service,JOYCAPTION_MODEL,
    )


def test_manage_installed_queues_exact_inventory_off_the_interface_thread(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.dependency_dialog import DependencyDialog

    app=QApplication.instance() or QApplication([])
    settings=AppSettings(ai_models_directory=str(tmp_path/"models"))
    panel=DependencyDialog(settings,embedded=True)
    plan=DependencyRemovalPlan("joy","AI Descriptions",(),(),(),0,"preserved")
    panel.service.removal_plan=Mock(return_value=plan)

    with patch.object(panel.pool,"start") as start:
        panel._start_removal_inventory("joy",model_ids=[JOYCAPTION_MODEL])

    panel.service.removal_plan.assert_not_called()
    start.assert_called_once()
    assert start.call_args.args[1]==-1
    assert not panel.progress.isHidden()
    assert panel.status.text().startswith("Reviewing installed AI Description")
    start.call_args.args[0].cancel()
    panel.close(); app.processEvents()


def test_uninstall_review_rejects_active_scan_before_inventory(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QMessageBox
    from qt_app.dependency_dialog import DependencyDialog

    class BusyState:
        @staticmethod
        def begin_long_operation(_owner,_label,**_kwargs):
            return False,"Refreshing the local image library"

    app=QApplication.instance() or QApplication([])
    settings=AppSettings(ai_models_directory=str(tmp_path/"models"))
    panel=DependencyDialog(settings,state=BusyState(),embedded=True)
    panel.service.removal_plan=Mock(side_effect=AssertionError(
        "removal inventory reached the interface thread",
    ))

    with patch.object(panel.pool,"start") as start, \
         patch.object(QMessageBox,"information") as information:
        panel._start_removal_inventory("joy",model_ids=[JOYCAPTION_MODEL])

    start.assert_not_called(); panel.service.removal_plan.assert_not_called()
    assert panel.status.text().startswith("Management did not open")
    information.assert_not_called()
    message=panel._window_status_footer.notice.toolTip()
    assert message.startswith("Uninstall Review Did Not Open\n")
    assert "Refreshing the local image library" in message
    assert "cancel it safely" in message and "choose Uninstall again" in message
    panel.close(); app.processEvents()


def test_setup_explains_when_another_long_task_blocks_installation(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QMessageBox
    from qt_app.dependency_dialog import DependencyDialog

    class BusyState:
        @staticmethod
        def begin_long_operation(_owner,_label):
            return False,"Opening the remembered library"

    app=QApplication.instance() or QApplication([])
    with TemporaryDirectory() as folder:
        settings=AppSettings(ai_models_directory=str(Path(folder)/"models"))
        panel=DependencyDialog(settings,state=BusyState(),embedded=True)
        work=[]
        with patch.object(QMessageBox,"information") as information, \
             patch.object(panel.pool,"start") as start:
            panel.run_task("Setting up SDXL Tags…",lambda:work.append(True),"SDXL Tags ready")
        panel.close(); app.processEvents()

    start.assert_not_called(); assert work==[]
    assert panel.status.text().startswith("Setup did not start")
    information.assert_not_called()
    message=panel._window_status_footer.notice.toolTip()
    assert message.startswith("Setup did not start\n")
    assert "Opening the remembered library" in message
    assert "cancel it safely" in message and "choose Set up again" in message


def test_component_setup_publishes_named_work_and_deferred_cleanup(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.dependency_dialog import DependencyDialog
    from qt_app.workers import ProgressCallTask

    class PhaseState:
        def __init__(self):
            self.updates=[]; self.finished=[]

        @staticmethod
        def begin_long_operation(_owner,_label):
            return True,""

        def update_long_operation(self,owner,current,total,message):
            self.updates.append((owner,current,total,message))

        def finish_long_operation(self,owner):
            self.finished.append(owner)

    app=QApplication.instance() or QApplication([])
    state=PhaseState()
    isolated_path=[
        value for value in sys.path
        if "optional-components" not in str(value).replace("\\","/").casefold()
    ]
    with patch("core.dependencies.OPTIONAL_COMPONENT_ROOT",tmp_path/"optional-components"), \
         patch.object(sys,"path",isolated_path):
        panel=DependencyDialog(
            AppSettings(
                ai_models_directory=str(tmp_path/"models"),
                wd_execution_provider="cpu",
            ),
            state=state,embedded=True,
        )
        with patch.object(panel.pool,"start") as start:
            panel.run_task(
                "Setting up JoyCaption…",
                lambda progress:progress(1,0,"Verifying the combined AI environment…"),
                "JoyCaption ready",with_progress=True,
            )
        task=start.call_args.args[0]
        assert isinstance(task,ProgressCallTask)
        task.signals.progress.emit(1,0,"Verifying the combined AI environment…")
        assert panel.status.text()=="Verifying the combined AI environment…"
        assert panel.progress.format()=="Verifying the combined AI environment…"
        assert state.updates[-1]==(
            "dependencies",1,0,"Verifying the combined AI environment…",
        )

        panel.service.optional_cleanup_pending=True
        with patch("qt_app.dependency_dialog.DependencyService",return_value=panel.service), \
             patch.object(panel,"refresh"):
            panel.task_complete("JoyCaption ready","Installed reviewed profile")
        assert "JoyCaption ready" in panel.status.text()
        assert "Restart to finish old-file cleanup" in panel.status.text()
        assert "requested component change is complete" in panel.status.toolTip()
        assert "Restart CollectiGen" in panel.status.toolTip()
        assert state.finished==["dependencies"]
        panel.close(); app.processEvents()


def test_confirmed_ai_capabilities_enter_visible_queue_without_blocking_next_choice(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from types import SimpleNamespace
    from PySide6.QtWidgets import QApplication,QMessageBox
    from core.events import EventBus
    from core.setup_operation_queue import SetupEnqueueResult,SetupOperation
    from qt_app.dependency_dialog import DependencyDialog

    class Queue:
        def __init__(self):
            self.operations=[]; self.load_error=""; self.requests=[]

        def snapshot(self):
            return tuple(self.operations)

        def enqueue_confirmed(self,kind,label,params=None):
            operation=SetupOperation(
                id=f"operation-{len(self.operations)}",kind=kind,label=label,
                params=dict(params or {}),key=kind,sequence=len(self.operations)+1,
                detail=(
                    "Ready to start when app resources are available."
                    if not self.operations else
                    f"Waiting behind {self.operations[-1].label} in confirmed order."
                ),
            )
            self.operations.append(operation); self.requests.append((kind,params))
            return SetupEnqueueResult(operation,True,f"Queued: {label}")

        @staticmethod
        def cancel_waiting(_operation_id):
            return True,"cancelled"

        @staticmethod
        def retry(_operation_id):
            return True,"retried"

    app=QApplication.instance() or QApplication([])
    settings=AppSettings(
        ai_models_directory=str(tmp_path/"models"),
        enabled_wd_taggers=[WD_EVA02_MODEL],
    )
    queue=Queue(); state=SimpleNamespace(setup_queue=queue,events=EventBus())
    panel=DependencyDialog(settings,state=state,embedded=True)
    original_component=panel.service.component

    def component(name):
        if name==DependencyService.JOY_HARDWARE_COMPONENT:
            return SimpleNamespace(installed=True)
        selected=original_component(name)
        return selected or SimpleNamespace(installed=False)

    with patch.object(panel.service,"component",side_effect=component), \
         patch.object(panel.service,"missing_packages",return_value=["missing"]), \
         patch.object(
             panel,"_choose_wd_setup_configuration",
             return_value=((WD_EVA02_MODEL,),1,"Custom"),
         ), \
         patch.object(QMessageBox,"question",return_value=QMessageBox.Yes), \
         patch.object(panel,"run_task") as run_task:
        assert panel.setup_wd()
        panel.setup_joy()

    assert [value[0] for value in queue.requests]==["setup_wd","setup_joy"]
    assert panel.queue_group.isVisibleTo(panel)
    assert panel.queue_table.topLevelItemCount()==2
    assert panel.queue_table.topLevelItem(0).text(0)=="Waiting"
    assert "Setting Up AI Tags" in panel.queue_table.topLevelItem(1).text(2)
    run_task.assert_not_called()

    for operation in queue.operations:
        operation.state="complete"
        operation.detail="Setup is ready."
    panel.refresh_setup_queue(); app.processEvents()
    assert panel.queue_group.title()=="Recent setup results"
    assert panel.queue_help.text()==(
        "All listed setup work is complete. Nothing is waiting or running."
    )
    assert [
        panel.queue_table.topLevelItem(index).text(1)
        for index in range(panel.queue_table.topLevelItemCount())
    ]==["Set up AI Tags","Set up JoyCaption"]
    assert panel.queue_table.headerItem().text(1)=="Setup item"
    assert panel.queue_table.headerItem().text(2)=="Result or current detail"
    assert panel.cancel_waiting_button.isHidden()
    assert panel.retry_setup_button.isHidden()
    panel.close(); app.processEvents()
