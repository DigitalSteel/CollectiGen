"""Bound typed intent uses the canonical draft transaction, never a run registry."""
import json
import pytest
from tests.test_training_profile_companions import setup
from core.collection_training_version import capture_collection_training_version
from core.training_plan_drafts import TrainingPlanDraftStore, TrainingPlanDraftError
from core import training_profile_companions as lineage


def test_typed_registration_reopens_with_exact_ordinary_collection_binding(tmp_path):
    collection, paths, current, preparation, versions, drafts = setup(tmp_path)
    registered = drafts.save_preparation(preparation, versions, collection, 'Bound intent')
    ordinary = TrainingPlanDraftStore(drafts.path).all_drafts()[0]
    assert ordinary.draft_id == registered.draft_id
    assert ordinary.collection_version == json.loads(preparation.version.to_bytes())
    assert ordinary.collection_version['version']['candidate_plan'] == ordinary.plan_manifest
    reloaded = lineage.ProfileCompanionDraftStore(drafts.path).reload_preparation(
        registered.draft_id, versions, collection, current)
    assert reloaded.preparation.version.version_id == ordinary.collection_version['version_id']
    assert not reloaded.execution_ready


def test_other_valid_collection_version_companion_refuses_before_write(tmp_path):
    collection, paths, current, preparation, versions, drafts = setup(tmp_path)
    drafts.save_manifest(current.to_manifest_dict(), 'Original')
    before = drafts.path.read_bytes()
    gid = preparation.version.to_dict()['collection']['id']
    collection.edit(gid, 'Changed collection', '', expected_revision=collection.snapshot()[1])
    other = capture_collection_training_version(collection, gid, current)
    other_preparation = lineage.profile_api.prepare(other, current, preparation.profile)
    companion = lineage.companion_for(other_preparation)
    with pytest.raises(TrainingPlanDraftError, match='exact Collection draft version'):
        drafts.save_manifest(current.to_manifest_dict(), 'Wrong binding', companion=companion,
            collection_version=json.loads(preparation.version.to_bytes()))
    assert drafts.path.read_bytes() == before
    assert len(TrainingPlanDraftStore(drafts.path).all_drafts()) == 1


def test_ordinary_manifest_default_retains_unbound_schema(tmp_path):
    collection, paths, current, preparation, versions, drafts = setup(tmp_path)
    saved = drafts.save_manifest(current.to_manifest_dict(), 'Legacy intent').draft
    assert saved.collection_version is None
    assert 'collection_version' not in saved.to_dict()
