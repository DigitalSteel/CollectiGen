"""Inherited no-bootstrap admission over fabricated identities; no OS lock trial."""
import ast
from contextlib import contextmanager
from contextvars import ContextVar
import os
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def admission():
    source = Path(__file__).resolve().parents[1] / 'core/knowledge_write_admission.py'
    tree = ast.parse(source.read_bytes())
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'KnowledgeWriteAdmission')
    locked = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == 'locked')
    nodes = [n for n in tree.body if isinstance(n, (ast.ClassDef, ast.FunctionDef))
             and n.name in {'KnowledgeAdmissionError', 'existing_directory_pin'}]
    events = []
    identities = {'initial': (7, 11), 'current': (7, 11)}
    scope = ContextVar('isolated_existing_directory_admission', default=())

    def checked(path, **kwargs):
        pin = identities['current' if events else 'initial']
        return SimpleNamespace(st_dev=pin[0], st_ino=pin[1])

    @contextmanager
    def history(path, **kwargs):
        events.append(('enter', path, kwargs))
        try:
            yield
        finally:
            events.append(('exit', path, kwargs))

    ns = dict(contextmanager=contextmanager, os=os,
              _EXISTING_DIRECTORY_SCOPES=scope, _checked_path=checked, history_lock=history)
    exec(compile(ast.Module(body=nodes + [locked], type_ignores=[]), str(source), 'exec'), ns)
    owner = SimpleNamespace(root=Path('C:/synthetic-unused/authority'),
                            lock_path=Path('C:/synthetic-unused/authority/.knowledge-write.lock'))
    return SimpleNamespace(ns=ns, owner=owner, events=events, identities=identities, scope=scope)


def test_exact_pin_is_inherited_and_cleared_after_body_failure(admission):
    a = admission
    with pytest.raises(ValueError, match='synthetic body'):
        with a.ns['locked'](a.owner, existing_directory=True, expected_directory=(7, 11)):
            assert a.ns['existing_directory_pin'](a.owner.root) == (7, 11)
            with a.ns['locked'](a.owner):
                assert len(a.scope.get()) == 2
            assert len(a.scope.get()) == 1
            raise ValueError('synthetic body')
    assert a.scope.get() == ()
    assert [event[0] for event in a.events] == ['enter', 'enter', 'exit', 'exit']
    assert all(event[2] == dict(existing_parent=True, expected_parent=(7, 11)) for event in a.events)


def test_wrong_expected_pin_refuses_before_lock_or_body(admission):
    a = admission
    with pytest.raises(a.ns['KnowledgeAdmissionError'], match='differs'):
        with a.ns['locked'](a.owner, existing_directory=True, expected_directory=(7, 12)):
            pytest.fail('Mismatched authority entered')
    assert a.events == [] and a.scope.get() == ()


def test_changed_directory_refuses_after_lock_and_revokes_context(admission):
    a = admission
    a.identities['current'] = (7, 12)
    with pytest.raises(a.ns['KnowledgeAdmissionError'], match='changed during'):
        with a.ns['locked'](a.owner, existing_directory=True):
            pytest.fail('Changed authority entered')
    assert [event[0] for event in a.events] == ['enter', 'exit']
    assert a.scope.get() == ()


@pytest.mark.parametrize('mode', [None, 1, 'true'])
def test_mode_must_be_exact_boolean(admission, mode):
    a = admission
    with pytest.raises(a.ns['KnowledgeAdmissionError'], match='exact existing-directory'):
        with a.ns['locked'](a.owner, existing_directory=mode):
            pytest.fail('Invalid mode entered')
    assert a.events == [] and a.scope.get() == ()


def test_rule_pair_uses_inherited_strict_scope_without_mkdir():
    source = Path(__file__).resolve().parents[1] / 'core/automation_rule_conversion.py'
    cls = next(n for n in ast.parse(source.read_bytes()).body if isinstance(n, ast.ClassDef) and n.name == 'RulePairAdmission')
    method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == 'admit')
    events = []
    class ForbiddenRoot:
        def mkdir(self, **kwargs):
            pytest.fail('Inherited scope must not bootstrap its authority')
    class Writer:
        def __init__(self, root):
            events.append('writer')
        @contextmanager
        def locked(self, **kwargs):
            events.append(kwargs)
            yield
    ns = dict(contextmanager=contextmanager, existing_directory_pin=lambda root: (7, 11),
              KnowledgeWriteAdmission=Writer, RuleConversionAdmissionError=RuntimeError)
    exec(compile(ast.Module(body=[method], type_ignores=[]), str(source), 'exec'), ns)
    owner = SimpleNamespace(root=ForbiddenRoot(), assert_clear=lambda: events.append('clear'))
    with ns['admit'](owner):
        events.append('body')
    assert events == ['writer', {'existing_directory': True, 'expected_directory': None}, 'clear', 'body']
