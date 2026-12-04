"""Generated forged caches and exact-source closures; no child/native process."""
from dataclasses import replace
import hashlib
import importlib
import importlib.util
import marshal
from pathlib import Path
import struct
import sys
from types import ModuleType, SimpleNamespace
from uuid import uuid4

import pytest

from core.training_source_loader import (MAX_SOURCE_BYTES, OwnedSourcePackage,
    SourceFile, SourceLoaderError, load_source_module)
from core import training_source_loader as loader_module


def binding(root, name, source):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = source.encode('utf-8') if isinstance(source, str) else source
    path.write_bytes(raw)
    return SourceFile(path, hashlib.sha256(raw).hexdigest(), len(raw))


def package_name():
    return '_collectigen_test_' + uuid4().hex


def forged_cache(selected, mode, *, code="raise AssertionError('FORGED CACHE EXECUTED')\n"):
    """A valid cache header carrying different generated code than the source."""
    path = Path(importlib.util.cache_from_source(str(selected.path)))
    path.parent.mkdir(exist_ok=True)
    if mode == 'unchecked_hash':
        header = importlib.util.MAGIC_NUMBER + struct.pack('<I', 1) + importlib.util.source_hash(selected.path.read_bytes())
    elif mode == 'timestamp':
        header = importlib.util.MAGIC_NUMBER + struct.pack('<III', 0,
            int(selected.path.stat().st_mtime) & 0xffffffff, selected.size_bytes & 0xffffffff)
    else:
        raise AssertionError('Unknown generated cache mode')
    path.write_bytes(header + marshal.dumps(compile(code, str(selected.path), 'exec')))
    return path


@pytest.mark.parametrize('mode', ['unchecked_hash', 'timestamp'])
def test_owned_source_ignores_forged_valid_cache_with_unchanged_receipt(tmp_path, mode):
    selected = binding(tmp_path, 'contract.py', 'VALUE = "reviewed source"\n')
    cache = forged_cache(selected, mode)
    cache_bytes = cache.read_bytes()
    with OwnedSourcePackage(package_name(), tmp_path, {'contract': selected}) as package:
        module = package.import_module('contract')
        assert module.VALUE == 'reviewed source'
        assert module.__file__ == str(selected.path) and module.__cached__ is None
        assert module.__loader__.get_source(module.__name__) == selected.path.read_text(encoding='utf-8')
    assert hashlib.sha256(selected.path.read_bytes()).hexdigest() == selected.sha256
    assert cache.read_bytes() == cache_bytes


@pytest.mark.parametrize('mode', ['unchecked_hash', 'timestamp'])
def test_standalone_bootstrap_and_fixed_patch_ignore_forged_caches(tmp_path, mode):
    selected = binding(tmp_path, 'bootstrap.py', 'VALUE = 42\n')
    cache = forged_cache(selected, mode)
    before = cache.read_bytes()
    names = [package_name(), 'train_network']
    assert 'train_network' not in sys.modules
    try:
        for name in names:
            loaded = load_source_module(name, selected, expected_path=selected.path)
            assert loaded.VALUE == 42 and loaded.__cached__ is None
            assert load_source_module(name, selected, expected_path=selected.path) is loaded
    finally:
        for name in names: sys.modules.pop(name, None)
    assert cache.read_bytes() == before


def test_relative_imports_nested_packages_and_dataclasses_use_exact_sources(tmp_path):
    rows = {
        'contract': binding(tmp_path, 'contract.py', 'VALUE = 40\n'),
        'helpers': binding(tmp_path, 'helpers/__init__.py', 'from .child import Item\n'),
        'helpers.child': binding(tmp_path, 'helpers/child.py',
            'from dataclasses import dataclass\nfrom ..contract import VALUE\n@dataclass\nclass Item:\n    number: int = VALUE + 2\n'),
        'entry': binding(tmp_path, 'entry.py', 'from . import contract\nfrom .helpers import Item\nVALUE = Item().number\n'),
    }
    for selected in rows.values(): forged_cache(selected, 'unchecked_hash')
    name = package_name()
    with OwnedSourcePackage(name, tmp_path, rows) as package:
        entry = package.import_module('entry')
        assert entry.VALUE == 42 and package.import_module('helpers').Item().number == 42
        assert set(key for key in sys.modules if key.startswith(name + '.')) == {name + '.' + key for key in rows}
    assert not any(key == name or key.startswith(name + '.') for key in sys.modules)


def test_relative_cycle_uses_only_approved_partially_loaded_modules(tmp_path):
    first = binding(tmp_path, 'first.py', 'VALUE = 42\nfrom . import second\nRESULT = second.VALUE\n')
    second = binding(tmp_path, 'second.py', 'from .first import VALUE\n')
    with OwnedSourcePackage(package_name(), tmp_path, {'first': first, 'second': second}) as package:
        assert package.import_module('first').RESULT == 42


def test_unlisted_relative_module_cannot_fall_back_to_adjacent_source_or_cache(tmp_path):
    entry = binding(tmp_path, 'entry.py', 'from . import unreviewed\n')
    other = binding(tmp_path, 'unreviewed.py', 'raise AssertionError("UNREVIEWED SOURCE EXECUTED")\n')
    forged_cache(other, 'unchecked_hash')
    with OwnedSourcePackage(package_name(), tmp_path, {'entry': entry}) as package:
        with pytest.raises(SourceLoaderError, match='module_unapproved'): package.import_module('entry')
        assert package.name + '.entry' not in sys.modules
        with pytest.raises(SourceLoaderError, match='module_unapproved'):
            importlib.import_module(package.name + '.unreviewed')


@pytest.mark.parametrize('mode', ['unchecked_hash', 'timestamp'])
def test_missing_source_never_uses_sourceless_or_cached_bytecode(tmp_path, mode):
    selected = binding(tmp_path, 'contract.py', 'VALUE = 42\n')
    cache = forged_cache(selected, mode)
    (tmp_path / 'contract.pyc').write_bytes(cache.read_bytes())
    selected.path.unlink()
    with OwnedSourcePackage(package_name(), tmp_path, {'contract': selected}) as package:
        with pytest.raises(SourceLoaderError, match='source_unavailable'): package.import_module('contract')


def test_normal_inventory_package_imports_are_untouched(tmp_path, monkeypatch):
    selected = binding(tmp_path, 'owned.py', 'VALUE = 42\n')
    native_root = tmp_path / 'inventory'; native_root.mkdir()
    name = 'generated_inventory_' + uuid4().hex
    native = binding(native_root, name + '.py', 'VALUE = "source"\n')
    forged_cache(native, 'unchecked_hash', code='VALUE = "inventory-covered bytecode"\n')
    monkeypatch.syspath_prepend(str(native_root))
    try:
        with OwnedSourcePackage(package_name(), tmp_path, {'owned': selected}) as package:
            assert package.import_module('owned').VALUE == 42
            assert importlib.import_module(name).VALUE == 'inventory-covered bytecode'
    finally:
        sys.modules.pop(name, None)


@pytest.mark.parametrize('fault', ['hash', 'size', 'content', 'changed_after_load'])
def test_changed_source_receipts_are_rejected_even_if_cache_is_valid(tmp_path, fault):
    selected = binding(tmp_path, 'contract.py', 'VALUE = 42\n')
    forged_cache(selected, 'unchecked_hash', code='VALUE = 42\n')
    if fault == 'hash': selected = replace(selected, sha256='f' * 64)
    elif fault == 'size': selected = replace(selected, size_bytes=selected.size_bytes + 1)
    elif fault == 'content': selected.path.write_text('VALUE = 43\n', encoding='utf-8')
    with OwnedSourcePackage(package_name(), tmp_path, {'contract': selected}) as package:
        if fault == 'changed_after_load':
            assert package.import_module('contract').VALUE == 42
            selected.path.write_text('VALUE = 43\n', encoding='utf-8')
        with pytest.raises(SourceLoaderError, match='source_changed'): package.import_module('contract')


@pytest.mark.parametrize('name', ['core', 'torch', 'arbitrary', '_collectigen_x.invalid', '../invalid'])
def test_unapproved_namespace_and_standalone_names_are_rejected(tmp_path, name):
    selected = binding(tmp_path, 'owned.py', 'VALUE = 42\n')
    with pytest.raises(SourceLoaderError): OwnedSourcePackage(name, tmp_path, {'owned': selected})
    with pytest.raises(SourceLoaderError): load_source_module(name, selected, expected_path=selected.path)


def test_unapproved_locations_and_missing_parent_package_fail_before_loading(tmp_path):
    root = tmp_path / 'root'; root.mkdir()
    outside = binding(tmp_path, 'outside.py', 'raise AssertionError("OUTSIDE SOURCE EXECUTED")\n')
    with pytest.raises(SourceLoaderError, match='location_unapproved'):
        OwnedSourcePackage(package_name(), root, {'outside': outside})
    with pytest.raises(SourceLoaderError, match='module_unapproved'):
        load_source_module(package_name(), outside, expected_path=root / 'outside.py')
    child = binding(root, 'helpers/child.py', 'VALUE = 42\n')
    with pytest.raises(SourceLoaderError, match='closure_invalid'):
        OwnedSourcePackage(package_name(), root, {'helpers.child': child})


@pytest.mark.parametrize('name', ['../owned', 'owned.py', '.owned', 'os/path', '__init__', 'helpers.__init__'])
def test_unapproved_relative_names_cannot_create_an_import_path(tmp_path, name):
    selected = binding(tmp_path, 'owned.py', 'VALUE = 42\n')
    with pytest.raises(SourceLoaderError): OwnedSourcePackage(package_name(), tmp_path, {name: selected})


def test_foreign_preloaded_modules_are_never_relabelled_or_overwritten(tmp_path, monkeypatch):
    selected = binding(tmp_path, 'owned.py', 'VALUE = 42\n')
    name = package_name(); foreign = ModuleType(name)
    monkeypatch.setitem(sys.modules, name, foreign)
    with pytest.raises(SourceLoaderError, match='package_occupied'): OwnedSourcePackage(name, tmp_path, {'owned': selected})
    with pytest.raises(SourceLoaderError, match='module_occupied'): load_source_module(name, selected, expected_path=selected.path)
    assert sys.modules[name] is foreign


@pytest.mark.parametrize('fault', ['foreign_module', 'unknown_none', 'root_path', 'finder_removed'])
def test_namespace_substitution_or_path_changes_are_detected(tmp_path, monkeypatch, fault):
    selected = binding(tmp_path, 'owned.py', 'VALUE = 42\n')
    with OwnedSourcePackage(package_name(), tmp_path, {'owned': selected}) as package:
        if fault == 'foreign_module': monkeypatch.setitem(sys.modules, package.name + '.owned', ModuleType('foreign'))
        elif fault == 'unknown_none': monkeypatch.setitem(sys.modules, package.name + '.unapproved', None)
        elif fault == 'root_path': monkeypatch.setattr(sys.modules[package.name], '__path__', [str(tmp_path.parent)])
        else: sys.meta_path.remove(package)
        with pytest.raises(SourceLoaderError): package.import_module('owned')


def test_context_close_removes_only_owned_namespace_and_finder(tmp_path, monkeypatch):
    selected = binding(tmp_path, 'owned.py', 'VALUE = 42\n')
    unrelated = ModuleType('generated_unrelated')
    monkeypatch.setitem(sys.modules, unrelated.__name__, unrelated)
    before = list(sys.meta_path)
    package = OwnedSourcePackage(package_name(), tmp_path, {'owned': selected})
    package.import_module('owned')
    package.close(); package.close()
    assert sys.meta_path == before and sys.modules[unrelated.__name__] is unrelated
    assert package.name not in sys.modules and package.name + '.owned' not in sys.modules
    with pytest.raises(SourceLoaderError): package.import_module('owned')


def test_failed_source_execution_does_not_leave_a_successful_module(tmp_path):
    selected = binding(tmp_path, 'owned.py', 'raise RuntimeError("generated failure")\n')
    name = package_name()
    with pytest.raises(RuntimeError): load_source_module(name, selected, expected_path=selected.path)
    assert name not in sys.modules
    with OwnedSourcePackage(package_name(), tmp_path, {'owned': selected}) as package:
        with pytest.raises(RuntimeError): package.import_module('owned')
        assert package.name + '.owned' not in sys.modules


def test_mutation_during_module_execution_rejects_the_import(tmp_path):
    selected = binding(tmp_path, 'owned.py', 'from pathlib import Path\nPath(__file__).write_bytes(b"changed")\n')
    with OwnedSourcePackage(package_name(), tmp_path, {'owned': selected}) as package:
        with pytest.raises(SourceLoaderError, match='source_changed'): package.import_module('owned')
        assert package.name + '.owned' not in sys.modules


def test_source_size_and_bytecode_file_bindings_are_bounded(tmp_path):
    selected = binding(tmp_path, 'owned.py', '')
    with pytest.raises(SourceLoaderError): replace(selected, size_bytes=MAX_SOURCE_BYTES + 1)
    with pytest.raises(SourceLoaderError): replace(selected, size_bytes=True)
    with pytest.raises(SourceLoaderError): replace(selected, path=tmp_path / 'owned.pyc')
    with pytest.raises(SourceLoaderError): OwnedSourcePackage(package_name(), tmp_path, {})


def test_helper_bootstraps_from_exact_source_without_an_application_package_import(tmp_path):
    helper = Path(__file__).resolve().parents[1] / 'core/training_source_loader.py'
    copied = binding(tmp_path, 'helper.py', helper.read_bytes())
    forged_cache(copied, 'unchecked_hash')
    name = package_name(); module = ModuleType(name); module.__file__ = str(copied.path)
    sys.modules[name] = module
    child_name = package_name()
    try:
        raw = copied.path.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == copied.sha256
        exec(compile(raw, str(copied.path), 'exec', dont_inherit=True), module.__dict__)
        selected = binding(tmp_path, 'generated.py', 'VALUE = 42\n')
        owned = module.SourceFile(selected.path, selected.sha256, selected.size_bytes)
        assert module.load_source_module(child_name, owned, expected_path=selected.path).VALUE == 42
    finally:
        sys.modules.pop(child_name, None); sys.modules.pop(name, None)


@pytest.mark.parametrize('change_identifier', [False, True])
def test_handle_guard_preserves_full_identifiers_without_windows_ctime_assumptions(tmp_path, monkeypatch, change_identifier):
    selected = binding(tmp_path, 'owned.py', 'VALUE = 42\n')
    actual = loader_module.os.fstat
    def observed(descriptor):
        value = actual(descriptor)
        return SimpleNamespace(st_dev=value.st_dev, st_ino=value.st_ino ^ ((1 << 128) if change_identifier else 0),
            st_size=value.st_size, st_mtime_ns=value.st_mtime_ns, st_ctime_ns=value.st_ctime_ns + 1,
            st_file_attributes=getattr(value, 'st_file_attributes', 0))
    monkeypatch.setattr(loader_module.os, 'fstat', observed)
    with OwnedSourcePackage(package_name(), tmp_path, {'owned': selected}) as package:
        if change_identifier:
            with pytest.raises(SourceLoaderError, match='source_changed'): package.import_module('owned')
        else:
            assert package.import_module('owned').VALUE == 42


def test_redirected_source_is_rejected_before_open(tmp_path, monkeypatch):
    selected = binding(tmp_path, 'owned.py', 'raise AssertionError("REDIRECTED SOURCE EXECUTED")\n')
    original = Path.lstat
    def observed(path):
        value = original(path)
        if path != selected.path: return value
        return SimpleNamespace(st_mode=value.st_mode, st_file_attributes=getattr(value, 'st_file_attributes', 0) | 0x400)
    monkeypatch.setattr(Path, 'lstat', observed)
    with OwnedSourcePackage(package_name(), tmp_path, {'owned': selected}) as package:
        with pytest.raises(SourceLoaderError, match='redirected'): package.import_module('owned')
