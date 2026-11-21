"""Safe checkpoint export preserves tensors and refuses stale publication."""
from copy import deepcopy
import hashlib
import json
import struct
from types import SimpleNamespace

import pytest

from core import training_checkpoint_export as export
from core.model_resource_registry import ModelResourceError
from core.training_process import _bytes


def network(value=0.25):
    payload = struct.pack('<ff', value, 0.5)
    header = {'lora_unet_block.lora_up.weight':
        {'dtype':'F32', 'shape':[1,2], 'data_offsets':[0,8]},
        '__metadata__': {'future':'preserved'}}
    raw = _bytes(header)
    return struct.pack('<Q',len(raw)) + raw + payload


SPECS = {'lora_unet_block.lora_up.weight':{'dtype':'F16','shape':[1,2]}}


def test_export_preserves_fp32_payload_and_unknown_metadata():
    source = network()
    result = export.encode_checkpoint_lora(source,SPECS,{'ss_network_module':'networks.lora'})
    length = int.from_bytes(result[:8],'little')
    header = json.loads(result[8:8+length])
    assert header['__metadata__'] == {'future':'preserved','ss_network_module':'networks.lora'}
    assert header['lora_unet_block.lora_up.weight']['dtype'] == 'F32'
    assert result[8+length:] == source[-8:]


@pytest.mark.parametrize('fault',['nonfinite','shape','extra','trailing','duplicate'])
def test_export_rejects_unadmitted_or_corrupt_network(fault):
    source = network(float('nan') if fault == 'nonfinite' else .25)
    specs=deepcopy(SPECS)
    if fault == 'shape': specs[next(iter(specs))]['shape']=[2,1]
    if fault == 'extra': specs['lora_unet_extra']={'shape':[1], 'dtype':'F16'}
    if fault == 'trailing': source += b'x'
    if fault == 'duplicate':
        raw=b'{"x":1,"x":2}'
        source=struct.pack('<Q',len(raw))+raw+b'abcdefgh'
    with pytest.raises((ValueError,ModelResourceError)): export.encode_checkpoint_lora(source,specs,{})


def fixture(tmp_path,monkeypatch):
    plan=SimpleNamespace(destination=tmp_path/'run',fingerprint='a'*64,
        preview_fingerprint='b'*64,run_id='1'*32)
    contract={'result_binding':{'required_metadata':{},'tensor_specs':SPECS}}
    previous={'step':1,'checkpoint_receipt_sha256':'c'*64}
    monkeypatch.setattr(export,'_checked_source',lambda *a,**kw:network())
    return plan,contract,previous


def publish(tmp_path,monkeypatch):
    plan,contract,previous=fixture(tmp_path,monkeypatch)
    args=(plan,contract,previous,tmp_path/'exports'/'step1.safetensors')
    kw={'confirmed_selection':hashlib.sha256(_bytes(previous)).hexdigest()}
    return args,kw


def test_publication_readback_and_recovery_preserve_existing_bytes(tmp_path,monkeypatch):
    args,kw=publish(tmp_path,monkeypatch)
    first=export.export_checkpoint(*args,**kw)
    assert first==export.export_checkpoint(*args,**kw)
    raw=first.path.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==first.sha256
    first.path.write_bytes(b'partial')
    with pytest.raises(ValueError,match='incomplete or changed'):
        export.export_checkpoint(*args,**kw)
    assert first.path.read_bytes()==b'partial'


def test_interrupted_before_output_recovers_only_exact_receipt(tmp_path,monkeypatch):
    args,kw=publish(tmp_path,monkeypatch)
    original=export._write_network
    def interrupt(path,raw):
        if path.suffix=='.safetensors': raise OSError('synthetic interruption')
        return original(path,raw)
    monkeypatch.setattr(export,'_write_network',interrupt)
    with pytest.raises(OSError): export.export_checkpoint(*args,**kw)
    monkeypatch.setattr(export,'_write_network',original)
    result=export.export_checkpoint(*args,**kw)
    assert result.path.exists()


def test_network_publication_supports_model_bytes_above_json_record_bound(tmp_path):
    from core.training_process import MAX_RECORD
    raw=b'\0'*(MAX_RECORD+1)
    path=tmp_path/'large.safetensors'
    export._write_network(path,raw)
    assert path.read_bytes()==raw
    with pytest.raises(FileExistsError):export._write_network(path,b'changed')
    assert path.read_bytes()==raw


def test_stale_confirmation_and_existing_destination_never_overwrite(tmp_path,monkeypatch):
    args,kw=publish(tmp_path,monkeypatch)
    with pytest.raises(ValueError,match='exact checkpoint'):
        export.export_checkpoint(*args,confirmed_selection='d'*64)
    args[-1].parent.mkdir();args[-1].write_bytes(b'original')
    with pytest.raises(ValueError,match='already exists'): export.export_checkpoint(*args,**kw)
    assert args[-1].read_bytes()==b'original'


def test_source_receipt_hash_is_rechecked_after_recovery_assessment(tmp_path,monkeypatch):
    from core import training_execution_plan,training_execution,training_continuation
    from core.training_checkpoint import _paths
    plan=SimpleNamespace(destination=tmp_path)
    previous={'anchor_sha256':'a'*64,'name':'training-state',
        'checkpoint_receipt_sha256':'b'*64,'continuation_receipt_sha256':'c'*64}
    monkeypatch.setattr(training_execution_plan,'validate_execution_contract',lambda *a:None)
    monkeypatch.setattr(training_execution,'recovery_choices',lambda *a,**kw:[{'previous':previous}])
    monkeypatch.setattr(export.TrainingRunJournal,'read',lambda self:([{}],'d'*64))
    prerequisite={'synthetic_prerequisite':True}
    def assess(_plan,_tip,_name,contract,**kwargs):
        assert contract==prerequisite
    monkeypatch.setattr(training_continuation,'assess_recovery',assess)
    contract={'continuation':{'contract':{'prerequisite':prerequisite}}}
    (tmp_path/'work').mkdir()
    (tmp_path/'events').mkdir()
    folder,receipt=_paths(tmp_path/'work',previous['name'])
    folder.mkdir(parents=True);(folder/'model.safetensors').write_bytes(network())
    receipt.write_bytes(_bytes({'files':{'model.safetensors':{'sha256':hashlib.sha256(network()).hexdigest()}}}))
    with pytest.raises(ValueError,match='receipt changed'):
        export._checked_source(plan,contract,previous)
    previous['checkpoint_receipt_sha256']=hashlib.sha256(receipt.read_bytes()).hexdigest()
    assert export._checked_source(plan,contract,previous)==network()
    (folder/'model.safetensors').write_bytes(network(.75))
    with pytest.raises(ValueError,match='network changed'):
        export._checked_source(plan,contract,previous)
