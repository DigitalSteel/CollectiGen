"""Synthetic 1080p evaluation, checkpoint export and trial visual evidence."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import sys
import time
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    options=parser.parse_args()
    from tools.test_evidence import claim_output_directory,build_test_evidence
    output=claim_output_directory(options.output)
    os.environ.update(QT_QPA_PLATFORM='offscreen',TAG_MANAGER_UI_TEST='1',
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output/'profile'),TAG_MANAGER_UI_TEST_CACHE_DIR=str(output/'cache'))
    import qt_visual_test as visual
    from PIL import Image,ImageDraw
    from PySide6.QtGui import QFont,QFontDatabase
    from PySide6.QtWidgets import QApplication
    from core.background_jobs import BackgroundJobManager
    from core.generation_planning import save_plan
    from core.training_evaluation import create_evaluation,evaluation_cells
    from qt_app.training_evaluation_dialog import TrainingEvaluationDialog
    from qt_app.training_checkpoint_export_dialog import TrainingCheckpointExportDialog
    from qt_app.training_run_dialog import TrainingRunDialog
    from qt_app.theme import apply_theme,APP_STYLESHEET
    from version import VERSION
    # These helpers only construct synthetic in-memory data and fake process results.
    sys.path.insert(0,str(ROOT/'tests'))
    from test_training_evaluation import template,lora
    from test_training_run_dialog import prepared,Service
    app=QApplication.instance() or QApplication([])
    for filename in ('segoeui.ttf','segoeuib.ttf'):
        if QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+filename)<0:
            raise RuntimeError('Segoe UI unavailable')
    app.setStyle('Fusion');app.setFont(QFont('Segoe UI',10));app.setStyleSheet(APP_STYLESHEET)
    visual.OUTPUT=output
    jobs=BackgroundJobManager();views=[];dialogs=[]
    def settled(dialog):
        limit=time.monotonic()+15
        while time.monotonic()<limit:
            app.processEvents()
            if dialog._task is None:return
            time.sleep(.01)
        raise RuntimeError('Synthetic review did not settle')
    def capture(dialog,name,width=1180,height=790):
        dialog.show();views.append(visual.capture(app,dialog,name,width,height))
    try:
        session=create_evaluation(template(),prompts=['A geometric red cube on a neutral background'],
            seeds=[42],loras=[lora()],strengths=[.5,1.0])
        cells=evaluation_cells(session);receipts=[];paths={}
        for index,cell in enumerate(cells):
            path=output/f'synthetic-result-{index}.png'
            image=Image.new('RGB',(512,512),'#dddde5');draw=ImageDraw.Draw(image)
            draw.rectangle((140,140,370,370),fill=('#bc4040','#db5555','#cf4141')[index]);image.save(path)
            job_id='gen-'+f'{index+1:032x}';paths[job_id]=str(path)
            receipts.append({'job_id':job_id,'state':'verified','prepared':{'plan':cell.plan.to_dict()},
                'outputs':[{'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}]})
        service=SimpleNamespace(history=lambda:receipts,root=output/'generation',verified_output_paths=lambda receipt:[paths[receipt['job_id']]])
        plan,contract=prepared(output)
        for theme in ('light','dark'):
            apply_theme(app,theme)
            evaluation=TrainingEvaluationDialog(jobs,service,template);dialogs.append(evaluation)
            capture(evaluation,'evaluation_empty_'+theme)
            evaluation._use_template()
            capture(evaluation,'evaluation_template_'+theme)
            path=output/('evaluation-'+theme+'.json');digest=save_plan(path,session)
            evaluation._loaded((session,path,digest));evaluation.refresh_results();settled(evaluation)
            for index in (0,2):evaluation.items.topLevelItem(index).setSelected(True)
            evaluation.preview_selected();settled(evaluation)
            capture(evaluation,'evaluation_comparison_'+theme)
            evaluation.items.clearSelection();evaluation.items.topLevelItem(0).setSelected(True)
            evaluation.notes.setText('Personal observation retained until explicitly saved or discarded.')
            capture(evaluation,'evaluation_unsaved_observation_'+theme)
            evaluation.notes.setText('')
            evaluation.status.setText('A selected output changed. Refresh the verified results before comparing or saving an observation.')
            capture(evaluation,'evaluation_changed_output_'+theme)
            large=create_evaluation(template(),prompts=[f'Synthetic shape {i}' for i in range(8)],seeds=list(range(8)))
            large_path=output/('evaluation-batches-'+theme+'.json')
            evaluation._loaded((large,large_path,save_plan(large_path,large)))
            evaluation.batch.setCurrentIndex(1)
            capture(evaluation,'evaluation_bounded_batches_'+theme)
            evaluation.reject()
            checkpoint=TrainingCheckpointExportDialog(plan,contract,{'step':2,'epoch':1},
                SimpleNamespace(snapshot=lambda:({'resources':{}},'a'*64)),jobs)
            dialogs.append(checkpoint);capture(checkpoint,'checkpoint_export_'+theme,740,450);checkpoint.reject()
            run=TrainingRunDialog(plan,contract,jobs,object(),expected_registry='a'*64,service=Service())
            dialogs.append(run);run.trial_toggle.setChecked(True);run.trial_confirm.setChecked(True)
            capture(run,'measured_trial_'+theme,940,820);run.reject()
    finally:
        for dialog in dialogs:dialog.reject()
        jobs.shutdown(wait=True);app.processEvents()
    report=dict(build_test_evidence(ROOT,VERSION,Path(__file__)),scope='training-evaluation-synthetic-1080p',
        views=views,status='passed' if not any(row['issues'] for row in views) else 'needs_layout_review',
        source_provenance='Generated colored shapes, exact in-memory evaluation receipts and synthetic process service; no native execution')
    (output/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print(json.dumps({'status':report['status'],'views':len(views),'issues':{row['name']:row['issues'] for row in views if row['issues']}}))
    return 0 if report['status']=='passed' else 1


if __name__=='__main__':raise SystemExit(main())
