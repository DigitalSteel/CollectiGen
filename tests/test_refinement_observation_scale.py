"""Synthetic 20k component budget: actual editor delivery through choice construction.

Dialog exec is intercepted to exclude human decision time. This is not a complete
visible journey or packaged acceptance. No retained fixture is read or reused.
"""
import json
import os
import time
from pathlib import Path
from uuid import uuid4

import pytest
from PySide6.QtWidgets import QDialog
from tests.test_editor_refinement_observation import coordinated, wait, click_review
from tests.test_relation_native_editor_ui import native_editor


@pytest.fixture(autouse=True)
def scaled_profile(monkeypatch):
    import tests.test_relation_native_editor_ui as ui
    from core.knowledge_lifecycle import enroll_current
    from core.tag_database import TagDatabase
    from core.tag_semantic_relationships import TagSemanticRelationshipService
    original = ui.native_profile
    def generated(root):
        kg, cats, semantic, policies, annotation = original(root)
        row = json.loads(kg.path.read_text(encoding='utf-8'))
        row['tags'].extend(dict(id='bulk.'+str(i), display='synthetic detail '+str(i),
            category='footwear', future={'keep': True}) for i in range(20000))
        env = cats.lifecycle_envelope
        row['knowledge_lifecycle'] = json.loads(enroll_current(namespace_id=env.namespace_id,
            enrollment_id=env.enrollment_id, entity_kind='tag',
            effective_ids=[v['id'] for v in row['tags']],
            prepared_tokens={v['id']:str(uuid4()) for v in row['tags']}).to_bytes())
        kg.path.write_text(json.dumps(row), encoding='utf-8')
        kg = TagDatabase(kg.path)
        semantic = TagSemanticRelationshipService(kg,
            default_path=root/'data/defaults/relationships.json',
            user_path=root/'data/user/relationships.json')
        return kg, cats, semantic, policies, annotation
    monkeypatch.setattr(ui, 'native_profile', generated)


def test_20k_actual_foreground_request_and_delivery_budget(coordinated, qt_test_scope, monkeypatch):
    import qt_app.refinement_observation as module
    from qt_app.tag_identity_review import RetiredImageTagDialog
    from core.relation_rule_service import FrozenPayload
    open_editor, image, profile, jobs = coordinated
    editor = open_editor()
    before = editor.record.sidecar_path.read_bytes()
    pixels = image.read_bytes()
    preparation = []; delivery = []; to_dialog = []; observed = []; started = []
    prepare = module.prepare_editor_observation
    deliver = module.EditorRefinementObservation._deliver
    observe = module.observe_native_request
    def timed_prepare(*args):
        start = time.perf_counter(); result = prepare(*args)
        preparation.append(time.perf_counter()-start)
        return result
    def timed_deliver(self):
        if self._outcome is None or not self._scope.physically_drained():
            return deliver(self)
        started.append(time.perf_counter())
        try: return deliver(self)
        finally: delivery.append(time.perf_counter()-started[-1])
    def worker(*args, **kwargs):
        result = observe(*args, **kwargs); observed.append(result); return result
    def reject(dialog):
        to_dialog.append(time.perf_counter()-started[-1])
        assert dialog.occurrence.count() == 2
        assert dialog.choices.topLevelItemCount() > 0
        return QDialog.Rejected
    monkeypatch.setattr(module, 'prepare_editor_observation', timed_prepare)
    monkeypatch.setattr(module.EditorRefinementObservation, '_deliver', timed_deliver)
    monkeypatch.setattr(module, 'observe_native_request', worker)
    monkeypatch.setattr(RetiredImageTagDialog, 'exec', reject)
    # Full observation payload decoding must remain off this foreground path.
    import threading
    owner = threading.get_ident(); decode = FrozenPayload.to_value
    def guarded(payload):
        if threading.get_ident() == owner:
            assert len(payload.canonical_json) < 100000, 'Full snapshot decode on foreground'
        return decode(payload)
    monkeypatch.setattr(FrozenPayload, 'to_value', guarded)
    for _ in range(2):
        click_review(editor, qt_test_scope)
        wait(qt_test_scope, lambda: editor._refinement_observation is not None
             and not editor._refinement_observation.busy)
    assert len(preparation) == 4 and len(delivery) == len(to_dialog) == 2
    result = dict(total_tags=len(profile[0].tags), preparation=preparation,
        actual_delivery=delivery, to_dialog=to_dialog,
        snapshot_bytes=len(observed[0].payload.canonical_json.encode('utf-8')))
    output = os.environ.get('REFINEMENT_SCALE_RESULT')
    if output:
        path = Path(output).resolve()
        assert path.is_relative_to(Path(__file__).resolve().parents[1]/'.tmp')
        path.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    assert max(preparation+delivery) < .25, result
    monkeypatch.setattr(FrozenPayload, 'to_value', decode)
    from core.relation_native_snapshot import capture_live_refinement
    for snapshot in observed:
        extra = snapshot.payload.to_value()['extra_dependencies']
        assert snapshot == capture_live_refinement(*profile, source_id='source',
            source_value='white footwear', extra_dependencies=extra)
    assert editor.record.sidecar_path.read_bytes() == before and image.read_bytes() == pixels
    assert not editor._pending_scoped_tag_additions and editor.close()
