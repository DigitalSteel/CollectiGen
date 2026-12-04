"""Synthetic Dataset history launch and shared preparation recovery states."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,Mock
import argparse
import json
import os
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--organization',action='store_true',help='Capture exact Dataset organization completion and comparison only.')
    args=parser.parse_args()
    from tools.test_evidence import claim_output_directory,build_test_evidence
    output=claim_output_directory(args.output)
    os.environ.update(QT_QPA_PLATFORM='offscreen',TAG_MANAGER_UI_TEST='1',
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output/'profile'),TAG_MANAGER_UI_TEST_CACHE_DIR=str(output/'cache'))
    import qt_visual_test as visual
    from PySide6.QtWidgets import QApplication
    from PySide6.QtGui import QFont,QFontDatabase,QImage,QColor
    from core import (AppSettings,ImageRecord,LibraryProfile,LibraryProfileRegistry,LibraryRole,
        AIInterrogationService,InterrogationResult,TagPrediction,OperationJournal,PreferredCaptionPreparationService)
    from core.history_configuration import HistoryConfigurationService,stage_binding,source_signature
    from core.history_workflow import HistoryCaptureOperation
    from qt_app.main_window import TagManagerWindow
    from qt_app.ai_run_dialog import RunAIDialog
    from qt_app.preferred_caption_preparation_dialog import PreferredCaptionPreparationDialog
    from qt_app.theme import apply_theme
    from version import VERSION
    visual.OUTPUT=output
    app=QApplication.instance() or QApplication([])
    for name in ('segoeui.ttf','segoeuib.ttf'):
        if QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+name)<0:raise RuntimeError('Segoe UI unavailable')
    app.setFont(QFont('Segoe UI',10)); app.setStyle('Fusion')
    window=TagManagerWindow(settings=AppSettings(),genuinely_new_profile=False)
    widgets=[window]; views=[]
    source=output/'Synthetic Dataset'; source.mkdir()
    paths=[]
    for number,color in enumerate(('#205072','#386641')):
        path=source/f'Synthetic scene {number+1}.png'
        pixels=QImage(320,220,QImage.Format_RGB32); pixels.fill(QColor(color)); pixels.save(str(path)); paths.append(path)
    profile=LibraryProfile.create('Synthetic Dataset',source,LibraryRole.LOCAL_ONLY,stable_id='synthetic-history')
    registry=LibraryProfileRegistry((profile,)); settings=window.settings
    settings.set_library_registry(registry,active_library_id=profile.stable_id)
    settings_path=output/'settings.json'; settings.save(settings_path)
    private=output/'Synthetic private history'
    value=stage_binding(settings,{},'library:'+profile.stable_id,private,private/'history',private_local=True)
    settings.update_history_storage(value,expected={},expected_sources=source_signature(settings),path=settings_path)
    configuration=HistoryConfigurationService(settings,settings_path=settings_path)
    window.state.history_configuration=configuration
    window.state.dataset.configure(registry,preferred_library_id=profile.stable_id)
    manager=window.state.dataset.manager(profile.stable_id); manager.root=source; manager.images=list(paths)
    window.state.dataset.set_library_availability(profile.stable_id,'current')
    operation=HistoryCaptureOperation(configuration,paths,operation_kind='dataset_saved_edit')
    for path in paths:
        record=ImageRecord(path,history_context=operation.context_for(path))
        record.annotation.plain_language=['A synthetic scene in soft afternoon light.']; record.save_sidecar(force=True)
    window.navigation.setCurrentRow(2); window.resize(1920,1040); window.show()
    deadline=time.monotonic()+20
    while not hasattr(window,'dataset_page') and time.monotonic()<deadline:
        app.processEvents(); time.sleep(.01)
    page=window.dataset_page
    page.set_dataset(window.state.dataset)
    visual.settle(app,150)
    visual.set_dataset_layout_scope(page,paths); page.batch_selected={str(paths[0])}
    page.render_page(); page.inspect_image(str(paths[0]),ImageRecord(paths[0]))
    page._remember_history_target('edit',paths[:1],operation.operation_id)
    page._remember_history_target('batch',paths,operation.operation_id)
    page._remember_history_target('preparation',paths,operation.operation_id)
    page.update_selection_controls(); window.command_controller.refresh()
    window.command_bar.select_group('History')

    def capture(widget,name,width=1080,height=740):
        for theme in ('light','dark'):
            apply_theme(app,theme); visual.settle(app,100)
            views.append(visual.capture(app,widget,name+'_'+theme,width,height))

    def settle(dialog):
        deadline=time.monotonic()+20
        while dialog._task is not None and time.monotonic()<deadline:
            app.processEvents(); time.sleep(.005)
        if dialog._task is not None:raise RuntimeError('Synthetic history job did not settle')

    class Pool:
        def start(self,task):task.run()

    class Backend:
        model_id='synthetic/local-captioner'; batch_size=1
        def evidence_identity(self):return dict(model_id=self.model_id,model_revision='synthetic-v1',kind='plain_language',prompt='',settings={})
        def analyze(self,image):return InterrogationResult(self.model_id,'plain_language',plain_language='A synthetic scene in warm evening light.',model_revision='synthetic-v1')
        def analyze_many(self,images):return [self.analyze(image) for image in images]

    def finish_report():
        report=dict(build_test_evidence(ROOT,VERSION,Path(__file__)),views=views,
            status='passed' if not any(view['issues'] for view in views) else 'needs_layout_review')
        (output/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        print(json.dumps({'status':report['status'],'views':len(views)}))
        return 0 if report['status']=='passed' else 1

    try:
        if args.organization:
            from core.edit_service import MoveHistoryService
            from core.history_moves import HistoryMoveCoordinator
            from PySide6.QtCore import Qt
            moves=MoveHistoryService(output/'moves.json',history_coordinator=HistoryMoveCoordinator(configuration))
            window.state.moves=moves
            moved=moves.move(paths[0],source/'Organized',group_id='synthetic-dataset-batch')
            current=Path(moved.files[0]['to'])
            manager.images=[current,paths[1]]
            visual.set_dataset_layout_scope(page,manager.images)
            page.current_path=None; page.current_record=None; page.inspector.hide()
            page.batch_selected={str(paths[1])}
            page._remember_organization_result(dict(organization_group_id='synthetic-dataset-batch',
                organization_operation_ids=(moved.operation_id,),organization_paths=(paths[0],current),
                cancelled=True,errors=['A second family was left unchanged after cancellation.']))
            page.render_page()
            capture(window,'dataset_move_history_completion',1920,1040)
            page.undo_file_move(); dialog=page._history_dialogs[-1]; widgets.append(dialog); settle(dialog)
            panel=dialog.active_panel
            panel.tree.topLevelItem(0).setCheckState(0,Qt.Checked)
            app.processEvents(); panel.compare_button.click(); settle(dialog)
            capture(dialog,'dataset_move_history_comparison',1540,930)
            assert page.batch_selected=={str(paths[1])}
        else:
            capture(window,'dataset_saved_changes',1920,1040)
        if args.organization:
            return finish_report()
        page.undo_edit(); browser=page._history_dialogs[-1]; widgets.append(browser); settle(browser)
        assert browser.active_panel.browser.operation_target==operation.operation_id
        capture(browser,'dataset_exact_saved_edit'); browser.close()
        backend=Backend()
        ai_operation=HistoryCaptureOperation(configuration,paths,operation_kind='dataset_ai')
        context=ai_operation.context_for(paths[1]); commit=context.store.commit
        def interrupt_second(intent):
            if intent.entity==context.entity:raise OSError('Synthetic receipt interruption; saved image needs recovery')
            return commit(intent)
        with patch('qt_app.ai_run_dialog.configured_plain_language_backend',return_value=backend),patch('qt_app.ai_run_dialog.ensure_capability',return_value=True):
            dialog=RunAIDialog(window.state,settings,paths,owner='dataset',scope='selection',preselect='descriptions',pool=Pool(),
                journal=OperationJournal(output/'unused-ai.jsonl'),history_operation_factory=lambda images:ai_operation,
                history_opener=lambda images,operation_id:None)
            widgets.append(dialog); dialog.show()
            with patch.object(context.store,'commit',side_effect=interrupt_second):dialog._start()
            assert dialog.result_data.history_interrupted
            capture(dialog,'ai_interrupted_history'); dialog.close()
        # A distinct image avoids silently recovering the interrupted fixture.
        preferred_path=source/'Synthetic preferred description.png'
        pixels.save(str(preferred_path)); AIInterrogationService().analyze_batch([preferred_path],backend)
        preferred_operation=HistoryCaptureOperation(configuration,[preferred_path],operation_kind='preferred_caption_preparation')
        service=PreferredCaptionPreparationService(OperationJournal(output/'unused-preferred.jsonl'),lambda record:backend.evidence_identity())
        preferred=PreferredCaptionPreparationDialog(service,[preferred_path],pool=Pool(),
            history_operation_factory=lambda images:preferred_operation,history_opener=lambda images,operation_id:None)
        widgets.append(preferred); preferred.show(); visual.settle(app); settle(preferred)
        assert preferred.preview.actionable==1
        context=preferred_operation.context_for(preferred_path)
        with patch.object(context.store,'commit',side_effect=OSError('Synthetic saved-history receipt interruption')):preferred._apply()
        assert preferred.result.history_interrupted
        capture(preferred,'preferred_interrupted_history'); preferred.close()
    finally:
        for widget in reversed(widgets):widget.close()
        window.state.jobs.shutdown(); app.processEvents()
    return finish_report()


if __name__=='__main__':raise SystemExit(main())
