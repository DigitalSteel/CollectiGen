"""Source-only closure: synthetic inputs, no GPU/native/private operations."""
from io import BytesIO
import json
from pathlib import Path
from types import SimpleNamespace as NS
import zipfile

import pytest


def test_selected_component_modules_belong_to_the_qualified_source_tree():
    import core.learning_library
    import core.ai_runtime_residency
    import core.setup_operation_queue
    import qt_app.onboarding_dialog
    from suite_core.knowledge import pack_container
    root=Path(__file__).resolve().parents[1]
    for module in (core.learning_library,core.ai_runtime_residency,
                   core.setup_operation_queue,qt_app.onboarding_dialog,pack_container):
        assert Path(module.__file__).resolve().is_relative_to(root)
    manifest=json.loads((root/'tools/public-source-manifest.json').read_text(encoding='utf-8'))
    assert manifest['files'].count('suite_core/knowledge/pack_container.py')==1


def test_pack_leaf_budget_checks_never_open_member_payloads():
    from suite_core.knowledge.pack_container import checked_archive_entries
    class Archive:
        def infolist(self):return [NS(file_size=4),NS(file_size=4)]
        def open(self,*a,**k):pytest.fail('Archive payload not authorized by metadata budget check')
    archive=Archive()
    assert len(checked_archive_entries(archive,max_files=2,max_uncompressed_bytes=8))==2
    for limits in ({'max_files':1},{'max_uncompressed_bytes':7},{'max_member_bytes':3}):
        with pytest.raises(ValueError):checked_archive_entries(archive,**limits)


def test_pack_leaf_depth_guard_preserves_quoted_unknown_values():
    from suite_core.knowledge.pack_container import validate_json_depth
    valid=json.dumps({'future':'[{}] and escaped " quotation','values':[None,False,17]}).encode()
    validate_json_depth(valid)
    validate_json_depth(b'['*64+b'0'+b']'*64)
    with pytest.raises(ValueError):validate_json_depth(b'['*65+b'0'+b']'*65)
    assert json.loads(valid)['values']==[None,False,17]


def test_memory_review_uses_only_injected_measurements(monkeypatch):
    import core.ai_interrogation as ai
    import core.ai_runtime_residency as residency
    key=NS(provider='CUDAExecutionProvider',device_index=0)
    spec=NS(key=key,display_name='Synthetic model',estimated_memory_mib=2048)
    monkeypatch.setattr(ai,'configured_runtime_specs',lambda *a,**k:(spec,))
    monkeypatch.setattr(residency,'_default_free_memory_probe',lambda *a:pytest.fail('No GPU probe authorized'))
    calls=[]
    text=residency.preparation_memory_review(NS(),NS(suggest_sdxl_tags=True,suggest_plain_language=False),probe=lambda value:calls.append(value) or 4096)
    assert calls==[key] and '4,096 MiB measured free' in text and '3,072 MiB admission requirement' in text
    assert 'does not bypass model readiness' in text


def test_retired_source_helper_is_conservative_without_native_history():
    from core.confirmed_tag_identity import retired_refinement_hold
    assert 'unavailable' in retired_refinement_hold(NS(removed_archive_for_tag=lambda _:None),'synthetic')
    assert 'does not establish' in retired_refinement_hold(NS(removed_archive_for_tag=lambda _:object()),'synthetic')


def test_setup_service_accessor_reuses_original_settings_without_queue_work():
    from core.setup_operation_queue import SetupOperationQueue
    owner=object.__new__(SetupOperationQueue);owner.settings=object()
    calls=[];service=object()
    owner.dependency_service_factory=lambda settings:calls.append(settings) or service
    assert owner.dependency_service() is service and calls==[owner.settings]
    with pytest.raises(ValueError,match='factory'):
        SetupOperationQueue(object(),object(),object(),Path('synthetic-not-written'),dependency_service_factory=object())
