"""Generated stock Qt indicator states and exact generated Archive scope."""
import hashlib,json,zipfile
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QLabel,QCheckBox,QRadioButton,QTreeWidget,QTreeWidgetItem
from qt_app.theme import apply_theme,build_stylesheet
from test_learning_focused_help_ui import capture,wait_for
from test_learning_guided_review_completion_ui import guided_source_font
from test_learning_feedback_archive_ui import show,safe,original_bytes


def raster(widget):
    image=widget.grab().toImage();return bytes(image.constBits())


@pytest.mark.parametrize('theme',['light','dark','midnight'])
def test_checked_partial_disabled_and_focused_states(qt_test_scope,theme,guided_source_font):
    scope=qt_test_scope;apply_theme(scope.app,theme,theme=='midnight');root=QWidget();layout=QVBoxLayout(root)
    layout.addWidget(QLabel('Generated indicator review — no user settings or reports'))
    checks=[]
    for title,state,enabled in [('Unchecked',Qt.Unchecked,True),('Checked',Qt.Checked,True),('Partially checked',Qt.PartiallyChecked,True),('Disabled unchecked',Qt.Unchecked,False),('Disabled checked',Qt.Checked,False),('Disabled partial',Qt.PartiallyChecked,False)]:
        row=QHBoxLayout();row.addWidget(QLabel(title));w=QCheckBox('Include generated item');w.setTristate(True);w.setCheckState(state);w.setEnabled(enabled);row.addWidget(w);layout.addLayout(row);checks.append(w)
    for title,checked,enabled in [('Radio unselected',False,True),('Radio selected',True,True),('Radio disabled selected',True,False)]:
        row=QHBoxLayout();row.addWidget(QLabel(title));w=QRadioButton('Generated option');w.setAutoExclusive(False);w.setChecked(checked);w.setEnabled(enabled);row.addWidget(w);layout.addLayout(row)
    tree=QTreeWidget();tree.setHeaderLabels(['Generated tree scope'])
    for text,state in [('Included',Qt.Checked),('Excluded',Qt.Unchecked),('Mixed',Qt.PartiallyChecked)]:
        item=QTreeWidgetItem([text]);item.setFlags(item.flags()|Qt.ItemIsUserCheckable);item.setCheckState(0,state);tree.addTopLevelItem(item)
    layout.addWidget(tree);scope.show(root,size=(1050,850));scope.app.processEvents()
    for tone in ['dark','light']:
        for name in ['check','partial','radio']:assert not QPixmap(':/collectigen/indicators/'+name+'-'+tone+'.svg').isNull()
    assert len({raster(w) for w in checks[:3]})==3
    assert raster(checks[0])!=raster(checks[3]) and raster(checks[1])!=raster(checks[4])
    before=raster(checks[1]);checks[1].setFocus();scope.app.processEvents();assert checks[1].hasFocus()
    assert raster(checks[1])!=before
    capture(root,theme,'00_indicator_states')
    checks[0].setTristate(False);checks[0].setFocus();QTest.keyClick(checks[0],Qt.Key_Space);assert checks[0].isChecked()


def test_system_theme_keeps_native_indicator_contract():
    style=build_stylesheet('system');assert '/collectigen/indicators/' not in style
    assert 'QPushButton[primary="true"]' in style


@pytest.mark.parametrize('theme',['light','dark'])
def test_archive_keyboard_scope_is_saved_exactly(qt_test_scope,tmp_path,safe,theme,guided_source_font):
    scope=qt_test_scope;apply_theme(scope.app,theme);d,root,new,old=show(scope,tmp_path,True)
    before=original_bytes(new,old);assert len(d._selected())==1
    row=next(i for i in range(d.report_list.count()) if d.report_list.item(i).checkState()==Qt.Unchecked)
    d.report_list.setCurrentRow(row);d.report_list.setFocus();QTest.keyClick(d.report_list,Qt.Key_Space)
    assert len(d._selected())==2 and all(d.report_list.item(i).text().startswith('Included · ') for i in range(2))
    capture(d,theme+'-archive','00_keyboard_selected_scope')
    destination=tmp_path/'generated-reviewed.zip';d.destination.setText(str(destination));QTest.mouseClick(d.export_button,Qt.LeftButton)
    assert d.archive_path==destination
    with zipfile.ZipFile(destination) as archive:
        manifest=json.loads(archive.read('feedback-archive-manifest.json'));assert manifest['report_count']==2
        for report in manifest['reports']:
            for entry in report['files']:assert hashlib.sha256(archive.read(entry['name'])).hexdigest()==entry['sha256']
    assert original_bytes(new,old)==before and not any(safe)
