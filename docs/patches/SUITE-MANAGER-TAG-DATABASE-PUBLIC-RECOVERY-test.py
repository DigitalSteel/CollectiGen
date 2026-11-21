from hashlib import file_digest
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

from core import tag_catalog_connection as connection
from suite_core.database_actions import DatabaseAction
from suite_core.discovery.component_staging import verify_directory
from core.tag_default_acquisition import TAG_DATABASE_COMPONENT

receipt=Path("docs/patches/SUITE-INSTALL-AND-PARITY-PRIORITIES.json")
data=json.loads(receipt.read_bytes())
prepared=data["tag_database_acquisition"]["preparation"]
source=Path(prepared["source"]).resolve()
verify_directory(source,prepared["inventory_sha256"],TAG_DATABASE_COMPONENT,"0.2.1-alpha.1")
work=Path(tempfile.mkdtemp(prefix="tag-data-transaction-",dir=source.parents[4]))
codec=work/"codec"
codec.mkdir()
tempfile.tempdir=str(codec)
settings=work/"settings.json"
root=work/"catalog"

def payload():
    values={}
    for path in (root/"data").rglob("*.json"):
        with path.open("rb") as stream:
            values[path.relative_to(root).as_posix()]=file_digest(stream,"sha256").hexdigest()
    return values

def preview(choice):
    review=choice.transactions.preview(DatabaseAction.INSTALL_DEFAULT,base_release=choice.base_release,
        available_release=choice.available_release,pack=choice.pack,installed=choice.installed)
    assert review.can_apply, review.holds
    return review

review=connection.prepare_connection(settings,source,root,True)
assert not settings.exists() and not root.exists()
choice=connection.confirm_connection(review,review.token).choice
assert choice.available_release.fingerprint==prepared["foundation_release"]
before=payload()
review=preview(choice)
atomic=connection.native._atomic_json
def interrupt(path,value):
    if path.name=="recovery.json" and value.get("status")=="complete":
        raise SystemExit("simulated interruption before recovery receipt commit")
    return atomic(path,value)

with patch.object(connection.native,"_atomic_json",interrupt):
    try:
        choice.transactions.apply(review,confirmed_token=review.token)
    except SystemExit as error:
        assert str(error)=="simulated interruption before recovery receipt commit"
    else:
        raise AssertionError("interruption did not reach the receipt boundary")
assert payload()!=before
pending=connection.open_saved_connection(settings).choice
assert pending.observation_status=="recovery_pending" and len(pending.recovery_receipts)==1
pending.transactions.recover(pending.recovery_receipts[0])
assert payload()==before
retry=connection.open_saved_connection(settings).choice
review=preview(retry)
retry.transactions.apply(review,confirmed_token=review.token)
installed=connection.open_saved_connection(settings).choice
assert installed.installed and installed.base_release==installed.available_release
assert installed.base_release.fingerprint==prepared["foundation_release"]
after=payload()
metadata = "data/user/default_knowledge_state.json"
protected = {k:v for k,v in before.items() if k.startswith("data/user/")}
assert metadata not in protected and metadata in after
assert {k:v for k,v in after.items() if k.startswith("data/user/") and k != metadata} == protected
receipts = [json.loads(p.read_bytes()) for p in root.rglob("recovery.json")]
assert any(r.get("status") == "restored" for r in receipts)
assert any(r.get("status") == "complete" for r in receipts)
verify_directory(source,prepared["inventory_sha256"],TAG_DATABASE_COMPONENT,"0.2.1-alpha.1")
result={"status":"passed","fixture":work.relative_to(Path.cwd()).as_posix(),
        "foundation_release":installed.base_release.fingerprint,"restored_json_hashes":len(before),
        "user_json_hashes_preserved":sum(k.startswith("data/user/") for k in before)}
(work/"RESULT.json").write_text(json.dumps(result,indent=2)+"\n")
print(result)
