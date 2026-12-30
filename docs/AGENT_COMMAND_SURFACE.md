# Agent command surface

An AI agent can now act on the suite without clicking a Qt window. The
surface is a typed, JSON-only command layer over the product's existing
acquisition, signature, staging and job-coordination code. It adds no trust
store, installer or scheduler of its own.

Source: `suite_core/manager/agent_commands.py`. Headless CLI:
`tools/agent_cli.py`. Optional MCP tools: `tools/assistant_mcp.py`
(`--action-config`).

## Commands

| Command | Mutates | Result |
| --- | --- | --- |
| `help` | no | command names, arguments and mutation flags |
| `list-offers` | no | headless signed-offer candidates from the public release feed |
| `install` | yes | acquire an exact offer and stage it through stock signature, payload-policy and staging checks |
| `job-start` | yes | submit a registered module job to the real `BackgroundJobManager` |
| `job-stop` | yes | request cancellation of one job |
| `job-status` | no | report one job or all active jobs |
| `installed` | no | verified installed versions from `State/<component>/active.json` |
| `updates` | no | verified installed versions compared with available offers |
| `manager.tag-caption.status` | no | typed model readiness, exact license terms and confirmation digest for a synthetic install |
| `manager.tag-caption.prepare` | yes | preview or acquire a scoped synthetic caption setup only with the exact license confirmation |

Every result has `schema_version: 1`, `command` and `state`. Refusals use
`state: "hold"` with a short `reason`; they never partially stage or publish.

## Authority model

No ambient authority is inferred from being a CLI or an MCP server:

- `list-offers` and `updates` require an explicit URL opener. They use the
  proven locator path and report `verification: "required"`. An incomplete
  release elsewhere in the feed cannot hide a valid candidate.
- `install` additionally requires publisher trust bytes and their digest, an
  exact `component_id` and `version` selected from discovery, and explicit
  `approve=true` and `idle=true`. It re-discovers and re-verifies the offer,
  acquires the artifact, then calls the stock `stage_and_activate` /
  `stage_and_activate_admitted`. Tampered signatures, wrong platform,
  oversized archives, stale active references and pending transactions refuse
  exactly as they do for the Manager UI.
- Job start requires a worker registered for that kind by the host. There is
  no synthetic job that stands in for a real tagging operation. The job
  manager owns resource accounting, cancellation and progress.
- The MCP adapter exposes the mutating tools only when an absolute
  `--action-config` file is supplied. Read-only tools keep their original
  annotations.
- `manager.tag-caption.status` and `manager.tag-caption.prepare` mirror the
  Manager's `caption_components_ui.py` license gate over an explicitly
  configured synthetic caption root. `status` and `preview=true` write nothing.
  Acquisition requires `license_confirmation` equal to the exact digest of the
  canonical `MODEL_ACQUISITIONS` terms (including the NVIDIA runtime notice)
  and the current `review_token`; a missing or wrong confirmation holds with
  `license_confirmation_required` or `license_confirmation_mismatch` and zero
  writes. A synthetic state with no NVIDIA GPU holds `nvidia_gpu_required`.

## Suite Manager is not an `agent_cli` install route

`list-offers`, `updates` and `install` never offer `collectigen.suite-manager`.
The published Manager NUPKG is a Velopack package admitted by the Manager's own
detached updater, not by generic component staging: its archive is about 80 MB
(above the 64 MiB frozen staging ceiling) and it has no root
`BOOTSTRAP_INVENTORY.json` for the generic installer. `install` therefore holds
with `manager_requires_suite_launcher` before any download; it never reaches the
`archive_size` refusal. A Manager release still appears in the public feed, so
its absence from these results is deliberate, not a discovery failure.

Install or update the Manager from the Suite ZIP using `CollectiGen.exe`, the
Suite launcher. The launcher runs the Manager's detached updater, which admits
the signed full NUPKG under its own contract. Do not pass a Manager NUPKG to
`agent_cli install`.

## Headless recipe

Config file (`agent-config.json`):

```json
{
  "code_root": "C:/cga-install/suite",
  "data_root": "C:/cga-install/data",
  "trust_file": "C:/Program Files/CollectiGen-Suite/_bootstrap/suite_core/manager/public_release_trust.json",
  "host_version": "0.10.2-alpha.5",
  "channel": "beta",
  "workers": {"organizer.tagging": "my_module:run_tagging"},
  "caption_root": "C:/cga-install/synthetic-caption",
  "components": {
    "collectigen.media-organizer": {
      "trust_file": "<Organizer publisher trust JSON>",
      "manifest_name": "release-manifest.json",
      "signature_name": "release-manifest.json.sig"
    }
  }
}
```

Component-scoped trust and metadata names matter: the published Organizer
release uses `release-manifest.json` / `.sig` and the tag-manager release key,
not the Manager's `collectigen-release.json` defaults. The command layer never
guesses those from a release title.

```bash
python -B tools/agent_cli.py --config agent-config.json list-offers component_id="collectigen.media-organizer"
python -B tools/agent_cli.py --config agent-config.json install component_id="collectigen.media-organizer" version="0.7.0-alpha.18" approve=true idle=true
python -B tools/agent_cli.py --config agent-config.json --job-host C:/cga-install/job-host.json job-start kind="organizer.tagging"
python -B tools/agent_cli.py --config agent-config.json --job-host C:/cga-install/job-host.json job-status
python -B tools/agent_cli.py --config agent-config.json installed
python -B tools/agent_cli.py --config agent-config.json updates
python -B tools/agent_cli.py --config agent-config.json manager.tag-caption.status
python -B tools/agent_cli.py --config agent-config.json manager.tag-caption.prepare preview=true
python -B tools/agent_cli.py --config agent-config.json manager.tag-caption.prepare license_confirmation="<confirmation_digest>"
```

`--offline` refuses network commands instead of silently using a cached feed.

## Verification

- `tests/test_agent_commands.py`: 7 passed; 153 passed with the adjacent
  acquisition, staging and encyclopedia-installation suites. Covers command
  listing, headless offer discovery, install through stock signature/staging
  checks with readback, tampered-signature refusal, component-specific
  metadata names, job start/status/stop, and the missing-transport hold.
- Live discovery on 2026-12-07 returned four `per_page=20` pages and the
  candidate `collectigen.media-organizer/v0.7.0-alpha.18` with its manifest,
  signature, platform archive and checksum assets.
- **Real headless install:** the exact public signed package
  `MediaOrganizer-0.7.0-alpha.18-windows-x64.zip` (117,829,691 bytes,
  SHA-256 `1fea276c…6d1b0cc`) was acquired, signature-verified and staged into
  a disposable root with no GUI. `installed` then read back
  `collectigen.media-organizer 0.7.0-alpha.18` as `verified` with inventory
  SHA-256 `c0fff0ff…ba0796193`.
- CLI smoke: `help`, offline hold, live filtered `list-offers`, `installed`,
  and job start/status through a persistent JSONL job host all returned typed
  JSON from real subprocess execution.
- MCP tool registration was exercised with SDK stubs because the MCP SDK is
  not installed in the local verification interpreter: 10 tools registered
  with the intended annotations, and the original three read-only tools remain
  unchanged when no `--action-config` is supplied. This is wiring evidence,
  not a live stdio MCP session.

## Boundaries

This change is source-level on the `bf0b0b3` tree. It does not rebuild or
re-sign an installed Manager, does not publish a release, and does not enroll
a real tagging worker. Packaging it would require the normal frozen-row and
tool-digest repins and owner review. The install command stages into the root
named by the config, not into `Program Files`.
