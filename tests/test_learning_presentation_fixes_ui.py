"""G105-G107 synthetic presentation checks; no actual record/import/media work."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor,QPalette,QPixmap
from PySide6.QtWidgets import QLabel

from test_learning_vocabulary_guidance_ui import vocabulary_owner
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


def contrast(first,second):
    def luminance(c):
        values=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in (c.redF(),c.greenF(),c.blueF())]
        return sum(v*w for v,w in zip(values,(.2126,.7152,.0722)))
    a,b=sorted((luminance(first),luminance(second)))
    return (b+.05)/(a+.05)


@pytest.mark.parametrize('theme',['light','dark'])
@pytest.mark.parametrize('vocabulary_owner',['character-create','character-edit','pack'],indirect=True)
def test_mode_and_held_names_remain_clear_without_operation(vocabulary_owner,guided_source_font,theme):
    from qt_app.theme import apply_theme
    o=vocabulary_owner
    apply_theme(o.scope.app,theme)
    if o.kind.startswith('character-'):
        heading=next(x for x in o.d.findChildren(QLabel) if x.objectName()=='sectionTitle')
        assert heading.text()==('Create' if o.d.creating else 'Edit')+' reusable Character Knowledge'
        assert not o.finished
        capture(o.d,theme+'-'+o.kind,'01_correct_mode')
    else:
        held=next(i for i in range(o.d.model.rowCount()) if o.d.model.index(i,3).data()=='Hold')
        index=o.d.model.index(held,0)
        assert not index.data(Qt.ForegroundRole)
        assert 'Synthetic source reason' in o.d.model.index(held,4).data()
        palette=o.d.table.palette()
        assert contrast(palette.color(QPalette.Text),palette.color(QPalette.Base))>=4.5
        assert contrast(palette.color(QPalette.HighlightedText),palette.color(QPalette.Highlight))>=4.5
        o.d.table.clearSelection()
        capture(o.d,theme+'-held-pack','01_unselected')
        o.d.table.setCurrentIndex(index)
        o.d.table.setFocus()
        capture(o.d,theme+'-held-pack','02_selected')
        assert not o.finished


@pytest.mark.parametrize('theme',['light','dark'])
def test_cleared_preview_message_sizes_after_an_image(qt_test_scope,guided_source_font,theme):
    from qt_app.gallery import ProtectedImageView
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme)
    view=ProtectedImageView()
    qt_test_scope.show(view,size=(960,680))
    image=QPixmap(8,8);image.fill(Qt.blue)
    view.set_image(image)
    view.viewer.set_zoom_scale(.25)
    for n,message in enumerate(('Loading the verified clip…','Preview unavailable')):
        view.clear(message)
        label=view.viewer.image_label
        assert label.text()==message
        assert label.width()>=label.fontMetrics().horizontalAdvance(message)
        assert label.height()>=label.fontMetrics().height()
        assert not view.reveal_button.isVisible()
        capture(view,theme+'-preview-placeholder',f'0{n+1}_readable')


@pytest.mark.parametrize('vocabulary_owner',['pack'],indirect=True)
def test_import_selection_palette_tracks_theme_without_changing_backgrounds(vocabulary_owner):
    from qt_app.theme import apply_theme
    o=vocabulary_owner
    for theme in ('light','dark','light'):
        apply_theme(o.scope.app,theme)
        palette=o.d.table.palette()
        assert palette.color(QPalette.Base)==o.scope.app.palette().color(QPalette.Base)
        for group in (QPalette.Active,QPalette.Inactive,QPalette.Disabled):
            assert contrast(palette.color(group,QPalette.HighlightedText),palette.color(group,QPalette.Highlight))>=4.5
    for background,foreground in (('#ffffff','#eeeeee'),('#000000','#222222'),('#224466','#ffffff')):
        requested=QPalette(o.d.table.palette())
        for group in (QPalette.Active,QPalette.Inactive,QPalette.Disabled):
            requested.setColor(group,QPalette.Highlight,QColor(background))
            requested.setColor(group,QPalette.HighlightedText,QColor(foreground))
        o.d.table.setPalette(requested)
        actual=o.d.table.palette()
        for group in (QPalette.Active,QPalette.Inactive,QPalette.Disabled):
            assert actual.color(group,QPalette.Highlight)==requested.color(group,QPalette.Highlight)
            assert actual.color(group,QPalette.Base)==requested.color(group,QPalette.Base)
            assert actual.color(group,QPalette.Text)==requested.color(group,QPalette.Text)
            assert contrast(actual.color(group,QPalette.HighlightedText),actual.color(group,QPalette.Highlight))>=4.5
            if contrast(QColor(foreground),QColor(background))>=4.5:
                assert actual.color(group,QPalette.HighlightedText)==QColor(foreground)
    assert not o.finished and o.d.model.index(2,3).data()=='Hold'
