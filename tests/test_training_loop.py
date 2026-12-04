"""Strict synthetic checks for the generated SDXL trainer-loop contract."""
from copy import deepcopy
from types import SimpleNamespace

import pytest

from core import training_loop_contract as contract


GIB = 1024**3
HASHES = tuple(character * 64 for character in "abcdef")


@pytest.mark.parametrize('value', (True, False, 1, None))
def test_pinned_checkpointing_query_is_called_and_requires_true(value):
    calls = []
    def query():
        calls.append(True)
        return value
    model = SimpleNamespace(is_gradient_checkpointing=query)
    if value is True:
        contract.require_checkpointing(model)
    else:
        with pytest.raises(ValueError, match='checkpointing_inactive'):
            contract.require_checkpointing(model)
    assert calls == [True]


def test_checkpointing_property_cannot_impersonate_the_pinned_method():
    with pytest.raises(ValueError, match='checkpointing_inactive'):
        contract.require_checkpointing(SimpleNamespace(is_gradient_checkpointing=True))


def _checkpoint(filename, step, epoch, weights, output):
    return {
        "filename": filename,
        "step": step,
        "epoch": epoch,
        "weights_sha256": weights,
        "output_sha256": output,
        "output_bytes": 4096,
        "saved_tensors": 2166,
        "readback_verified": True,
    }


def _report():
    bases = {
        role: {
            "tensors": contract.BASE_TENSORS[role],
            "before_sha256": HASHES[index],
            "after_sha256": HASHES[index],
        }
        for index, role in enumerate(contract.ROLES)
    }
    lora = {
        "modules": 722,
        "parameters": 1444,
        "before_sha256": HASHES[0],
        "after_sha256": HASHES[2],
    }
    checkpoints = [
        _checkpoint(contract.filenames()[0], 1, 0, HASHES[1], HASHES[3]),
        _checkpoint(contract.filenames()[1], 2, 1, HASHES[2], HASHES[4]),
        _checkpoint(contract.filenames()[2], 2, 2, HASHES[2], HASHES[5]),
    ]
    device = {
        "index": 0,
        "capability": [8, 9],
        "total_bytes": 16 * GIB,
        "free_before_bytes": 10 * GIB,
        "peak_allocated_bytes": 7 * GIB,
    }
    return contract.report(
        device,
        bases,
        lora,
        [1.0, 0.75, 0.5, 0.25],
        checkpoints,
        [2, 2],
    )


def test_exact_report_proves_generated_loop_without_expanding_authority():
    value = _report()
    assert contract.validate_report(deepcopy(value)) == value
    assert value["configuration"] == contract.CONFIG
    assert value["completed_optimizer_steps"] == 2
    assert value["vae_batches"] == 4
    assert value["encoder_batches"] == [4, 4]
    assert value["example_batches"] == [2, 2]
    assert value["image_caption_pairing_verified"] is True
    assert value["noise_batches"] == 4
    assert all(value[name] is False for name in contract.FALSE_FLAGS)
    assert [row["filename"] for row in value["checkpoints"]] == list(contract.filenames())


@pytest.mark.parametrize("value", (None, True, [], "report"))
def test_malformed_report_container_is_rejected(value):
    with pytest.raises(ValueError, match="training_loop_report_changed"):
        contract.validate_report(value)


@pytest.mark.parametrize(
    "mutation",
    (
        lambda value: value.update(extra=True),
        lambda value: value.update(schema_version=True),
        lambda value: value.update(kind="selected_sdxl_training_loop"),
        lambda value: value.update(profile="future-v2"),
        lambda value: value.update(catalog_sha256="0" * 64),
        lambda value: value["configuration"].update(optimizer_steps=3),
        lambda value: value.update(accumulation_verified=1),
        lambda value: value.update(completed_optimizer_steps=True),
        lambda value: value.update(vae_batches=3),
        lambda value: value.update(encoder_batches=(4, 4)),
        lambda value: value.update(example_batches=[4, 0]),
        lambda value: value.update(example_batches=(2, 2)),
        lambda value: value.update(example_batches=[2, True]),
        lambda value: value.update(image_caption_pairing_verified=False),
        lambda value: value.update(image_caption_pairing_verified=1),
        lambda value: value.update(noise_batches=5),
        lambda value: value.update(execution_ready=True),
        lambda value: value.update(selected_training_started=0),
        lambda value: value.update(selected_model_weights_loaded=True),
    ),
)
def test_top_level_counts_configuration_and_authority_are_exact(mutation):
    value = _report()
    mutation(value)
    with pytest.raises(ValueError, match="training_loop_report_changed"):
        contract.validate_report(value)


@pytest.mark.parametrize(
    "mutation",
    (
        lambda row: row.update(extra=True),
        lambda row: row.pop("capability"),
        lambda row: row.update(index=True),
        lambda row: row.update(index=1),
        lambda row: row.update(capability=(8, 9)),
        lambda row: row.update(capability=[8]),
        lambda row: row.update(capability=[8, True]),
        lambda row: row.update(total_bytes=True),
        lambda row: row.update(total_bytes=7 * GIB),
        lambda row: row.update(free_before_bytes=17 * GIB),
        lambda row: row.update(peak_allocated_bytes=0),
        lambda row: row.update(peak_allocated_bytes=17 * GIB),
    ),
)
def test_device_identity_capacity_and_types_are_strict(mutation):
    value = _report()
    mutation(value["device"])
    with pytest.raises(ValueError, match="training_loop_device_changed"):
        contract.validate_report(value)


@pytest.mark.parametrize(
    "mutation,error",
    (
        (lambda value: value.update(base_models=None), "training_loop_base_roles_changed"),
        (lambda value: value["base_models"].pop("vae"), "training_loop_base_roles_changed"),
        (lambda value: value["base_models"]["unet"].update(extra=True), "training_loop_base_changed"),
        (lambda value: value["base_models"]["unet"].update(tensors=True), "training_loop_base_changed"),
        (lambda value: value["base_models"]["unet"].update(tensors=1679), "training_loop_base_changed"),
        (lambda value: value["base_models"]["vae"].update(tensors=0), "training_loop_base_changed"),
        (lambda value: value["base_models"]["vae"].update(after_sha256=HASHES[5]), "training_loop_base_changed"),
        (lambda value: value["base_models"]["vae"].update(before_sha256="A" * 64), "training_loop_base_changed"),
        (lambda value: value.update(lora=None), "training_loop_lora_changed"),
        (lambda value: value["lora"].update(modules=721), "training_loop_lora_changed"),
        (lambda value: value["lora"].update(parameters=True), "training_loop_lora_changed"),
        (lambda value: value["lora"].update(after_sha256=value["lora"]["before_sha256"]), "training_loop_lora_changed"),
    ),
)
def test_base_freeze_and_lora_scope_cannot_be_forged(mutation, error):
    value = _report()
    mutation(value)
    with pytest.raises(ValueError, match=error):
        contract.validate_report(value)


@pytest.mark.parametrize(
    "losses",
    (
        None,
        (1.0, 0.75, 0.5, 0.25),
        [1.0, 0.75, 0.5],
        [1, 0.75, 0.5, 0.25],
        [1.0, 0.0, 0.5, 0.25],
        [1.0, float("nan"), 0.5, 0.25],
        [1.0, float("inf"), 0.5, 0.25],
    ),
)
def test_four_positive_finite_batch_losses_are_required(losses):
    value = _report()
    value["losses"] = losses
    with pytest.raises(ValueError, match="training_loop_losses_changed"):
        contract.validate_report(value)


@pytest.mark.parametrize(
    "mutation",
    (
        lambda rows: rows.pop(),
        lambda rows: rows.reverse(),
        lambda rows: rows.__setitem__(0, None),
        lambda rows: rows[0].update(extra=True),
        lambda rows: rows[0].update(filename="other.safetensors"),
        lambda rows: rows[0].update(step=True),
        lambda rows: rows[0].update(epoch=2),
        lambda rows: rows[0].update(weights_sha256="A" * 64),
        lambda rows: rows[0].update(output_bytes=0),
        lambda rows: rows[0].update(output_bytes=contract.MAX_OUTPUT_BYTES + 1),
        lambda rows: rows[0].update(saved_tensors=2165),
        lambda rows: rows[0].update(readback_verified=1),
    ),
)
def test_checkpoint_count_order_identity_and_readback_are_strict(mutation):
    value = _report()
    mutation(value["checkpoints"])
    with pytest.raises(ValueError, match="training_loop_checkpoints?_changed"):
        contract.validate_report(value)


@pytest.mark.parametrize(
    "mutation",
    (
        lambda value: value["checkpoints"][0].update(weights_sha256=value["lora"]["before_sha256"]),
        lambda value: value["checkpoints"][1].update(weights_sha256=value["checkpoints"][0]["weights_sha256"]),
        lambda value: value["checkpoints"][2].update(weights_sha256=HASHES[4]),
        lambda value: value["lora"].update(after_sha256=HASHES[4]),
    ),
)
def test_optimizer_update_and_final_checkpoint_linkage_are_required(mutation):
    value = _report()
    mutation(value)
    with pytest.raises(ValueError, match="training_loop_updates_changed"):
        contract.validate_report(value)


class FakeCuda:
    def __init__(self, *, available=True, bf16=True, free=10 * GIB, total=16 * GIB):
        self.available, self.bf16, self.free, self.total = available, bf16, free, total

    def is_available(self):
        return self.available

    def is_bf16_supported(self):
        return self.bf16

    def mem_get_info(self, index):
        assert index == 0
        return self.free, self.total

    def get_device_capability(self, index):
        assert index == 0
        return 8, 9


@pytest.mark.parametrize("cuda", (FakeCuda(available=False), FakeCuda(bf16=False)))
def test_device_gate_holds_for_missing_cuda_or_bf16(cuda):
    with pytest.raises(ValueError, match="unet_step_cuda_precision_unavailable"):
        contract.device_gate(SimpleNamespace(cuda=cuda))


def test_device_gate_holds_before_allocation_below_capacity():
    from core.training_unet_step_contract import MIN_FREE_BYTES

    with pytest.raises(ValueError, match="unet_step_gpu_capacity_held"):
        contract.device_gate(SimpleNamespace(cuda=FakeCuda(free=MIN_FREE_BYTES - 1)))
