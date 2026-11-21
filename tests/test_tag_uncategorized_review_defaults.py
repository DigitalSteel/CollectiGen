"""Reviewed organization must preserve identity and evidence boundaries."""
import json
from pathlib import Path

import pytest

from core.category_registry import CategoryRegistry
from core.consumer_policies import ConsumerPolicyResolver, ConsumerPolicyStore
from core.default_sync import load_effective_tag_defaults, sync_promoted_defaults
from core.tag_alias_relationships import TagAliasRelationshipService
from core.tag_database import TagDatabase


DEFAULTS = Path(__file__).resolve().parents[1] / 'data/defaults'


@pytest.fixture(scope='module')
def compiled():
    result = load_effective_tag_defaults(DEFAULTS)
    assert not result.findings
    return result


def test_source_year_organization_does_not_become_scene_time_or_fact_authority(compiled, tmp_path):
    tags = {r['id']: r for r in compiled.tags}
    categories = CategoryRegistry(DEFAULTS / 'categories.json', tmp_path / 'categories.json')
    assert categories.get('source_year').parent_id == 'source_metadata'
    assert categories.get('source_metadata').base_tag_policy == 'none'
    assert categories.get('source_year').base_tag_policy == 'none'
    resolver = ConsumerPolicyResolver([
        ConsumerPolicyStore(DEFAULTS / 'consumer_policies.json', expected_layer='default')
    ])
    assert not resolver.authority_error
    for year in map(str, range(2007, 2025)):
        assert tags[year]['category'] == 'source_year'
        assert tags[year]['notes'].startswith('Source-year compatibility vocabulary')
        for consumer in ('image_identification', 'training_projection', 'generation_prompt_planning'):
            assert resolver.resolve(consumer, tag_id=year).mode == 'exclude_from_consumer'
    for decade in ('1970s_style', '1980s_(style)', '1990s_(style)', '2000s_style'):
        assert tags[decade]['category'] == 'uncategorized'


def test_typo_and_exact_alternate_names_resolve_without_collapsing_distinct_meanings(compiled, tmp_path):
    path = tmp_path / 'tags.json'
    path.write_text(json.dumps({'tags': list(compiled.tags)}), encoding='utf-8')
    tags = TagDatabase(path)
    aliases = TagAliasRelationshipService(tags, default_path=DEFAULTS / 'relationships.json',
                                         user_path=tmp_path / 'relationships.json')
    assert 'metalic_luster' not in tags.tags
    assert compiled.merged_tag_ids['metalic_luster'] == 'metallic_luster'
    for name, canonical in [('metalic luster', 'metallic luster'),
                            ('nami from one piece', 'nami (one piece)'),
                            ('roronoa zoro from one piece', 'roronoa zoro'),
                            ('with purple hair', 'purple hair')]:
        assert aliases.resolve(name).resolved
        assert aliases.resolve(name).tag_id == aliases.resolve(canonical).tag_id
    for exact, broader in [('oversaturated', 'saturated'), ('thick hair', 'long hair'),
                           ('high-waist', 'high-waist pants'),
                           ('wearing a purple crop top', 'crop top')]:
        assert aliases.resolve(exact).resolved
        assert aliases.resolve(broader).resolved
        assert aliases.resolve(exact).tag_id != aliases.resolve(broader).tag_id


def test_startup_sync_preserves_personal_category_and_definition_overrides(tmp_path):
    user = tmp_path / 'user'
    sync_promoted_defaults(DEFAULTS, user)
    tags = TagDatabase(user / 'tags.json')
    assert tags.tags['2007'].category == 'source_year'
    tags.tags['2007'].category = 'uncategorized'
    tags.tags['2007'].notes = 'A deliberate personal review note retained across startup.'
    tags.save_verified()
    for _ in range(2):
        sync_promoted_defaults(DEFAULTS, user)
        tags = TagDatabase(user / 'tags.json')
        assert tags.tags['2007'].category == 'uncategorized'
        assert tags.tags['2007'].notes == 'A deliberate personal review note retained across startup.'
        assert tags.tags['2008'].category == 'source_year'
        assert tags.merged_tag_ids['metalic_luster'] == 'metallic_luster'
