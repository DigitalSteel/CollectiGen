"""Behavioral guardrails for the bounded September maintainer Tag review."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.content_sensitivity import effective_rating, effective_tag_sensitivity
from core.default_sync import load_effective_tag_defaults
from core.relationship_store import RelationshipStore
from core.tag_database import TagDatabase, TagRecord


DEFAULTS = Path(__file__).resolve().parents[1] / 'data' / 'defaults'


@pytest.fixture(scope='module')
def records():
    return {p['id']: TagRecord.from_dict(p) for p in load_effective_tag_defaults(DEFAULTS).tags}


def test_clothing_and_missing_anatomy_do_not_overstate_or_lower_ratings(records, tmp_path):
    no_nipples = records['no_nipples']
    assert no_nipples.content_sensitivity.classification_status == 'intentionally_unclassified'
    assert no_nipples.content_sensitivity.minimum_rating == ''
    assert no_nipples.content_sensitivity.content_flags == []
    inherited = SimpleNamespace(effective_sensitivity=lambda _: ('questionable', 'parent', 'inherited'))
    assert effective_tag_sensitivity(no_nipples, inherited) == ('', None, 'explicit_none')
    assert effective_tag_sensitivity(records['nude'])[0] == 'sensitive'
    assert records['nude'].content_sensitivity.content_flags == ['nudity']
    assert effective_tag_sensitivity(records['no_panties'])[0] == 'questionable'

    database = TagDatabase(tmp_path / 'tags.json')
    database.tags = {key: records[key] for key in ('nude', 'no_nipples', 'no_panties')}
    database._rebuild_lookup()
    annotation = lambda tags: SimpleNamespace(all_structured_tags=lambda: tags)
    assert effective_rating(annotation(['nude', 'no nipples']), database) == 'sensitive'
    assert effective_rating(annotation(['nude', 'no panties']), database) == 'questionable'
    assert effective_rating(annotation(['nude', 'explicit']), database) == 'explicit'


def test_exact_new_semantics_do_not_detach_material_or_color(records):
    relationships = list(RelationshipStore(DEFAULTS / 'relationships.json').relationships.values())
    for source, target in [('lavafall', 'lava'), ('licking_breast', 'licking'),
                           ('yellow_platform_sandals', 'platform_sandals')]:
        links = [r for r in relationships if r.kind == 'specificity' and r.source_endpoint.id == source and not r.disabled]
        assert len(links) == 1
        assert [e.id for e in links[0].target_endpoints] == [target]
        assert not [r for r in relationships if r.kind == 'entailment' and r.source_endpoint.id == source and not r.disabled]
        assert records[source].notes
    assert records['lavafall'].category == 'scene_background'
    assert records['licking_breast'].category == 'licking'
    modifiers = [r for r in relationships if r.kind == 'modifier_value' and r.source_endpoint.id == 'yellow_platform_sandals' and not r.disabled]
    assert len(modifiers) == 1
    assert 'yellow' in [e.id for e in modifiers[0].endpoints]
    assert dict(modifiers[0].details)['base_tag_id'] == 'platform_sandals'


def test_cheek_marks_do_not_infer_emotion_or_physical_material(records, tmp_path):
    from core.related_tag_suggestions import RelatedTagSuggestionService

    assert records['blush_stickers'].category == 'facial_mark'
    database = TagDatabase(tmp_path / 'tags.json')
    database.tags = dict(records)
    database._rebuild_lookup()
    suggestions = RelatedTagSuggestionService(database).suggest(['blush stickers'], max_depth=3)
    assert not {'blush', 'sticker', 'embarrassed', 'makeup'} & {item.display for item in suggestions}


def test_clothing_cutout_minimum_preserves_stronger_image_evidence(records, tmp_path):
    assert effective_tag_sensitivity(records['cleavage_cutout'])[0] == 'sensitive'
    assert records['cleavage_cutout'].content_sensitivity.content_flags == ['suggestive clothing']
    database = TagDatabase(tmp_path / 'tags.json')
    database.tags = dict(records)
    database._rebuild_lookup()
    annotation = lambda tags: SimpleNamespace(all_structured_tags=lambda: tags)
    assert effective_rating(annotation(['cleavage cutout']), database) == 'sensitive'
    assert effective_rating(annotation(['cleavage cutout', 'questionable']), database) == 'questionable'
    assert effective_rating(annotation(['cleavage cutout', 'explicit']), database) == 'explicit'


def test_judy_identity_has_source_and_no_forced_outfit(records):
    import json
    relationships = list(RelationshipStore(DEFAULTS / 'relationships.json').relationships.values())
    source = [r for r in relationships if r.kind == 'character_source' and r.source_endpoint.id == 'judy_hopps_zootopia' and not r.disabled]
    assert len(source) == 1
    assert [e.id for e in source[0].target_endpoints] == ['zootopia']
    character = next(c for c in json.loads((DEFAULTS / 'characters.json').read_text(encoding='utf-8'))['characters'] if c['id'] == 'judy_hopps_zootopia')
    assert character['sdxl_tags'] == []
    assert records['judy_hopps_(zootopia)'].category == 'character_identity'
    assert records['zootopia'].category == 'copyright_series'

def test_restored_broad_facts_keep_identity_without_inventing_details(records, tmp_path):
    from core.related_tag_suggestions import RelatedTagSuggestionService
    selected = {
        'asian': 'subject_background', 'egyptian': 'subject_background',
        'human': 'species', 'octarian': 'species', 'spirit': 'spirit_undead',
        'white_tiger_girl': 'humanoid_species', 'kemonomimi': 'anthropomorphic',
        'highleg_swimsuit': 'swimsuit', 'o_ring_swimsuit': 'swimsuit',
        'black_leather_jacket': 'jacket', 'hand_in_panties': 'sex',
        'black_footwear': 'clothing_footwear', 'holding_footwear': 'holding',
        'gradient_skin': 'appearance_skin', 'starry_background': 'scene_background',
    }
    for stable_id, category in selected.items():
        assert records[stable_id].category == category
        assert 'retirement_guidance' not in records[stable_id].to_dict()
    assert records['asian'].concept_id is None
    assert any(p.get('research_url') == 'https://safebooru.donmai.us/wiki_pages/asian' for p in records['asian'].provenance)
    assert any(p.get('source_version') == 'km04_semantic_retirement_correction_20260909' for p in records['asian'].provenance)
    assert records['egyptian'].concept_id is None
    database = TagDatabase(tmp_path / 'tags.json')
    database.tags = dict(records)
    database._rebuild_lookup()
    service = RelatedTagSuggestionService(database)
    for source, forbidden in {
        'asian': {'japan', 'black hair', 'dark skin', 'human'},
        'white tiger girl': {'white fur', 'stripes', 'tiger ears', 'tiger tail'},
        'black footwear': {'black boots', 'black shoes', 'black'},
        'highleg swimsuit': {'highleg bikini', 'highleg one-piece swimsuit'},
        'hand in panties': {'hand in own panties', "hand in another's panties"},
        'starry background': {'night', 'space', 'starry sky background'},
    }.items():
        assert not forbidden & {item.display for item in service.suggest([source], max_depth=3)}
    relationships = list(RelationshipStore(DEFAULTS / 'relationships.json').relationships.values())
    # Restoring source records must not resurrect the removed speculative paths.
    blocked_sources = {'asian', 'egyptian', 'white_tiger_girl', 'kemonomimi', 'highleg_swimsuit', 'hand_in_panties'}
    assert not [r for r in relationships if not r.disabled and r.kind in {'specificity', 'entailment'}
                and r.source_endpoint.id in blocked_sources]


def test_restored_identity_context_is_separate_from_confirmation_and_projection():
    from core.consumer_policies import ConsumerPolicyStore, ConsumerPolicyResolver
    resolver = ConsumerPolicyResolver((ConsumerPolicyStore(DEFAULTS / 'consumer_policies.json', expected_layer='default'),))
    for stable_id in ('asian', 'egyptian', 'human', 'spirit', 'octarian', 'greek_clothes'):
        decision = resolver.resolve('image_identification', tag_id=stable_id)
        assert decision.mode == 'manual_context_only'
        assert not decision.permits_fact_expansion
        assert not decision.permits_related_review
        assert resolver.resolve('maximal_image_knowledge', tag_id=stable_id).mode == 'retain_when_confirmed'
        assert resolver.resolve('training_projection', tag_id=stable_id).mode == 'conditional_projection'


def test_reviewed_restoration_rejects_stale_identity_cohort_and_duplicates():
    import copy
    from core.reviewed_tag_semantics import reviewed_tag_retirement_plan, reviewed_tag_restoration_plan
    tags = [{'id': 'broad', 'display': 'broad'}]
    prior = {'cohort_id': 'original', 'selection': {'retirement_candidates': ['broad'],
             'existence_dispositions': [{'candidate': 'broad', 'action': 'retire_candidate', 'reason': 'Too broad.'}]}}
    correction = {'cohort_id': 'correction', 'restorations': [
        {'id': 'broad', 'tag': 'broad', 'retirement_cohort': 'original', 'previous_reason': 'Too broad.', 'reason': 'Valid broad fact.'}]}
    assert reviewed_tag_retirement_plan(tags, [prior, correction]) == {}
    assert reviewed_tag_restoration_plan(tags, [prior, correction]) == {'broad': 'broad'}
    for key, value in [('id', 'other'), ('tag', 'other'), ('retirement_cohort', 'missing'), ('previous_reason', 'Changed reason'), ('reason', '')]:
        invalid = copy.deepcopy(correction)
        invalid['restorations'][0][key] = value
        with pytest.raises(ValueError, match='stale or incomplete'):
            reviewed_tag_restoration_plan(tags, [prior, invalid])
    for compatibility in ('broad', ['broad', 'broad'], ['']):
        invalid = copy.deepcopy(correction)
        invalid['restorations'][0]['compatibility_ids'] = compatibility
        with pytest.raises(ValueError, match='compatibility IDs'):
            reviewed_tag_restoration_plan(tags, [prior, invalid])
    invalid = copy.deepcopy(correction)
    invalid['restorations'][0].update(id='wrong', compatibility_ids=['broad'])
    with pytest.raises(ValueError, match='stale or incomplete'):
        reviewed_tag_restoration_plan(tags, [prior, invalid])
    invalid = copy.deepcopy(correction)
    invalid['restorations'] *= 2
    with pytest.raises(ValueError, match='stale or incomplete'):
        reviewed_tag_restoration_plan(tags, [prior, invalid])


def test_shipped_restoration_preserves_personal_tombstone_until_explicit_restore(tmp_path, records):
    import json
    from core.default_sync import sync_promoted_defaults, shipped_tag_record
    defaults = tmp_path / 'defaults'; defaults.mkdir()
    user = tmp_path / 'user'; user.mkdir()
    (defaults / 'promoted_tags.json').write_text(json.dumps({'schema_version': 5,
        'tags': [records['asian'].to_dict()], 'removed_tag_ids': [], 'merged_tag_ids': {}}), encoding='utf-8')
    (user / 'tags.json').write_text(json.dumps({'schema_version': TagDatabase.SCHEMA_VERSION,
        'tags': [], 'removed_tag_ids': ['asian']}), encoding='utf-8')
    sync_promoted_defaults(defaults, user)
    database = TagDatabase(user / 'tags.json')
    assert database.find('asian') is None
    recovery = shipped_tag_record(defaults, 'asian')
    restored = database.restore_removed_tag('asian', stable_id='asian', recovery_record=recovery)
    assert restored.category == 'subject_background'
    assert restored.notes == records['asian'].notes
    database.save()
    assert TagDatabase(user / 'tags.json').find('asian').id == 'asian'
