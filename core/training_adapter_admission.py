"""Recipe-bound local prerequisite admission through existing contained services.

This is not a launcher or a cached permission. It checks a current package and
component selection, measures fixed generated captions, then rechecks originals.
Tokenization uses normal connectivity. Learned-weight loading, selected image
execution and training remain separate qualification steps.
"""
from __future__ import annotations

from dataclasses import asdict
import json
import os
from pathlib import Path

from . import training_component_profile as component_profile
from . import training_continuation as continuation
from . import training_dataset_preparation as dataset
from . import training_selected_tokenizers as tokenizers
from .training_adapter_preview import ADAPTER_ID, ADAPTER_VERSION, SOURCE_REVISION, SdxlLoraRecipe
from .training_configuration import TrainingConfiguration
from .training_dataset_binding import ContainedDatasetPreparationService
from .training_preflight import ContainedRuntimeQualificationService
from .training_process import TrainingProcessError, _bytes, _sha, _write_new
from .training_tokenizer_contract import LIMITS


PROFILE = 'sdxl-lora-local-prerequisite-admission-v3'
FALSE_FLAGS = ('selected_dataset_verified', 'model_compatibility_verified',
    'selected_model_weights_loaded', 'configuration_execution_verified',
    'offline_execution_verified', 'runtime_code_verified', 'execution_ready', 'training_started',
    'selected_recipe_resume_verified', 'resume_ready')
REMAINING_GATES = ('learned_tokenizer_encoder_alignment', 'selected_weight_loading',
    'gpu_mixed_precision_and_unet', 'selected_dataset_execution',
    'training_and_recovery', 'output_verification_and_registration', 'application_setup_and_launch')


def admission_request(package, recipe, selection, expected_binding, runtime_profile):
    """Capture expected authority in memory before any selected-data read."""
    selection.validate()
    if not isinstance(recipe, SdxlLoraRecipe) or not package.valid or type(package.manifest) is not dict:
        raise ValueError('Start from a verified package and explicit SDXL LoRA recipe.')
    recipe.validate()
    if type(expected_binding) is not str or not component_profile.components.SHA.fullmatch(expected_binding):
        raise ValueError('Bind reviewed component identities before admission.')
    if runtime_profile not in component_profile.components.runtime.PROFILES:
        raise ValueError('Choose an accepted trainer prerequisite profile.')
    manifest = json.loads(_bytes(package.manifest))
    config = TrainingConfiguration.from_dict(manifest['training_configuration'])
    config.require_single_checkpoint_adapter()
    if (config.target_model_family.casefold() != 'sdxl' or config.target_model_version not in {'', '1.0', 'base-1.0'}
            or config.output_kind != 'lora' or config.max_caption_tokens not in LIMITS):
        raise ValueError('This admission covers the accepted SDXL 1.0 LoRA recipe only.')
    if config.base_model_id != selection.base.resource_id:
        raise ValueError('The selected base differs from the exact training configuration.')
    selected = dataset.validate_selection({'root': str(Path(os.path.abspath(package.destination))),
        'package_fingerprint': package.package_fingerprint, 'manifest_sha256': dataset.digest(manifest),
        'recipe': asdict(recipe)})
    summary = dataset.assess_manifest(manifest)
    bound = {'schema_version': 3, 'profile': PROFILE,
        'environment_profile': 'local-processing-v1', 'runtime_receipt_sha256': None,
        'continuation_profile_sha256': continuation.digest(continuation.profile_contract()),
        'continuation_contract_sha256': None,
        'adapter_id': ADAPTER_ID, 'adapter_version': ADAPTER_VERSION, 'source_revision': SOURCE_REVISION,
        'runtime_profile': runtime_profile, 'package': dataset.binding(selected),
        'configuration_sha256': dataset.digest(manifest['training_configuration']),
        'component_binding_sha256': expected_binding, 'registry_revision': selection.registry_revision,
        'base_id': selection.base.resource_id,
        'local_vae_override_id': selection.vae.resource_id if selection.vae else None,
        'caption_limit': config.max_caption_tokens}
    return selected, summary, bound


def _helper_result(value):
    if type(value) is not dict or type(value.get('preflight_receipt_sha256')) is not str or not dataset.SHA.fullmatch(value['preflight_receipt_sha256']):
        raise ValueError('Admission requires a bound contained-helper receipt.')
    return {key: item for key, item in value.items() if key != 'preflight_receipt_sha256'}


def _package_check(value, selected, summary):
    result = _helper_result(value)
    reason = result.get('reason')
    if reason not in {'admitted', 'policy_held', 'package_unavailable_or_changed'}:
        raise ValueError('The package admission receipt changed.')
    expected = dataset.profile_report(dataset.binding(selected),
        None if reason == 'package_unavailable_or_changed' else summary, reason)
    if _bytes(expected) != _bytes(result) or (reason == 'admitted' and summary['holds']) or (reason == 'policy_held' and not summary['holds']):
        raise ValueError('The package admission binding changed.')
    return result['status'] == 'admitted'


def _component_check(value, selection, expected_binding):
    result = component_profile.validate_report(_helper_result(value), selection, expected_binding)
    return result['component_profile_verified']


def _tokenizer_selection(selection, checked, expected_binding):
    identities = checked['model_layout_check']['component_check']['components']
    return tokenizers.validate_selection({'binding_sha256': expected_binding,
        'slots': [{'role': role, 'path': getattr(selection, 'tokenizer_' + str(role)),
                   'identity': identities['tokenizer_' + str(role)]['identity']} for role in (1, 2)]})


def _runtime_checked(value, selected_binding, runtime_profile):
    if type(value) is not dict:
        raise ValueError('The contained runtime receipt is unavailable.')
    if (value.get('status') != 'parser_checked' or value.get('selected_tokenizer_behavior_verified') is not True
            or value.get('software_inventory_verified') is not True
            or value.get('native_selected_tokenizer_behavior_verified') is not True):
        return False
    if (value.get('source_revision') != SOURCE_REVISION or value.get('profile') != runtime_profile
            or value.get('runtime_code_verified') is not False or value.get('execution_ready') is not False
            or any(value[name] is not False for name in FALSE_FLAGS if name in value)):
        raise ValueError('The runtime selection or authority changed.')
    runtime = component_profile.components.runtime
    if (value.get('environment_profile') != 'local-processing-v1'
            or _bytes(value.get('local_processing_checks')) != _bytes(runtime.native_connectivity_checks(15))
            or value.get('training_started') is not False):
        raise ValueError('The native tokenizer execution evidence changed.')
    tokenizers.validate_report(value['selected_tokenizer_checks'], selected_binding)
    return True


class ContainedAdapterAdmissionService:
    def __init__(self):
        self.packages = ContainedDatasetPreparationService()
        self.components = component_profile.ContainedComponentProfileService()
        self.runtime = ContainedRuntimeQualificationService()

    def admit_selection(self, package, recipe, selection, expected_binding, source, environment,
                        python_base, root, jobs, *, profile='kohya-uv-45088f04', should_cancel=None, progress=None):
        """Caller owns package/component read and tokenizer-execution authority.

        No selected path is read on the controller, and no model is loaded.
        The two final checks are fresh observations, never reused preflight.
        """
        selected, summary, bound = admission_request(package, recipe, selection, expected_binding, profile)
        continuation.check_profile_code(should_cancel)
        root = component_profile.components._path(str(Path(os.path.abspath(root))))
        software = tuple(Path(os.path.abspath(item)) for item in (source, environment, python_base))
        roots = (*selection.roots(), Path(selected['root']), *software)
        if any(root.is_relative_to(folder) for folder in roots):
            raise TrainingProcessError('Keep admission work outside selected data and software locations.')
        report = {'schema_version': 3, 'kind': 'sdxl_adapter_prerequisite_admission', 'profile': PROFILE,
            'status': 'held', 'reason': 'package_check_held', 'binding': bound,
            'binding_sha256': _sha(_bytes(bound)), 'package_checks': [], 'component_checks': [],
            'runtime_check': None, 'adapter_component_admission_verified': False,
            'continuation_profile': continuation.profile_contract(),
            'continuation_contract': None, 'continuation_profile_bound': False,
            'remaining_gates': list(REMAINING_GATES), **{name: False for name in FALSE_FLAGS}}
        options = {'should_cancel': should_cancel, 'progress': progress}
        before_package = self.packages.check(selected, summary, root, jobs, **options)
        report['package_checks'].append(before_package)
        if not _package_check(before_package, selected, summary):
            return report, None
        before_components = self.components.check_profile(selection, root, jobs, expected_binding=expected_binding, **options)
        report['component_checks'].append(before_components)
        if not _component_check(before_components, selection, expected_binding):
            report['reason'] = 'component_profile_held'
            return report, None
        chosen_tokenizers = _tokenizer_selection(selection, before_components, expected_binding)
        memory = tokenizers.SelectionMemory(chosen_tokenizers)
        try:
            measured, destination = self.runtime.qualify(source, environment, root, jobs, profile=profile,
                probe_parser=True, python_base=python_base, native_selected_tokenizers=True,
                selected_tokenizers={'memory': memory.descriptor, 'binding': tokenizers.binding(chosen_tokenizers)}, **options)
        finally:
            memory.close()
        report['runtime_check'] = measured
        after_components = self.components.check_profile(selection, root, jobs, expected_binding=expected_binding, **options)
        report['component_checks'].append(after_components)
        after_package = self.packages.check(selected, summary, root, jobs, **options)
        report['package_checks'].append(after_package)
        components_ok = _component_check(after_components, selection, expected_binding)
        package_ok = _package_check(after_package, selected, summary)
        runtime_ok = _runtime_checked(measured, tokenizers.binding(chosen_tokenizers), profile)
        if not components_ok:
            report['reason'] = 'components_changed_after_probe'
        elif not package_ok:
            report['reason'] = 'package_changed_after_probe'
        elif not runtime_ok:
            report['reason'] = 'tokenizer_runtime_held'
        else:
            # Complete ordered identities and the same catalog/profile are
            # already strictly bound; compare before/after observations too.
            if _bytes(_helper_result(before_components)) != _bytes(_helper_result(after_components)):
                raise ValueError('The final component observation differs.')
            continuation.check_profile_code(should_cancel)
            contract = continuation.bind_admission(bound, measured)
            # Bind the actual runtime evidence, including its exact inventories,
            # process/input/native receipts and final inspection. This is a
            # snapshot digest, never permission to reuse it for a later launch.
            bound['runtime_receipt_sha256'] = _sha(_bytes(measured))
            bound['continuation_contract_sha256'] = continuation.digest(contract)
            report['binding_sha256'] = _sha(_bytes(bound))
            report.update(status='prerequisites_checked', reason='local_structure_and_generated_tokenizer_behavior_only',
                          adapter_component_admission_verified=True,
                          continuation_contract=contract, continuation_profile_bound=True)
        if destination is not None:
            _write_new(destination / 'adapter-admission.json', _bytes(report))
        return report, destination
