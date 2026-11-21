from __future__ import annotations

import json
from datetime import datetime,timezone,timedelta
from urllib.parse import parse_qs,urlparse

import pytest

from core.model_provider_evidence import (
    CACHE_MAX_BYTES,ProviderConfirmationRequired,ProviderEvidenceError,
    ProviderEvidenceService,ProviderQuery,
)


NOW=datetime(2026,9,14,12,0,tzinfo=timezone.utc)
FULL_HASH="a"*64


class Fetcher:
    def __init__(self,payload,status=200,final_url=None):
        self.payload=payload; self.status=status; self.final_url=final_url; self.calls=[]

    def __call__(self,url,headers,timeout,cancelled):
        self.calls.append((url,dict(headers),timeout,cancelled))
        body=self.payload if isinstance(self.payload,bytes) else json.dumps(self.payload).encode()
        return self.status,{},body,self.final_url or url


def service(tmp_path,fetcher,clock=lambda:NOW,age=7*24*60*60):
    return ProviderEvidenceService(tmp_path/"provider-evidence.json",fetcher=fetcher,clock=clock,cache_max_age_seconds=age)


def civitai_version():
    return {
        "id":22,"modelId":11,"name":"Exact v2","baseModel":"SDXL 1.0",
        "trainedWords":["exact trigger"],"createdAt":"2026-09-01T00:00:00Z",
        "model":{"name":"Exact Model","type":"LORA","nsfw":True,"poi":False,
                 "creator":{"username":"maker"},"allowCommercialUse":["Image"],
                 "allowDerivatives":False,"license":"custom"},
        "files":[{"id":33,"name":"exact.safetensors","type":"Model","sizeKB":2,
                  "downloadUrl":"https://civitai.com/api/download/models/33",
                  "metadata":{"format":"SafeTensor"},
                  "hashes":{"SHA256":FULL_HASH,"AutoV2":"1234567890"}}],
        "images":[{"url":"https://image.civitai.com/ignored.jpeg"}],
    }


def hf_model():
    return {
        "id":"owner/model","author":"owner","sha":"b"*40,
        "lastModified":"2026-09-02T00:00:00Z","pipeline_tag":"text-to-image",
        "private":False,"gated":"auto","tags":["diffusers","license:apache-2.0","nsfw"],
        "cardData":{"base_model":"stabilityai/stable-diffusion-xl-base-1.0","trigger_words":["hf trigger"]},
        "siblings":[
            {"rfilename":"model.safetensors","lfs":{"sha256":FULL_HASH,"size":4096}},
            {"rfilename":"README.md","size":123,"blobId":"c"*40},
        ],
    }


def test_offline_lookup_never_calls_network_and_requires_no_confirmation(tmp_path):
    fetch=Fetcher(civitai_version())
    result=service(tmp_path,fetch).lookup(ProviderQuery("civitai","version_id","22"))
    assert result["state"]=="offline" and result["items"]==[]
    assert fetch.calls==[]


def test_network_requires_specific_confirmation_before_fetch(tmp_path):
    fetch=Fetcher(civitai_version())
    with pytest.raises(ProviderConfirmationRequired,match="exact query"):
        service(tmp_path,fetch).lookup(ProviderQuery("civitai","version_id","22"),allow_network=True)
    assert fetch.calls==[]


def test_civitai_version_evidence_labels_hash_scope_and_omits_images(tmp_path):
    fetch=Fetcher(civitai_version())
    result=service(tmp_path,fetch).lookup(
        ProviderQuery("civitai","version_id","022"),allow_network=True,confirmed=True,
    )
    item=result["items"][0]; file=item["files"][0]
    assert fetch.calls[0][0]=="https://civitai.com/api/v1/model-versions/22"
    assert item["role"]=="LORA" and item["base_model"]=="SDXL 1.0"
    assert item["trigger_words"]==["exact trigger"] and item["creator"]=="maker"
    assert item["content_rating"]=={"nsfw":True,"poi":False,"nsfw_level":None,"minor":None,"sfw_only":None}
    assert item["terms"]["allowDerivatives"] is False and item["license"]=="custom"
    assert file["size_bytes"]==2048 and file["sha256"]==FULL_HASH and file["hash_scope"]=="full_file"
    assert file["filename"]=="exact.safetensors" and item["version_id"]==22
    assert file["hashes"]==[
        {"algorithm":"SHA256","value":FULL_HASH,"scope":"full_file","provider_reported":True},
        {"algorithm":"AUTOV2","value":"1234567890","scope":"provider_hash","provider_reported":True},
    ]
    assert "images" not in item and "ignored.jpeg" not in json.dumps(result)


def test_civitai_url_prefers_explicit_version_and_hash_requires_full_sha256(tmp_path):
    fetch=Fetcher(civitai_version())
    svc=service(tmp_path,fetch)
    svc.lookup(ProviderQuery("civitai","url","https://civitai.com/models/11?modelVersionId=22"),allow_network=True,confirmed=True)
    assert fetch.calls[-1][0].endswith("/model-versions/22")
    with pytest.raises(ProviderEvidenceError,match="64-character"):
        svc.lookup(ProviderQuery("civitai","sha256","abc"),allow_network=True,confirmed=True)
    assert len(fetch.calls)==1


def test_provider_url_rejects_token_tracking_and_fragment_before_cache_or_network(tmp_path):
    fetch=Fetcher(civitai_version()); svc=service(tmp_path,fetch)
    for url in (
        "https://civitai.com/models/11?modelVersionId=22&token=secret",
        "https://civitai.com/models/11?utm_source=private",
        "https://huggingface.co/owner/model?token=secret",
        "https://huggingface.co/owner/model#private-fragment",
    ):
        provider="hugging_face" if "huggingface" in url else "civitai"
        with pytest.raises(ProviderEvidenceError):
            svc.lookup(ProviderQuery(provider,"url",url),allow_network=True,confirmed=True)
    assert fetch.calls==[] and not (tmp_path/"provider-evidence.json").exists()


def test_civitai_api_model_url_is_canonicalized(tmp_path):
    model={"id":11,"name":"Exact Model","type":"LORA","creator":{"username":"maker"},
           "license":"custom","allowNoCredit":True,"modelVersions":[civitai_version()]}
    fetch=Fetcher(model)
    result=service(tmp_path,fetch).lookup(ProviderQuery("civitai","url","https://civitai.com/api/v1/models/011"),allow_network=True,confirmed=True)
    assert fetch.calls[0][0]=="https://civitai.com/api/v1/models/11" and result["items"][0]["provider_model_id"]==11


def test_civitai_exact_hash_lookup_discloses_only_the_confirmed_hash(tmp_path):
    fetch=Fetcher(civitai_version())
    result=service(tmp_path,fetch).lookup(ProviderQuery("civitai","sha256",FULL_HASH.upper()),allow_network=True,confirmed=True)
    assert fetch.calls[0][0].endswith("/by-hash/"+FULL_HASH)
    assert result["query"]["value"]==FULL_HASH
    assert result["query"]["disclosure"]=="Only this explicit provider query was sent."


def test_provider_identity_drift_and_ambiguous_hash_are_held(tmp_path):
    changed=civitai_version(); changed["id"]=23
    result=service(tmp_path,Fetcher(changed)).lookup(ProviderQuery("civitai","version_id","22"),allow_network=True,confirmed=True)
    assert result["state"]=="malformed" and "different or ambiguous" in result["detail"]
    changed=civitai_version(); changed["files"][0]["hashes"]["SHA256"]="b"*64
    result=service(tmp_path,Fetcher(changed)).lookup(ProviderQuery("civitai","sha256",FULL_HASH),allow_network=True,confirmed=True)
    assert result["state"]=="malformed" and "changed or ambiguous" in result["detail"]


def test_civitai_version_fetches_parent_for_creator_and_terms_when_omitted(tmp_path):
    version=civitai_version(); version["model"].pop("creator"); version["model"].pop("allowCommercialUse"); version["model"].pop("allowDerivatives"); version["model"].pop("license")
    parent={"id":11,"name":"Exact Model","type":"LORA","nsfw":True,"nsfwLevel":4,
            "creator":{"username":"maker"},"allowNoCredit":True,"allowCommercialUse":["Image"],
            "allowDerivatives":False,"allowDifferentLicense":False,"modelVersions":[]}
    calls=[]
    def fetch(url,headers,timeout,cancelled):
        calls.append(url); payload=version if len(calls)==1 else parent
        return 200,{},json.dumps(payload).encode(),url
    result=service(tmp_path,fetch).lookup(ProviderQuery("civitai","version_id","22"),allow_network=True,confirmed=True)
    item=result["items"][0]
    assert calls==["https://civitai.com/api/v1/model-versions/22","https://civitai.com/api/v1/models/11"]
    assert item["creator"]=="maker" and item["terms"]["allowNoCredit"] is True
    assert item["content_rating"]["nsfw_level"]==4 and result["enrichment"]["state"]=="available"


def test_hugging_face_known_repo_records_revision_gating_and_lfs_sha256(tmp_path):
    fetch=Fetcher(hf_model())
    result=service(tmp_path,fetch).lookup(ProviderQuery("huggingface","repo_id","owner/model"),allow_network=True,confirmed=True)
    item=result["items"][0]
    assert fetch.calls[0][0]=="https://huggingface.co/api/models/owner/model?blobs=true"
    assert item["revision"]=="b"*40 and item["availability"]=="gated"
    assert item["license"]=="apache-2.0" and item["trigger_words"]==["hf trigger"]
    assert item["description"] is None and item["description_status"]=="unavailable_from_model_info"
    assert item["files"][0]["sha256"]==FULL_HASH and item["files"][0]["hash_scope"]=="full_file"
    assert item["files"][0]["hashes"]==[{"algorithm":"SHA256","value":FULL_HASH,"scope":"full_file","provider_reported":True}]
    assert item["files"][1]["size_bytes"]==123
    assert item["files"][1]["sha256"] is None and item["files"][1]["hash_scope"]=="unknown" and item["files"][1]["hashes"]==[]


def test_hugging_face_url_preserves_explicit_revision_without_reverse_hash_claim(tmp_path):
    fetch=Fetcher(hf_model())
    service(tmp_path,fetch).lookup(ProviderQuery("hf","url","https://huggingface.co/owner/model/blob/rev-2/model.safetensors"),allow_network=True,confirmed=True)
    assert fetch.calls[0][0]=="https://huggingface.co/api/models/owner/model/revision/rev-2?blobs=true"


def test_hugging_face_url_decodes_then_safely_encodes_revision_and_filename(tmp_path):
    payload=hf_model(); payload["siblings"]=[payload["siblings"][0]|{"rfilename":"folder/model one.safetensors"}]
    fetch=Fetcher(payload)
    result=service(tmp_path,fetch).lookup(ProviderQuery("hf","url","https://huggingface.co/owner/model/blob/refs%2Fpr%2F1/folder/model%20one.safetensors"),allow_network=True,confirmed=True)
    parsed=urlparse(fetch.calls[0][0])
    assert parsed.path.endswith("/revision/refs%2Fpr%2F1") and parse_qs(parsed.query)=={"blobs":["true"]}
    assert result["items"][0]["files"][0]["download_url"].endswith("/folder/model%20one.safetensors")


def test_hugging_face_explicit_file_missing_is_changed_but_gating_is_preserved(tmp_path):
    payload=hf_model(); payload["siblings"]=[]; payload["gated"]=False
    query=ProviderQuery("hf","url","https://huggingface.co/owner/model/blob/main/model.safetensors")
    changed=service(tmp_path,Fetcher(payload)).lookup(query,allow_network=True,confirmed=True)
    assert changed["state"]=="changed" and changed["currentness"]=="changed"
    payload["gated"]="auto"
    gated=service(tmp_path,Fetcher(payload)).lookup(query,allow_network=True,confirmed=True)
    assert gated["state"]=="available" and gated["items"][0]["availability"]=="gated"


@pytest.mark.parametrize("url",[
    "http://civitai.com/models/11","https://evil.example/models/11",
    "https://token" + "@" + "huggingface.co/owner/model","https://huggingface.co:444/owner/model",
])
def test_provider_urls_reject_wrong_scheme_host_credentials_and_ports(tmp_path,url):
    provider="hugging_face" if "huggingface" in url else "civitai"
    with pytest.raises(ProviderEvidenceError):
        service(tmp_path,Fetcher({})).lookup(ProviderQuery(provider,"url",url),allow_network=True,confirmed=True)


def test_final_redirect_host_is_validated_even_for_injected_fetcher(tmp_path):
    fetch=Fetcher(civitai_version(),final_url="https://evil.example/api")
    result=service(tmp_path,fetch).lookup(ProviderQuery("civitai","version_id","22"),allow_network=True,confirmed=True)
    assert result["state"]=="unavailable" and result["items"]==[]


def test_credentials_are_memory_only_and_cache_reuses_without_network(tmp_path):
    fetch=Fetcher(civitai_version()); svc=service(tmp_path,fetch)
    online=svc.lookup(ProviderQuery("civitai","version_id","22"),allow_network=True,confirmed=True,credentials="secret-token")
    assert fetch.calls[0][1]["Authorization"]=="Bearer secret-token"
    raw=(tmp_path/"provider-evidence.json").read_text(encoding="utf-8")
    assert "secret-token" not in raw and "Authorization" not in raw
    offline=svc.lookup(ProviderQuery("civitai","version_id","22"))
    assert offline["cache"]["used"] and offline["items"]==online["items"] and len(fetch.calls)==1


def test_stale_cache_survives_offline_and_rate_limited_refresh(tmp_path):
    current=[NOW]
    fetch=Fetcher(civitai_version()); svc=service(tmp_path,fetch,clock=lambda:current[0],age=60)
    query=ProviderQuery("civitai","version_id","22")
    svc.lookup(query,allow_network=True,confirmed=True)
    current[0]=NOW+timedelta(seconds=61)
    stale=svc.lookup(query)
    assert stale["currentness"]=="stale" and stale["cache"]["age_seconds"]==61
    fetch.status=429; refreshed=svc.lookup(query,allow_network=True,confirmed=True)
    assert refreshed["currentness"]=="stale" and refreshed["refresh"]["state"]=="rate_limited"


def test_deleted_or_changed_version_retains_prior_evidence(tmp_path):
    fetch=Fetcher(civitai_version()); svc=service(tmp_path,fetch)
    query=ProviderQuery("civitai","version_id","22")
    svc.lookup(query,allow_network=True,confirmed=True)
    fetch.status=404
    result=svc.lookup(query,allow_network=True,confirmed=True)
    assert result["currentness"]=="changed"
    assert result["refresh"]["state"]=="deleted_or_unpublished" and result["items"]


@pytest.mark.parametrize("status,state",[(401,"gated"),(403,"gated"),(404,"deleted_or_unpublished"),(429,"rate_limited"),(503,"unavailable")])
def test_empty_cache_reports_provider_failure_without_ambiguity(tmp_path,status,state):
    result=service(tmp_path,Fetcher({},status=status)).lookup(ProviderQuery("civitai","version_id","22"),allow_network=True,confirmed=True)
    assert result["state"]==state and result["currentness"]=="unavailable" and result["items"]==[]


@pytest.mark.parametrize("payload",[b"not-json",[],{}, {"id":22,"files":[]}])
def test_malformed_or_incomplete_responses_are_not_cached_as_evidence(tmp_path,payload):
    result=service(tmp_path,Fetcher(payload)).lookup(ProviderQuery("civitai","version_id","22"),allow_network=True,confirmed=True)
    assert result["state"]=="malformed" and result["items"]==[]
    assert not (tmp_path/"provider-evidence.json").exists()


def test_cancellation_before_request_and_during_fetch_never_writes_cache(tmp_path):
    fetch=Fetcher(civitai_version()); svc=service(tmp_path,fetch)
    with pytest.raises(InterruptedError,match="cancelled"):
        svc.lookup(ProviderQuery("civitai","version_id","22"),allow_network=True,confirmed=True,cancelled=lambda:True)
    assert fetch.calls==[] and not (tmp_path/"provider-evidence.json").exists()

    def cancelled_fetch(url,headers,timeout,cancelled):
        raise InterruptedError("Provider evidence lookup was cancelled.")
    svc=service(tmp_path,cancelled_fetch)
    with pytest.raises(InterruptedError):
        svc.lookup(ProviderQuery("civitai","version_id","22"),allow_network=True,confirmed=True)
    assert not (tmp_path/"provider-evidence.json").exists()


def test_search_is_explicit_bounded_and_serializable(tmp_path):
    payload={"items":[{"id":index,"name":f"model {index}","type":"Checkpoint","modelVersions":[{"id":index+100,"modelId":index,"name":"v1","files":[]}]} for index in range(30)]}
    fetch=Fetcher(payload); svc=service(tmp_path,fetch)
    result=svc.search(ProviderQuery("civitai","search","portrait style"),limit=3,allow_network=True,confirmed=True)
    params=parse_qs(urlparse(fetch.calls[0][0]).query)
    assert params=={"query":["portrait style"],"limit":["3"]}
    assert len(result["items"])==3
    json.dumps(result,allow_nan=False)
    with pytest.raises(ProviderEvidenceError,match="1 to 20"):
        svc.search(ProviderQuery("civitai","search","portrait"),limit=21,allow_network=True,confirmed=True)


def test_hugging_face_search_uses_bounded_public_metadata_endpoint(tmp_path):
    fetch=Fetcher([hf_model()])
    result=service(tmp_path,fetch).search(ProviderQuery("hugging_face","search","sdxl lora"),limit=5,allow_network=True,confirmed=True)
    params=parse_qs(urlparse(fetch.calls[0][0]).query)
    assert params["search"]==["sdxl lora"] and params["limit"]==["5"]
    assert result["items"][0]["repo_id"]=="owner/model"


def test_malformed_cache_is_held_without_network_or_rewrite(tmp_path):
    path=tmp_path/"provider-evidence.json"; path.write_text("[]",encoding="utf-8")
    fetch=Fetcher(civitai_version())
    with pytest.raises(ProviderEvidenceError,match="schema"):
        service(tmp_path,fetch).lookup(ProviderQuery("civitai","version_id","22"),allow_network=True,confirmed=True)
    assert fetch.calls==[] and path.read_text(encoding="utf-8")=="[]"


def test_cache_is_bounded_during_read_and_duplicate_json_is_rejected(tmp_path):
    path=tmp_path/"provider-evidence.json"; path.write_bytes(b" "*(CACHE_MAX_BYTES+1))
    with pytest.raises(ProviderEvidenceError,match="size limit"):
        service(tmp_path,Fetcher({})).lookup(ProviderQuery("civitai","version_id","22"))
    path.write_text('{"schema_version":1,"schema_version":1,"entries":{}}',encoding="utf-8")
    with pytest.raises(ProviderEvidenceError,match="malformed"):
        service(tmp_path,Fetcher({})).lookup(ProviderQuery("civitai","version_id","22"))


def test_independent_service_writers_merge_entries_and_preserve_unknown_root_fields(tmp_path):
    path=tmp_path/"provider-evidence.json"
    path.write_text(json.dumps({"schema_version":1,"entries":{},"future":{"keep":True}}),encoding="utf-8")
    first=civitai_version(); second=civitai_version(); second["id"]=23
    service(tmp_path,Fetcher(first)).lookup(ProviderQuery("civitai","version_id","22"),allow_network=True,confirmed=True)
    service(tmp_path,Fetcher(second)).lookup(ProviderQuery("civitai","version_id","23"),allow_network=True,confirmed=True)
    saved=json.loads(path.read_text(encoding="utf-8"))
    assert saved["future"]=={"keep":True} and len(saved["entries"])==2
