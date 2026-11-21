"""Editorial contract for the explicit shipped instructional cohort, not user data."""
from dataclasses import fields
from datetime import date
import ast
import hashlib
import json
from pathlib import Path
import re
import socket

import pytest

from core.learning_topic_search import KINDS, LearningTopic, LearningTopicIndex
from qt_app.help_content import SECTION_HELP, WORKSPACE_HELP


ROOT = Path(__file__).resolve().parents[1]
COHORT_PATH = ROOT / "resources" / "learning" / "bundled_topics.json"
SUBJECTS = {
    "foundations", "terminology", "image-workflows", "model-workflows", "metadata",
    "sdxl-tags", "plain-language-descriptions", "prompting", "datasets", "training",
    "model-resource-compatibility", "editing", "generation", "safety", "performance",
    "common-errors", "recovery",
}

# Reviewed variants preserve each guide's actual authority, rather than requiring
# unrelated workflows to repeat the foundation article's exact sentence.
AUTHORITY_BOUNDARIES = {
    'learning:character-source': 'Reading does not authorize a Character save.',
    'learning:category-details': 'Reading is neither a second save command nor permission to discard a Category draft.',
    'learning:fast-storage': 'Reading and private Learning notes do not save storage policy',
    'learning:components': 'Reading changes no setup choices',
    'learning:prompt-presets': 'Learning history/notes remain separate',
    'learning:preferred-descriptions': 'Learning notes/history remain separate',
    'learning:description-ignores': 'Saving a note or reading this guide does not restore ignores or change image facts.',
    'learning:library-profile': 'Image Knowledge, raw evidence, image files and TXT captions retain their separate authority.',
    'learning:library-scope': 'Help, article Find/Return, bookmarks and reading history do not apply a library filter or request a folder.',
    'learning:ai-baseline-review': 'Model execution and configuration changes retain their separate authority.',
    'learning:caption-quality-review': 'Model execution and configuration keep their separate authority.',
    'learning:generation-setup-authoring': 'Learning notes have their own **Save Note** authority.',
    'learning:generation-setup-from-image': 'Reading notes have their own **Save Note**.',
    'learning:generation-setup-from-owner': 'Notes have their own **Save Note**.',
    'learning:automation-rule-authoring': '**Save Note** saves your reading note, not the rule.',
    'learning:automation-legacy-values': '**Save Note** saves a reading note, not the list.',
    'learning:training-collections': 'Reading guidance changes no image facts, membership, rule, model or training plan.',
}
BOUNDARY_HEADINGS = {
    'learning:preferred-descriptions': 'Source and authority boundary',
    'learning:caption-quality-review': 'Understand privacy capture and source scope',
}


# Finite reviewed forms;historical body hashes are evidence,not mutable source pins.
SOURCE_BOUNDARY_VARIANTS = json.loads((ROOT / 'docs/LEARNING_BOUNDARY_VARIANTS.json').read_bytes())['records']


def _assert_source_boundary(article):
    if article['topic_id'] in SOURCE_BOUNDARY_VARIANTS:
        record = SOURCE_BOUNDARY_VARIANTS[article['topic_id']]
        sections = re.split(r'^## (.+)\s*$', article['body'], flags=re.MULTILINE)
        matches = [sections[i+1] for i in range(1, len(sections), 2) if sections[i].strip() == record['heading']]
        assert len(matches) == 1, article['topic_id']
        assert record['qualified_paragraph'] in matches[0], article['topic_id']
        date_location = record.get('date_location', 'paragraph')
        assert date_location in {'paragraph', 'heading'}
        date_text = record['heading'] if date_location == 'heading' else record['qualified_paragraph']
        assert record['as_of'] in date_text
        assert record['native_marker'].lower() in record['qualified_paragraph'].lower()
        assert record['package_marker'].lower() in record['qualified_paragraph'].lower()
        assert any(word in record['qualified_paragraph'].lower() for word in ['unqualified', 'do not qualify', 'do not establish'])
        assert record['authority'] in article['body'], article['topic_id']
        for key in ['source', 'as_of', 'applicability', 'author', 'reviewer', 'review_state', 'license']:
            assert article[key] == record[key], (article['topic_id'], key)
        return
    # Four separately reviewed guides keep qualification in the existing
    # Source and Review metadata UI rather than developer paragraphs in prose.
    if article['topic_id'] in {'learning:automation-value-review', 'learning:training-plan-review', 'learning:ingest-import-review', 'learning:source-write-review'}:
        review = json.loads((ROOT / 'docs/LEARNING_REVIEW_GUIDES_EDITORIAL.json').read_bytes())
        record = review['topics'][article['topic_id']]
        for key in ['revision', 'body', 'source', 'as_of', 'applicability', 'author', 'license', 'reviewer', 'review_state']:
            assert article[key] == record[key], (article['topic_id'], key)
        assert article['applicability'] == [['CollectiGen source', article['as_of']]]
        assert 'source-based instructions' in article['body'] and 'Source and Review' in article['body']
        assert 'native execution' in review['qualification_limits'].lower() and 'unqualified' in review['qualification_limits'].lower()
        assert 'package' in review['qualification_limits'].lower() and 'novice' in review['qualification_limits'].lower()
        assert set(review['source_claim_pins']) == {'qt_app/metadata_backup_dialog.py', 'qt_app/ingest_import_dialog.py', 'qt_app/source_correction_dialog.py', 'qt_app/learning_library_dialog.py', 'core/learning_library.py', 'qt_app/ingest_add_batch_dialog.py', 'qt_app/training_candidate_plan_dialog.py', 'qt_app/reusable_value_migration_dialog.py'}
        # These hashes identify the historical editorial review inputs. Current
        # source freshness belongs to its evidence review, not every content test.
        for path, digest in review['source_claim_pins'].items():
            assert re.fullmatch(r'[0-9a-f]{64}', digest), path
        return
    body=article['body'];heading=BOUNDARY_HEADINGS.get(article['topic_id'],'Source scope')
    sections=re.split(r'^## (.+)\s*$',body,flags=re.MULTILINE)
    matches=[sections[i+1] for i in range(1,len(sections),2) if sections[i].strip()==heading]
    assert len(matches)==1,article['topic_id']
    scope=matches[0]
    assert re.search(r'CollectiGen source snapshot dated\s*'+re.escape(article['as_of'])+r'\b',scope),article['topic_id']
    # Native/package limits must be in the same explicit sentence inside the
    # boundary, not an unrelated warning elsewhere in the article.
    limits=re.compile(r'\b(?:(?:are|remain|remains) (?:separately )?unqualified|(?:do not|cannot) qualify)\b')
    assert any('native' in sentence.lower() and 'package' in sentence.lower()
               and limits.search(sentence.lower())
               for sentence in re.split(r'(?<=[.!?])\s+',scope)),article['topic_id']
    assert AUTHORITY_BOUNDARIES.get(article['topic_id'],'Reading guidance changes no Image Knowledge') in body,article['topic_id']


def _defines_source_symbol(text,qualified_name):
    parts=qualified_name.split('.')
    if not all(part.isidentifier() for part in parts):return False
    body=ast.parse(text).body
    constant_scope=True  # Direct module/class declarations; never function locals.
    for index,part in enumerate(parts):
        definitions=[]
        for node in body:
            if isinstance(node,(ast.ClassDef,ast.FunctionDef,ast.AsyncFunctionDef)) and node.name==part:
                definitions.append((node,True))
            elif isinstance(node,(ast.Assign,ast.AnnAssign)):
                targets=node.targets if isinstance(node,ast.Assign) else [node.target]
                for target in targets:
                    for name in ast.walk(target):
                        if isinstance(name,ast.Name) and isinstance(name.ctx,ast.Store) and name.id==part:
                            supported=(constant_scope and index==len(parts)-1 and part.isupper()
                                and isinstance(target,ast.Name) and node.value is not None)
                            definitions.append((node,supported))
            elif isinstance(node,(ast.Import,ast.ImportFrom)):
                for alias in node.names:
                    bound=alias.asname or (alias.name.split('.')[0] if isinstance(node,ast.Import) else alias.name)
                    if bound==part:definitions.append((node,False))
        if len(definitions)!=1:return False
        node,supported=definitions[0]
        if not supported:return False
        if isinstance(node,(ast.Assign,ast.AnnAssign)):return True
        body=node.body
        constant_scope=isinstance(node,ast.ClassDef)
    return True


def cohort():
    return json.loads(COHORT_PATH.read_bytes())


def topic(article):
    values = {field.name: article[field.name] for field in fields(LearningTopic)}
    values["as_of"] = date.fromisoformat(values["as_of"])
    values["synonyms"] = tuple(values["synonyms"])
    values["tags"] = tuple(values["tags"])
    values["applicability"] = tuple(tuple(item) for item in values["applicability"])
    return LearningTopic(**values)


def test_shipped_cohort_covers_subjects_kinds_and_observed_help_contexts():
    content = cohort()
    assert content["schema_version"] == 1
    assert content["cohort_id"] == "collectigen-foundations-2026-10"
    assert content["revision"] and date.fromisoformat(content["as_of"])
    articles = content["topics"]
    ids = {item["topic_id"] for item in articles}
    assert len(ids) == len(articles)
    assert all(re.fullmatch(r"learning:[a-z]+(?:-[a-z]+)*", value) for value in ids)
    assert {item["kind"] for item in articles} == KINDS
    assert SUBJECTS <= {tag for item in articles for tag in item["tags"]}
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    observed = set(LEARNING_CONTEXT_TOPICS)
    covered = {context for item in articles for context in item["contexts"]}
    assert set(WORKSPACE_HELP) | {"models"} <= covered <= observed
    assert covered == observed
    for article in articles:
        assert article["links"] and set(article["links"]) <= ids
        assert len(set(article["links"])) == len(article["links"])
        assert article["topic_id"] not in article["links"]
        assert article["contexts"] and set(article["contexts"]) <= observed
        assert article["applicability"] == [["CollectiGen source", article["as_of"]]]


def test_authorship_license_review_and_execution_limits_are_honest():
    content = cohort()
    assert content["license"] == "CC-BY-SA-4.0"
    scope = (ROOT / "LICENSES.md").read_text(encoding="utf-8")
    assert "Original CollectiGen prose" in scope and "CC-BY-SA-4.0" in scope
    for article in content["topics"]:
        assert article["license"] == content["license"]
        assert article["author"] == "Codex (AI-authored)"
        assert article["review_state"] in {
            "reviewed-source", "review-needed", "deprecated", "unsupported",
        }
        if article["review_state"] == "review-needed":
            assert article["reviewer"] == "Pending editorial review"
        elif article["review_state"] == "reviewed-source":
            assert article["reviewer"] not in {"", "Pending editorial review"}
        assert date.fromisoformat(article["as_of"]) <= date.fromisoformat(content["as_of"])
        _assert_source_boundary(article)


def _heading_anchor(heading):
    text = re.sub(r"[^\w\- ]", "", heading.lower())
    return text.replace(" ", "-")


def test_library_help_and_public_guide_are_one_versioned_body():
    article = next(a for a in cohort()['topics'] if a['topic_id'] == 'learning:library')
    assert article['as_of'] == '2026-10-29'
    assert (ROOT/'docs/LEARNING_LIBRARY.md').read_text(encoding='utf-8') == '# '+article['title']+'\n\n'+article['body']
    for action in ('Find Topics', 'Read Topic', 'Save Note', 'Review Previous Revision', 'Restore Reviewed Activation'):
        assert action in article['body']


def test_every_source_reference_resolves_to_an_explicit_repository_section():
    """Catch dead references without discovering libraries, resources or profiles."""
    for article in cohort()["topics"]:
        for reference in article["source"].split("; "):
            path_text = reference.split("::", 1)[0].split("#", 1)[0]
            assert not Path(path_text).is_absolute()
            path = (ROOT / path_text).resolve()
            assert path.is_relative_to(ROOT) and path.is_file(), reference
            text = path.read_text(encoding="utf-8")
            if "#" in reference:
                anchor = reference.split("#", 1)[1]
                headings = re.findall(r"^#{1,6} (.+)$", text, flags=re.MULTILINE)
                assert anchor in {_heading_anchor(value.strip()) for value in headings}, reference
            if "::" in reference:
                symbol = reference.split("::", 1)[1]
                if symbol.startswith("WORKSPACE_HELP["):
                    assert symbol[15:-1] in WORKSPACE_HELP, reference
                elif symbol.startswith("SECTION_HELP["):
                    assert symbol[13:-1] in SECTION_HELP, reference
                else:
                    # One explicit file may cite several independent owners.
                    # Each member must resolve; an empty or foreign member fails.
                    assert all(_defines_source_symbol(text,value.strip())
                               for value in symbol.split(',')), reference


@pytest.mark.parametrize('mutation',[
    lambda body:body.replace('2026-10-28','2026-10-27'),
    lambda body:body.replace('are unqualified here','are qualified here'),
    lambda body:body.replace('native execution','runtime execution'),
    lambda body:body.replace('Installed-package','Installed-feature'),
    lambda body:body.replace('Reading guidance changes no Image Knowledge','Reading grants write authority'),
    lambda body:body.replace('## Source scope','## Unrelated information'),
    lambda body:body.replace('Installed-package behavior, exact model/runtime compatibility and native execution are unqualified here.','')+'\n## Other task\n\nInstalled-package behavior and native execution are unqualified here.',
])
def test_source_boundary_rejects_lost_or_misplaced_qualification(mutation):
    article=dict(cohort()['topics'][0]);article['body']=mutation(article['body'])
    with pytest.raises(AssertionError):_assert_source_boundary(article)


@pytest.mark.parametrize('identity',sorted(AUTHORITY_BOUNDARIES))
def test_source_specific_boundary_cannot_lose_its_authority_statement(identity):
    article=dict(next(a for a in cohort()['topics'] if a['topic_id']==identity))
    _assert_source_boundary(article)
    article['body']=article['body'].replace(AUTHORITY_BOUNDARIES[identity],'')
    with pytest.raises(AssertionError):_assert_source_boundary(article)


@pytest.mark.parametrize('symbol,expected',[
    ('Owner',True),('Owner.save',True),('Owner.load',True),('Owner.Inner.save',True),
    ('Other.save',False),('Owner.missing',False),('Missing.save',False),
    ('save',False),('Imported',False),('Pretend',False),('Owner.save()',False),
])
def test_source_symbol_requires_exact_definition_ownership(symbol,expected):
    source='''from elsewhere import Imported
# def Pretend(): pass
text = "def save(): pass"
class Owner:
    def save(self): pass
    async def load(self): pass
    class Inner:
        def save(self): pass
class Other:
    def load(self): pass
'''
    assert _defines_source_symbol(source,symbol) is expected


@pytest.mark.parametrize('symbol,expected',[
    ('PRESETS',True),('ANNOTATED',True),('CHAIN_A',True),('CHAIN_B',True),
    ('Owner.PRESETS',True),('Owner.Inner.PRESETS',True),
    ('Other.PRESETS',False),('Owner.MISSING',False),('MISSING',False),
    ('DECLARED_ONLY',False),('IMPORTED',False),('ALIAS',False),('COMMENT_ONLY',False),
    ('STRING_ONLY',False),('DUPLICATE',False),('REBOUND',False),
    ('TUPLE_A',False),('Owner.ATTRIBUTE',False),('Owner.method.LOCAL',False),
    ('Owner.PRESETS.value',False),('lowercase',False),('PRESETS()',False),
    ('Owner..PRESETS',False),('PRESETS.missing',False),
])
def test_source_constants_require_unambiguous_lexical_declaration(symbol,expected):
    source='''from elsewhere import IMPORTED, REBOUND
import somewhere as ALIAS
# COMMENT_ONLY = {}
text = "STRING_ONLY = {}"
PRESETS = {"synthetic": "metadata only"}
ANNOTATED: dict = {}
DECLARED_ONLY: dict
CHAIN_A = CHAIN_B = {}
DUPLICATE = {}
DUPLICATE = {}
REBOUND = {}
TUPLE_A, TUPLE_B = {}, {}
lowercase = {}
class Owner:
    PRESETS = {}
    class Inner:
        PRESETS: dict = {}
    def method(self):
        LOCAL = {}
Owner.ATTRIBUTE = {}
class Other:
    pass
'''
    assert _defines_source_symbol(source,symbol) is expected


@pytest.mark.parametrize('identity',[
    'learning:model-usage','learning:model-workflow-guidance','learning:model-companion-resources',
])
@pytest.mark.parametrize('mutation',['relocate-date','paragraph-location','unknown-location'])
def test_heading_dated_forms_cannot_relocate_or_waive_date(identity,mutation,monkeypatch):
    article=dict(next(a for a in cohort()['topics'] if a['topic_id']==identity))
    record=dict(SOURCE_BOUNDARY_VARIANTS[identity]);_assert_source_boundary(article)
    if mutation=='relocate-date':
        article['body']=article['body'].replace(record['heading'],'Source scope')+'\n'+record['as_of']
    else:
        record['date_location']='paragraph' if mutation=='paragraph-location' else 'unverified'
        monkeypatch.setitem(SOURCE_BOUNDARY_VARIANTS,identity,record)
    with pytest.raises(AssertionError):_assert_source_boundary(article)


@pytest.mark.parametrize('identity',[
    'learning:model-usage','learning:model-workflow-guidance','learning:model-companion-resources',
])
@pytest.mark.parametrize('field',['source','as_of','applicability','author','reviewer','review_state','license'])
def test_heading_dated_forms_reject_metadata_drift(identity,field):
    article=dict(next(a for a in cohort()['topics'] if a['topic_id']==identity));_assert_source_boundary(article)
    article[field]=[['Installed package','verified']] if field=='applicability' else 'Synthetic changed metadata'
    with pytest.raises(AssertionError):_assert_source_boundary(article)


@pytest.mark.parametrize('symbols,valid',[
    ('First,Second',True),('First, Second.save',True),('First,PRESETS',True),
    ('First,Missing',False),('First,First.save',False),('First,Imported',False),
    ('First,',False),(',Second',False),('',False),
])
def test_grouped_source_reference_requires_every_exact_owner(tmp_path,monkeypatch,symbols,valid):
    source=tmp_path/'owners.py';source.write_text('''from other import Imported
PRESETS = {}
class First:
    pass
class Second:
    def save(self): pass
''')
    monkeypatch.setattr(__import__(__name__,fromlist=['ROOT']),'ROOT',tmp_path)
    monkeypatch.setattr(__import__(__name__,fromlist=['cohort']),'cohort',
        lambda:{'topics':[{'source':'owners.py::'+symbols}]})
    if valid:test_every_source_reference_resolves_to_an_explicit_repository_section()
    else:
        with pytest.raises(AssertionError):
            test_every_source_reference_resolves_to_an_explicit_repository_section()


@pytest.mark.parametrize(("query", "expected"), [
    ("EXIF", "learning:metadata"),
    ("data leakage", "learning:datasets"),
    ("caption example", "learning:plain-language-descriptions"),
    ("prompt versus caption", "learning:prompts-vs-captions"),
    ("VRAM", "learning:performance"),
    ("deprecated", "learning:support-levels"),
])
def test_offline_index_finds_useful_topics_and_preserves_exact_provenance(monkeypatch, query, expected):
    monkeypatch.setattr(socket, "socket", lambda *args, **kwargs: pytest.fail("No network"))
    topics = tuple(topic(article) for article in cohort()["topics"])
    with_index = LearningTopicIndex(topics)
    try:
        matches = with_index.search(query)
        selected = next(match for match in matches if match.topic.topic_id == expected)
        assert selected.topic == next(value for value in topics if value.topic_id == expected)
        assert selected.excerpt
        assert with_index.search(query, tag="not-a-shipped-subject") == ()
    finally:
        with_index.close()

# Global shipped identities have one reviewed owner. Dialog-specific modules
# retain exact guide/body/link/context checks without repeating cohort totals.
SHIPPED_IDENTITY_SNAPSHOT = ROOT / "docs" / "patches" / "LRN-01G86C-F14-identity.json"
CHARACTER_ADMISSION_SNAPSHOT = ROOT / "docs" / "patches" / "LRN-01G86C-admission-identity.json"


def _restore_reviewed_predecessor(topics, snapshot):
    changes = snapshot['changed_topic_objects']
    restored = []
    for topic in topics:
        record = changes.get(topic['topic_id'])
        if record is not None:
            raw = json.dumps(topic, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
            assert hashlib.sha256(raw).hexdigest() == record['after_object_sha256']
            topic = record['before_topic']
        restored.append(topic)
    return restored


@pytest.mark.parametrize('identity',[
    'learning:training-validation','learning:training-anima','learning:training-retained-review',
])
@pytest.mark.parametrize('mutation',['original','date','native','package','qualification','authority','placement'])
def test_training_boundaries_reject_missing_or_relocated_limits(identity,mutation):
    article=dict(next(t for t in cohort()['topics'] if t['topic_id']==identity))
    _assert_source_boundary(article)
    if mutation=='original':return
    prefix,boundary=article['body'].split('## Source scope',1)
    if mutation=='placement':article['body']=prefix+'## Source scope\n\nSee another task.\n\n## Other task'+boundary
    else:
        before,after={
            'date':('2026-11-01','2026-10-31'),
            'native':('native execution','runtime execution'),
            'package':('installed-package','installed-software'),
            'qualification':('remain unqualified','are qualified'),
            'authority':('Reading guidance changes no Image Knowledge','Reading grants write authority'),
        }[mutation]
        assert boundary.count(before)==1
        article['body']=prefix+'## Source scope'+boundary.replace(before,after,1)
    with pytest.raises(AssertionError):_assert_source_boundary(article)


@pytest.mark.parametrize('identity',[
    'learning:training-validation','learning:training-anima','learning:training-retained-review',
])
@pytest.mark.parametrize('field',['source','as_of','applicability','author','reviewer','review_state','license'])
def test_training_boundary_metadata_drift_requires_review(identity,field):
    from copy import deepcopy
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    content=deepcopy(cohort());expected=json.loads(SHIPPED_IDENTITY_SNAPSHOT.read_bytes())
    _assert_shipped_identity_snapshot(content,LEARNING_CONTEXT_TOPICS,expected)
    article=next(t for t in content['topics'] if t['topic_id']==identity)
    article[field]=[['Installed package','verified']] if field=='applicability' else 'Synthetic unreviewed metadata'
    with pytest.raises(AssertionError):_assert_shipped_identity_snapshot(content,LEARNING_CONTEXT_TOPICS,expected)


def test_training_source_sections_preserve_all_prior_instructions_and_other_articles():
    from copy import deepcopy
    current=json.loads((ROOT/'docs/patches/LRN-01H8C-reviewed-identity.json').read_bytes());content=cohort()
    restored=deepcopy([t for t in content['topics'] if t['topic_id'] in current['changed_topic_objects']])
    assert set(current['changed_topic_objects'])=={'learning:training-validation','learning:training-anima','learning:training-retained-review'}
    for article in restored:
        record=current['changed_topic_objects'].get(article['topic_id'])
        if record:
            assert article['revision']=='2' and article['body'].endswith(record['added_body_suffix'])
            article['body']=article['body'][:-len(record['added_body_suffix'])];article['revision']='1'
            assert hashlib.sha256(json.dumps(article,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()==record['before_object_sha256']
    # This transition owns only its three changed objects;current fullcohort is pinned centrally.
    assert len(restored)==3


def _assert_shipped_identity_snapshot(content, context_topics, expected):
    assert {key: content[key] for key in expected["cohort"]} == expected["cohort"], "Review changed cohort metadata"
    assert hashlib.sha256(json.dumps(content["topics"],sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest() == expected["reviewed_topic_objects_sha256"], "Review changed article content or metadata"
    identities = [article["topic_id"] for article in content["topics"]]
    assert len(identities) == expected["topic_count"], "Review changed shipped topic count"
    assert identities == expected["topic_ids"], "Review changed shipped topic identities"
    assert len(set(identities)) == len(identities), "Duplicate shipped topic identity"
    assert len(context_topics) == expected["context_count"], "Review changed context count"
    assert dict(context_topics) == expected["context_topics"], "Review changed context bindings"
    assert set(context_topics.values()) <= set(identities), "Context target missing from shipped identities"


def test_shipped_identity_matches_reviewed_snapshot():
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    expected = json.loads(SHIPPED_IDENTITY_SNAPSHOT.read_bytes())
    content = cohort()
    _assert_shipped_identity_snapshot(content, LEARNING_CONTEXT_TOPICS, expected)
    previous = CHARACTER_ADMISSION_SNAPSHOT.read_bytes()
    assert expected['previous_snapshot'] == {
        'path': CHARACTER_ADMISSION_SNAPSHOT.relative_to(ROOT).as_posix(),
        'sha256': hashlib.sha256(previous).hexdigest(),
    }
    restored = dict(content, topics=_restore_reviewed_predecessor(content['topics'], expected),
                    revision='103')
    _assert_shipped_identity_snapshot(restored, LEARNING_CONTEXT_TOPICS, json.loads(previous))


def test_current_identity_snapshot_preserves_historical_review():
    import hashlib
    current = json.loads((ROOT / "docs/patches/LRN-01G103-reviewed-identity.json").read_bytes())
    previous_path = ROOT / "docs" / "patches" / "LRN-01G102A3-reviewed-identity.json"
    previous = json.loads(previous_path.read_bytes())
    assert current["previous_snapshot"] == {"path": previous_path.relative_to(ROOT).as_posix(), "sha256": hashlib.sha256(previous_path.read_bytes()).hexdigest()}
    assert current["topic_ids"][:previous["topic_count"]] == previous["topic_ids"]
    assert current["topic_ids"][previous["topic_count"]:] == current["added_topic_objects"]
    assert current["changed_topic_objects"] == {}
    prior_objects = cohort()["topics"][:previous["topic_count"]]
    prior_digest = hashlib.sha256(json.dumps(prior_objects,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
    assert prior_digest == previous["reviewed_topic_objects_sha256"]
    assert current["previous_topic_objects_sha256"] == prior_digest
    assert {key: current["context_topics"][key] for key in previous["context_topics"]} == previous["context_topics"]
    history = current["historical_snapshot"]
    original_path = ROOT / "tests" / "fixtures" / "learning_shipped_identity_snapshot.json"
    assert history["path"] == original_path.relative_to(ROOT).as_posix()
    assert hashlib.sha256(original_path.read_bytes()).hexdigest() == history["sha256"]
    original = json.loads(original_path.read_bytes())
    assert current["topic_ids"][:original["topic_count"]] == original["topic_ids"]
    assert {key: current["context_topics"][key] for key in original["context_topics"]} == original["context_topics"]
    assert previous["topic_ids"][original["topic_count"]:] == [
        "learning:known-model-folders", "learning:exact-model-copy", "learning:category-creation",
        "learning:category-member-reset",
        "learning:character-source",
        "learning:category-details",
        "learning:saved-generation-work",
        "learning:generation-setup-source",
        "learning:guided-tag-review",
        "learning:image-knowledge-history",
        "learning:saved-history-workspace",
        "learning:image-change-goal",
        "learning:character-ownership",
        "learning:image-context",
        "learning:image-record-recovery",
        "learning:add-category-tags",
        "learning:modifier-batch-preview",
        "learning:modifier-compatibility-review",
        "learning:modifier-value-scope",
        "learning:tag-category-change",
        "learning:safe-fix-review",
        "learning:future-defaults-review",
        "learning:knowledge-pack-export-review",
        "learning:model-artwork",
        "learning:model-cache",
        "learning:training-checkpoint-export",
        "learning:training-comparison",
        "learning:training-validation",
        "learning:training-anima",
        "learning:training-retained-review",
        "learning:training-saved-history",
        "learning:model-relocation",
        "learning:preparation-impact",
        "learning:recycle-recovery",
        "learning:relationship-workbench",
        "learning:relationship-batch-preview",
    ]


@pytest.mark.parametrize("drift", [
    "revision", "dropped-topic", "added-topic", "duplicate-topic",
    "renamed-topic", "missing-context", "added-context", "retargeted-context",
])
def test_shipped_snapshot_detects_synthetic_drift(drift):
    from copy import deepcopy
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    content = deepcopy(cohort())
    bindings = dict(LEARNING_CONTEXT_TOPICS)
    expected = json.loads(SHIPPED_IDENTITY_SNAPSHOT.read_bytes())
    if drift == "revision":
        content["revision"] = "synthetic-unreviewed-revision"
    elif drift == "dropped-topic":
        content["topics"].pop()
    elif drift == "added-topic":
        article = deepcopy(content["topics"][-1])
        article["topic_id"] = "learning:synthetic-unreviewed-topic"
        content["topics"].append(article)
    elif drift == "duplicate-topic":
        content["topics"][-1]["topic_id"] = content["topics"][0]["topic_id"]
    elif drift == "renamed-topic":
        content["topics"][-1]["topic_id"] = "learning:synthetic-renamed-topic"
    elif drift == "missing-context":
        bindings.pop(next(iter(bindings)))
    elif drift == "added-context":
        bindings["synthetic-unreviewed-context"] = content["topics"][0]["topic_id"]
    else:
        key = next(iter(bindings))
        bindings[key] = next(article["topic_id"] for article in content["topics"] if article["topic_id"] != bindings[key])
    with pytest.raises(AssertionError):
        _assert_shipped_identity_snapshot(content, bindings, expected)


@pytest.mark.parametrize('identity', sorted(SOURCE_BOUNDARY_VARIANTS))
@pytest.mark.parametrize('mutation', ['date', 'qualification', 'native', 'package', 'authority', 'placement', 'metadata'])
def test_reviewed_source_boundary_forms_reject_lost_limits(identity, mutation):
    article = dict(next(a for a in cohort()['topics'] if a['topic_id'] == identity))
    record = SOURCE_BOUNDARY_VARIANTS[identity]
    _assert_source_boundary(article)
    if mutation == 'date':
        article['body'] = article['body'].replace(record['as_of'], '1900-01-01')
    elif mutation == 'qualification':
        article['body'] = article['body'].replace(record['qualified_paragraph'], 'Native and package behavior is verified.')
    elif mutation in {'native', 'package'}:
        paragraph = record['qualified_paragraph'].replace(record[mutation + '_marker'], 'verified-feature')
        assert paragraph != record['qualified_paragraph']
        article['body'] = article['body'].replace(record['qualified_paragraph'], paragraph)
    elif mutation == 'authority':
        article['body'] = article['body'].replace(record['authority'], '')
    elif mutation == 'placement':
        article['body'] = article['body'].replace(record['qualified_paragraph'], '') + '\n## Unrelated task\n\n' + record['qualified_paragraph']
    else:
        article['applicability'] = [['Installed package', 'verified']]
    with pytest.raises(AssertionError):
        _assert_source_boundary(article)


def test_authorized_source_handoffs_preserve_prior_cohort_and_bindings():
    current = json.loads((ROOT / "docs/patches/LRN-01-source-handoffs-identity.json").read_bytes())
    prior_path = ROOT / current['previous_snapshot']['path']
    # The receipt pins the Git blob, which Windows may check out as CRLF.
    raw = prior_path.read_bytes().replace(b'\r\n', b'\n')
    assert hashlib.sha256(raw).hexdigest() == current['previous_snapshot']['sha256']
    prior = json.loads(raw)
    assert current['topic_ids'][:prior['topic_count']] == prior['topic_ids']
    assert current['topic_ids'][prior['topic_count']:] == current['added_topic_objects']
    f14 = json.loads(SHIPPED_IDENTITY_SNAPSHOT.read_bytes())
    admission = json.loads(CHARACTER_ADMISSION_SNAPSHOT.read_bytes())
    retained = _restore_reviewed_predecessor(cohort()['topics'], f14)
    retained = _restore_reviewed_predecessor(retained, admission)[:prior['topic_count']]
    digest = hashlib.sha256(json.dumps(retained,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    assert digest == prior['reviewed_topic_objects_sha256'] == current['previous_topic_objects_sha256']
    assert {k:current['context_topics'][k] for k in prior['context_topics']} == prior['context_topics']
    assert current['changed_topic_objects'] == {}


def test_embedded_character_admission_guide_retains_every_other_topic_and_context():
    current=json.loads(CHARACTER_ADMISSION_SNAPSHOT.read_bytes())
    prior_path=ROOT/current['previous_snapshot']['path']
    prior_raw=prior_path.read_bytes();prior=json.loads(prior_raw)
    assert hashlib.sha256(prior_raw).hexdigest()==current['previous_snapshot']['sha256']
    assert current['topic_ids']==prior['topic_ids'] and current['context_topics']==prior['context_topics']
    assert current['added_topic_objects']==[]
    assert set(current['changed_topic_objects'])=={'learning:tag-details'}
    f14=json.loads(SHIPPED_IDENTITY_SNAPSHOT.read_bytes())
    admission_topics=_restore_reviewed_predecessor(cohort()['topics'], f14)
    assert next(topic for topic in admission_topics if topic['topic_id']=='learning:tag-details')['revision']=='2'
    restored=_restore_reviewed_predecessor(admission_topics, current)
    assert hashlib.sha256(json.dumps(restored,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()==prior['reviewed_topic_objects_sha256']
