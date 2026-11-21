from __future__ import annotations
import json
import subprocess
from pathlib import Path
from tools.checkpoint_knowledge import read_catalog, review_changes, synthetic_profile


def write_defaults(root, notes='Original useful description'):
    defaults=root/'data/defaults'; defaults.mkdir(parents=True,exist_ok=True)
    (defaults/'foundation_tags.json').write_text(json.dumps({'tags':[{'id':'fixture_tag','display':'fixture tag','category':'objects','notes':notes}]}),encoding='utf-8')
    for name,payload in {'community_tags.json':{'tags':[]},'promoted_tags.json':{'tags':[]},'characters.json':{'characters':[]},'series.json':{'series':[]},'outfits.json':{'outfits':[]},'relationships.json':{'relationships':[]}}.items():
        (defaults/name).write_text(json.dumps(payload),encoding='utf-8')
    return defaults


def test_adapter_uses_effective_retirements_and_aliases(tmp_path):
    defaults=write_defaults(tmp_path)
    (defaults/'promoted_tags.json').write_text(json.dumps({'tags':[],'removed_tag_ids':['fixture_tag']}),encoding='utf-8')
    with synthetic_profile(tmp_path/'profile'):
        result=read_catalog(defaults)
    assert result['tags']==[]


def test_git_adapter_reviews_only_shipped_diff_and_leaves_source_bytes_unchanged(tmp_path):
    root=tmp_path/'repo'; root.mkdir()
    defaults=write_defaults(root)
    def git(*args):
        return subprocess.check_output(['git',*args],cwd=root)
    git('init','-q')
    git('add','--','data/defaults')
    git('-c','user.name=Synthetic Test','-c','user.email=synthetic-test@localhost','commit','-qm','synthetic baseline')
    base=git('rev-parse','HEAD').decode().strip()
    path=defaults/'foundation_tags.json'
    payload=json.loads(path.read_text()); payload['tags'][0]['notes']='Clearer description for identifying this subject'
    path.write_text(json.dumps(payload),encoding='utf-8')
    original={p.name:p.read_bytes() for p in defaults.iterdir()}
    # A working-user sentinel is neither read nor included in the report.
    user=root/'data/user'; user.mkdir(); (user/'tags.json').write_text('PRIVATE SENTINEL',encoding='utf-8')
    report=review_changes(root,base,tmp_path/'review')
    assert [(r['kind'],r['id'],r['action']) for r in report['changed']]==[('tag','fixture_tag','edit')]
    assert len(report['pending'])==1 and not report['new_issues']
    assert 'PRIVATE SENTINEL' not in json.dumps(report)
    assert {p.name:p.read_bytes() for p in defaults.iterdir()}==original
    assert not (defaults/'__audit_no_user_tags__.json').exists()
    evidence=root/'tools/tag-identity-reviews/new.json'
    evidence.parent.mkdir(parents=True)
    evidence.write_text('{}',encoding='utf-8')
    report=review_changes(root,base,tmp_path/'new-evidence',None,('tools/tag-identity-reviews/new.json',))
    assert report['changed']


def test_canonical_resolver_keeps_malformed_record_findings_visible(tmp_path):
    defaults=write_defaults(tmp_path)
    payload=json.loads((defaults/'foundation_tags.json').read_text())
    payload['tags'].append({'display':'Missing stable ID'})
    (defaults/'foundation_tags.json').write_text(json.dumps(payload),encoding='utf-8')
    with synthetic_profile(tmp_path/'profile'):
        catalog=read_catalog(defaults)
    assert catalog['effective_default_findings']
