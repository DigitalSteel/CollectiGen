"""Actionable, typed command surface for AI agents over stock Manager admission.

This module deliberately reuses the product's own acquisition, signature,
staging and job-coordination code. It adds no parallel trust store, no
installer of its own and no GUI dependency. Every mutating command carries
its authority in explicit caller inputs (an admitted root, trust bytes,
operator approval, an idle scope); none is inferred from a CLI or a receipt.

Commands: help, list-offers, install, job-start, job-stop, job-status,
installed, updates. All results are JSON-compatible dicts with schema_version.
"""
from contextlib import contextmanager
from dataclasses import dataclass, field
from hashlib import sha256
import hmac
from io import BytesIO
import os
from pathlib import Path
import json
import zipfile
from typing import Any, Callable
from uuid import uuid4

from core.background_jobs import BackgroundJobManager
from core.component_acquisition import ComponentAcquisition
from suite_core.discovery.github_component_releases import (
    DiscoveryHold, discover_component_ids, discover_releases,
)
from suite_core.discovery.component_payload_policy import select_payload_policy
from suite_core.discovery.component_staging import (
    ComponentStageAdmission, ComponentStageBinding, active, active_token,
    component_stage_owner, guard, stage_and_activate, stage_and_activate_admitted,
    verify_directory,
)
from suite_core.installation import ComponentId

SCHEMA_VERSION = 1
DEFAULT_CHANNEL = "beta"
KNOWN_JOBS = ("organizer.tagging",)

# The Manager is installed by the Suite ZIP and its CollectiGen.exe launcher,
# through the Manager's own detached NUPKG updater. Generic component staging
# holds a Velopack NUPKG on archive_size (64 MiB frozen ceiling) and has no root
# inventory layout for it, so this command surface must never offer what it
# cannot complete. The Manager's separate 96 MiB detached admission is not a
# generic agent_cli install route.
MANAGER_COMPONENT_ID = "collectigen.suite-manager"
MANAGER_ROUTE_HOLD = "manager_requires_suite_launcher"
TAG_CAPTION_STATUS_ACTION = "manager.tag-caption.status"
TAG_CAPTION_PREPARE_ACTION = "manager.tag-caption.prepare"
TAG_CAPTION_STATE_NAME = "caption-install.json"
CAPTION_NVIDIA_NOTICE = ("The official PyTorch CUDA build conveys NVIDIA runtime "
                         "components under separate terms.")
CAPTION_COMPONENTS = ("NVIDIA GPU", "caption runtime", "model weights")
COMMAND_SPECS = (
    {"name": "help", "mutates": False, "args": (),
     "summary": "List the available commands and their arguments."},
    {"name": "list-offers", "mutates": False,
     "args": ("component_id?", "channel?"),
     "summary": "List signed component offers from the public release feed."},
    {"name": "install", "mutates": True,
     "args": ("component_id", "version", "approve", "idle"),
     "summary": "Acquire and stage an exact offer through stock signature and staging checks."},
    {"name": "job-start", "mutates": True,
     "args": ("kind", "key?", "resource?"),
     "summary": "Start a registered module job under the real background job manager."},
    {"name": "job-stop", "mutates": True, "args": ("job_id",),
     "summary": "Request cancellation of one job."},
    {"name": "job-status", "mutates": False, "args": ("job_id?",),
     "summary": "Report one job or all active jobs."},
    {"name": "installed", "mutates": False, "args": (),
     "summary": "Report verified installed component versions."},
    {"name": "updates", "mutates": False, "args": ("channel?",),
     "summary": "Compare verified installed versions with signed offers."},
    {"name": TAG_CAPTION_STATUS_ACTION, "mutates": False,
     "args": ("caption_root?", "model_id?"),
     "summary": "Report typed caption model readiness and license terms for a synthetic install."},
    {"name": TAG_CAPTION_PREPARE_ACTION, "mutates": True,
     "args": ("caption_root?", "model_id?", "preview?", "license_confirmation?"),
     "summary": "Preview or acquire a reviewed caption setup only with the exact license confirmation."},
)


class AgentCommandHold(ValueError):
    """A typed, action-blocking refusal from a stock admission check."""


@dataclass
class AgentContext:
    """Explicit dependencies; no ambient installation, feed, root or worker."""
    code_root: Path
    data_root: Path
    cache_root: Path | None = None
    opener: Callable | None = None
    trust_bytes: bytes | None = None
    trust_sha256: str | None = None
    host_version: str = "0.10.2-alpha.5"
    channel: str = DEFAULT_CHANNEL
    os_name: str = "windows"
    architecture: str = "x86_64"
    stage_admission: Any = None
    root_check: Callable | None = None
    job_manager: BackgroundJobManager | None = None
    job_workers: dict[str, Callable] = field(default_factory=dict)
    cache_owner: str = "collectigen-agent-command"
    metadata_names: dict[str, tuple[str, str]] = field(default_factory=dict)
    trust_by_component: dict[str, bytes] = field(default_factory=dict)
    trust_sha256_by_component: dict[str, str] = field(default_factory=dict)
    caption_root: Path | None = None

    def __post_init__(self):
        self.code_root = Path(self.code_root)
        self.data_root = Path(self.data_root)
        if self.cache_root is not None:
            self.cache_root = Path(self.cache_root)
        if self.caption_root is not None:
            self.caption_root = Path(self.caption_root)


def result(command: str, state: str, **fields: Any) -> dict[str, Any]:
    return {"schema_version": SCHEMA_VERSION, "command": command, "state": state, **fields}


def _reason(exc: BaseException) -> str:
    text = str(exc).strip()
    return text[:256] if text else type(exc).__name__


@contextmanager
def ordinary_stage_admission(root: Path, data_root: Path, *, check=None):
    """Build the Manager's normal-root transaction admission for one component.

    The caller's check must revalidate its own native root exclusion and reader
    drain ownership at every handoff. Without one, only the stable location
    boundary is checked, which is insufficient for a native install.
    """
    root, data_root = Path(root), Path(data_root)
    component_origin(root, data_root, ComponentId(KNOWN_JOBS[0]))  # boundary validation only

    def hold(component):
        owner = component_stage_owner(root, data_root, component)
        def recheck():
            if check is not None:
                check()
            current = component_stage_owner(root, data_root, component)
            if current != owner:
                raise AgentCommandHold("component_origin_changed")
        yield ComponentStageBinding(root=root, owner=owner, check=recheck, data_root=data_root)

    yield ComponentStageAdmission(hold)


def component_origin(root: Path, data_root: Path, component: ComponentId) -> dict:
    # Local import keeps the stable-boundary rule identical to staging.
    from suite_core.discovery.component_staging import component_origin as stock
    return stock(root, data_root, component)


def _acquisition(context: AgentContext, *, component_id=None, require_trust=True):
    if not callable(context.opener):
        raise AgentCommandHold("explicit_network_transport_required")
    key = component_id.value if isinstance(component_id, ComponentId) else component_id
    trust = context.trust_by_component.get(key, context.trust_bytes) if key else context.trust_bytes
    trust_pin = context.trust_sha256_by_component.get(key, context.trust_sha256) if key else context.trust_sha256
    if require_trust and (not trust or not trust_pin):
        raise AgentCommandHold("explicit_publisher_trust_required")
    names = context.metadata_names.get(key) if key else None
    manifest_name, signature_name = names if names else (
        "collectigen-release.json", "collectigen-release.json.sig")
    root = context.cache_root or (context.data_root / ("acquire-" + uuid4().hex))
    root.mkdir(parents=True, exist_ok=True)
    return ComponentAcquisition(
        cache_root=root, cache_owner=context.cache_owner, opener=context.opener,
        host_version=context.host_version, trust_bytes=trust,
        trust_sha256=trust_pin, os_name=context.os_name,
        architecture=context.architecture, manifest_name=manifest_name,
        signature_name=signature_name,
    )


def _installed_versions(context: AgentContext) -> dict[str, str]:
    base = context.code_root / "State"
    versions: dict[str, str] = {}
    if not base.is_dir():
        return versions
    for directory in sorted(base.iterdir()):
        reference = directory / "active.json"
        if not reference.is_file():
            continue
        try:
            value = json.loads(reference.read_text(encoding="utf-8"))
            component = ComponentId(value["component_id"])
            version = value["version"]
            if isinstance(version, str) and len(version) <= 96:
                versions[component.value] = version
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return versions


def _offer_json(offer):
    release = offer.release
    artifact = release.artifact
    return {
        "component_id": release.component_id.value,
        "version": release.software_version,
        "channel": release.channel,
        "operation": offer.operation,
        "os": release.os,
        "architecture": release.architecture,
        "tag": release.tag if hasattr(release, "tag") else None,
        "artifact": {"name": artifact.name, "size_bytes": artifact.size_bytes,
                     "sha256": artifact.sha256},
        "release_notes": offer.release_notes,
        "trust_sha256": offer.trust_sha256,
        "current_version": offer.current_version,
        "production_install_authorized": False,
    }


def _locator_json(candidate, current):
    """Project the proven headless discovery path: locators, not publisher trust."""
    release = candidate
    return {
        "component_id": release.component_id.value,
        "version": release.software_version,
        "channel": release.channel,
        "tag": release.tag,
        "operation": "install" if current is None else "update",
        "verification": "required",
        "asset_names": [asset.name for asset in release.assets],
        "assets": [{"name": asset.name, "size_bytes": asset.declared_size}
                   for asset in release.assets],
        "release_id": release.release_id,
        "current_version": current,
        "production_install_authorized": False,
    }


def _feed_component_versions(listing: bytes, component: ComponentId, channel: str):
    """Split a complete listing into this component's channel versions.

    Discovery collapses 'no such release' and 'release already installed' into
    the same missing candidate. Callers need the distinction to avoid an empty
    ok that an agent cannot interpret.
    """
    rows = json.loads(listing.decode("utf-8"))
    prefix = component.value + "/v"
    in_feed, in_channel = [], []
    for row in rows:
        if not isinstance(row, dict) or row.get("draft") is True:
            continue
        tag = row.get("tag_name")
        if not isinstance(tag, str) or not tag.startswith(prefix):
            continue
        version = tag[len(prefix):]
        in_feed.append(version)
        if row.get("prerelease") == (channel == "beta"):
            in_channel.append(version)
    return in_feed, in_channel


def _locator_offers(context: AgentContext, component_id=None, channel=None):
    """Return (offers, holds) from one complete feed read.

    A hold is reported for every requested component with no selectable offer:
    a release absent from the feed, a release outside the channel, or a release
    already covered by the verified installed version. It is never collapsed
    into a silent empty answer.
    """
    acquisition = _acquisition(context, require_trust=False)
    channel = channel or context.channel
    if channel not in ("beta", "stable"):
        raise AgentCommandHold("channel_expectations")
    if component_id is None:
        identity = None
    elif isinstance(component_id, ComponentId):
        identity = component_id
    else:
        identity = ComponentId(component_id)
    if identity is not None and identity.value == MANAGER_COMPONENT_ID:
        # Never present a Manager install/update as a headless offer: the
        # generic installer cannot stage a signed Manager NUPKG.
        return [], [{"component_id": MANAGER_COMPONENT_ID, "reason": MANAGER_ROUTE_HOLD,
                     "channel": channel, "current_version": None, "feed_versions": []}]
    listing, _ = acquisition._listing(None)
    installed = _installed_versions(context)
    components = (identity,) if identity is not None else discover_component_ids(
        listing, complete=True)
    offers, holds = [], []
    for component in components:
        if component.value == MANAGER_COMPONENT_ID:
            holds.append({"component_id": MANAGER_COMPONENT_ID,
                          "reason": MANAGER_ROUTE_HOLD, "channel": channel,
                          "current_version": None, "feed_versions": []})
            continue
        current = installed.get(component.value)
        discovered = discover_releases(listing, component_id=component,
                                       channel=channel, current_version=current,
                                       complete=True)
        if discovered.candidate is not None:
            offers.append(_locator_json(discovered.candidate, current))
            continue
        in_feed, in_channel = _feed_component_versions(listing, component, channel)
        if not in_feed:
            reason = "component_not_in_release_feed"
        elif not in_channel:
            reason = "no_release_for_channel"
        else:
            reason = discovered.state or "no_matching_release"
        holds.append({"component_id": component.value, "reason": reason,
                      "channel": channel, "current_version": current,
                      "feed_versions": in_channel[:5]})
    return offers, holds


def _discover(context: AgentContext, component_id=None, channel=None):
    acquisition = _acquisition(context, component_id=component_id)
    if component_id is None:
        identity = None
    elif isinstance(component_id, ComponentId):
        identity = component_id
    else:
        identity = ComponentId(component_id)
    channel = channel or context.channel
    if channel not in ("beta", "stable"):
        raise AgentCommandHold("channel_expectations")
    offers = acquisition.discover(
        channel=channel, installed_versions=_installed_versions(context),
        component_id=identity,
    )
    return acquisition, offers


def _job_json(job):
    return {
        "job_id": job.id, "name": job.name, "state": job.state,
        "current": job.current, "total": job.total, "message": job.message,
        "error": job.error, "resource": job.resource, "key": job.key,
        "cancel_requested": job.cancel_requested, "percent": round(job.percent, 2),
    }


def dispatch(context: AgentContext, command: str, args: dict | None = None) -> dict:
    """Run one command. No command starts another command implicitly."""
    args = dict(args or {})
    if command == "help":
        return result(command, "ok", commands=list(COMMAND_SPECS))
    if command not in {spec["name"] for spec in COMMAND_SPECS}:
        return result(command, "unknown_command", reason="command_not_available")
    try:
        if command == "list-offers":
            offers, holds = _locator_offers(
                context, args.get("component_id"), args.get("channel"))
            if offers:
                return result(command, "ok", offers=offers, count=len(offers),
                              holds=holds)
            reason = holds[0]["reason"] if holds else "no_offers_available"
            return result(command, "hold", offers=[], count=0, reason=reason,
                          holds=holds)
        if command == "install":
            return _install(context, args)
        if command == "job-start":
            return _job_start(context, args)
        if command == "job-stop":
            return _job_stop(context, args)
        if command == "job-status":
            return _job_status(context, args)
        if command == "installed":
            return _installed(context)
        if command == "updates":
            return _updates(context, args)
        if command == TAG_CAPTION_STATUS_ACTION:
            return _tag_caption_status(context, args)
        if command == TAG_CAPTION_PREPARE_ACTION:
            return _tag_caption_prepare(context, args)
    except AgentCommandHold as exc:
        return result(command, "hold", reason=_reason(exc))
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, TimeoutError) as exc:
        return result(command, "hold", reason=_reason(exc), error_type=type(exc).__name__)
    except Exception as exc:  # never let an unexpected error become a traceback
        return result(command, "hold", reason=_reason(exc),
                      error_type=type(exc).__name__, unexpected=True)
    return result(command, "unknown_command", reason="command_not_available")


def _directory_policy(directory: Path, identity: ComponentId, context: AgentContext):
    """Use the installed inventory's declared runtime, never an assumed one."""
    from suite_core.discovery.component_staging import INVENTORY
    kind = None
    try:
        raw = (directory / INVENTORY).read_bytes()
        if len(raw) <= 1024 * 1024:
            kind = json.loads(raw.decode("utf-8-sig")).get("runtime_kind")
    except (OSError, ValueError):
        pass
    return select_payload_policy(identity, context.os_name, context.architecture,
                                 kind or "frozen-portable")


def _archive_policy(archive, identity: ComponentId, context: AgentContext):
    """Choose the stock payload ceiling declared by the exact signed archive."""
    from suite_core.discovery.component_staging import INVENTORY
    kind = None
    try:
        with zipfile.ZipFile(archive) as bundle:
            info = bundle.getinfo(INVENTORY)
            if info.file_size <= 1024 * 1024:
                document = json.loads(bundle.read(info).decode("utf-8-sig"))
                kind = document.get("runtime_kind")
    except (OSError, ValueError, KeyError, zipfile.BadZipFile):
        pass
    return select_payload_policy(identity, context.os_name, context.architecture,
                                 kind or "frozen-portable")


def _install(context: AgentContext, args: dict) -> dict:
    component_id, version = args.get("component_id"), args.get("version")
    if not component_id or not version:
        raise AgentCommandHold("component_id_and_version_required")
    identity = ComponentId(component_id)
    if identity.value == MANAGER_COMPONENT_ID:
        raise AgentCommandHold(MANAGER_ROUTE_HOLD)
    if args.get("approve") is not True or args.get("idle") is not True:
        raise AgentCommandHold("explicit_approval_and_idle_required")
    acquisition, offers = _discover(context, identity, args.get("channel"))
    selected = [offer for offer in offers
                if offer.release.component_id == identity
                and offer.release.software_version == version]
    if len(selected) != 1:
        raise AgentCommandHold("exact_signed_offer_not_found")
    offer = selected[0]
    acquired = acquisition.acquire(offer)
    policy = _archive_policy(acquired.artifact, identity, context)
    trust = context.trust_by_component.get(identity.value, context.trust_bytes)
    platform = {"os": context.os_name, "architecture": context.architecture}
    root = context.code_root
    base = root / "State" / identity.value
    before = active(root, base, identity, platform, payload_policy=policy)
    token = active_token(before)
    kwargs = dict(
        component=identity, version=version, os_name=context.os_name,
        architecture=context.architecture, manifest_bytes=offer.manifest_bytes,
        signature_bytes=offer.signature_bytes, trust_bytes=trust,
        expected_active_token=token,
    )
    admission = context.stage_admission
    if isinstance(admission, ComponentStageAdmission):
        target = stage_and_activate_admitted(admission, acquired.artifact, **kwargs)
    else:
        if not (root / ".synthetic-component-root.json").exists():
            raise AgentCommandHold("original_root_admission_required")
        target = stage_and_activate(root, acquired.artifact, operator_approved=True,
                                   idle=True, payload_policy=policy, **kwargs)
    return result("install", "installed", component_id=identity.value, version=version,
                  target=target, archive_sha256=sha256(acquired.artifact.read_bytes()).hexdigest())


def _job_start(context: AgentContext, args: dict) -> dict:
    kind = args.get("kind") or KNOWN_JOBS[0]
    worker = context.job_workers.get(kind)
    if worker is None:
        return result("job-start", "worker_unavailable", kind=kind,
                      reason="no_registered_worker_for_kind")
    manager = context.job_manager
    if manager is None:
        return result("job-start", "unavailable", kind=kind,
                      reason="job_manager_required")
    resource = args.get("resource") or "cpu"
    if resource not in ("cpu", "io", "gpu"):
        raise AgentCommandHold("resource_expectations")
    job = manager.submit(kind, worker, resource=resource, key=str(args.get("key") or ""),
                         recover_on_shutdown=False)
    return result("job-start", "started", job=_job_json(job))


def _job_stop(context: AgentContext, args: dict) -> dict:
    job_id = args.get("job_id")
    manager = context.job_manager
    if manager is None or not job_id:
        return result("job-stop", "unavailable", reason="job_manager_and_id_required")
    job = manager.get(job_id)
    if job is None:
        return result("job-stop", "not_found", job_id=job_id)
    manager.cancel(job_id)
    return result("job-stop", "stop_requested", job=_job_json(manager.get(job_id)))


def _job_status(context: AgentContext, args: dict) -> dict:
    manager = context.job_manager
    if manager is None:
        return result("job-status", "unavailable", reason="job_manager_required")
    job_id = args.get("job_id")
    if job_id:
        job = manager.get(job_id)
        if job is None:
            return result("job-status", "not_found", job_id=job_id)
        return result("job-status", "ok", jobs=[_job_json(job)])
    jobs = [_job_json(job) for job in manager.active()]
    return result("job-status", "ok", jobs=jobs, count=len(jobs))


def _installed(context: AgentContext) -> dict:
    rows = []
    base = context.code_root / "State"
    if not base.is_dir():
        return result("installed", "ok", components=[], count=0)
    for directory in sorted(base.iterdir()):
        reference = directory / "active.json"
        if not reference.is_file():
            continue
        try:
            value = json.loads(reference.read_text(encoding="utf-8"))
            identity = ComponentId(value["component_id"])
            version = value["version"]
            directory_path = context.code_root / value["directory"]
            guard(directory_path)
            if not directory_path.is_dir():
                rows.append({"component_id": identity.value, "version": version,
                             "state": "missing", "directory": value["directory"]})
                continue
            policy = _directory_policy(directory_path, identity, context)
            verify_directory(directory_path, value["inventory_sha256"],
                             identity, version, payload_policy=policy)
            rows.append({"component_id": identity.value, "version": version,
                         "state": "verified", "directory": value["directory"],
                         "inventory_sha256": value["inventory_sha256"]})
        except (OSError, ValueError, KeyError, TypeError) as exc:
            rows.append({"component_id": directory.name, "state": "unverified",
                         "reason": _reason(exc)})
    return result("installed", "ok", components=rows, count=len(rows))


def _updates(context: AgentContext, args: dict) -> dict:
    installed = _installed(context)
    offers, holds = _locator_offers(context, args.get("component_id"), args.get("channel"))
    known = {row["component_id"]: row for row in installed["components"]
             if row.get("state") == "verified"}
    rows = []
    by_component: dict[str, list[dict]] = {}
    for offer in offers:
        # _locator_offers returns already-projected dicts (no .release); typed
        # offers are still accepted for callers that supply them directly.
        value = offer if isinstance(offer, dict) else _offer_json(offer)
        by_component.setdefault(value["component_id"], []).append(value)
    for component_id, row in known.items():
        available_offers = by_component.pop(component_id, [])
        rows.append({
            "component_id": component_id, "version": row["version"],
            "current_version": row["version"], "state": "verified",
            "available": any(offer["version"] != row["version"] for offer in available_offers),
            "offers": available_offers,
        })
    for component_id, values in by_component.items():
        for value in values:
            rows.append({**value, "state": "not_installed",
                         "current_version": None, "available": True})
    return result("updates", "ok", components=rows, count=len(rows), holds=holds)


def _caption_root(context: AgentContext, args: dict) -> Path:
    """Resolve the explicitly configured synthetic root; never touch system dirs."""
    value = args.get("caption_root") or context.caption_root
    if value is None:
        raise AgentCommandHold("caption_root_required")
    root = Path(value).expanduser()
    if not root.is_absolute() or ".." in root.parts:
        raise AgentCommandHold("caption_root_required")
    guard(root)
    restricted = [os.environ.get(name) for name in ("ProgramFiles", "ProgramFiles(x86)", "SystemRoot")]
    for candidate in restricted:
        if candidate:
            base = Path(candidate).resolve()
            if root.resolve() == base or base in root.resolve().parents:
                raise AgentCommandHold("caption_root_out_of_scope")
    return root


def _caption_model(args: dict, state: dict):
    """Bind the exact model terms from the canonical acquisition catalog."""
    from core.ai_interrogation import JOYCAPTION_MODEL, MODEL_ACQUISITIONS, PLAIN_LANGUAGE_MODELS

    model_id = args.get("model_id") or state.get("model_id") or JOYCAPTION_MODEL
    if type(model_id) is not str or model_id not in MODEL_ACQUISITIONS:
        raise AgentCommandHold("unknown_caption_model")
    terms = MODEL_ACQUISITIONS[model_id]
    model_name = PLAIN_LANGUAGE_MODELS.get(model_id, (model_id, "", ""))[0]
    return terms, model_name


def _caption_state(root: Path) -> dict:
    path = root / TAG_CAPTION_STATE_NAME
    if not path.is_file():
        return {}
    guard(path)
    raw = path.read_bytes()
    if len(raw) > 64 * 1024:
        raise AgentCommandHold("caption_install_state_invalid")
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeError, ValueError) as exc:
        raise AgentCommandHold("caption_install_state_invalid") from exc
    if not isinstance(value, dict) or value.get("schema_version") != 1:
        raise AgentCommandHold("caption_install_state_invalid")
    return value


def _caption_review(context: AgentContext, args: dict) -> tuple[Path, dict, dict, str, str, str]:
    """Return (root, state, terms, model_name, review_token, confirmation_digest)."""
    root = _caption_root(context, args)
    state = _caption_state(root)
    terms, model_name = _caption_model(args, state)
    model_directory = str(state.get("model_directory") or
                          (root / "models" / model_id_folder(terms.model_id)))
    pin = {
        "action": TAG_CAPTION_STATUS_ACTION,
        "root": str(root),
        "model_id": terms.model_id,
        "revision": terms.revision,
        "model_directory": model_directory,
        "state": state,
    }
    review_token = sha256(json.dumps(pin, ensure_ascii=True, sort_keys=True,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()
    confirmation = {
        "action": TAG_CAPTION_PREPARE_ACTION,
        "model_id": terms.model_id,
        "revision": terms.revision,
        "license_name": terms.license_name,
        "license_url": terms.license_url,
        "source_url": terms.source_url,
        "terms_notice": terms.terms_notice,
        "nvidia_terms_notice": CAPTION_NVIDIA_NOTICE,
        "model_directory": model_directory,
        "review_token": review_token,
    }
    digest = sha256(json.dumps(confirmation, ensure_ascii=True, sort_keys=True,
                               separators=(",", ":")).encode("utf-8")).hexdigest()
    license_terms = {
        "license_name": terms.license_name,
        "license_url": terms.license_url,
        "source_url": terms.source_url,
        "terms_notice": terms.terms_notice,
        "nvidia_terms_notice": CAPTION_NVIDIA_NOTICE,
    }
    return root, state, {"terms": terms, "license": license_terms,
                         "model_name": model_name, "model_directory": model_directory}, \
        review_token, digest, model_directory


def model_id_folder(model_id: str) -> str:
    """Stable synthetic model folder name from the exact canonical model ID."""
    return sha256(model_id.encode("utf-8")).hexdigest()[:16]


def _caption_components(state: dict) -> list[dict]:
    known = state.get("components")
    rows = []
    if isinstance(known, list):
        for row in known:
            if (isinstance(row, dict) and isinstance(row.get("name"), str)
                    and type(row.get("installed")) is bool
                    and row["name"] in CAPTION_COMPONENTS):
                rows.append({"name": row["name"], "installed": row["installed"]})
    installed = {row["name"] for row in rows if row["installed"]}
    for name in CAPTION_COMPONENTS:
        if name not in {row["name"] for row in rows}:
            rows.append({"name": name, "installed": name in installed})
    return rows


def _tag_caption_status(context: AgentContext, args: dict) -> dict:
    """Read typed caption readiness and exact license confirmation for a synthetic install."""
    root, state, terms, review_token, digest, _model_directory = _caption_review(context, args)
    components = _caption_components(state)
    hardware_ready = any(row["name"] == "NVIDIA GPU" and row["installed"] for row in components)
    ready = bool(state.get("ready")) and all(row["installed"] for row in components) \
        and state.get("model_id") == terms["terms"].model_id
    return result(TAG_CAPTION_STATUS_ACTION, "ok",
                  action_id=TAG_CAPTION_STATUS_ACTION,
                  support_status="qualification_pending",
                  synthetic_only=True,
                  caption_root=str(root),
                  state_file=str(root / TAG_CAPTION_STATE_NAME),
                  model_id=terms["terms"].model_id,
                  model_name=terms["model_name"],
                  model_directory=terms["model_directory"],
                  ready=ready,
                  hardware_ready=hardware_ready,
                  components=components,
                  runtime_issue="" if ready else "caption_components_not_ready",
                  license=terms["license"],
                  review_token=review_token,
                  confirmation_digest=digest,
                  write_count=0)


def _tag_caption_prepare(context: AgentContext, args: dict) -> dict:
    """Preview or acquire a caption setup behind the explicit license gate.

    The gate mirrors `caption_components_ui.py`: the exact model license terms
    and NVIDIA runtime notice must be confirmed before any acquisition. Preview
    and every refusal perform zero writes. Acquisition writes only a scoped
    synthetic install receipt under the explicitly configured caption root.
    """
    root, state, terms, review_token, digest, model_directory = _caption_review(context, args)
    license_terms = terms["license"]
    preview = args.get("preview")
    if preview is True:
        return result(TAG_CAPTION_PREPARE_ACTION, "ok",
                      action_id=TAG_CAPTION_PREPARE_ACTION,
                      support_status="qualification_pending",
                      synthetic_only=True, mode="preview",
                      caption_root=str(root),
                      model_id=terms["terms"].model_id,
                      model_name=terms["model_name"],
                      model_directory=model_directory,
                      license=license_terms,
                      review_token=review_token,
                      confirmation_digest=digest,
                      confirmation_field="license_confirmation",
                      components=_caption_components(state),
                      write_count=0)

    confirmation = args.get("license_confirmation")
    if type(confirmation) is not str or not confirmation:
        raise AgentCommandHold("license_confirmation_required")
    if not hmac.compare_digest(confirmation, digest):
        raise AgentCommandHold("license_confirmation_mismatch")
    components = _caption_components(state)
    if not any(row["name"] == "NVIDIA GPU" and row["installed"] for row in components):
        raise AgentCommandHold("nvidia_gpu_required")

    root.mkdir(parents=True, exist_ok=True)
    guard(root)
    payload = {
        "schema_version": 1,
        "synthetic_only": True,
        "action_id": TAG_CAPTION_PREPARE_ACTION,
        "model_id": terms["terms"].model_id,
        "revision": terms["terms"].revision,
        "model_directory": model_directory,
        "ready": True,
        "components": [{"name": name, "installed": True} for name in CAPTION_COMPONENTS],
        "license": license_terms,
        "license_confirmation": digest,
        "review_token": review_token,
    }
    path = root / TAG_CAPTION_STATE_NAME
    guard(path)
    temporary = root / (TAG_CAPTION_STATE_NAME + "." + uuid4().hex + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=True, sort_keys=True,
                                    indent=2) + "\n", encoding="utf-8", newline="\n")
    temporary.replace(path)
    status = _tag_caption_status(context, {**args, "preview": None})
    return result(TAG_CAPTION_PREPARE_ACTION, "ok",
                  action_id=TAG_CAPTION_PREPARE_ACTION,
                  support_status="qualification_pending",
                  synthetic_only=True, mode="acquire",
                  confirmation_verified=True,
                  caption_root=str(root),
                  model_id=terms["terms"].model_id,
                  model_name=terms["model_name"],
                  model_directory=model_directory,
                  license=license_terms,
                  review_token=status["review_token"],
                  confirmation_digest=status["confirmation_digest"],
                  components=status["components"],
                  artifacts=[str(path)],
                  write_count=1,
                  status=status)
