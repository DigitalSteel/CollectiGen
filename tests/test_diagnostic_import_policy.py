"""Exact import boundary for isolated diagnostic component checks."""
import pytest
from pathlib import Path
from types import FunctionType, ModuleType


PURE_CORE_MODULES = frozenset({
    'core', 'core.connected_version_observation', 'core.connected_version_projection',
})


def assert_diagnostic_import_boundary(module_names):
    """Inspect names only; importing this helper grants no execution authority."""
    forbidden = sorted(name for name in module_names
                       if name.startswith(('PySide6', 'core', 'torch', 'onnxruntime'))
                       and name not in PURE_CORE_MODULES)
    assert not forbidden, f'Unexpected diagnostic imports: {forbidden}'


def _pytest_bootstrap_imports(modules):
    """Attribute one existing pytest helper, without admitting it to products.

    Inspect source-module/function identities only. No path guard is executed,
    no profile/data is read, and no module is removed from the interpreter.
    """
    root = Path(__file__).absolute().parents[1]
    expected = {
        'conftest': root / 'conftest.py',
        'tools.test_profile_isolation': root / 'tools/test_profile_isolation.py',
        'core.profile_paths': root / 'core/profile_paths.py',
    }
    for name, path in expected.items():
        module = modules.get(name)
        if type(module) is not ModuleType or type(getattr(module, '__file__', None)) is not str:
            return frozenset()
        try:
            if Path(module.__file__).absolute() != path:
                return frozenset()
        except (OSError, ValueError):
            return frozenset()
    conftest = modules['conftest']
    isolation = modules['tools.test_profile_isolation']
    profile = modules['core.profile_paths']
    directory = getattr(profile, 'unredirected_directory', None)
    validated = getattr(isolation, 'validated_profile', None)
    if (type(directory) is not FunctionType or type(validated) is not FunctionType
        or directory.__module__ != 'core.profile_paths'
        or validated.__module__ != 'tools.test_profile_isolation'
        or getattr(isolation, 'unredirected_directory', None) is not directory
        or getattr(conftest, 'unredirected_directory', None) is not directory
        or getattr(conftest, 'validated_profile', None) is not validated):
        return frozenset()
    return frozenset({'core.profile_paths'})


def assert_pytest_diagnostic_import_boundary(modules):
    """Apply the strict policy after exact pytest-bootstrap attribution only."""
    bootstrap = _pytest_bootstrap_imports(modules)
    assert_diagnostic_import_boundary(name for name in modules if name not in bootstrap)


def test_exact_pure_modules_and_standard_dependencies_allowed():
    assert_diagnostic_import_boundary(PURE_CORE_MODULES | {'sys', 'json', 'suite_core'})


@pytest.mark.parametrize('name', [
    'core.settings', 'core.image_record', 'core_unreviewed',
    'core.connected_version_projection.extra', 'core.connected_version_observation_extra',
    'core.profile_paths', 'core.profile_paths.extra',
    'PySide6', 'PySide6.QtWidgets', 'torch', 'torch.cuda',
    'onnxruntime', 'onnxruntime.capi',
])
def test_unreviewed_or_heavy_module_rejected(name):
    with pytest.raises(AssertionError, match='Unexpected diagnostic imports'):
        assert_diagnostic_import_boundary(PURE_CORE_MODULES | {name})
