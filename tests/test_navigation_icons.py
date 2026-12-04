from __future__ import annotations


def _app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def test_navigation_icon_set_covers_every_page_and_renders(monkeypatch):
    _app(monkeypatch)
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QIcon
    from qt_app.navigation_icons import (
        NAVIGATION_ICON_NAMES,navigation_icons,navigation_mode_icon,
    )

    expected=(
        "Dashboard","Ingest","Dataset","Review Center",
        "Tag Encyclopedia","Rules & Automation","Setup","Generate","Training",
    )
    assert NAVIGATION_ICON_NAMES==expected
    icons=navigation_icons(expected)
    assert len(icons)==len(expected)
    assert all(not icon.isNull() for icon in icons)
    assert all(
        not icon.pixmap(QSize(24,24),mode).isNull()
        for icon in icons
        for mode in (QIcon.Normal,QIcon.Selected,QIcon.Disabled)
    )
    assert not navigation_mode_icon(False).isNull()
    assert not navigation_mode_icon(True).isNull()
    mode_pixmap=navigation_mode_icon(True).pixmap(QSize(24,24),QIcon.Normal)
    mode_image=mode_pixmap.toImage()
    assert all(
        mode_image.pixelColor(x,y).alpha()==0
        for x,y in ((0,0),(23,0),(0,23),(23,23))
    )
    opaque=sum(
        mode_image.pixelColor(x,y).alpha()>0
        for y in range(mode_image.height()) for x in range(mode_image.width())
    )
    assert 20<=opaque<mode_image.width()*mode_image.height()//2


def test_navigation_icon_uses_current_palette_for_normal_and_selected(monkeypatch):
    app=_app(monkeypatch)
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QColor,QIcon,QPalette
    from qt_app.navigation_icons import navigation_icon

    original=QPalette(app.palette())
    palette=QPalette(original)
    normal_color=QColor("#d21874")
    selected_color=QColor("#16b8cf")
    palette.setColor(QPalette.Active,QPalette.Text,normal_color)
    palette.setColor(QPalette.Active,QPalette.HighlightedText,selected_color)
    app.setPalette(palette)
    try:
        icon=navigation_icon("Review Center")
        normal=icon.pixmap(QSize(32,32),QIcon.Normal).toImage()
        selected=icon.pixmap(QSize(32,32),QIcon.Selected).toImage()
        assert any(
            normal.pixelColor(x,y)==normal_color
            for y in range(normal.height()) for x in range(normal.width())
        )
        assert any(
            selected.pixelColor(x,y)==selected_color
            for y in range(selected.height()) for x in range(selected.width())
        )
    finally:
        app.setPalette(original)


def test_compact_delegate_centers_the_icon_in_the_item(monkeypatch):
    app=_app(monkeypatch)
    from PySide6.QtCore import QRect,QSize,Qt
    from PySide6.QtGui import QColor,QImage,QPainter
    from PySide6.QtWidgets import QListWidget,QListWidgetItem,QStyleOptionViewItem
    from qt_app.navigation_icons import NavigationItemDelegate,navigation_icon

    view=QListWidget()
    view.setIconSize(QSize(26,26))
    item=QListWidgetItem(navigation_icon("Dashboard"),"")
    item.setData(Qt.AccessibleTextRole,"Dashboard")
    view.addItem(item)
    delegate=NavigationItemDelegate(view); delegate.set_compact(True)
    image=QImage(58,52,QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor("white"))
    option=QStyleOptionViewItem()
    option.rect=QRect(0,0,58,52)
    option.decorationSize=QSize(26,26)
    option.widget=view
    painter=QPainter(image)
    delegate.paint(painter,option,view.model().index(0,0))
    painter.end(); app.processEvents()

    changed=[]
    for y in range(image.height()):
        for x in range(image.width()):
            if image.pixelColor(x,y)!=QColor("white"):
                changed.append((x,y))
    assert changed
    left=min(x for x,_y in changed); right=max(x for x,_y in changed)
    assert abs((left+right)/2-image.rect().center().x())<=1
    assert item.data(Qt.AccessibleTextRole)=="Dashboard"
    view.close()


def test_navigation_stylesheet_removes_compact_horizontal_item_padding():
    from qt_app.theme import build_stylesheet

    stylesheet=build_stylesheet("light")
    assert 'QListWidget#navigation[compactNavigation="true"]' in stylesheet
    assert 'padding:4px 0px;' in stylesheet


def test_reordered_sidebar_mouse_keyboard_and_programmatic_routes(qt_test_scope):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QListWidgetItem
    from qt_app.main_window import TagManagerWindow
    from qt_app.navigation_icons import PageNavigationList

    order=TagManagerWindow.NAVIGATION_PAGE_ORDER
    names=TagManagerWindow.PAGE_NAMES
    assert tuple(names[index] for index in order)==(
        "Dashboard","Ingest","Dataset","Review Center","Tag Encyclopedia",
        "Generate","Training","Rules & Automation","Setup",
    )
    assert sorted(order)==list(range(len(names)))
    nav=PageNavigationList()
    for page_index in order:
        item=QListWidgetItem(names[page_index])
        item.setData(nav.PAGE_INDEX_ROLE,page_index)
        nav.addItem(item)
    qt_test_scope.show(nav,size=(320,600)); changes=[]
    nav.pageChanged.connect(changes.append)
    nav.setCurrentRow(-1)
    for row,page_index in enumerate(order):
        QTest.mouseClick(nav.viewport(),Qt.LeftButton,pos=nav.visualItemRect(nav.item(row)).center())
        assert nav.currentRow()==page_index
        assert nav.currentItem().text()==names[page_index]
        assert changes[-1]==page_index
    nav.setCurrentRow(0)
    for page_index in order[1:]:
        QTest.keyClick(nav,Qt.Key_Down)
        assert nav.currentRow()==page_index
        assert changes[-1]==page_index
    for page_index in (6,5,8,7,2):
        nav.setCurrentRow(page_index)
        assert nav.currentItem().text()==names[page_index]
        assert nav.currentIndex().row()==order.index(page_index)
        assert changes[-1]==page_index


def test_sidebar_setup_cancel_preserves_canonical_page_and_highlight(monkeypatch,qt_test_scope):
    from types import SimpleNamespace
    from unittest.mock import Mock
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    window=qt_test_scope.show(TagManagerWindow())
    # Keep page construction outside this focused shell guard test.
    window._ensure_page=Mock()
    window.navigation.setCurrentRow(6)
    window.setup_page=SimpleNamespace(confirm_leave=Mock(return_value=False))
    generate_row=window.NAVIGATION_PAGE_ORDER.index(7)
    item=window.navigation.item(generate_row)
    QTest.mouseClick(window.navigation.viewport(),Qt.LeftButton,
                     pos=window.navigation.visualItemRect(item).center())
    assert window.stack.currentIndex()==6
    assert window.navigation.currentRow()==6
    assert window.navigation.currentIndex().row()==8
    assert window.navigation.currentItem().text()=="Setup"
    window.setup_page.confirm_leave.assert_called_once_with()
    del window.setup_page
