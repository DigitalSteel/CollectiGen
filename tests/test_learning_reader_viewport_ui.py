"""Bounded Learning-topic size;synthetic widgets,not native Root/Reader trials."""
from dataclasses import replace
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QRect,Qt
from PySide6.QtGui import QFont
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton

from core.learning_library import bundled_cohort
from qt_app.learning_library_dialog import LearningTopicReader
from test_learning_focused_help_ui import library,capture


def article(kind):
    base=next(a for a in bundled_cohort().articles if a.topic.topic_id=='learning:model-companion-resources')
    if kind=='long':
        base=replace(base,origin='imported',review_state='review-needed',topic=replace(base.topic,
            title='A bounded imported title for explicit evidence and recovery: '+'reading exact source and versions '*5))
    return base


def screen(m,rect):
    m.setattr(LearningTopicReader,'screen',lambda self:SimpleNamespace(availableGeometry=lambda:rect))


@pytest.mark.parametrize('kind',['normal','long'])
@pytest.mark.parametrize('theme',['dark','light'])
def test_reader_default_gives_article_space(qt_test_scope,monkeypatch,kind,theme,native_screen=False):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);qt_test_scope.app.setFont(QFont('Segoe UI',10))
    available=QRect(0,0,1920,1080)
    if not native_screen:screen(monkeypatch,available)
    a=article(kind);d=LearningTopicReader(a,(('learning:model-workflow-guidance','Review model workflow guidance'),))
    qt_test_scope.show(d,size=(d.width(),d.height()));qt_test_scope.settle(2)
    try:
        metrics={'dialog':[d.width(),d.height()],'article':[d.guide.viewport().width(),d.guide.viewport().height()]}
        assert d.guide.viewport().height()>=360 and d.guide.viewport().height()>=.45*d.height(),metrics
        assert d.width()<=available.width() and d.height()<=available.height(),metrics
        for name in ['Return to Learning Library','Close']:
            b=next(b for b in d.findChildren(QPushButton) if b.accessibleName()==name or b.text()==name)
            assert b.isVisible() and d.rect().contains(b.mapTo(d,b.rect().topLeft()))
        assert d.find_text.isVisible() and d.related.isVisible() and d.guide.isReadOnly()
        assert d.guide.toPlainText() and not d.guide.openExternalLinks()
        capture(d,theme+'-reader-'+kind,'01_default_article_space')
        d.guide.setFocus();QTest.keyClick(d.guide,Qt.Key_End,Qt.ControlModifier)
        assert d.guide.textCursor().atEnd()
        capture(d,theme+'-reader-'+kind,'02_article_end')
    finally:d.close()


def test_reader_compact_declared_area_and_caller_resize(qt_test_scope,monkeypatch):
    screen(monkeypatch,QRect(0,0,800,600));d=LearningTopicReader(article('normal'),())
    qt_test_scope.show(d,size=(d.width(),d.height()));qt_test_scope.settle(2)
    try:
        assert d.width()<=800 and d.height()<=600
        d.resize(720,600);qt_test_scope.settle(2)
        assert d.width()==720 and d.height()==600
        assert d.find_text.isVisible() and d.guide.viewport().height()>0
    finally:d.close()


@pytest.mark.parametrize('theme',['dark','light'])
def test_larger_reader_preserves_note_and_owner_return(qt_test_scope,tmp_path,monkeypatch,library,theme,native_screen=False):
    import tests.test_learning_companion_resources_ui as owner
    import tests.test_learning_ingest_import_review_ui as shared
    if not native_screen:screen(monkeypatch,QRect(0,0,1920,1080))
    inspected=[]
    def observe(widget,group,name):
        if name.startswith('03_reader'):
            assert widget.guide.viewport().height()>=360
            assert widget.guide.viewport().height()>=.45*widget.height()
            inspected.append(name)
        capture(widget,group,name)
    monkeypatch.setattr(owner,'capture',observe);monkeypatch.setattr(shared,'capture',observe)
    owner.test_companion_help_reader_note_returns_exact_choices(qt_test_scope,tmp_path,monkeypatch,library,theme)
    assert inspected
