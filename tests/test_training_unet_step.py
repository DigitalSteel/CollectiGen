"""Synthetic contract checks for generated SDXL U-Net/LoRA GPU steps."""
from copy import deepcopy
from types import SimpleNamespace

import pytest

from core import training_unet_step_contract as contract


GIB = 1024**3
HASHES = tuple(character * 64 for character in "abcdef")


def _step(number):
    return {
        "step": number,
        "loss": 0.25 / number,
        "gradient_norm": 0.5 / number,
        "changed_up": 500,
        "changed_down": 0 if number == 1 else 500,
        "nonzero_up": 500,
        "nonzero_down": 0 if number == 1 else 500,
    }


def _row(precision, offset=0):
    before, after, layout, output = HASHES[offset : offset + 4]
    return {
        "precision": precision,
        "base_tensors": 1680,
        "lora_modules": 500,
        "lora_parameters": 1000,
        "base_before_sha256": before,
        "base_after_sha256": before,
        "lora_before_sha256": before,
        "lora_after_sha256": after,
        "lora_layout_sha256": layout,
        "output_sha256": output,
        "output_bytes": 4096,
        "saved_tensors": 1500,
        "peak_allocated_bytes": 7 * GIB,
        "steps": [_step(1), _step(2)],
        "initial_zero_delta_verified": True,
        "final_output_changed": True,
        "saved_readback_verified": True,
    }


def _report():
    device = {
        "index": 0,
        "capability": [8, 9],
        "total_bytes": 16 * GIB,
        "free_before_bytes": 10 * GIB,
    }
    return contract.report(device, [_row("fp16", 0), _row("bf16", 2)])


def test_exact_generated_report_retains_bounded_scope_and_false_readiness():
    value = _report()
    assert contract.validate_report(deepcopy(value)) == value
    assert value["configuration"] == {
        "rank": 32,
        "alpha": 16,
        "learning_rate": 0.0001,
        "optimizer": "AdamW",
        "weight_decay": 0.0,
        "gradient_checkpointing": True,
        "attention": "sdpa",
        "steps_per_precision": 2,
        "latent_shape": [1, 4, 8, 8],
        "text_tokens": 77,
        "generated_seed": 42,
        "saved_precision": "fp16",
    }
    assert value["generated_optimizer_steps"] == 4
    assert [row["precision"] for row in value["checks"]] == list(contract.PRECISIONS)
    assert all(value[name] is False for name in contract.FALSE_FLAGS)
    assert all(row["base_before_sha256"] == row["base_after_sha256"] for row in value["checks"])
    assert all(row["lora_before_sha256"] != row["lora_after_sha256"] for row in value["checks"])
    assert all(row["output_bytes"] <= contract.MAX_OUTPUT_BYTES for row in value["checks"])


def test_report_configuration_does_not_alias_mutable_contract_constants():
    value = _report()
    value["configuration"]["latent_shape"][0] = 2
    with pytest.raises(ValueError, match="unet_step_report_changed"):
        contract.validate_report(value)
    assert contract.CONFIG["latent_shape"] == [1, 4, 8, 8]


@pytest.mark.parametrize("value", (None, True, [], "report"))
def test_malformed_report_container_is_a_controlled_hold(value):
    with pytest.raises(ValueError, match="unet_step_report_changed"):
        contract.validate_report(value)


@pytest.mark.parametrize(
    "mutation",
    (
        lambda value: value.update(extra=True),
        lambda value: value.update(schema_version=True),
        lambda value: value.update(kind="selected_sdxl_training"),
        lambda value: value.update(profile="future-v2"),
        lambda value: value.update(catalog_sha256="0" * 64),
        lambda value: value["configuration"].update(rank=4),
        lambda value: value.update(generated_optimizer_steps=True),
        lambda value: value.update(generated_optimizer_steps=3),
        lambda value: value.update(execution_ready=True),
        lambda value: value.update(selected_training_started=0),
    ),
)
def test_top_level_mutation_and_authority_expansion_are_rejected(mutation):
    value = _report()
    mutation(value)
    with pytest.raises(ValueError, match="unet_step_report_changed"):
        contract.validate_report(value)


@pytest.mark.parametrize(
    "mutation",
    (
        lambda device: device.update(extra=True),
        lambda device: device.pop("capability"),
        lambda device: device.update(index=True),
        lambda device: device.update(index=1),
        lambda device: device.update(capability=(8, 9)),
        lambda device: device.update(capability=[8]),
        lambda device: device.update(capability=[8, True]),
        lambda device: device.update(capability=[100, 0]),
        lambda device: device.update(total_bytes=True),
        lambda device: device.update(total_bytes=contract.MIN_FREE_BYTES - 1),
        lambda device: device.update(total_bytes=1024**4 + 1),
        lambda device: device.update(free_before_bytes=True),
        lambda device: device.update(free_before_bytes=contract.MIN_FREE_BYTES - 1),
        lambda device: device.update(free_before_bytes=17 * GIB),
    ),
)
def test_device_identity_capacity_and_types_are_strict(mutation):
    value = _report()
    mutation(value["device"])
    with pytest.raises(ValueError, match="unet_step_device_changed"):
        contract.validate_report(value)


def test_malformed_device_row_and_step_containers_are_controlled_holds():
    value = _report()
    value["device"] = None
    with pytest.raises(ValueError, match="unet_step_device_changed"):
        contract.validate_report(value)

    value = _report()
    value["checks"][0] = None
    with pytest.raises(ValueError, match="unet_step_weights_changed"):
        contract.validate_report(value)

    value = _report()
    value["checks"][0]["steps"][0] = None
    with pytest.raises(ValueError, match="unet_step_optimizer_changed"):
        contract.validate_report(value)


@pytest.mark.parametrize(
    "mutation,error",
    (
        (lambda value: value.update(checks=tuple(value["checks"])), "unet_step_precisions_changed"),
        (lambda value: value["checks"].pop(), "unet_step_precisions_changed"),
        (lambda value: value["checks"].reverse(), "unet_step_weights_changed"),
        (lambda value: value["checks"][0].update(extra=True), "unet_step_weights_changed"),
        (lambda value: value["checks"][0].pop("output_bytes"), "unet_step_weights_changed"),
        (lambda value: value["checks"][0].update(precision="fp32"), "unet_step_weights_changed"),
        (lambda value: value["checks"][0].update(base_tensors=True), "unet_step_weights_changed"),
        (lambda value: value["checks"][0].update(base_tensors=1679), "unet_step_weights_changed"),
        (lambda value: value["checks"][0].update(lora_modules=99), "unet_step_weights_changed"),
        (lambda value: value["checks"][0].update(lora_parameters=999), "unet_step_weights_changed"),
        (lambda value: value["checks"][0].update(saved_tensors=1499), "unet_step_weights_changed"),
        (lambda value: value["checks"][0].update(output_bytes=0), "unet_step_weights_changed"),
        (lambda value: value["checks"][0].update(output_bytes=contract.MAX_OUTPUT_BYTES + 1), "unet_step_weights_changed"),
        (lambda value: value["checks"][0].update(peak_allocated_bytes=0), "unet_step_weights_changed"),
        (lambda value: value["checks"][0].update(peak_allocated_bytes=17 * GIB), "unet_step_weights_changed"),
        (lambda value: value["checks"][0].update(initial_zero_delta_verified=1), "unet_step_weights_changed"),
        (lambda value: value["checks"][0].update(final_output_changed=False), "unet_step_weights_changed"),
        (lambda value: value["checks"][0].update(saved_readback_verified=False), "unet_step_weights_changed"),
        (lambda value: value["checks"][0].update(output_sha256="A" * 64), "unet_step_weights_changed"),
        (lambda value: value["checks"][0].update(base_after_sha256="f" * 64), "unet_step_weights_changed"),
        (lambda value: value["checks"][0].update(lora_after_sha256=value["checks"][0]["lora_before_sha256"]), "unet_step_weights_changed"),
    ),
)
def test_precision_rows_freeze_adapter_and_output_evidence_are_strict(mutation, error):
    value = _report()
    mutation(value)
    with pytest.raises(ValueError, match=error):
        contract.validate_report(value)


@pytest.mark.parametrize(
    "mutation",
    (
        lambda steps: steps.append(_step(3)),
        lambda steps: steps.reverse(),
        lambda steps: steps.__setitem__(0, {**steps[0], "extra": True}),
        lambda steps: steps[0].pop("loss"),
        lambda steps: steps[0].update(step=True),
        lambda steps: steps[0].update(loss=1),
        lambda steps: steps[0].update(loss=0.0),
        lambda steps: steps[0].update(loss=float("nan")),
        lambda steps: steps[0].update(gradient_norm=float("inf")),
        lambda steps: steps[0].update(changed_up=True),
        lambda steps: steps[0].update(changed_up=0),
        lambda steps: steps[0].update(changed_down=501),
        lambda steps: steps[0].update(nonzero_up=0),
        lambda steps: steps[0].update(nonzero_down=501),
        lambda steps: steps[1].update(changed_down=0),
        lambda steps: steps[1].update(nonzero_down=0),
    ),
)
def test_step_count_finite_metrics_and_nonzero_evidence_are_strict(mutation):
    value = _report()
    mutation(value["checks"][0]["steps"])
    with pytest.raises(ValueError, match="unet_step_(count|optimizer)_changed"):
        contract.validate_report(value)


class FakeCuda:
    def __init__(self, *, available=True, bf16=True, free=10 * GIB, total=16 * GIB):
        self.available = available
        self.bf16 = bf16
        self.free = free
        self.total = total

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
def test_device_gate_holds_when_required_cuda_precision_is_unsupported(cuda):
    with pytest.raises(ValueError, match="unet_step_cuda_precision_unavailable"):
        contract.device_gate(SimpleNamespace(cuda=cuda))


def test_device_gate_holds_before_allocation_when_capacity_is_below_bound():
    cuda = FakeCuda(free=contract.MIN_FREE_BYTES - 1)
    with pytest.raises(ValueError, match="unet_step_gpu_capacity_held"):
        contract.device_gate(SimpleNamespace(cuda=cuda))


def test_device_gate_returns_exact_selected_device_evidence():
    cuda = FakeCuda()
    assert contract.device_gate(SimpleNamespace(cuda=cuda)) == {
        "index": 0,
        "capability": [8, 9],
        "total_bytes": 16 * GIB,
        "free_before_bytes": 10 * GIB,
    }
