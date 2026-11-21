# LM Studio image-description protocol boundary

2026-11-15. Canonical owner: AI-05. AI-05J completes this protocol decision;
AI-05J1 owns the pure codec implementation below. Organizer 0.6.0 already delivers
connection preferences and model discovery. This document enables no inference.

Product fit: connect the user's local server to the existing reviewed description
workflow while preserving model identity, confirmed facts and external ownership.

## Decision and current primary evidence

Select native `POST /api/v1/chat` for the first description adapter. No automatic
OpenAI-compatible, older-native or streaming fallback. The native route explicitly
documents image data URLs, a returned loaded-instance identity and a switch to
avoid conversation storage. These address image transport and provenance without
an SDK or a new scheduler. This is a protocol choice, not exact-server qualification.
See the [native chat contract](https://lmstudio.ai/docs/developer/rest/chat).

The [compatible chat endpoint](https://lmstudio.ai/docs/developer/openai-compat/chat-completions)
remains a valid general service, but its compatibility alone does not prove the
loaded-instance correlation required here. Do not mix its message/choice schema
with native input/output objects.

[Model discovery](https://lmstudio.ai/docs/developer/rest/list) distinguishes a
model key from loaded-instance IDs and supplied instance configuration. Keep both;
an advertised vision flag is not proof of a working image request or projector.

The [JIT/eviction documentation](https://lmstudio.ai/docs/developer/core/ttl-and-auto-evict)
still says inference can load models and evict other JIT models. The
[server settings reference](https://lmstudio.ai/docs/developer/core/server/settings)
exposes a Just in Time Model Loading switch. None of the inspected request fields
documents an atomic no-load/no-evict condition. This is a bounded finding about
these documents, not proof that no such capability exists anywhere.

Do not send a live request on the strength of a fresh loaded-model GET alone.
Actual execution needs exact server/version policy evidence preventing implicit
loading, or separate explicit authority for the concrete loading/eviction
consequences. Do not change server configuration, run management commands or infer
that authority from saved connection preferences. A returned load-time statistic
is retrospective evidence and cannot prevent a mutation already performed.

## Existing owners and smallest missing component

Inspected current public Organizer source: `816850c`, following immutable runtime
source `43a66a2`. This decision does not import or adopt the shared dirty checkout.

- `core/generation_transport.py::strict_json` rejects duplicate/nonfinite JSON;
  reuse it. Its Swarm `/API/` POST client is protocol-specific and stays unchanged.
- `core/lmstudio_discovery.py` already supplies immutable model and instance
  descriptors. `core/lmstudio_transport.py` remains fixed metadata GET only.
- `core/ai_interrogation.py::InterrogationResult`, `validate_interrogation_result`
  and `result_to_evidence` provide the eventual plain-language result/review seam.
  They must retain prompt, provenance and image identity; no direct confirmed-fact
  update is added by this protocol work.
- Existing `AIInterrogationService` and `AutomaticAIAnalysisService` retain job,
  review and write authority. Local runtime lease/load/unload owners do not acquire
  the externally managed server.

Missing component: a bounded native image-description encoder/decoder. It can be
implemented and qualified entirely on caller-supplied synthetic bytes before a
POST transport, provider activation or actual-model trial is admitted.

## Frozen AI-05J1 pure codec outcome

Base: exact clean public Organizer `816850c`. Owned future application paths:
`core/lmstudio_description.py`, `tests/test_lmstudio_description.py`, and only their
source inventory/notes declarations. No edits to Setup, settings, jobs, evidence
writers, existing discovery transport or provider selection under J1.

Proposed encoder inputs are explicit model key, expected loaded-instance ID,
prompt, encoded image bytes/MIME, temperature and maximum output tokens. This is
data construction, not an execution capability. Return immutable request bytes
and a detached correlation descriptor; no endpoint, credentials, file path,
filesystem access, socket, process, image decoding or model operation.

The native body uses model key plus one text input and one inline image input;
`store=false`, `stream=false`, and explicit temperature/output bound. Omit tools,
integrations, prior response, context/load configuration, TTL and reasoning
overrides. Omission does not prove unchanged effective server defaults. The
future qualification receipt must distinguish requested sampling from observed
instance configuration and unknown effective settings.

Codec limits are product defensive limits, not server capacity claims: one PNG or
JPEG, nonempty bytes at most 8 MiB, body at most 12 MiB, nonblank prompt at most
32,768 characters, output tokens integer 1..4096, finite temperature 0..1, key/ID
at most 512 characters with no control/format characters. Reject bool-as-number,
bad MIME and unsupported inputs before producing bytes. MIME is caller supplied;
J1 does not claim to authenticate pixel contents or sanitize metadata. A later
image-preparation owner must qualify the exact bytes sent and lineage.

Decode at most 4 MiB using existing strict JSON. Require the expected loaded ID;
accept bounded message text, discard reasoning text from the returned DTO, and
refuse tool/invalid-tool/unknown output item types. Do not execute response content.
At most 256 items and 131,072 description characters; require a nonempty final
description. A response ID is an unexpected stateful result and must refuse.
Unknown top-level fields may be ignored without retaining arbitrary raw payload.
Allow only detached, finite, nonnegative documented numeric token/timing statistics;
missing load time remains unknown, not a zero-load assertion. Failures expose
stable content-free codes, never prompts, image bytes, reasoning or response text.

The returned DTO is unreviewed external text, not an `AIEvidence` write or proof of
model quality, identity hash, revision, context fit or no-JIT safety. A later
consumer maps validated text/provenance into `InterrogationResult` and the existing
review route; it cannot manufacture a model revision from a display name.

## J1 final acceptance and delivery boundary

Implement the connected codec and tests, self-review, then run one focused final
validation. Cover deterministic body/correlation, exact bounds and UTF-8/base64;
malformed/duplicate/nonfinite responses; wrong instance; stateful/tool/unknown
output; empty/reasoning-only output; bounds and detached results. Demonstrate no
network/process/file/profile/provider actions. No app launch or GPU test for J1.

Use the stock public inventory/privacy checks on the explicitly selected export.
Review the owned diff, commit/push only clean public source, read back exact blobs
and record applicable CI honestly. Source completion is not a delivered update:
future runtime consumption retains the existing `collectigen.media-organizer`
signed-package route. No standalone LM Studio component or evidence-only version.

## Remaining execution and consumer gates

J1 can proceed independently of the exact-server inference hold. A later POST
transport must freeze a single numeric-loopback origin, no redirects/proxies,
bounded deadlines/body/response, cancellation, physical client cleanup and no
automatic retry. Client cancellation does not prove server generation stopped.
Authentication remains separate from saved preferences; no durable secret owner
is invented here. Do not broaden the existing fixed GET client into a generic POST.

Actual vision support still requires one explicitly admitted server/version,
model/revision/quantization, image/request identity and resource policy, followed
by original result review and measured cold/warm behavior. Check restart,
disconnect, stale instance and retry without duplicate evidence. Model policy,
credential authority, image preparation and job/evidence integration keep their
existing owners; none is silently implemented by this planning child. C3A,
Root/Reader, Local Only, real-library and retained-fixture holds remain unchanged.


## AI-05J1 source result — November 15

Public `7643f8e` implements this bounded codec.57distinct synthetic cases pass,
with two Windows pytest parameter-ID failures corrected without changing runtime
code or repeating passing cases. Stock selected source inventory/privacy and four
anonymous source readbacks pass;no attached CI is not a CI pass. See the
[source result](patches/AI-05J1-description-codec-source.json). The module has no
runtime consumer;Organizer0.6.0 and actual inference remain unchanged.
