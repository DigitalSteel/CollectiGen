"""Original caller/review with a real Qt widget chooser and generated saved ZIP."""
import hashlib,json,os
from pathlib import Path
import pytest
from PySide6.QtCore import Qt,QTimer,QSettings,QCoreApplication,QUrl
from PySide6.QtGui import QFont,QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QWidget,QLabel,QPushButton,QVBoxLayout,QFileDialog,QLineEdit,QDialogButtonBox,QMessageBox
from test_knowledge_pack_records import _root
from test_learning_pack_export_legacy_workflow import snapshot,verify_zip

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def generated_app_root():
    evidence=os.environ.get('G88_EVIDENCE_DIR')
    if not evidence or ROOT.absolute()!=(Path(evidence).absolute().parent/'component-tree'):
        pytest.skip('Dedicated generated-source runner required; normal profile data is never inspected')
    assert not (ROOT/'data').exists()
    root=_root(ROOT);path=root/'data/user/tags.json';value=json.loads(path.read_bytes());value['tags'].append(dict(id='generated_export_tag',display='Generated export tag',category='colors',notes='Generated reviewed knowledge'));path.write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')
    assert not (root/'data/user/catalog_identity.json').exists()
    return root


def capture(widget,theme,name):
    path=Path(os.environ['G88_EVIDENCE_DIR'])/'captures'/theme/(name+'.png');path.parent.mkdir(parents=True,exist_ok=True)
    assert widget.width()<=1920 and widget.height()<=1080
    assert widget.grab().save(str(path))


@pytest.mark.parametrize('theme',['light','dark'])
def test_original_caller_reaches_visible_chooser_saved_zip_and_completion(generated_app_root,qt_test_scope,monkeypatch,tmp_path,theme):
    from qt_app import knowledge_pack_actions as actions
    from qt_app.knowledge_pack_dialog import KnowledgePackExportDialog
    from qt_app.modal_feedback import FeedbackEnabledDialog
    from qt_app.theme import apply_theme
    root=generated_app_root;before=snapshot(root);scope=qt_test_scope
    # Reuse explicit stock font; isolate all chooser settings and directory state.
    font=QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf');assert font>=0
    scope.app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0],10));apply_theme(scope.app,theme)
    old_format=QSettings.defaultFormat();old_org=QCoreApplication.organizationName();old_app=QCoreApplication.applicationName()
    QSettings.setDefaultFormat(QSettings.IniFormat);QSettings.setPath(QSettings.IniFormat,QSettings.UserScope,str(tmp_path/'qt-settings'));QSettings.setPath(QSettings.IniFormat,QSettings.SystemScope,str(tmp_path/'qt-system-settings'));QCoreApplication.setOrganizationName('CollectiGenGeneratedQA');QCoreApplication.setApplicationName('G89CSourceCaller')
    window=FeedbackEnabledDialog();layout=QVBoxLayout(window);page=QWidget(window);layout.addWidget(page);body=QVBoxLayout(page);body.addWidget(QLabel('Generated source caller — no Root/Reader or enrolled catalog'))
    button=QPushButton('Export Knowledge Pack…');body.addWidget(button);body.addStretch(1);button.clicked.connect(lambda:actions.export_pack(page));scope.show(window,size=(1000,560))
    target=tmp_path/'generated-caller-pack.zip';events=[];errors=[];driven=set()
    def choose_file(parent,title,*args,**kwargs):
        # Existing source harness adapter; actual widget/typed selection, not a
        # predetermined path return or a Windows native chooser qualification.
        dialog=QFileDialog(parent,title,str(target.parent));dialog.setOption(QFileDialog.DontUseNativeDialog,True);dialog.setSidebarUrls([QUrl.fromLocalFile(str(target.parent))]);dialog.setHistory([str(target.parent)]);dialog.setAcceptMode(QFileDialog.AcceptSave);dialog.setFileMode(QFileDialog.AnyFile);dialog.setNameFilter('ZIP archive (*.zip)');dialog.setDefaultSuffix('zip')
        return (dialog.selectedFiles()[0],'ZIP') if dialog.exec() else ('','')
    monkeypatch.setattr(actions.QFileDialog,'getSaveFileName',choose_file)
    timer=QTimer(window);timer.setInterval(25);deadline=QTimer(window);deadline.setSingleShot(True)
    def drive():
        dialog=QApplication.activeModalWidget()
        if dialog is None or dialog in driven:return
        driven.add(dialog)
        try:
            if isinstance(dialog,KnowledgePackExportDialog):
                assert dialog.export_button.isEnabled();events.append('review');capture(dialog,theme,'01_actual_review');QTest.mouseClick(dialog.export_button,Qt.LeftButton)
            elif isinstance(dialog,QFileDialog):
                assert events==['review'];field=dialog.findChild(QLineEdit,'fileNameEdit');assert field is not None;field.setFocus();QTest.keyClick(field,Qt.Key_A,Qt.ControlModifier);QTest.keyClicks(field,str(target));capture(dialog,theme,'02_widget_destination');events.append('chooser');QTest.mouseClick(dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Save),Qt.LeftButton)
            elif isinstance(dialog,QMessageBox):
                assert dialog.windowTitle()=='Export complete',dialog.text();capture(dialog,theme,'03_completion_notice');QTest.mouseClick(dialog.button(QMessageBox.Ok),Qt.LeftButton)
            else:raise AssertionError(type(dialog).__name__)
        except BaseException as exc:errors.append(repr(exc));dialog.reject()
    def timeout():
        errors.append('Source caller modal deadline');dialog=QApplication.activeModalWidget()
        if isinstance(dialog,QDialog):dialog.reject()
    timer.timeout.connect(drive);deadline.timeout.connect(timeout);timer.start();deadline.start(10000)
    try:
        capture(window,theme,'00_source_entry');QTest.mouseClick(button,Qt.LeftButton)
        assert not errors and events==['review','chooser'],errors
        assert target.is_file();verify_zip(target);assert snapshot(root)==before
        assert not window._knowledge_pack_export_busy
        labels='\n'.join(w.text() for w in window.findChildren(QLabel))
        assert 'exported' in labels.lower() or 'export complete' in labels.lower(),labels
        capture(window,theme,'04_parent_saved_completion');assert window.close()
        assert snapshot(root)==before
        record=Path(os.environ['G88_EVIDENCE_DIR'])/(theme+'-saved-caller.json');record.write_text(json.dumps(dict(mode='source caller,legacy core,Qt widget chooser',root=str(root),output=str(target),zip_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),source_hashes={p:hashlib.sha256(raw).hexdigest() for p,raw in before.items()},events=events,core_intercepted=False,caller_source_rebound=False),indent=2)+'\n',encoding='utf-8')
    finally:
        timer.stop();deadline.stop();QCoreApplication.setOrganizationName(old_org);QCoreApplication.setApplicationName(old_app);QSettings.setDefaultFormat(old_format);assert QFontDatabase.removeApplicationFont(font)
