import json
import os
from pathlib import Path
import subprocess
from unittest.mock import patch

import pytest

from core import resolution_ai as ai


def _fixture(path, *, nf=2, nb=1, gc=1, extra=None, key_format="modern"):
    shapes=ai._expected_shapes(nf,nb,gc)
    if extra: shapes.update(extra)
    offset=0; header={}
    for key,shape in shapes.items():
        if key_format=="sequential":
            replacements={"conv_first.":"model.0.","conv_body.":f"model.1.sub.{nb}.",
                          "conv_up1.":"model.3.","conv_up2.":"model.6.",
                          "conv_hr.":"model.8.","conv_last.":"model.10."}
            match=__import__("re").match(r"body\.(\d+)\.rdb([123])\.conv([1-5])\.(weight|bias)",key)
            if match: key=f"model.1.sub.{match.group(1)}.RDB{match.group(2)}.conv{match.group(3)}.0.{match.group(4)}"
            else:
                for old,new in replacements.items():
                    if key.startswith(old): key=new+key[len(old):]; break
        length=4
        for value in shape: length*=value
        header[key]={"dtype":"F32","shape":list(shape),"data_offsets":[offset,offset+length]}; offset+=length
    encoded=json.dumps(header,separators=(",",":")).encode(); padding=(-len(encoded))%8; encoded+=b" "*padding
    path.write_bytes(len(encoded).to_bytes(8,"little")+encoded+b"\0"*offset)


def _status(cuda=False):
    return {"ready":True,"versions":{"torch":"2.7.0+cu128","safetensors":"0.8.0","numpy":"2.2.5"},
            "cuda_available":cuda,"device":"cuda" if cuda else "cpu","error":""}


def test_inspect_validates_synthetic_header_and_stable_spec(tmp_path):
    path=tmp_path/"tiny.safetensors"; _fixture(path)
    with patch.object(ai,"runtime_status",return_value=_status()): spec=ai.inspect_ai_model(path)
    assert spec["adapter"]==ai.ADAPTER_ID and spec["device"]=="cpu"
    assert spec["config"]["architecture"]=="RRDBNet" and spec["config"]["blocks"]==1
    assert spec["sha256"] and spec["fingerprint"] and spec["path"]==str(path.absolute())


def test_inspect_maps_multiple_old_sequential_blocks_deterministically(tmp_path):
    path=tmp_path/"old.safetensors"; _fixture(path,nb=3,key_format="sequential")
    with patch.object(ai,"runtime_status",return_value=_status()): spec=ai.inspect_ai_model(path)
    assert spec["config"]["blocks"]==3 and spec["config"]["key_format"]=="sequential"


def test_inspect_rejects_unsafe_extension_unknown_keys_and_shape(tmp_path):
    wrong=tmp_path/"model.pth"; wrong.write_bytes(b"x")
    with pytest.raises(ValueError,match="Safetensors models only"): ai.inspect_ai_model(wrong)
    extra=tmp_path/"extra.safetensors"; _fixture(extra,extra={"surprise.weight":(1,)})
    with patch.object(ai,"runtime_status",return_value=_status()), pytest.raises(ValueError,match="keys mismatch"):
        ai.inspect_ai_model(extra)
    bad=tmp_path/"bad.safetensors"; _fixture(bad); raw=bytearray(bad.read_bytes()); raw[:8]=(2**25).to_bytes(8,"little"); bad.write_bytes(raw)
    with pytest.raises(ValueError,match="header"): ai.inspect_ai_model(bad)


def test_runtime_failure_is_actionable_and_model_inspection_remains_available(tmp_path):
    path=tmp_path/"tiny.safetensors"; _fixture(path)
    unavailable={"ready":False,"versions":{},"cuda_available":False,"device":"unavailable","error":"Native ESRGAN runtime unavailable: ABI mismatch"}
    with patch.object(ai,"runtime_status",return_value=unavailable): spec=ai.inspect_ai_model(path)
    assert spec["device"]=="unavailable" and "ABI mismatch" in spec["runtime"]["error"]


def test_redirected_guard_runs_before_model_read(tmp_path):
    path=tmp_path/"tiny.safetensors"; _fixture(path)
    with patch.object(ai,"_assert_unredirected",side_effect=RuntimeError("redirected")), pytest.raises(RuntimeError,match="redirected"):
        ai.inspect_ai_model(path)


def test_resize_rejects_non_upscale_and_aspect_distortion_before_model_read():
    from PIL import Image
    spec={"adapter":ai.ADAPTER_ID,"device":"cpu","path":"missing.safetensors"}
    with pytest.raises(ValueError,match="larger than the source"):
        ai.resize_ai(Image.new("RGB",(10,10)),(10,10),spec)
    with pytest.raises(ValueError,match="preserve source aspect ratio"):
        ai.resize_ai(Image.new("RGB",(10,10)),(21,30),spec)


@pytest.mark.skipif(not Path("data/runtime/python/python.exe").is_file(),reason="portable runtime unavailable")
def test_portable_runtime_executes_small_synthetic_network(tmp_path):
    script=r'''import sys
from pathlib import Path
sys.path.insert(0, r"D:\CollectiGen-Dev")
from PIL import Image
from core import resolution_ai as ai
import torch
from safetensors.torch import save_file
p=Path(sys.argv[1]); config={"features":2,"blocks":1,"growth_channels":1}
m=ai._build_model(torch,config); save_file(m.state_dict(),str(p))
s=ai.inspect_ai_model(p,device="cpu")
out=ai.resize_ai(Image.new("RGBA",(4,3),(10,20,30,100)),(15,11),s)
assert out.mode=="RGBA" and out.size==(15,11) and out.getchannel("A").getextrema()==(100,100)
print("portable-esrgan-ok")'''
    env=os.environ.copy(); env["PYTHONPATH"]=str(Path.cwd())
    result=subprocess.run(["data/runtime/python/python.exe","-c",script,str(tmp_path/"tiny.safetensors")],
                          cwd=Path.cwd(),env=env,text=True,capture_output=True,timeout=120)
    assert result.returncode==0,result.stdout+result.stderr
    assert "portable-esrgan-ok" in result.stdout
