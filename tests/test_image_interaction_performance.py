from __future__ import annotations

from types import MethodType, SimpleNamespace
from unittest.mock import Mock

import pytest


@pytest.fixture
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize('surface',('editable','relationship','status','heading','empty_state'))
def test_tag_surface_construction_never_shows_temporary_windows(app,surface):
    from PySide6.QtCore import QEvent, QObject
    from PySide6.QtWidgets import QWidget
    from qt_app.tag_editor import TagChip, TagChipEditor
    from qt_app.components import PageHeader, EmptyStatePanel

    class WindowShows(QObject):
        def __init__(self):
            super().__init__()
            self.shown=[]

        def eventFilter(self,watched,event):
            if event.type()==QEvent.Show and isinstance(watched,QWidget) and watched.isWindow():
                self.shown.append((type(watched).__name__,watched.objectName()))
            return False

    # Observe synchronous Show events: checking topLevelWidgets only after the
    # constructor returns misses controls that have already been reparented.
    observer=WindowShows(); owner=QWidget(); app.installEventFilter(observer)
    try:
        for index in range(24):
            if surface=='heading':
                widget=PageHeader('Synthetic heading','Synthetic subtitle',parent=owner)
                assert not widget.subtitle.isHidden()
            elif surface=='empty_state':
                widget=EmptyStatePanel('Synthetic empty message','Synthetic title',parent=owner)
                assert not widget.title_label.isHidden()
            elif surface=='status':
                widget=TagChipEditor(owner,show_status=True)
                assert not widget.status.isHidden()
            else:
                widget=TagChip(
                    f'synthetic {index}',category_label='Synthetic',parent=owner,
                    editable=surface=='editable',
                    relationship_label='Related' if surface=='relationship' else '',
                )
                assert not widget.remove_button.isHidden()
            assert not widget.isVisible()
        assert observer.shown==[]
    finally:
        app.removeEventFilter(observer)
        owner.close(); owner.deleteLater()


def _ingest_harness(tmp_path):
    from qt_app.ingest_page import IngestPage
    from PySide6.QtCore import QObject

    class Page(QObject):
        def __init__(self,**values):
            super().__init__();self.__dict__.update(values)
    page=Page(
        state=SimpleNamespace(knowledge=object()),characters=object(),
        current_path=None,current_record=None,current_report=None,
        cards={},pool=SimpleNamespace(start=Mock()),
        _reopen_editor_after_inspection=False,_editor_queue=[],
        _editor_queue_index=0,_current_editor_preview=None,
        _inspection_complete=Mock(),_inspection_failed=Mock(),
        _run_data_editor=Mock(),_start_editor_queue=Mock(),
        _queue_responsive_layout=Mock(),_set_quick_review_count=Mock(),
        _set_summary_action=Mock(),update_summary=Mock(),populate_found=Mock(),
    )
    for name in (
        'review_panel','image_name','editor_hint','found','inline_suggestions',
        'additional_label','recommended_button','recommendation',
    ):
        setattr(page,name,Mock())
    page._editor_source_signature=IngestPage._editor_source_signature
    for name in (
        'select_image','_start_pending_image_inspection','_selected_image_inspected',
        '_selected_image_inspection_finished','_selected_image_inspection_failed','_editor_context_token',
        'open_data_editor','_image_editor_context_ready','_image_editor_context_failed',
    ):
        setattr(page,name,MethodType(getattr(IngestPage,name),page))
    return page


def test_rapid_ingest_selection_keeps_only_latest_read(app,tmp_path,monkeypatch):
    from qt_app import ingest_page as module

    page=_ingest_harness(tmp_path)
    images=[tmp_path/f'synthetic-{index}.png' for index in range(100)]
    for image in images:image.write_bytes(b'synthetic image')
    inspector=Mock()
    monkeypatch.setattr(module,'ImageEvidenceInspector',Mock(return_value=inspector))
    for image in images:page.select_image(str(image))
    assert page.pool.start.call_count==1
    first=page.pool.start.call_args.args[0]
    first.run()
    assert page.pool.start.call_count==2
    inspector.inspect.assert_not_called()
    latest=page.pool.start.call_args.args[0]
    assert page.pool.start.call_args.args[1]==1
    latest.run()
    inspector.inspect.assert_called_once_with(images[-1])
    assert page._inspection_complete.call_args.args[0]==str(images[-1])
    assert page._image_inspection_task is None


def test_ingest_cancel_after_record_load_skips_obsolete_metadata(app,tmp_path,monkeypatch):
    from qt_app import ingest_page as module

    page=_ingest_harness(tmp_path)
    first=tmp_path/'first.png'; latest=tmp_path/'latest.png'
    first.write_bytes(b'first'); latest.write_bytes(b'latest')
    record_factory=module.ImageRecord
    def load(path):
        record=record_factory(path)
        if path==first:page.select_image(str(latest))
        return record
    inspector=Mock()
    monkeypatch.setattr(module,'ImageRecord',load)
    monkeypatch.setattr(module,'ImageEvidenceInspector',Mock(return_value=inspector))
    page.select_image(str(first)); page.pool.start.call_args.args[0].run()
    inspector.inspect.assert_not_called()
    page.pool.start.call_args.args[0].run()
    inspector.inspect.assert_called_once_with(latest)


@pytest.mark.parametrize('change',('source','knowledge','selection'))
def test_ingest_discards_inspection_that_changed_before_delivery(app,tmp_path,monkeypatch,change):
    from qt_app import ingest_page as module

    page=_ingest_harness(tmp_path)
    image=tmp_path/'synthetic.png'; image.write_bytes(b'synthetic')
    def inspect(path):
        if change=='source':path.with_suffix('.txt').write_text('new source',encoding='utf-8')
        elif change=='knowledge':page.state.knowledge=object()
        else:page.select_image(str(image))
        return object()
    monkeypatch.setattr(module,'ImageEvidenceInspector',lambda **_:SimpleNamespace(inspect=inspect))
    page.select_image(str(image)); page.pool.start.call_args.args[0].run()
    page._inspection_complete.assert_not_called()
    assert page.pool.start.call_count==2


def test_ingest_prepares_editor_and_preview_off_thread_then_reuses_context(app,tmp_path,monkeypatch):
    from PySide6.QtGui import QImage
    from core import ImageRecord
    from qt_app import ingest_page as module

    page=_ingest_harness(tmp_path)
    image=tmp_path/'synthetic.png'; QImage(32,24,QImage.Format_RGB32).save(str(image))
    page.current_path=image; page.current_record=ImageRecord(image)
    page._editor_queue=[image]
    context=object(); prepare=Mock(return_value=context)
    monkeypatch.setattr(module,'prepare_image_data_editor_context',prepare)
    page.open_data_editor(); page.open_data_editor()
    prepare.assert_not_called(); page._run_data_editor.assert_not_called()
    assert page.pool.start.call_count==1
    page.pool.start.call_args.args[0].run()
    prepare.assert_called_once_with(page.state.knowledge,page.characters)
    app.processEvents()
    page._run_data_editor.assert_called_once_with(_context_envelope=[context])
    assert not page._current_editor_preview.isNull()
    page.open_data_editor()
    assert page.pool.start.call_count==1
    assert page._run_data_editor.call_count==2


@pytest.mark.parametrize('change',('source','knowledge','selection','shutdown'))
def test_ingest_editor_handoff_rejects_stale_context(app,tmp_path,monkeypatch,change):
    from PySide6.QtGui import QImage
    from core import ImageRecord
    from qt_app import ingest_page as module

    page=_ingest_harness(tmp_path)
    image=tmp_path/'synthetic.png'; QImage(32,24,QImage.Format_RGB32).save(str(image))
    page.current_path=image; page.current_record=ImageRecord(image); page._editor_queue=[image]
    def prepare(*_):
        if change=='source':image.with_suffix('.txt').write_text('new source',encoding='utf-8')
        elif change=='knowledge':page.state.knowledge=object()
        elif change=='selection':page.current_path=tmp_path/'another.png'
        else:page._shutdown_requested=True
        return object()
    monkeypatch.setattr(module,'prepare_image_data_editor_context',prepare)
    page.open_data_editor(); page.pool.start.call_args.args[0].run()
    page._run_data_editor.assert_not_called()
    assert getattr(page,'_prepared_editor_context',None) is None
    if change=='knowledge':
        app.processEvents()
        assert page.pool.start.call_count==2
        assert page._editor_context_request is not None


def test_ingest_editor_context_refreshes_after_knowledge_change(app,tmp_path,monkeypatch):
    from PySide6.QtGui import QImage
    from core import ImageRecord
    from qt_app import ingest_page as module

    page=_ingest_harness(tmp_path)
    image=tmp_path/'synthetic.png'; image.write_bytes(b'synthetic')
    page.current_path=image; page.current_record=ImageRecord(image); page._editor_queue=[image]
    page._current_editor_preview=QImage(32,24,QImage.Format_RGB32)
    page._prepared_editor_context=(page._editor_context_token(),object())
    page.state.knowledge=object()
    prepare=Mock(return_value=object())
    monkeypatch.setattr(module,'prepare_image_data_editor_context',prepare)
    page.open_data_editor(); page.pool.start.call_args.args[0].run()
    prepare.assert_called_once()
    app.processEvents()
    page._run_data_editor.assert_called_once_with(_context_envelope=[prepare.return_value])


def test_palette_preparation_resolves_each_category_once(tmp_path):
    from core import TagDatabase,TagRecord
    from qt_app.tag_editor import prepare_tag_palette_index

    knowledge=TagDatabase(tmp_path/'tags.json')
    knowledge.tags={str(index):TagRecord(id=str(index),display=f'Synthetic {index}',category='body')
                    for index in range(20_000)}
    knowledge._rebuild_lookup()
    categories=SimpleNamespace(
        path_ids=Mock(return_value=('appearance','body')),
        path_label=Mock(return_value='Appearance > Body'),
    )
    result=prepare_tag_palette_index(knowledge,categories)
    categories.path_ids.assert_called_once_with('body')
    categories.path_label.assert_called_once_with('body')
    assert len(result.ordered_entries)==20_000
    assert result.descendant_counts=={'appearance':20_000,'body':20_000}
    assert 'appearance > body' in result.ordered_entries[0][2]


def test_palette_preparation_preserves_sort_ties_and_ambiguous_identity_order(tmp_path):
    from core import TagDatabase,TagRecord
    from core.tag_collection import normalize_tag
    from core.tag_ordering import ORDER_GROUP_RANK
    from core.tag_palette_index import prepare_tag_palette_index

    knowledge=TagDatabase(tmp_path/'tags.json')
    records=[]
    for key,display,group,priority in (
        ('z','Same','scene',10),('a','SAME','scene',10),
        ('b','Zed','scene',20),('c','Alpha','other',100),
        ('u','Unknown','future group',0),
    ):
        record=TagRecord(id=key,display=display,aliases=['Shared','Duplicate','DUPLICATE'])
        record.ordering.group=group;record.ordering.priority=priority
        records.append(record)
    knowledge.tags={record.id:record for record in records}
    knowledge._rebuild_lookup()
    expected=tuple(sorted(records,key=lambda item:(
        ORDER_GROUP_RANK.get(item.ordering.group,99),-item.ordering.priority,item.display.casefold(),
    )))
    exact={}
    for record in expected:
        for name in knowledge.identity_names(record):
            exact.setdefault(normalize_tag(name),[]).append(record)
    actual=prepare_tag_palette_index(knowledge,None)
    assert actual.ordered_records==expected
    assert tuple(entry[0] for entry in actual.ordered_entries)==expected
    assert actual.exact_identity_index=={key:tuple(values) for key,values in exact.items()}
    assert actual.known_keys==frozenset(normalize_tag(record.display) for record in records)


@pytest.mark.parametrize('override',(None,'all','eligible'))
@pytest.mark.parametrize('view',(
    ('__all__',None,'','__all__','all'),
    ('__all__',None,'','__all__','clear'),
    ('__all__',None,'','__all__','conflicts'),
    ('appearance',None,'','__all__','all'),
    ('__all__','body','','__all__','all'),
    ('__all__',None,'beta','__all__','all'),
    ('__all__',None,'','__favorites__','all'),
    ('__all__',None,'','__recent__','all'),
))
def test_shared_palette_all_view_matches_general_filter_and_current_membership(view,override):
    from qt_app.tag_editor import TagPalette
    root,child,query,collection,mode=view
    values=('alpha','beta','gamma','delta')
    entries=tuple((SimpleNamespace(display=value),value,value,('appearance','body')
                   if index%2 else ('scene',)) for index,value in enumerate(values))
    palette=SimpleNamespace(
        knowledge=object(),shared_root_category=object(),
        _selected_root=lambda:root,_view_filter_state=lambda:view,
        child=SimpleNamespace(currentData=lambda:child),search=SimpleNamespace(text=lambda:query),
        main=SimpleNamespace(currentData=lambda:collection),
        availability=SimpleNamespace(currentData=lambda:mode),
        favorites=['beta'],recents=['delta','alpha'],
        _favorite_keys={'beta'},_recent_keys={'delta','alpha'},
        conflicts={'beta':['conflict'],'gamma':[]},present={'alpha'},
        _ordered_entries=entries,_ordered_records=tuple(row[0] for row in entries),
    )
    palette._matches_view_entry=MethodType(TagPalette._matches_view_entry,palette)
    for present in ({'alpha'},{'beta','delta'},set()):
        palette.present=present
        expected=[record for record,key,haystack,path_ids in entries
                  if (override is not None or key not in present)
                  and palette._matches_view_entry(key,haystack,path_ids,
                      bool(palette.conflicts.get(key)),ignore_conflict=override=='all',state=view)]
        if collection=='__recent__':
            expected.sort(key=lambda item:{'delta':0,'alpha':1}.get(item.display,9999))
        assert TagPalette._records(palette,override)==expected


@pytest.mark.parametrize('change',('return_to_same_path','source','knowledge'))
def test_obsolete_ingest_inspection_failure_does_not_replace_current_selection(app,tmp_path,change):
    page=_ingest_harness(tmp_path)
    path=tmp_path/'synthetic.png'; path.write_bytes(b'synthetic')
    page.select_image(str(path)); task=page.pool.start.call_args.args[0]
    task.signature=page._editor_source_signature(path)
    if change=='return_to_same_path':
        page.select_image(str(tmp_path/'another.png')); page.select_image(str(path))
    elif change=='source':path.with_suffix('.txt').write_text('changed',encoding='utf-8')
    else:page.state.knowledge=object()
    task.signals.failed.emit(str(path),'record: obsolete error')
    page._inspection_failed.assert_not_called()
    task.signals.finished.emit()
    assert page.pool.start.call_count==2


def test_new_tag_chip_applies_initial_state_once_and_keeps_accessible_status(app,monkeypatch):
    from qt_app.tag_editor import TagChip
    original=TagChip._apply_appearance; calls=[]
    def apply(chip):
        calls.append(chip); original(chip)
    monkeypatch.setattr(TagChip,'_apply_appearance',apply)
    chip=TagChip('synthetic tag',category_label='Appearance',
        state_indicator=('Review needed','#ffcc00','dashed','!'))
    try:
        assert calls==[chip]
        assert 'Application state: Review needed' in chip.accessibleName()
        assert chip.state_mark.text()=='!'
        chip.set_state_indicator('Review needed','#ffcc00','dashed','!')
        assert calls==[chip]
        chip.set_state_indicator('Confirmed','#00aa00','solid','✓')
        assert len(calls)==2 and 'Application state: Confirmed' in chip.accessibleName()
    finally:chip.close(); chip.deleteLater()


@pytest.mark.parametrize('phase',('record','evidence'))
def test_dataset_superseded_inspection_skips_remaining_phases(app,tmp_path,monkeypatch,phase):
    from qt_app import dataset_page as module
    path=tmp_path/'synthetic.png'; path.write_bytes(b'synthetic image')
    page=SimpleNamespace(
        current_path=None,inspector=Mock(),image_name=Mock(),cards={},tabs=Mock(),overview=Mock(),
        training_preview=Mock(),issue_details=Mock(),_record_inspection_generation=0,
        _record_inspection_task=None,pool=SimpleNamespace(start=Mock()),
        _record_inspection_loaded=Mock(),_record_inspection_failed=Mock(),
        _cancel_transient_inspection=Mock(),_queue_responsive_layout=Mock(),
        workflow_states=Mock(),state=SimpleNamespace(knowledge=None),
    )
    original=module.ImageRecord
    def load(target):
        record=original(target)
        if phase=='record':page._record_inspection_task.cancel()
        return record
    def inspect(_):
        page._record_inspection_task.cancel()
        return object()
    inspector=SimpleNamespace(inspect=Mock(side_effect=inspect))
    monkeypatch.setattr(module,'ImageRecord',load)
    monkeypatch.setattr(module,'ImageEvidenceInspector',lambda **_:inspector)
    module.DatasetPage.inspect_image(page,str(path))
    page.pool.start.call_args.args[0].run()
    page._record_inspection_loaded.assert_not_called()
    page.workflow_states.assess_record.assert_not_called()
    assert inspector.inspect.call_count==(1 if phase=='evidence' else 0)


@pytest.mark.parametrize('change',('selection','knowledge','source','shutdown'))
def test_obsolete_editor_preparation_error_does_not_open_warning(app,tmp_path,monkeypatch,change):
    from core import ImageRecord
    from qt_app import ingest_page as module
    page=_ingest_harness(tmp_path)
    path=tmp_path/'synthetic.png'; path.write_bytes(b'synthetic')
    page.current_path=path; page.current_record=ImageRecord(path); page._editor_queue=[path]
    warning=Mock(); monkeypatch.setattr(module.QMessageBox,'warning',warning)
    def fail(*_):
        if change=='selection':page.current_path=tmp_path/'another.png'
        elif change=='knowledge':page.state.knowledge=object()
        elif change=='source':path.with_suffix('.txt').write_text('changed',encoding='utf-8')
        else:page._shutdown_requested=True
        raise RuntimeError('Obsolete preparation error')
    monkeypatch.setattr(module,'prepare_image_data_editor_context',fail)
    page.open_data_editor(); page.pool.start.call_args.args[0].run()
    warning.assert_not_called()


@pytest.mark.parametrize('action',('create','edit'))
@pytest.mark.parametrize('outcome',('ready','cancelled','source_closed','superseded'))
def test_first_tag_editor_open_waits_without_losing_image_context(app,action,outcome):
    from PySide6.QtWidgets import QDialog
    from qt_app.main_window import TagManagerWindow as MainWindow

    source=QDialog(); source.show(); app.processEvents()
    class WindowHarness(SimpleNamespace):
        """User-defined namespace keeps bound Qt signal receivers weak-referenceable."""

    window=WindowHarness(
        _ensure_page=Mock(),_knowledge_page_preparation=object(),
        navigation=SimpleNamespace(currentRow=lambda:2),
    )
    for name in (
        'create_system_tag','edit_system_tag','_wait_for_knowledge_editor',
        '_finish_knowledge_editor_wait','_resume_knowledge_editor_action',
        '_materialize_prepared_knowledge_page',
    ):
        setattr(window,name,MethodType(getattr(MainWindow,name),window))
    try:
        getattr(window,f'{action}_system_tag')('synthetic tag',source)
        progress=window._pending_knowledge_editor_progress
        assert progress.isVisible()
        assert not hasattr(window,'knowledge_page')
        if outcome=='cancelled':window._finish_knowledge_editor_wait()
        elif outcome=='source_closed':source.close()
        page=SimpleNamespace(
            allow_external_knowledge_action=Mock(return_value=True),
            create_tag_from_image=Mock(),_open_tag_details=Mock(),
        )
        window.knowledge_page=page
        window._materialize_prepared_knowledge_page()
        if outcome=='superseded':getattr(window,f'{action}_system_tag')('latest request',source)
        app.processEvents()
        method=page.create_tag_from_image if action=='create' else page._open_tag_details
        if outcome=='ready':method.assert_called_once_with('synthetic tag',source)
        elif outcome=='superseded':method.assert_called_once_with('latest request',source)
        else:method.assert_not_called()
        assert window._pending_knowledge_editor_progress is None
    finally:
        window._finish_knowledge_editor_wait(); source.close(); app.processEvents()


def test_populated_editor_opens_with_one_refresh_and_reuses_shared_authority(app,tmp_path,monkeypatch):
    from time import perf_counter
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QDialog
    from core import CharacterDatabase,ImageRecord,TagDatabase,TagRecord
    from qt_app import image_data_editor as module

    monkeypatch.setattr(module,'CATEGORIES_PATH',tmp_path/'categories.json')
    knowledge=TagDatabase(tmp_path/'tags.json')
    knowledge.tags={f'synthetic_{index:05d}':TagRecord(
        id=f'synthetic_{index:05d}',display=f'synthetic tag {index:05d}',category='appearance_body',
    ) for index in range(20_000)}
    knowledge._rebuild_lookup()
    characters=CharacterDatabase(tmp_path/'characters'); characters.load()
    image=tmp_path/'synthetic.png'; image.write_bytes(b'synthetic image')
    record=ImageRecord(image)
    record.annotation.sdxl_tags=[f'synthetic tag {index:05d}' for index in range(56)]
    record.annotation.tag_identities={
        f'synthetic tag {index:05d}':f'synthetic_{index:05d}' for index in range(56)
    }
    record.annotation.source['candidate_findings']=[
        {'kind':'tag','value':f'synthetic tag {index:05d}','sources':['Synthetic evidence']}
        for index in range(56,63)
    ]
    context=module.prepare_image_data_editor_context(knowledge,characters)
    knowledge._app_tag_semantic_service=context.related_tag_service.semantic_relationships
    original_refresh=module.ImageDataEditor._refresh_tag_lists
    calls=[]
    def refresh(editor,**kwargs):
        calls.append(1)
        return original_refresh(editor,**kwargs)
    monkeypatch.setattr(module.ImageDataEditor,'_refresh_tag_lists',refresh)
    pending_refreshes=[]
    original_pending=module.ImageDataEditor._refresh_pending_tag_surface
    def refresh_pending(editor,*args,**kwargs):
        pending_refreshes.append(1)
        return original_pending(editor,*args,**kwargs)
    monkeypatch.setattr(module.ImageDataEditor,'_refresh_pending_tag_surface',refresh_pending)
    character_refreshes=[]
    original_character=module.ImageDataEditor._refresh_character_view
    def refresh_character(editor):
        character_refreshes.append(1)
        return original_character(editor)
    monkeypatch.setattr(module.ImageDataEditor,'_refresh_character_view',refresh_character)
    # Exclude garbage retained by previously collected Qt test fixtures.
    import gc
    gc.collect()
    started=perf_counter()
    editor=module.ImageDataEditor(
        record,knowledge=knowledge,characters=characters,allow_ai=False,
        prepared_context=context,preview_image=QImage(32,24,QImage.Format_RGB32),
    )
    elapsed=perf_counter()-started
    try:
        assert len(calls)==1
        assert len(pending_refreshes)==1
        assert len(character_refreshes)==1
        assert len(editor.tag_chips._chips)==56
        assert len(editor.pending_tag_chips._chips)==7
        assert len(editor.tag_palette._buttons)==80
        assert elapsed<0.25
        # A nested save must reuse the app's canonical semantic authority.
        service=Mock(wraps=module.RelatedTagSuggestionService)
        monkeypatch.setattr(module,'RelatedTagSuggestionService',service)
        selected='synthetic tag 00056'
        editor.pending_tag_chips.select_values((selected,))
        pending_refreshes.clear()
        palette_records=Mock(wraps=editor.tag_palette._records)
        monkeypatch.setattr(editor.tag_palette,'_records',palette_records)
        editor.refresh_system_knowledge()
        assert palette_records.call_count==1
        assert len(pending_refreshes)==1
        assert editor.pending_tag_chips.selected_values()==(selected,)
        assert len(editor.pending_tag_chips._chips)==7
        # Ordinary evidence refresh uses the same final render and preserves
        # selection without briefly replacing it with an intermediate list.
        pending_refreshes.clear()
        editor._refresh_suggestions()
        assert len(pending_refreshes)==1
        assert editor.pending_tag_chips.selected_values()==(selected,)
        assert len(editor.pending_tag_chips._chips)==7
        assert service.call_count==1
        assert service.call_args.kwargs['semantic_relationships'] is knowledge._app_tag_semantic_service
        record.annotation.source['candidate_findings'].append({
            'kind':'tag','value':'synthetic tag 00063','sources':['Synthetic evidence'],
        })
        from core.related_tag_suggestions import RelatedTagSuggestion
        editor.related_tag_suggestions=(RelatedTagSuggestion(
            tag_id='synthetic_00064',display='synthetic tag 00064',
            supporting_tag_id='synthetic_00000',supporting_display='synthetic tag 00000',
            path_ids=('synthetic_00000','synthetic_00064'),
            path_displays=('synthetic tag 00000','synthetic tag 00064'),
            relation_kinds=('implies',),
        ),)
        editor._related_suggestion_count=1
        editor._visible_related_tag_count=1
        editor._refresh_pending_tag_surface()
        assert {item.tag_id for item in editor._related_review_rows.values()}=={'synthetic_00064'}
        editor.review_tag_more_button.show()
        monkeypatch.setattr(editor._related_tag_service,'suggest',Mock(
            side_effect=RuntimeError('synthetic related-suggestion failure')))
        pending_refreshes.clear()
        with pytest.raises(RuntimeError,match='synthetic related-suggestion failure'):
            editor._refresh_suggestions()
        assert len(pending_refreshes)==1
        assert len(editor.pending_tag_chips._chips)==8
        assert not editor._related_review_rows
        assert not editor.related_tag_suggestions
        assert editor._related_suggestion_count==editor._visible_related_tag_count==0
        assert editor.review_tag_more_button.isHidden()
        assert not editor._selected_related_suggestions()
        assert editor.pending_tag_chips.selected_values()==(selected,)
        assert record.annotation.sdxl_tags==editor.original_tags
    finally:
        QDialog.done(editor,QDialog.Rejected); app.processEvents()


def test_dataset_issue_refresh_keeps_retired_groups_owned(app):
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QWidget,QVBoxLayout,QLabel,QPushButton
    from shiboken6 import getCppPointer,isValid
    from qt_app.dataset_page import DatasetPage
    host=QWidget(); layout=QVBoxLayout(host)
    page=SimpleNamespace(issue_actions=host,issue_actions_layout=layout,
        issue_action_summary=QLabel(host),review_all_issues_button=QPushButton(host),
        _issue_action_rows=[],_issue_action_buttons=[],_run_issue_action=Mock())
    actions=[dict(group=f'Group {i}',title=f'Synthetic issue {i}',action_id='edit_image_data') for i in range(3)]
    DatasetPage._render_issue_actions(page,actions); host.show(); app.processEvents()
    top_levels={getCppPointer(widget)[0] for widget in app.topLevelWidgets()}
    try:
        retired=[]
        for _ in range(8):
            old=list(page._issue_action_rows); retired.extend(old)
            DatasetPage._render_issue_actions(page,actions)
            assert all(row.parentWidget() is host and row.isHidden() and not row.isEnabled() for row in old)
            assert {getCppPointer(widget)[0] for widget in app.topLevelWidgets()}<=top_levels
            assert layout.count()==3
        page._issue_action_buttons[0].click()
        page._run_issue_action.assert_called_once_with('edit_image_data')
        DatasetPage._render_issue_actions(page,[])
        assert layout.count()==0 and host.isHidden()
        app.sendPostedEvents(None,QEvent.DeferredDelete)
        assert all(not isValid(row) for row in retired)
    finally:host.close(); host.deleteLater()


def test_inline_character_editor_retirement_preserves_ownership(app):
    from PySide6.QtWidgets import QWidget,QVBoxLayout
    from qt_app.knowledge_page import KnowledgePage
    host=QWidget(); layout=QVBoxLayout(host); editor=QWidget(host)
    editor.flush_pending=Mock(return_value=True); editor.dispose=Mock()
    layout.addWidget(editor); host.show(); app.processEvents()
    page=SimpleNamespace(tag_identity_inline_editor=editor,
        _tag_identity_inline_key=('Characters','synthetic'),tag_identity_inline_layout=layout)
    try:
        editor.flush_pending.return_value=False
        assert KnowledgePage._set_tag_identity_inline_editor(page,None) is False
        assert page.tag_identity_inline_editor is editor and editor.isVisible()
        editor.dispose.assert_not_called()
        editor.flush_pending.return_value=True
        assert KnowledgePage._set_tag_identity_inline_editor(page,None)
        assert editor.parentWidget() is host and not editor.isWindow()
        assert editor.isHidden() and not editor.isEnabled()
        editor.dispose.assert_called_once_with()
        assert page.tag_identity_inline_editor is None and layout.count()==0
    finally:host.close(); host.deleteLater()


def test_chip_optional_controls_preserve_state_and_removal_when_needed(app,qt_test_scope):
    from PySide6.QtWidgets import QLabel,QPushButton
    from qt_app.tag_editor import TagChip

    choice=TagChip("available value",category_label="Category",editable=False,selectable=True)
    assert choice.findChild(QPushButton,"tagChipRemove") is None
    assert choice.findChild(QLabel,"tagChipStateMark") is None
    choice.set_state_indicator("Needs review","#D99B20","dashed","!")
    mark=choice.state_mark
    assert mark.parentWidget() is choice.inner
    assert mark.text()=="!" and not mark.isHidden()
    assert "Needs review" in choice.accessibleName()
    choice.set_state_indicator()
    assert mark.isHidden() and mark.text()==""
    choice.set_state_indicator("Conflict","#D99B20","solid","?")
    assert choice.state_mark is mark and mark.text()=="?"
    assert choice.inner.layout().itemAt(0).widget() is mark

    # Existing callers can request the inactive control without making it visible.
    hidden=choice.remove_button
    assert hidden is choice.remove_button and hidden.isHidden()
    assert hidden.parentWidget() is choice.inner
    assert hidden.accessibleName()=="Remove SDXL Tag available value"

    editable=TagChip("confirmed value",category_label="Category")
    removed=[];editable.remove_requested.connect(removed.append)
    button=editable.findChild(QPushButton,"tagChipRemove")
    assert button is editable.remove_button and not button.isHidden()
    button.click()
    assert removed==["confirmed value"]
