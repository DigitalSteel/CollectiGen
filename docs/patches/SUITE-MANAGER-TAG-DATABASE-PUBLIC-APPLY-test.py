"""Normal source Manager -> original Tag content owner, signed synthetic feed only."""
from pathlib import Path
from hashlib import sha256
from datetime import datetime, timezone
from types import SimpleNamespace
from threading import Event
import pytest,os,json
from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog,QPushButton,QToolButton
from tools.qt_test_support import QtTestScope
from suite_core.tests.manager_hook_test_controls import main_controls
from time import monotonic, sleep
def wait(app, predicate):
    deadline = monotonic() + 300
    while not predicate() and monotonic() < deadline:
        app.processEvents()
        sleep(.01)
    assert predicate()

from tests.test_component_acquisition import FakeFeed,service
from tests.test_tag_default_package import acquired_fixture
from tests.test_tag_database_feed_binding import root_bytes
from core import tag_database_feed_binding as binding
from core.component_acquisition import ExactComponentOffer
from core.tag_default_acquisition import TAG_DATABASE_COMPONENT
from core.tag_default_package import prepare_tag_default_package
from core.tag_catalog_connection import prepare_connection,confirm_connection
from suite_core.manager import tag_database_controller as tag_module
from suite_core.manager.window import create_window,unconfigured
from suite_core.encyclopedia import __main__ as tag_entry
from suite_core.encyclopedia import tag_data_feed_entry as public_entry


def feed_fixture(tmp_path,monkeypatch):
    from core.tag_database_feed_registration import published_tag_data_registration
    retained=Path(".tmp/organizer-offer-admission").resolve()
    source=retained/"tag-data-preparation-vnwv78lx/prepared/Apps/TagDatabase/data"
    trust=(retained/"manager-trust.json").read_bytes()
    registration=published_tag_data_registration(trust)
    metadata=retained/"tag-public-ui-metadata-52964"
    listing=json.loads((metadata/"listing.json").read_text(encoding="utf-8-sig"))
    payload=next((retained/"tag-data-offer-b_er4tir").glob("attempt-*/TagDatabase-0.2.1-alpha.1.zip"))
    settings=tmp_path/"settings.json"
    catalog=tmp_path/"catalog"
    review=prepare_connection(settings,source,catalog,True)
    confirm_connection(review,review.token)
    feed=FakeFeed()
    feed.rows=[listing]
    assets={payload.name:payload}
    assets.update({name:metadata/name for name in ("collectigen-release.json","collectigen-release.json.sig")})
    for row in listing["assets"]:
        if row["name"] in assets:
            data=assets[row["name"]].read_bytes()
            assert sha256(data).hexdigest()==row["digest"].removeprefix("sha256:")
            feed.resources[row["browser_download_url"]]=data
    feed.resources["https://api.github.com/repos/DigitalSteel/CollectiGen"]=b'{"id":1301951104,"full_name":"DigitalSteel/CollectiGen"}'
    cache=tmp_path/"feed-parent"
    cache.mkdir()
    return settings,catalog,feed,registration,cache


@pytest.mark.parametrize('default_entry',[True])
@pytest.mark.parametrize('cancel',['apply'])
def test_normal_main_visible_stock_content_download_review_and_cancel(tmp_path,monkeypatch,cancel,default_entry):
    settings,catalog,feed,registration,cache=feed_fixture(tmp_path,monkeypatch)
    before_tags=(catalog/'data/user/tags.json').read_bytes()
    entered=Event();release=Event();blocked=[False]
    def transport(*args,**kwargs):
        if blocked[0]:entered.set();assert release.wait(10)
        return feed(*args,**kwargs)
    monkeypatch.setattr(binding,'ComponentReleaseTransport',lambda policy:transport)
    factory=binding.factory_for_tag_data(registration,opt_in=True,cache_parent=cache,host_version='0.2.1-alpha.16')
    registration_calls=[]
    monkeypatch.setattr(public_entry,'published_tag_data_registration',lambda trust:registration_calls.append(trust) or registration)
    saved=settings.read_bytes();before=root_bytes(catalog)
    with QtTestScope() as scope:
        from PySide6.QtGui import QFont,QFontDatabase
        font_ids=[];previous_font=scope.app.font()
        for font_path in ('C:/Windows/Fonts/segoeui.ttf','C:/Windows/Fonts/segoeuib.ttf'):
            font_id=QFontDatabase.addApplicationFont(font_path);assert font_id>=0;font_ids.append(font_id)
        scope.app.setFont(QFont('Segoe UI',10))
        capture_root=os.environ.get('COLLECTIGEN_MANAGER_TAG_CONTENT_CAPTURE_DIR')
        def capture(widget,name):
            if capture_root:
                target=Path(capture_root).resolve()
                assert target.is_relative_to(Path(__file__).resolve().parents[2]/'.tmp')
                target.mkdir(parents=True,exist_ok=True)
                assert widget.grab().save(str(target/((('cancel-' if cancel else 'review-')+name)+'.png')))
        ns,calls=main_controls(monkeypatch);original_import=ns['__builtins__']['__import__'];windows=[];hosts=[]
        def window(view,**kwargs):
            host=kwargs['tag_content_host'];hosts.append(host)
            assert host.controller is kwargs['tag_database_controller']
            assert host.executor is host.controller.executor and not host.controller.owns_executor
            assert host.controller.before_baseline_change==host.invalidate_default_baseline
            w=create_window(unconfigured(datetime.now(timezone.utc)),tag_database_controller=host.controller,
                tag_encyclopedia=host.window,tag_content_host=host)
            windows.append(w);return w
        def importer(name,*a,**kw):
            if name=='window':return SimpleNamespace(create_window=window,unconfigured=lambda now:None,synthetic_demo=lambda now:None)
            if name=='suite_core.encyclopedia.__main__':return tag_entry
            if name=='suite_core.encyclopedia.tag_data_feed_entry':return public_entry
            if name=='tag_database_controller':return tag_module
            return original_import(name,*a,**kw)
        ns['__builtins__']['__import__']=importer
        monkeypatch.setattr(QFileDialog,'getExistingDirectory',lambda *a,**k:str(catalog))
        def probe(w,app):
            scope.show(w);assert not feed.calls
            if default_entry:
                assert hosts[0].default_acquisition is None and callable(hosts[0].optional_content_factory)
                assert not registration_calls and not (settings.parent/'TagDataAcquisition').exists()
            assert not w.tag_database_pane.timer.isActive() and w.tag_database_pane.encyclopedia is None
            item=w.navigation.item(w.page_rows['Databases'])
            QTest.mouseClick(w.navigation.viewport(),Qt.LeftButton,pos=w.navigation.visualItemRect(item).center())
            scope.settle();capture(w,'manager-entry')
            launcher=next(b for b in w.bar.findChildren(QToolButton) if b.text()=='Get or update Tag content' and b.isVisible())
            QTest.mouseClick(launcher,Qt.LeftButton);scope.settle();host=hosts[0]
            assert host.window.isVisible() and host.dialog.isVisible()
            if default_entry:assert len(registration_calls)==1 and host.optional_content_factory is None
            # Original visible control opens the native catalog before any feed access.
            button=next(b for b in host.window.findChildren(QToolButton) if b.text()=='Open Tag Database' and b.isVisible())
            assert button.isEnabled()
            button.click();wait(scope.app,lambda:not host.busy)
            assert host.accepted_source is not None, (host.window.status.text(),host.window.status.toolTip(),host.controller.error)
            assert host.accepted_source.path==catalog
            host.pane.open_connection.click()
            wait(scope.app,lambda:host.controller.choice is not None and not host.busy)
            assert not host.controller.choice.installed
            epoch=host.baseline_generation;blocked[0]=cancel is True
            wait(scope.app,host.content_refresh.isEnabled)
            host.content_refresh.click()
            if cancel is True:
                assert entered.wait(2);original=host.default_acquisition._future
                assert w.close() is False and w.isVisible() and host.executor.close_held
                assert host.default_acquisition._future is original and w.close_context().worker_pending
                wait(scope.app,lambda:not w.tag_database_pane.isEnabled())
                scope.settle();capture(w,'held-close')
                QTimer.singleShot(50,release.set);wait(scope.app,lambda:not w.isVisible())
                assert host.default_acquisition.discovery is None and host.default_acquisition.result is None
            else:
                wait(scope.app,lambda:host.content_offers.count()==1 and not host.busy)
                assert not host.default_acquisition.error
                host.content_confirm.setChecked(True);wait(scope.app,host.content_download.isEnabled);host.content_download.click()
                wait(scope.app,lambda:host.default_acquisition.result is not None and not host.busy)
                wait(scope.app,host.content_review.isEnabled);host.content_review.click();wait(scope.app,lambda:host.prepared_default_review is not None and not host.busy)
                assert host.prepared_default_review.connection_review.catalog_root==catalog
                assert host.pane.source_directory.text()==str(host.prepared_default_review.package.source_directory)
                assert host.controller.review is None # no Apply or implicit import
                scope.settle();capture(host.dialog,'prepared-review')
                assert host.baseline_generation>=epoch
                if cancel == 'apply':
                    pane = host.pane
                    pane.confirm_connection.click()
                    pane.connect_catalog.click()
                    wait(scope.app, lambda: not host.busy)
                    assert host.controller.choice is not None
                    pane.preview.click()
                    wait(scope.app, lambda: host.controller.review is not None and not host.busy)
                    assert host.controller.review.can_apply, host.controller.review.holds
                    assert (catalog/'data/user/tags.json').read_bytes() == before_tags
                    pane.confirm.click()
                    assert pane.apply.isEnabled()
                    pane.apply.click()
                    wait(scope.app, lambda: not host.busy)
                    from core.tag_catalog_connection import open_saved_connection
                    assert open_saved_connection(settings).choice.base_release.fingerprint == '3019a499b0aa7cf6f1fc176439d4d9cfd80aa56b82061c658286644099624735'
                    assert (catalog/'data/user/tags.json').read_bytes() == before_tags
                assert w.close() is True
            if cancel != 'apply':
                assert root_bytes(catalog)==before and settings.read_bytes()==saved
        try:
            assert ns['main']([],settings_path=settings,entry_probe=probe,**({}if default_entry else{'tag_content_factory':factory}))==0
            assert hosts[0].executor.closed and not hosts[0].executor.close_held
        finally:
            release.set()
            for w in windows:w.close()
            for host in hosts:host.window.close()
            scope.settle()
            scope.app.setFont(previous_font)
            for font_id in font_ids:QFontDatabase.removeApplicationFont(font_id)
