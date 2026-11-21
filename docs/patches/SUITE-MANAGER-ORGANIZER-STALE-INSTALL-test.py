from contextlib import contextmanager
from hashlib import file_digest
from io import BytesIO
import json
from pathlib import Path

import pytest
from core.component_acquisition import ComponentAcquisition, ExactComponentOffer, ExactOfferAsset
from core.organizer_connection import COMPONENT
from core.organizer_connection_settings import OrganizerConnectionStore
from core.organizer_installation import OrganizerInstallation
from suite_core.discovery.component_staging import ComponentStageAdmission, ComponentStageBinding, component_stage_owner

@pytest.mark.parametrize("changed_asset", ["manifest", "signature"])
def test_organizer_install_refuses_offer_change_after_review(tmp_path, changed_asset):
    out=Path(__file__).resolve().parent
    assert Path(__import__("core.organizer_installation", fromlist=[""]).__file__).is_relative_to(out/"manager-integrated-replay-lsm8dwlg/generate-draft-recovery-public")
    record=json.loads((out.parents[1]/"docs/patches/SUITE-09-organizer-0423-signed-offer.json").read_bytes())
    pin=record["offer"]
    exact=ExactComponentOffer(**{**pin,"component_id":COMPONENT,
        **{key:ExactOfferAsset(**pin[key]) for key in ("manifest","signature","artifact")}})
    transport=json.loads((out/"stock-6xq4dmzd/transport.json").read_bytes())
    archive=out/transport["archive"]
    with archive.open("rb") as f:
        assert file_digest(f,"sha256").hexdigest()==exact.artifact.sha256
    row=json.loads((out/"github-release.json").read_text(encoding="utf-8-sig"))
    repo="https://api.github.com/repos/"+exact.repository
    replies={repo:json.dumps({"id":exact.repository_id,"full_name":exact.repository}).encode(),
             repo+"/releases?per_page=50&page=1":json.dumps([row]).encode(),
             exact.manifest.url:(out/"release-manifest.json").read_bytes(),
             exact.signature.url:(out/"release-manifest.json.sig").read_bytes()}
    calls=[]
    def replay(request,*,timeout):
        calls.append(request.full_url)
        if request.full_url != exact.artifact.url:
            return BytesIO(replies[request.full_url])
        stream = archive.open("rb")
        stream.getcode = lambda: 200
        return stream
    cache=tmp_path/"cache"; cache.mkdir()
    acquisition=ComponentAcquisition(cache_root=cache,cache_owner="signed-offline-fixture",
        opener=replay,host_version="0.5.1-alpha.1",trust_bytes=(out/"manager-trust.json").read_bytes(),
        trust_sha256=exact.trust_sha256,expected_offer=exact,max_artifact_bytes=exact.artifact.size_bytes,
        manifest_name=exact.manifest.name,signature_name=exact.signature.name)
    root=tmp_path/"suite"; data=root/"Data"; data.mkdir(parents=True)
    settings=data/"manager.json"; settings.write_bytes(b'{"future_field":{"keep":true}}')
    sentinel=data/"user.json"; sentinel.write_bytes(b'{"fixture":true}')
    held=False
    def check():
        assert held
    @contextmanager
    def hold(component):
        nonlocal held
        assert component==COMPONENT and not held
        held=True
        try:
            yield ComponentStageBinding(root,component_stage_owner(root,data,component),check,data)
        finally:
            held=False
    store=OrganizerConnectionStore(settings)
    service=OrganizerInstallation(acquisition,store,admission=ComponentStageAdmission(hold))
    offer,=service.discover(channel="beta")
    review=service.review(offer)
    before={f.relative_to(root):f.read_bytes() for f in root.rglob("*") if f.is_file()}
    calls.clear()
    url=getattr(exact, changed_asset).url
    replies[url]+=b" "
    with pytest.raises(ValueError):
        service.install(review,confirmed=True)
    assert url in calls
    assert exact.artifact.url not in calls
    assert store.selected(store.observe()) is None
    assert {f.relative_to(root):f.read_bytes() for f in root.rglob("*") if f.is_file()}==before
    assert not (root/"Apps").exists()
    with pytest.raises(ValueError, match="explicit_current_installation_confirmation_required"):
        service.install(review,confirmed=True)
    assert not held
