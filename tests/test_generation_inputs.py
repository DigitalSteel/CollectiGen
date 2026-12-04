import hashlib
import io

import pytest
from PIL import Image

from core.generation_inputs import freeze_init_image


def image_bytes(format="PNG"):
    output = io.BytesIO()
    Image.new("RGB", (16, 16), "blue").save(output, format=format)
    return output.getvalue()


def test_freeze_init_image_preserves_exact_local_bytes():
    raw = image_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    frozen = freeze_init_image(lambda: {"bytes": raw, "sha256": sha}, sha)
    assert frozen["sha256"] == sha
    assert frozen["data_url"].startswith("data:image/png;base64,")
    assert frozen["size"] == len(raw)


@pytest.mark.parametrize("case", ["changed", "false_claim", "oversize", "non_image"])
def test_freeze_init_image_rejects_unstable_or_unsupported_input(case):
    raw = image_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    supplied = {"bytes": raw, "sha256": sha}
    if case == "changed":
        supplied["bytes"] = image_bytes("JPEG")
    elif case == "false_claim":
        supplied["sha256"] = "0" * 64
    elif case == "oversize":
        supplied["bytes"] = b"x" * (4 * 1024 * 1024 + 1)
    else:
        supplied["bytes"] = b"not an image"
        supplied["sha256"] = hashlib.sha256(supplied["bytes"]).hexdigest()
        sha = supplied["sha256"]
    with pytest.raises(ValueError, match="changed|at most|PNG or JPEG"):
        freeze_init_image(lambda: supplied, sha)
