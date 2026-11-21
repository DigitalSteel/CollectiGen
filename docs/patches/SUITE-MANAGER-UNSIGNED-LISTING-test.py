import difflib
import hashlib
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from urllib.parse import quote

stage = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(stage))
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from core.component_acquisition import ComponentAcquisition
from core.manager_update_service import ManagerUpdateService
from suite_core.discovery.github_component_releases import REPOSITORY
from suite_core.manager import update_review_ui as ui

relative = "suite_core/manager/update_review_ui.py"
path = stage / relative
before = path.read_text(encoding="utf-8")
line = next(line for line in before.splitlines(keepends=True) if "self.message = 'Update review failed:" in line)
replacement = """                if self.operation == 'discover' and isinstance(error, ValueError) and error.args == ('signed_asset_pair_required',):
                    self.message = ('The listed Manager release is missing signed update metadata. '
                        'No update can be staged from this release. Check again after the publisher adds the metadata.')
                else:
""" + '    ' + line
after = before.replace(line, replacement)
assert before != after

class Response(io.BytesIO):
    status = 200

app = QApplication([])
tag = "collectigen.suite-manager/v9.0.0-alpha.1"
name = "Manager.zip"
listing = json.dumps([dict(tag_name=tag, prerelease=True, draft=False, assets=[dict(
    name=name, size=10,
    browser_download_url=f"https://github.com/{REPOSITORY}/releases/download/{quote(tag, safe='')}/{name}"
)])]).encode()
trust = b"synthetic trust placeholder, never used to verify a signature"

def check(cache, expected):
    cache.mkdir()
    requests = []
    def opener(request, **kwargs):
        requests.append(request.full_url)
        assert request.full_url.startswith("https://api.github.com/") and request.full_url.endswith("page=1")
        return Response(listing)
    acquisition = ComponentAcquisition(cache_root=cache, cache_owner="synthetic unsigned listing",
        opener=opener, host_version="0.2.1-alpha.9", trust_bytes=trust,
        trust_sha256=hashlib.sha256(trust).hexdigest())
    panel = ui.ManagerUpdateReviewPanel(ManagerUpdateService(acquisition,
        current_version="0.2.1-alpha.9", channel="beta"))
    panel.show()
    QTest.mouseClick(panel.check, Qt.LeftButton)
    deadline = monotonic() + 5
    while panel.close_held and monotonic() < deadline:
        app.processEvents()
        QTest.qWait(10)
    assert not panel.close_held
    assert expected in panel.status.text(), panel.status.text()
    assert panel.offer is panel.prepared is None
    assert not panel.stage.isEnabled() and not panel.apply.isEnabled()
    assert panel.review.toPlainText() == ""
    assert len(requests) == 1
    assert len(list(cache.iterdir())) == 1
    assert panel.permit_close()
    panel.close()

with TemporaryDirectory(dir=Path(__file__).resolve().parent) as temporary:
    check(Path(temporary) / "baseline", "signed_asset_pair_required")
    exec(compile(after, str(path), "exec"), vars(ui))
    check(Path(temporary) / "candidate", "missing signed update metadata")
    print("Baseline and candidate passed. Candidate explains the missing metadata. No download, staging or Apply.")
if len(sys.argv) == 3:
    patch = "".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
        "a/" + relative, "b/" + relative, n=1))
    Path(sys.argv[2]).write_bytes(patch.encode())
for label, value in (("before", before), ("after", after)):
    print(label, hashlib.sha256(value.encode()).hexdigest())
