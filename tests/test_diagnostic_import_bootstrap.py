"""QA-03F: namespace attribution never changes strict product dependency policy."""
import sys
from types import ModuleType

import pytest

from test_diagnostic_import_policy import (
    PURE_CORE_MODULES, _pytest_bootstrap_imports,
    assert_diagnostic_import_boundary, assert_pytest_diagnostic_import_boundary,
)


def context():
    names = PURE_CORE_MODULES | {
        'conftest', 'tools.test_profile_isolation', 'core.profile_paths',
    }
    return {name: sys.modules.get(name) for name in names}


def clone(module):
    copied = ModuleType(module.__name__)
    copied.__dict__.update(module.__dict__)
    return copied


def test_real_pytest_bootstrap_is_attributed_without_mutating_modules():
    modules = context()
    before = dict(modules)
    assert _pytest_bootstrap_imports(modules) == {'core.profile_paths'}
    assert_pytest_diagnostic_import_boundary(modules)
    assert modules == before
    # The SAME name is still refused by the product policy; it was not added
    # to PURE_CORE_MODULES or accepted through a generic exemption argument.
    assert 'core.profile_paths' not in PURE_CORE_MODULES
    with pytest.raises(AssertionError, match='core.profile_paths'):
        assert_diagnostic_import_boundary(modules)


@pytest.mark.parametrize('missing', ['conftest', 'tools.test_profile_isolation'])
def test_product_namespace_without_bootstrap_provenance_is_refused(missing):
    modules = context()
    modules.pop(missing)
    assert not _pytest_bootstrap_imports(modules)
    with pytest.raises(AssertionError, match='core.profile_paths'):
        assert_pytest_diagnostic_import_boundary(modules)


@pytest.mark.parametrize('name', ['conftest', 'tools.test_profile_isolation', 'core.profile_paths'])
def test_foreign_bootstrap_module_path_is_refused(name):
    modules = context()
    modules[name] = clone(modules[name])
    modules[name].__file__ = 'foreign-source.py'
    assert not _pytest_bootstrap_imports(modules)
    with pytest.raises(AssertionError, match='core.profile_paths'):
        assert_pytest_diagnostic_import_boundary(modules)


@pytest.mark.parametrize('name,attribute', [
    ('conftest', 'unredirected_directory'), ('conftest', 'validated_profile'),
    ('tools.test_profile_isolation', 'unredirected_directory'),
    ('tools.test_profile_isolation', 'validated_profile'),
    ('core.profile_paths', 'unredirected_directory'),
])
def test_mismatched_original_function_bindings_are_refused(name, attribute):
    modules = context()
    modules[name] = clone(modules[name])
    setattr(modules[name], attribute, lambda *args: None)
    assert not _pytest_bootstrap_imports(modules)
    with pytest.raises(AssertionError, match='core.profile_paths'):
        assert_pytest_diagnostic_import_boundary(modules)


@pytest.mark.parametrize('name', [
    'core.settings', 'core.image_record', 'core_unreviewed',
    'core.profile_paths.extra', 'core.connected_version_projection.extra',
    'PySide6', 'PySide6.QtWidgets', 'torch', 'torch.cuda',
    'onnxruntime', 'onnxruntime.capi',
])
def test_exact_bootstrap_attribution_cannot_hide_other_product_imports(name):
    modules = context()
    modules[name] = None
    with pytest.raises(AssertionError, match='Unexpected diagnostic imports'):
        assert_pytest_diagnostic_import_boundary(modules)


def test_no_profile_helper_needs_no_exemption_or_profile_access():
    modules = {name: None for name in PURE_CORE_MODULES | {'sys', 'json'}}
    assert not _pytest_bootstrap_imports(modules)
    assert_pytest_diagnostic_import_boundary(modules)
