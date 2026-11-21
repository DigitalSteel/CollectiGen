"""Fixed package, full verifier, parser oracle and source authority regressions."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from core import training_dataset_package_contract as contract
from core.training_package import TrainingPackageService
from core.training_preflight import ContainedRuntimeQualificationService
from core.training_process import TrainingProcessError
from tools.qualify_training_runtime import main

CATALOG=Path(__file__).resolve().parents[1]/'tools/training_dataset_package.json'


def test_generated_catalog_reconstructs_a_fully_verified_shared_package(tmp_path):
    raw=CATALOG.read_bytes()
    assert contract.sha(raw)==contract.CATALOG_SHA256
    package,manifest,snapshots=contract.materialize(json.loads(raw),tmp_path)
    verified=TrainingPackageService().verify(package)
    assert verified.valid,verified.issues
    assert verified.package_fingerprint==contract.PACKAGE_FINGERPRINT
    assert len(snapshots)==22
    assert manifest['counts']['included_images']==8
    contract.verify_unchanged(package,snapshots)


@pytest.mark.parametrize('fault',('pixel_recipe','caption','path','identity','extra'))
def test_catalog_changes_hold_before_creating_any_package(tmp_path,fault):
    value=json.loads(CATALOG.read_bytes())
    if fault=='pixel_recipe':value['images'][0]['pattern_index']=7
    elif fault=='caption':value['files'][0]['base64']='eA=='
    elif fault=='path':value['images'][0]['path']='../unexpected.png'
    elif fault=='identity':value['package_fingerprint']='0'*64
    else:value['extra']=True
    with pytest.raises(ValueError,match='catalog_changed'):contract.materialize(value,tmp_path)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize('fault',('value','bool','default','extra','directory'))
def test_blueprint_rejects_every_changed_value_and_implicit_default(fault):
    value=contract.expected_blueprint('synthetic-training')
    dataset=value['dataset_group']['datasets'][0]
    if fault=='value':dataset['params']['resolution']=(512,512)
    elif fault=='bool':dataset['params']['debug_dataset']=0
    elif fault=='default':dataset['subsets'][0]['params']['caption_suffix']='changed'
    elif fault=='extra':dataset['params']['extra']=False
    else:dataset['subsets'][0]['params']['image_dir']='synthetic-holdout'
    with pytest.raises(ValueError,match='mapping_changed'):contract.validate_blueprint(value,'synthetic-training')


@pytest.mark.parametrize('fault',('artifact','directory'))
def test_package_readback_refuses_changed_bytes_or_new_empty_directories(tmp_path,fault):
    root=tmp_path/'generated';root.mkdir()
    (root/'caption.txt').write_text('synthetic',encoding='utf-8')
    expected={'caption.txt':contract.sha(b'synthetic')}
    if fault=='artifact':(root/'caption.txt').write_text('changed',encoding='utf-8')
    else:(root/'cache').mkdir()
    with pytest.raises(ValueError,match='dataset_package_'):contract.verify_unchanged(root,expected)


@pytest.mark.parametrize('operation',('write','mkdir','rename'))
def test_caught_package_write_attempt_cannot_produce_a_successful_receipt(tmp_path,operation):
    root=tmp_path/'generated';root.mkdir()
    path=root/'caption.txt';path.write_bytes(b'exact')
    with pytest.raises(ValueError,match='write_attempted'):
        with contract.readonly_package(root):
            with pytest.raises(PermissionError,match='write_denied'):
                if operation=='write':path.write_bytes(b'changed')
                elif operation=='mkdir':(root/'cache').mkdir()
                else:path.rename(root/'renamed.txt')
    assert path.read_bytes()==b'exact'
    assert list(root.iterdir())==[path]


@pytest.mark.parametrize('fault',('count','bool','hash','selected','offline','crop','extra'))
def test_dataset_receipt_rejects_tampering_and_readiness_overclaims(fault):
    value=deepcopy(contract.expected_report())
    if fault=='count':value['exposures']=19
    elif fault=='bool':value['package_unchanged']=1
    elif fault=='hash':value['blueprint_sha256']='0'*64
    elif fault=='selected':value['selected_dataset_verified']=True
    elif fault=='offline':value['offline_execution_verified']=True
    elif fault=='crop':value['crop_conflict_images']=0
    else:value['private']='synthetic marker'
    with pytest.raises(ValueError,match='report_changed'):contract.validate_report(value)


@pytest.mark.parametrize('other',('synthetic_tokenizers','synthetic_model_layout','synthetic_tensor_loading','synthetic_model_loading','synthetic_image_effects'))
def test_dataset_experiment_requires_separate_explicit_software_scope(tmp_path,monkeypatch,other):
    service=ContainedRuntimeQualificationService()
    monkeypatch.setattr(service,'_run',lambda *a,**k:pytest.fail('Invalid experiment reached helper'))
    with pytest.raises(TrainingProcessError):
        service.preflight(tmp_path/'source',tmp_path/'env',tmp_path/'work',None,
            prepare=True,python_base=tmp_path/'base',synthetic_dataset_package=True,**{other:True})
    with pytest.raises(SystemExit) as exc:
        main(['--source',str(tmp_path/'source'),'--environment',str(tmp_path/'env'),
              '--report',str(tmp_path/'report.json'),'--work-root',str(tmp_path),
              '--probe-parser','--python-base',str(tmp_path/'base'),
              '--synthetic-dataset-package','--'+other.replace('_','-')])
    assert exc.value.code==2


@pytest.mark.parametrize('prepare,base,flag',((False,True,True),(True,False,True),(True,True,1)))
def test_dataset_experiment_refuses_missing_or_ill_typed_authority(tmp_path,monkeypatch,prepare,base,flag):
    service=ContainedRuntimeQualificationService()
    monkeypatch.setattr(service,'_run',lambda *a,**k:pytest.fail('Invalid experiment reached helper'))
    with pytest.raises(TrainingProcessError):
        service.preflight(tmp_path/'source',tmp_path/'env',tmp_path/'work',None,
            prepare=prepare,python_base=tmp_path/'base' if base else None,synthetic_dataset_package=flag)
