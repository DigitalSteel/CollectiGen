"""Source-boundary content and shared reading components; no owning operations."""
from pathlib import Path
from copy import deepcopy
import hashlib,json,os
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox,QLineEdit,QPushButton,QVBoxLayout
from qt_app.components import ContextHelpButton
from qt_app.modal_feedback import FeedbackEnabledDialog
from test_learning_focused_help_ui import library,wait_for,capture

MANIFEST=Path('docs/LEARNING_BOUNDARY_REPAIRS.json')
RECORDS=json.loads(MANIFEST.read_bytes())['records']

def envelope():return json.loads(Path('resources/learning/bundled_topics.json').read_bytes())

@pytest.mark.parametrize('identity',sorted(RECORDS))
def test_repaired_boundary_preserves_task_body_and_metadata(identity):
    from qt_app.help_content import SECTION_HELP
    from test_learning_bundled_topics import _assert_source_boundary
    article=next(a for a in envelope()['topics'] if a['topic_id']==identity);record=RECORDS[identity]
    assert article['body']==SECTION_HELP[record['context']]
    assert article['body'].endswith(record['addition']) and article['revision']==record['revision']
    assert hashlib.sha256(article['body'].encode()).hexdigest()==record['body_sha256']
    assert hashlib.sha256(article['body'][:-len(record['addition'])].encode()).hexdigest()==record['previous_body_sha256']
    assert all(article[key]==value for key,value in record['metadata'].items())
    _assert_source_boundary(article)

@pytest.mark.parametrize('identity',sorted(RECORDS))
@pytest.mark.parametrize('mutation',['date','qualification','native','package','authority','placement','metadata'])
def test_repaired_boundary_rejects_lost_limits(identity,mutation):
    from test_learning_bundled_topics import _assert_source_boundary
    article=deepcopy(next(a for a in envelope()['topics'] if a['topic_id']==identity));record=RECORDS[identity]
    if mutation=='date':article['body']=article['body'].replace(record['metadata']['as_of'],'1900-01-01')
    elif mutation=='qualification':article['body']=article['body'].replace('remain unqualified','are qualified')
    elif mutation=='native':article['body']=article['body'].replace('Native execution','Verified runtime')
    elif mutation=='package':article['body']=article['body'].replace('installed-package behavior','installed-feature behavior')
    elif mutation=='authority':article['body']=article['body'].replace('Reading guidance changes no Image Knowledge','Reading grants image-write authority')
    elif mutation=='placement':
        article['body']=article['body'].replace(record['addition'],'')+'\n## Unrelated task\n\n'+record['addition'].split('This guide describes',1)[1]
    else:article['as_of']='1900-01-01'
    with pytest.raises(AssertionError):_assert_source_boundary(article)

def test_boundary_revisions_preserve_exact_reading_state(tmp_path):
    from core.learning_library import LearningLibrary,parse_cohort,bundled_cohort
    from core.paths import USER_DATA_DIR
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert tmp_path.resolve().is_relative_to(Path.cwd().resolve())
    previous=envelope();previous['revision']=json.loads(MANIFEST.read_bytes())['previous_cohort_revision']
    for article in previous['topics']:
        if article['topic_id'] not in RECORDS:continue
        record=RECORDS[article['topic_id']];article['revision']=record['previous_revision'];article['body']=article['body'][:-len(record['addition'])]
    old=LearningLibrary(tmp_path/'explicit-reading',parse_cohort(json.dumps(previous).encode()))
    for identity,record in RECORDS.items():
        old.save_note(identity,'Synthetic boundary note '+identity);old.bookmark(identity,record['previous_revision']);old.record_read(identity,record['previous_revision'])
    bookmarks,history,generation=old.bookmarks(),old.history(),old.generation
    current=LearningLibrary(tmp_path/'explicit-reading',bundled_cohort())
    assert (current.bookmarks(),current.history(),current.generation)==(bookmarks,history,generation)
    for identity,record in RECORDS.items():
        assert current.note(identity)=='Synthetic boundary note '+identity
        assert current.find(identity,record['revision']).topic.body.endswith(record['addition'])
        assert current.find(identity,record['previous_revision']) is None

@pytest.mark.parametrize('identity',sorted(RECORDS))
@pytest.mark.parametrize('theme',['dark','light'])
def test_new_boundary_visible_in_shared_help_and_reader(qt_test_scope,library,identity,theme):
    from qt_app.help_content import SECTION_HELP
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);record=RECORDS[identity]
    host=FeedbackEnabledDialog();layout=QVBoxLayout(host);field=QLineEdit('Synthetic draft stays independent',host);layout.addWidget(field)
    help_button=ContextHelpButton('Source guidance preview',SECTION_HELP[record['context']],host,learning_context=record['context'],focus_scope=host);layout.addWidget(help_button)
    qt_test_scope.show(host,size=(720,420));QTest.mouseClick(help_button,Qt.LeftButton);guide=help_button._help_dialog
    guide.guide.setFocus();QTest.keyClick(guide.guide,Qt.Key_End,Qt.ControlModifier);QTest.qWait(20)
    assert record['authority'] in guide.guide.toPlainText();group=theme+'-'+record['context'];capture(guide,group,'01_new_source_boundary')
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
    dialog=library[1][-1];reader=dialog._reader
    assert dialog._current.topic.topic_id==identity and dialog._current.topic.revision==record['revision']
    assert 'Installed compatibility unverified' in reader.evidence_status.text()
    reader.guide.setFocus();QTest.keyClick(reader.guide,Qt.Key_End,Qt.ControlModifier);QTest.qWait(20)
    assert record['authority'] in reader.guide.toPlainText();capture(reader,group,'02_new_source_boundary')
    assert library[0].history()[0][:2]==(identity,record['revision'])
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton)
    QTest.mouseClick(dialog.buttons.button(QDialogButtonBox.Close),Qt.LeftButton)
    QTest.mouseClick(guide.findChild(QDialogButtonBox).button(QDialogButtonBox.Close),Qt.LeftButton)
    assert field.text()=='Synthetic draft stays independent';host.close()
