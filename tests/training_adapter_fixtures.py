"""Generated-only fixtures shared by the adapter's core and Qt tests."""
from dataclasses import replace
import json

from PIL import Image

from core import CandidateOverride, ImageRecord, LibraryImageIdentity, TagDatabase, TrainingCandidateSelectionService, TrainingGoal, TrainingPermissionDisposition
from core.model_resource_registry import ModelResourceRegistry, inspect_model_resource
from core.training_package import TrainingPackageService


def adapter_package(tmp_path, *, count=2, update_config=None, roles=(), image_specs=(), image_payloads=(), caption_tags=()):
    root=tmp_path/"synthetic-library"; root.mkdir()
    base=tmp_path/"synthetic-base.safetensors"
    header=json.dumps({"w":{"dtype":"F32","shape":[1],"data_offsets":[0,4]}}).encode()
    base.write_bytes(len(header).to_bytes(8,"little")+header+b"1234")
    registry=ModelResourceRegistry(tmp_path/"private"/"models.json")
    base_id=registry.register(inspect_model_resource(base),role="checkpoint",family="SDXL",expected_registry=registry.snapshot()[1])
    images=[]; identities={}
    for index in range(count):
        mode, size, format_name = image_specs[index] if image_specs else ("RGB", (768+index,896), "PNG")
        path=root/f"image-{index}.{format_name.lower()}"
        if image_payloads:
            path.write_bytes(image_payloads[index])
        else:
            Image.new(mode,size,"navy" if mode in {"RGB", "RGBA"} else 128).save(path, format=format_name)
        record=ImageRecord(path); record.annotation.sdxl_tags=list(caption_tags[index]) if caption_tags else ["hero",f"pose_{index}"]
        record.modified=True; record.save_sidecar(force=True)
        images.append(path); identities[path]=LibraryImageIdentity("synthetic",path.name)
    selection=TrainingCandidateSelectionService(TagDatabase(tmp_path/"tags.json"))
    plan=selection.plan(images,TrainingGoal("Teach hero",kind="character",base_model_id=base_id),identities=identities)
    if roles:
        overrides={candidate.stable_id:CandidateOverride("exclude" if role=="excluded" else "include", "Explicit synthetic role", "training" if role=="excluded" else role)
                   for candidate,role in zip(plan.candidates,roles)}
        plan=selection.apply_overrides(plan,overrides)
    if update_config:
        config=replace(plan.configuration,**update_config,override_reason="Explicit synthetic fixture request.")
        plan=selection.apply_configuration(plan,config)
    plan=selection.apply_permission_disposition(plan,TrainingPermissionDisposition("proceed","Synthetic fixture only.",True))
    service=TrainingPackageService()
    proposed=service.preview(plan,tmp_path/"package")
    assert proposed.ready, proposed.issues
    result=service.apply(proposed,proposed.decision.execution())
    assert result.status=="created", result.issues
    return result,registry,base
