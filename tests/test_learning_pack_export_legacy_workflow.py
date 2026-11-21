"""Real legacy core export on newly generated data; no enrollment or Root."""
import json,os,zipfile,hashlib
from pathlib import Path
import pytest
from core import knowledge_pack as core
from test_knowledge_pack_records import _root


def snapshot(root):return {p.relative_to(root).as_posix():p.read_bytes() for p in (root/'data').rglob('*.json')}
def load(path):return json.loads(path.read_bytes())


@pytest.fixture
def legacy(tmp_path):
    root=_root(tmp_path/'generated-legacy')
    assert root.resolve().is_relative_to(Path(__file__).resolve().parents[1])
    user=root/'data/user/tags.json';value=load(user)
    value['tags'].append(dict(id='generated_export_tag',display='Generated export tag',category='colors',notes='Generated reviewed knowledge'))
    user.write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')
    assert not (root/'data/user/catalog_identity.json').exists()
    before=snapshot(root);plan=core.plan_knowledge_pack_export(root);assert plan.can_export
    assert snapshot(root)==before
    output=tmp_path/'generated-output.zip'
    yield root,plan,output,before
    record=Path(os.environ['G88_EVIDENCE_DIR'])/('store-'+tmp_path.name+'.json')
    record.write_text(json.dumps(dict(mode='original non-enrolled legacy',root=str(root),source_hashes={p:hashlib.sha256(raw).hexdigest() for p,raw in snapshot(root).items()},artifacts={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in tmp_path.glob('*.zip')}),indent=2)+'\n',encoding='utf-8')


def verify_zip(output):
    with zipfile.ZipFile(output) as archive:
        assert archive.testzip() is None
        names=set(archive.namelist());assert 'manifest.json' in names
        manifest=json.loads(archive.read('manifest.json'))
        assert manifest['format']=='tagmanager_knowledge_pack' and manifest['scope']=='user_layer_patch'
        assert names==set(manifest['files'])|{'manifest.json'}
        assert all(not n.startswith(('/', '\\')) and '..' not in Path(n).parts for n in names)
        tags=json.loads(archive.read('data/user/tags.json'))['tags']
        row=next(x for x in tags if x['id']=='generated_export_tag')
        assert row['display']=='Generated export tag' and row['category']=='colors'


def test_reviewed_legacy_export_has_verified_local_zip_readback(legacy):
    root,plan,output,before=legacy
    assert core.export_knowledge_pack(root,output,plan=plan)==output
    verify_zip(output);assert snapshot(root)==before


def test_deliberate_existing_output_replacement_preserves_source(legacy):
    root,plan,output,before=legacy;output.write_bytes(b'Generated prior output')
    core.export_knowledge_pack(root,output,plan=plan);verify_zip(output);assert snapshot(root)==before


def test_stale_source_refuses_and_preserves_prior_output(legacy):
    root,plan,output,before=legacy;output.write_bytes(b'Generated retained old output');path=root/'data/user/tags.json';value=load(path);value['tags'][-1]['notes']='Generated later correction';path.write_text(json.dumps(value),encoding='utf-8');current=snapshot(root)
    with pytest.raises(RuntimeError,match='changed|matches current'):core.export_knowledge_pack(root,output,plan=plan)
    assert output.read_bytes()==b'Generated retained old output' and snapshot(root)==current


def test_archive_verification_failure_retains_old_output_and_evidence(legacy,monkeypatch):
    root,plan,output,before=legacy;output.write_bytes(b'Generated retained old output');retained=output.with_name('generated-failed-stage.zip')
    def fault(staged,*args):retained.write_bytes(staged.read_bytes());raise OSError('Generated archive verification failure')
    monkeypatch.setattr(core,'_verify_export_archive',fault)
    with pytest.raises(OSError,match='Generated archive verification'):core.export_knowledge_pack(root,output,plan=plan)
    assert output.read_bytes()==b'Generated retained old output';assert retained.is_file() and snapshot(root)==before
    assert not list(output.parent.glob('.collectigen-pack-*'))


def test_raced_destination_survives_without_overwrite(legacy,monkeypatch):
    root,plan,output,before=legacy;verify=core._verify_export_archive
    def race(*args):verify(*args);output.write_bytes(b'Generated competing destination')
    monkeypatch.setattr(core,'_verify_export_archive',race)
    with pytest.raises(RuntimeError,match='destination changed'):core.export_knowledge_pack(root,output,plan=plan)
    assert output.read_bytes()==b'Generated competing destination' and snapshot(root)==before
    assert not list(output.parent.glob('.collectigen-pack-*'))


def test_managed_destination_is_refused_without_source_mutation(legacy):
    root,plan,output,before=legacy;unsafe=root/'data/user/generated-refused.zip'
    with pytest.raises(RuntimeError,match='Export outside'):core.export_knowledge_pack(root,unsafe,plan=plan)
    assert not unsafe.exists() and snapshot(root)==before
