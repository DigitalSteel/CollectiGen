"""Original page entry over fabricated stores; no candidate/default discovery."""
import ast
import importlib
from pathlib import Path
from types import SimpleNamespace as NS

from PySide6.QtWidgets import QDialog
import pytest


@pytest.fixture
def entry(monkeypatch):
    path=Path(__file__).resolve().parents[1]/'qt_app/knowledge_page.py'
    cls=next(n for n in ast.parse(path.read_bytes()).body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage')
    names={'_knowledge_promotion_dialog_type','show_knowledge_promotion'}
    body=[n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name in names]
    notices=[]
    ns=dict(__package__='qt_app',QDialog=QDialog,QMessageBox=NS(information=lambda *args:notices.append(args)))
    exec(compile(ast.Module(body=body,type_ignores=[]),str(path),'exec'),ns)
    owner=NS(editor_context=NS(standalone=False,app_root=Path('synthetic-unused-root')))
    owner._knowledge_promotion_dialog_type=lambda:ns['_knowledge_promotion_dialog_type'](owner)
    return NS(ns=ns,owner=owner,notices=notices)


def test_selected_context_never_imports_private_plugin(entry,monkeypatch):
    entry.owner.editor_context.standalone=True
    monkeypatch.setattr(importlib,'import_module',lambda *args:pytest.fail('Selected editor must not import private proposal plugin'))
    assert entry.owner._knowledge_promotion_dialog_type() is None


@pytest.mark.parametrize('missing_dependency',[False,True])
def test_optional_plugin_absence_only_hides_its_own_module(entry,monkeypatch,missing_dependency):
    missing='synthetic_private_dependency' if missing_dependency else 'qt_app.knowledge_promotion_dialog'
    def load(name):
        assert name=='qt_app.knowledge_promotion_dialog'
        raise ModuleNotFoundError('synthetic missing source',name=missing)
    monkeypatch.setattr(importlib,'import_module',load)
    if missing_dependency:
        with pytest.raises(ModuleNotFoundError) as error:entry.owner._knowledge_promotion_dialog_type()
        assert error.value.name==missing
    else:assert entry.owner._knowledge_promotion_dialog_type() is None


@pytest.mark.parametrize('hold',['save','category'])
def test_original_pending_owner_holds_before_constructor(entry,hold):
    owner=entry.owner;calls=[]
    owner._knowledge_promotion_dialog_type=lambda:lambda *args:pytest.fail('Held entry must not discover candidates')
    owner._flush_tag_save=lambda:calls.append('flush')
    owner._tag_save_pending=hold=='save'
    owner._set_tag_save_status=lambda *args,**kwargs:calls.append('status')
    owner._category_staging_active=lambda:hold=='category'
    entry.ns['show_knowledge_promotion'](owner)
    assert calls[0]=='flush'
    assert ('status' in calls) if hold=='save' else bool(entry.notices)


@pytest.mark.parametrize('result',[QDialog.Accepted,QDialog.Rejected])
def test_original_return_refreshes_only_after_accepted_result(entry,result):
    owner=entry.owner;calls=[]
    def dialog(root,parent):
        assert root is owner.editor_context.app_root and parent is owner
        calls.append('construct')
        return NS(candidates=[object()],exec=lambda:result)
    owner._knowledge_promotion_dialog_type=lambda:dialog
    owner._flush_tag_save=lambda:calls.append('flush');owner._tag_save_pending=False
    owner._category_staging_active=lambda:False
    for name in ['tags','categories','patterns','characters']:
        setattr(owner,name,NS(load=lambda name=name:calls.append('load:'+name)))
    owner.tags.apply_category_ordering=lambda categories:calls.append('order')
    owner.category_workspace=NS(reload_from_live=lambda:calls.append('workspace'))
    owner.refresh_all=lambda **kwargs:calls.append(('refresh',kwargs))
    owner.state=NS(events=NS(publish=lambda name:calls.append(name)))
    entry.ns['show_knowledge_promotion'](owner)
    if result==QDialog.Rejected:assert calls==['flush','construct']
    else:
        assert calls[:2]==['flush','construct']
        assert calls[2:6]==['load:tags','load:categories','load:patterns','load:characters']
        assert calls[-1]=='knowledge_changed' and owner._tag_view_cache is None
