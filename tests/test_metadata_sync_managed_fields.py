import subprocess
from pathlib import Path

import pytest

from core.metadata_sync import MetadataSyncService


def test_managed_xmp_tag_correction_does_not_touch_description(
    monkeypatch,tmp_path,
):
    import core.metadata_sync as metadata_module

    calls=[]
    monkeypatch.setattr(
        metadata_module,"_run_exiftool_argfile",
        lambda executable,arguments,**kwargs:calls.append(
            (executable,arguments,kwargs),
        ),
    )
    image=tmp_path/"sample.png"

    MetadataSyncService("exiftool").write_managed_xmp(
        image,tags=["blue eyes","solo"],
    )

    assert len(calls)==2
    assert calls[0][1][-2:]==["-XMP:Subject=",str(image)]
    assert "-XMP:Subject=blue eyes" in calls[1][1]
    assert "-XMP:Subject+=solo" in calls[1][1]
    assert not any("Description" in value for value in calls[0][1]+calls[1][1])
    assert calls[0][2]["timeout"]==120.0
    assert calls[1][2]["timeout"]==120.0


def test_managed_xmp_description_correction_does_not_touch_subject(
    monkeypatch,tmp_path,
):
    import core.metadata_sync as metadata_module

    calls=[]
    monkeypatch.setattr(
        metadata_module,"_run_exiftool_argfile",
        lambda executable,arguments,**kwargs:calls.append(
            (executable,arguments,kwargs),
        ),
    )
    image=Path(tmp_path/"sample.png")

    MetadataSyncService("exiftool").write_managed_xmp(
        image,description="Updated description.",
    )

    assert len(calls)==1
    assert "-XMP:Description=Updated description." in calls[0][1]
    assert not any("Subject" in value for value in calls[0][1])
    assert calls[0][2]["timeout"]==120.0


def test_managed_xmp_can_clear_only_the_requested_field(monkeypatch,tmp_path):
    import core.metadata_sync as metadata_module

    calls=[]
    monkeypatch.setattr(
        metadata_module,"_run_exiftool_argfile",
        lambda executable,arguments,**kwargs:calls.append(
            (executable,arguments,kwargs),
        ),
    )
    image=tmp_path/"sample.png"
    service=MetadataSyncService("exiftool")

    service.write_managed_xmp(image,tags=[])
    service.write_managed_xmp(image,description="")

    assert len(calls)==2
    assert calls[0][1][-2:]==["-XMP:Subject=",str(image)]
    assert calls[1][1][-2:]==["-XMP:Description=",str(image)]


def test_managed_xmp_write_timeout_is_bounded_and_actionable(monkeypatch,tmp_path):
    import core.metadata_sync as metadata_module

    def timeout_run(command,**kwargs):
        assert kwargs["timeout"]==0.25
        raise subprocess.TimeoutExpired(command,kwargs["timeout"])

    monkeypatch.setattr(metadata_module.subprocess,"run",timeout_run)
    service=MetadataSyncService("exiftool",write_timeout=0.25)

    with pytest.raises(TimeoutError,match="Metadata write within 0.25 seconds"):
        service.write_managed_xmp(
            tmp_path/"sample.png",description="Updated description.",
        )
