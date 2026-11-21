"""Canonical read-admission on generated roots; no host/default/export execution."""
import ast
from contextlib import contextmanager
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import pytest


@pytest.fixture
def facade(monkeypatch):
    directory = Path(__file__).resolve().parents[1] / "core"
    package_name = "_learning_catalog_read_review"
    package = ModuleType(package_name)
    package.__path__ = [str(directory)]
    monkeypatch.setitem(sys.modules, package_name, package)
    modules = []
    for leaf in ("catalog_identity_codec", "catalog_admission"):
        name = package_name + "." + leaf
        spec = importlib.util.spec_from_file_location(name, directory / (leaf + ".py"))
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, name, module)
        spec.loader.exec_module(module)
        modules.append(module)
    return SimpleNamespace(codec=modules[0], admission=modules[1])


@pytest.fixture
def observed(tmp_path):
    events = []

    class RulePairAdmission:
        def __init__(self, root):
            self.root = root

        @contextmanager
        def admit(self):
            events.append(("enter", self.root))
            try:
                yield
            finally:
                events.append(("exit", self.root))

    def state(path):
        return (sha256(path.read_bytes()).hexdigest(),) if path.exists() else None

    def recovery(path):
        raw = path.read_bytes()
        return raw, (sha256(raw).hexdigest(),)

    def receipt(path, root):
        assert path.parent.parent == root / "backups/knowledge-pack-import"
        raw, stamp = recovery(path)
        value = json.loads(raw)
        if value.get("status") not in {"pending", "complete", "restored"}:
            raise ValueError("Malformed synthetic receipt")
        return value, stamp

    native = SimpleNamespace(RulePairAdmission=RulePairAdmission,
        _export_path_state=state, _recovery_bytes=recovery, _read_pack_receipt=receipt)
    return SimpleNamespace(root=tmp_path, native=native, events=events)


def enroll(facade, observed):
    path = observed.root / facade.admission.HEADER
    path.parent.mkdir(parents=True)
    identity = facade.codec.CatalogIdentity(
        "11111111-1111-1111-1111-111111111111",
        "22222222-2222-2222-2222-222222222222")
    path.write_bytes(facade.codec.encode_identity(identity))
    return path


def write_receipt(observed, *, status="complete"):
    path = observed.root / "backups/knowledge-pack-import/generated/recovery.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"schema_version": 5, "status": status}), encoding="utf-8")
    return path


def test_legacy_and_enrolled_read_scope_retains_exclusion(facade, observed):
    admission = facade.admission
    with admission.catalog_admission(observed.root, observed.native, role="export_plan") as legacy:
        assert not legacy.enrolled
    enroll(facade, observed)
    write_receipt(observed)
    with admission.catalog_admission(observed.root, observed.native, role="export") as enrolled:
        assert enrolled.enrolled and enrolled.receipt_epoch
        assert enrolled.catalog_id.endswith("22222222-2222-2222-2222-222222222222")
    assert [event for event, _ in observed.events] == ["enter", "exit", "enter", "exit"]
    assert admission._ACTIVE.get() is None


def test_pending_receipt_refuses_before_read_body(facade, observed):
    enroll(facade, observed)
    write_receipt(observed, status="pending")
    with pytest.raises(RuntimeError, match="Pending catalog operation"):
        with facade.admission.catalog_admission(observed.root, observed.native, role="export"):
            pytest.fail("Pending operation must prevent the body")
    assert facade.admission._ACTIVE.get() is None


@pytest.mark.parametrize("change", ["header", "receipt", "enrollment"])
def test_changed_observation_holds_and_resets_context(facade, observed, change):
    if change != "enrollment":
        header = enroll(facade, observed)
        receipt = write_receipt(observed)
    with pytest.raises(RuntimeError, match="header changed|history changed|enrolled during"):
        with facade.admission.catalog_admission(observed.root, observed.native, role="export_plan"):
            if change == "header":
                value = json.loads(header.read_bytes())
                value["incarnation_id"] = "33333333-3333-3333-3333-333333333333"
                header.write_text(json.dumps(value), encoding="utf-8")
            elif change == "receipt":
                receipt.write_text('{"schema_version":5,"status":"restored"}', encoding="utf-8")
            else:
                enroll(facade, observed)
    assert facade.admission._ACTIVE.get() is None


def test_receipt_enrollment_without_header_and_malformed_header_refuse(facade, observed):
    write_receipt(observed)
    for raw in (None, b"not-json"):
        if raw is not None:
            path = observed.root / facade.admission.HEADER
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        with pytest.raises(ValueError):
            with facade.admission.catalog_admission(observed.root, observed.native, role="export"):
                pytest.fail("Invalid identity must prevent the body")


def test_nested_scope_reuses_exact_root_and_refuses_recursive_import(facade, observed):
    admission = facade.admission
    with admission.catalog_admission(observed.root, observed.native, role="export") as outer:
        with admission.catalog_admission(observed.root, observed.native, role="export_plan") as inner:
            assert inner is outer
        with pytest.raises(RuntimeError, match="Cross-catalog"):
            with admission.catalog_admission(observed.root / "other", observed.native, role="export"):
                pytest.fail("Cross-catalog nesting must refuse")
        with pytest.raises(RuntimeError, match="Recursive Pack import"):
            with admission.catalog_admission(observed.root, observed.native, role="import"):
                pytest.fail("Nested import must refuse")
    assert [event for event, _ in observed.events] == ["enter", "exit"]


@pytest.mark.parametrize("name,role", [
    ("plan_knowledge_pack_export", "export_plan"), ("export_knowledge_pack", "export")])
@pytest.mark.parametrize("fail", [False, True])
def test_exact_public_wrapper_enters_guard_before_unchanged_body(monkeypatch, name, role, fail):
    source = Path(__file__).resolve().parents[1] / "core/knowledge_pack.py"
    parsed = ast.parse(source.read_bytes())
    wrapper = next(node for node in parsed.body if isinstance(node, ast.FunctionDef) and node.name == name)
    module = ModuleType("_learning_export_wrapper_review")
    monkeypatch.setitem(sys.modules, module.__name__, module)
    events = []

    @contextmanager
    def guard(root, native, *, role):
        assert native is module
        events.append(("enter", role))
        try:
            yield
        finally:
            events.append(("exit", role))

    def body(*args, **kwargs):
        assert events == [("enter", role)]
        events.append(("body", role))
        if fail:
            raise ValueError("Synthetic body refusal")
        return "synthetic-result"

    module.__dict__.update(Path=Path, catalog_admission=guard,
        KnowledgePackExportPlan=object, _plan_knowledge_pack_export_admitted=body,
        _export_knowledge_pack_admitted=body)
    isolated = ast.Module(body=[wrapper], type_ignores=[])
    exec(compile(isolated, str(source) + ":public-wrapper-only", "exec"), module.__dict__)
    if fail:
        with pytest.raises(ValueError, match="Synthetic body refusal"):
            getattr(module, name)(Path("synthetic-unused-root"))
    else:
        assert getattr(module, name)(Path("synthetic-unused-root")) == "synthetic-result"
    assert events == [("enter", role), ("body", role), ("exit", role)]
