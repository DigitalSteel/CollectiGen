"""Remaining selector operation states over explicit memory-only backends."""
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import re

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog

from test_learning_model_selector_guards_ui import actor, Reading
from test_learning_focused_help_ui import library, capture

PHASES=['preferences','managed_preview','managed_registration','import_choice']
THEMES=['dark','light']


@contextmanager
def operation(scope,tmp,monkeypatch,phase,theme):
    managed=phase in {'managed_preview','managed_registration'}
    with actor(scope,tmp,monkeypatch,'import' if phase=='import_choice' else 'ordinary',theme,
               role='tagger' if managed else 'checkpoint') as o:
        d=o.d;b=SimpleNamespace(fail=False,inspections=0,registrations=0)
        original_snapshot=o.registry.snapshot
        def snapshot():
            if b.fail and phase=='import_choice':raise ValueError('Synthetic recorded-choice check failed')
            return original_snapshot()
        o.registry.snapshot=snapshot
        original_save=d.service.save_preferences
        def save(*args,**kwargs):
            if b.fail:raise ValueError('Synthetic preference save failed')
            return original_save(*args,**kwargs)
        d.service.save_preferences=save
        if managed:
            pack=tmp/'synthetic'/'installed-tagger-pack'
            identity='pack-sha256:'+'c'*64
            inspected=SimpleNamespace(path=pack,resource_id=identity,size=64*1024*1024,
                identity={'model_id':'synthetic-tagger','files':[{'path':'synthetic-only.weights'}]})
            def inspect(model_id,**options):
                assert model_id=='synthetic-tagger'
                if b.fail:raise ValueError('Synthetic installed-pack preview failed')
                b.inspections+=1
                options['progress'](16*1024*1024,64*1024*1024,'Synthetic installed-pack bytes')
                return inspected
            source=SimpleNamespace(choices=lambda role:(('synthetic-tagger','Synthetic installed tagger','tagger','SDXL'),),
                target=lambda model_id:pack,inspect=inspect)
            d.component_source=source;d.service.component_source=source
            d.managed_models.addItem('Synthetic installed tagger (Tagger)','synthetic-tagger')
            for widget in (d.managed_models,d.preview_pack_button,d.register_pack_button):widget.show()
            def register(value,**options):
                assert value is inspected and options['expected_registry']==o.state.revision
                if b.fail:raise ValueError('Synthetic managed identity registration failed')
                b.registrations+=1;o.state.revision='registered-'+str(b.registrations)
                o.state.data['resources'][identity]={'identity':{'kind':'managed_model_pack','model_id':'synthetic-tagger'},
                    'declarations':[{'role':'tagger','family':'SDXL'}],'locations':[{'path':str(pack)}]}
                o.state.project_rows=(*o.state.project_rows,replace(o.rows[0],resource_id=identity,
                    display_name='Registered synthetic tagger',default_name='Registered synthetic tagger',locations=(str(pack),)))
                options['progress'](64*1024*1024,64*1024*1024,'Synthetic registered identity')
                return identity
            o.registry.register_managed_pack=register
            project=d.service.project
            def projected(**options):
                rows,revision=project(**options);query=options.get('query','').casefold()
                return tuple(row for row in rows if not query or query in (row.resource_id+' '+row.display_name).casefold()),revision
            d.service.project=projected
            d._update_actions();scope.settle(2)
            if phase=='managed_registration':
                QTest.mouseClick(d.preview_pack_button,Qt.LeftButton);assert d._task is not None
                d._task.deliver();assert d.register_pack_button.isEnabled() and b.inspections==1
            button=d.preview_pack_button if phase=='managed_preview' else d.register_pack_button
            b.pack_id=identity
        elif phase=='preferences':
            d.display_name.selectAll();QTest.keyClicks(d.display_name,'Preferred synthetic model')
            button=d.save_preferences_button
        else:button=d.use_button
        accepted=[]
        d.accepted.connect(lambda:accepted.append((d.selected_resource_id,d.selected_role,d.selected_family,d.selected_path)))
        o.backend=b;o.button=button;o.accepted=accepted;o.phase=phase
        scope.settle(2);assert button.isVisible() and button.isEnabled()
        yield o


def start(o):
    QTest.mouseClick(o.button,Qt.LeftButton);assert o.d._task is not None
    return o.d._task


def counts(o):return o.state.saves,o.backend.registrations,o.state.records


def full_status(scope,o,group,name):
    footer=o.d._window_status_footer
    if footer.details_button.isVisible() and not footer.details_button.isChecked():
        QTest.mouseClick(footer.details_button,Qt.LeftButton);scope.settle(2)
    capture(o.d,group,name)
    if footer.details_button.isChecked():QTest.mouseClick(footer.details_button,Qt.LeftButton)


def assert_completion(o):
    d=o.d
    if o.phase=='preferences':
        assert o.state.saves==1 and d._current_row().display_name=='Preferred synthetic model'
        assert not d._preference_drafts and not o.accepted
    elif o.phase=='managed_preview':
        assert d._pack_preview is not None and d.register_pack_button.isEnabled()
        assert o.backend.inspections>=1 and counts(o)==(0,0,0) and not o.accepted
    elif o.phase=='managed_registration':
        assert o.backend.registrations==1 and any(row.resource_id==o.backend.pack_id for row in d._rows)
        assert d._pack_preview is None and not d.register_pack_button.isEnabled() and not o.accepted
    else:
        assert d.result()==QDialog.Accepted and o.accepted==[(o.rows[0].resource_id,o.rows[0].role,o.rows[0].family,o.rows[0].locations[0])]
        assert counts(o)==(0,0,0) and not getattr(d,'_selector_operation_outcomes',())
    if o.phase!='import_choice':assert d.selected_resource_id=='' and d.isVisible()
    assert d._task is None and d._window_job_progress.task is None
    assert not d._window_job_progress.timer.isActive()


@pytest.mark.parametrize('phase',PHASES)
@pytest.mark.parametrize('theme',THEMES)
def test_operation_delay_feedback_and_visible_control_completion(qt_test_scope,tmp_path,monkeypatch,library,phase,theme):
    with operation(qt_test_scope,tmp_path,monkeypatch,phase,theme) as o:
        task=start(o);d=o.d;binding=d._window_job_progress
        assert binding.activity.active and 'Total not yet known' in binding.bar.format()
        before=binding.activity._phase;QTest.qWait(1100);binding.refresh()
        elapsed=re.search(r'Elapsed (\d+)s',binding.bar.accessibleDescription());assert elapsed and int(elapsed.group(1))>=1
        if binding.activity._motion_enabled():assert binding.activity._phase!=before
        QTest.mouseClick(d.help_button,Qt.LeftButton);help_dialog=d.help_button._help_dialog
        assert help_dialog.isVisible() and d._task is task
        help_dialog.close();qt_test_scope.settle(2)
        group=f'{theme}-{phase}-delay';capture(d,group,'01_waiting_unknown_total')
        if phase in {'managed_preview','managed_registration'}:
            task.job.current,task.job.total,task.job.message=16,64,'Synthetic installed-pack bytes:16 of64MiB'
            binding.refresh();qt_test_scope.settle(2)
            assert binding.bar.value()==16 and binding.bar.maximum()==64 and not binding.activity.active
            assert 'MiB' in binding.bar.toolTip()
            capture(d,group,'02_measured_progress')
        task.deliver();qt_test_scope.settle(2);assert_completion(o)
        if phase!='import_choice':full_status(qt_test_scope,o,group,'03_completed')


@pytest.mark.parametrize('phase',PHASES)
@pytest.mark.parametrize('theme',THEMES)
def test_operation_reading_refusal_precedes_intent_and_holds_return_without_replay(qt_test_scope,tmp_path,monkeypatch,library,phase,theme):
    with operation(qt_test_scope,tmp_path,monkeypatch,phase,theme) as o:
        d=o.d;reading=Reading(d);reading.show();before=len(o.state.task_list)
        QTest.mouseClick(o.button,Qt.LeftButton)
        assert d._task is None and len(o.state.task_list)==before and counts(o)==(0,0,0)
        reading.refuse=False;reading.close();task=start(o)
        reading=Reading(d);reading.show();task.deliver()
        assert d._task is None and not o.accepted and d.selected_resource_id=='' and d._selector_ui_held
        if phase=='preferences':assert counts(o)==(1,0,0)
        elif phase=='managed_registration':assert counts(o)==(0,1,0)
        else:assert counts(o)==(0,0,0)
        if phase=='managed_preview':assert 'Verify Installed Pack' in d.status.text()
        if phase=='import_choice':assert 'Use File Choice in Import' in d.status.text()
        if phase in {'preferences','managed_registration'}:assert 'Reload' in d.status.text() and 'Use Model' not in d.status.text()
        reading.refuse=False;reading.close();qt_test_scope.settle(2)
        full_status(qt_test_scope,o,f'{theme}-{phase}-reading','01_return_held')
        if phase=='import_choice':
            before=len(o.state.task_list);QTest.mouseClick(o.button,Qt.LeftButton)
            assert len(o.state.task_list)==before;assert_completion(o)
        else:
            QTest.mouseClick(d.reload_button,Qt.LeftButton)
            if phase=='managed_preview':start(o).deliver()
            assert_completion(o)
            if phase=='managed_registration':
                assert 'preview expired' in d.status.text()
                full_status(qt_test_scope,o,f'{theme}-{phase}-reading','02_catalog_refreshed')


@pytest.mark.parametrize('phase',PHASES)
@pytest.mark.parametrize('theme',THEMES)
def test_operation_failure_is_explicit_and_retry_keeps_exact_authority(qt_test_scope,tmp_path,monkeypatch,library,phase,theme):
    with operation(qt_test_scope,tmp_path,monkeypatch,phase,theme) as o:
        o.backend.fail=True;task=start(o);task.deliver();qt_test_scope.settle(2)
        assert o.d.isVisible() and o.d._task is None and o.d.selected_resource_id=='' and not o.accepted
        assert 'Synthetic' in o.d.status.text() and 'failed' in o.d.status.text() and counts(o)==(0,0,0)
        assert not o.d._window_job_progress.timer.isActive() and o.button.isEnabled()
        full_status(qt_test_scope,o,f'{theme}-{phase}-failure','01_failure_retry')
        o.backend.fail=False;start(o).deliver();qt_test_scope.settle(2);assert_completion(o)


@pytest.mark.parametrize('phase',PHASES)
@pytest.mark.parametrize('theme',THEMES)
def test_operation_stop_preserves_returned_effects_without_automatic_retry(qt_test_scope,tmp_path,monkeypatch,library,phase,theme):
    with operation(qt_test_scope,tmp_path,monkeypatch,phase,theme) as o:
        d=o.d;task=start(o);reading=Reading(d);reading.show()
        QTest.mouseClick(d.stop_work_button,Qt.LeftButton);assert not o.state.cancelled
        reading.refuse=False;reading.close();QTest.mouseClick(d.stop_work_button,Qt.LeftButton)
        assert o.state.cancelled==[task.job_id] and d._task is task and not d._closing
        capture(d,f'{theme}-{phase}-stop','01_stopping')
        task.deliver();qt_test_scope.settle(2)
        assert d._task is None and d.isVisible() and not o.accepted and d.selected_resource_id==''
        assert not d._window_job_progress.timer.isActive()
        if phase in {'preferences','managed_registration'}:
            assert d._selector_ui_held and not d.use_button.isEnabled() and not d.save_preferences_button.isEnabled()
        if phase=='preferences':assert not d.preference_notice.isVisible() and not d.discard_preferences_button.isVisible()
        if phase=='managed_registration':assert not d.register_pack_button.isEnabled()
        if phase=='preferences':assert counts(o)==(1,0,0) and 'already saved' in d.status.text()
        elif phase=='managed_registration':assert counts(o)==(0,1,0) and 'already registered' in d.status.text()
        else:assert counts(o)==(0,0,0)
        full_status(qt_test_scope,o,f'{theme}-{phase}-stop','02_return_retained')
        before=counts(o)
        if phase in {'preferences','managed_registration'}:
            QTest.mouseClick(d.reload_button,Qt.LeftButton)
            assert counts(o)==before
        else:start(o).deliver()
        assert_completion(o)


def test_new_current_pack_preview_survives_reload_after_retained_registration(qt_test_scope,tmp_path,monkeypatch,library):
    with operation(qt_test_scope,tmp_path,monkeypatch,'managed_registration','dark') as o:
        task=start(o);QTest.mouseClick(o.d.stop_work_button,Qt.LeftButton);task.deliver()
        QTest.mouseClick(o.d.reload_button,Qt.LeftButton)
        assert o.d._pack_preview is None and o.backend.registrations==1
        QTest.mouseClick(o.d.preview_pack_button,Qt.LeftButton);o.d._task.deliver()
        current=o.d._pack_preview;assert current[1]==o.state.revision and o.d.register_pack_button.isEnabled()
        QTest.mouseClick(o.d.reload_button,Qt.LeftButton)
        assert o.d._pack_preview is current and o.d.register_pack_button.isEnabled()
        assert o.backend.registrations==1 and o.backend.inspections==2 and counts(o)==(0,1,0)
