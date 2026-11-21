"""Four-guide source/editorial checks;no owning operations or live profile."""
from pathlib import Path
from copy import deepcopy
from contextlib import contextmanager
import importlib,json,hashlib,os
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton
from test_learning_focused_help_ui import library,wait_for,capture

CONTEXTS=('training-plan-review','automation-value-review','source-write-review','ingest-import-review')
MANIFEST=Path('docs/LEARNING_REVIEW_GUIDES_EDITORIAL.json')
OWNERS={'training-plan-review':('test_learning_training_review_batch_ui','permission'),
        'automation-value-review':('test_learning_legacy_value_review_batch_ui','compatibility'),
        'source-write-review':('test_learning_source_write_review_batch_ui','correction-plan'),
        'ingest-import-review':('test_learning_ingest_import_review_ui','import')}

def articles():return {t['topic_id']:t for t in json.loads(Path('resources/learning/bundled_topics.json').read_bytes())['topics']}

@pytest.mark.parametrize('context',CONTEXTS)
def test_review_guide_source_boundary_is_honest(context):
    from test_learning_bundled_topics import _assert_source_boundary
    _assert_source_boundary(articles()['learning:'+context])

@pytest.mark.parametrize('context',CONTEXTS)
def test_editorial_body_keeps_its_decision_and_recovery_meaning(context):
    from qt_app.help_content import SECTION_HELP
    record=json.loads(MANIFEST.read_bytes())['topics']['learning:'+context];article=articles()['learning:'+context]
    assert article['body']==record['body']==SECTION_HELP[context]
    assert hashlib.sha256(record['body'].encode()).hexdigest()==record['body_sha256']
    assert all(phrase in record['body'] for phrase in record['required_phrases'])
    assert 'Source and Review' in record['body'] and 'source-based instructions' in record['body']
    for developer_text in ['synthetic','Root/Reader','source component qualification','independent novice understanding','unexecuted']:
        assert developer_text.casefold() not in record['body'].casefold()

@pytest.mark.parametrize('field',['body','source','applicability','reviewer'])
def test_editorial_source_boundary_rejects_drift(field):
    from test_learning_bundled_topics import _assert_source_boundary
    article=deepcopy(articles()['learning:training-plan-review'])
    article[field]=[['Installed package','verified']] if field=='applicability' else 'Synthetic unreviewed claim'
    with pytest.raises(AssertionError):_assert_source_boundary(article)

def test_editorial_revision_preserves_existing_reading_state(tmp_path):
    from core.learning_library import LearningLibrary,parse_cohort,bundled_cohort
    from core.paths import USER_DATA_DIR
    assert tmp_path.resolve().is_relative_to(Path.cwd().resolve()) and USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    manifest=json.loads(MANIFEST.read_bytes());old_envelope=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());old_envelope['revision']=manifest['previous_cohort_revision']
    old_envelope['topics']=[deepcopy(manifest['topics'][a['topic_id']]['previous_article']) if a['topic_id'] in manifest['topics'] else a for a in old_envelope['topics']]
    old=LearningLibrary(tmp_path/'explicit-reading',parse_cohort(json.dumps(old_envelope).encode()))
    for context in CONTEXTS:
        identity='learning:'+context;old.save_note(identity,'Synthetic H6 note for '+context);old.bookmark(identity,'1');old.record_read(identity,'1')
    bookmarks=old.bookmarks();history=old.history();generation=old.generation
    current=LearningLibrary(tmp_path/'explicit-reading',bundled_cohort())
    assert current.bookmarks()==bookmarks and current.history()==history and current.generation==generation
    for context in CONTEXTS:
        identity='learning:'+context
        assert current.note(identity)=='Synthetic H6 note for '+context
        assert current.find(identity,'2').topic.body==manifest['topics'][identity]['body']
        assert current.find(identity,'1') is None # Do not silently relabel inactive exact-revision reading.

def scroll(browser,host,group,prefix):
    QTest.keyClick(browser,Qt.Key_Home,Qt.ControlModifier);bar=browser.verticalScrollBar();n=0
    while True:
        capture(host,group,f'{prefix}_{n:02d}');n+=1
        if bar.value()==bar.maximum():break
        bar.setValue(min(bar.maximum(),bar.value()+max(1,bar.pageStep()-24)));QTest.qWait(15)

@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('context',CONTEXTS)
def test_editorial_guide_and_source_panel_return_to_unchanged_owner(qt_test_scope,tmp_path,monkeypatch,library,context,theme):
    module_name,role=OWNERS[context];owner=importlib.import_module(module_name)
    with owner.actor(qt_test_scope,tmp_path,monkeypatch,role,theme) as o:
        d=o.d;before=owner.state(o);group=theme+'-editorial-'+context
        QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
        assert guide.windowTitle()==d.windowTitle()+' Help'
        scroll(guide.guide,guide,group,'01_help')
        QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
        wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
        lib=library[1][-1];reader=lib._reader
        assert lib._current.topic.topic_id=='learning:'+context and lib._current.topic.revision=='2'
        assert 'Installed compatibility unverified' in reader.evidence_status.text()
        scroll(reader.guide,reader,group,'02_reader')
        QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'source-based instructions');QTest.keyClick(reader.find_text,Qt.Key_Return)
        assert reader.guide.textCursor().hasSelection();reader.close()
        QTest.mouseClick(lib.details_button,Qt.LeftButton);assert lib.guide_details.isVisible()
        record=json.loads(MANIFEST.read_bytes())['topics']['learning:'+context];text=lib.guide_details.toPlainText()
        assert all(x in text for x in [record['author'],record['reviewer'],record['license'],record['as_of'],record['source'],'CollectiGen source'])
        assert 'Installed compatibility unverified' in lib.source.text()
        scroll(lib.guide_details,lib,group,'03_source_and_review')
        lib.close();guide.close();assert owner.state(o)==before and not o.calls
