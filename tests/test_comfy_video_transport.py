import hashlib
from io import BytesIO
import json

from PIL import Image
import pytest

from core.comfy_video_transport import ComfyVideoTransport, output_descriptor


class FakeTransport(ComfyVideoTransport):
    def __init__(self, **kwargs):
        super().__init__("http://127.0.0.1:8188", **kwargs)
        self.calls = []
        self.response = {}

    def _request(self, method, path, **kwargs):
        self.calls.append((method, path, kwargs))
        return json.dumps(self.response).encode()


def test_http_validation_failure_retains_bounded_details_without_retry(monkeypatch):
    from types import SimpleNamespace
    calls = []
    response = SimpleNamespace(status=400, read=lambda limit: b'{"error":{"type":"prompt_outputs_failed_validation"}}')
    class Connection:
        def __init__(self, *args, **kwargs): pass
        def request(self, *args, **kwargs): calls.append(args)
        def getresponse(self): return response
        def close(self): pass
    monkeypatch.setattr('core.comfy_video_transport.http.client.HTTPConnection', Connection)
    with pytest.raises(RuntimeError, match='prompt_outputs_failed_validation') as error:
        ComfyVideoTransport('http://127.0.0.1:8818').submit({},prompt_id='owned',client_id='client',manifest={})
    assert error.value.status_code == 400
    assert error.value.response_details['error']['type'] == 'prompt_outputs_failed_validation'
    assert len(calls) == 1


def test_submit_retains_caller_id_and_does_not_retry_lost_ack():
    transport = FakeTransport()
    transport.response = {"prompt_id": "owned-job"}
    assert transport.submit({"1": {}}, prompt_id="owned-job", client_id="client", manifest={"sha256": "a" * 64}) == transport.response
    payload = json.loads(transport.calls[0][2]["body"])
    assert payload["prompt_id"] == "owned-job" and payload["extra_data"]["collectigen"]["sha256"] == "a" * 64
    transport.response = {"prompt_id": "foreign"}
    with pytest.raises(ValueError, match="reconcile"):
        transport.submit({}, prompt_id="owned-job", client_id="client", manifest={})
    assert len(transport.calls) == 2


def test_cancel_never_uses_global_interrupt():
    transport = FakeTransport()
    with pytest.raises(ValueError, match="global interrupt"):
        transport.cancel("owned-job", running=True)
    assert transport.calls == []
    transport.cancel("owned-job")
    assert json.loads(transport.calls[-1][2]["body"]) == {"delete": ["owned-job"]}
    targeted = FakeTransport(targeted_interrupt=True)
    targeted.cancel("owned-job", running=True)
    assert json.loads(targeted.calls[-1][2]["body"]) == {"prompt_id": "owned-job"}
    with pytest.raises(ValueError):
        targeted.cancel("../foreign", running=True)


@pytest.mark.parametrize("change", [{"type": "input"}, {"filename": "foreign_00001_.mp4"},
    {"subfolder": "../outside"}, {"filename": "collectigen_job_00001_.png"}, {"filename": "/collectigen_job_00001_.mp4"}])
def test_video_download_rejects_foreign_or_redirected_descriptors(change):
    value = {"type": "output", "filename": "collectigen_job_00001_.mp4", "subfolder": ""}
    assert output_descriptor(value, output_token="job") == value
    with pytest.raises(ValueError):
        output_descriptor({**value, **change}, output_token="job")


def test_source_upload_freezes_exact_bytes_and_never_overwrites():
    transport = FakeTransport()
    stream = BytesIO()
    Image.new("RGB", (32, 32), "navy").save(stream, format="PNG")
    raw = stream.getvalue()
    transport.response = {"name": "collectigen_job_source.png", "subfolder": "", "type": "input"}
    transport.upload_source(raw, source_sha256=hashlib.sha256(raw).hexdigest(), output_token="job")
    body = transport.calls[0][2]["body"]
    assert b'name="overwrite"\r\n\r\nfalse' in body and raw in body
    transport.response["name"] = "collectigen_job_source (1).png"
    with pytest.raises(ValueError, match="reconcile"):
        transport.upload_source(raw, source_sha256=hashlib.sha256(raw).hexdigest(), output_token="job")
    with pytest.raises(ValueError, match="reviewed bytes"):
        transport.upload_source(raw, source_sha256="0" * 64, output_token="job")
    assert len(transport.calls) == 2


@pytest.mark.parametrize("endpoint", ["https://127.0.0.1:8188", "http://example.com", "http://u:p@localhost", "http://localhost/path"])
def test_native_transport_is_loopback_only(endpoint):
    with pytest.raises(ValueError):
        ComfyVideoTransport(endpoint)
