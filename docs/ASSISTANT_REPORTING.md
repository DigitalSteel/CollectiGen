# Reporting a problem from an assistant workflow

Use these instructions when a CollectiGen workflow fails, gives a misleading result, or leaves the user unsure how to continue. Use the module's **Report a Bug** action or **Feedback** form where available. An external client can prepare the same text for the user to review in that form.

1. Record the user's goal and the first step that diverged. Classify an unexpected result as a bug, an unclear but working route as a difficult workflow, and a requested new capability as an improvement. A documented missing component is expected. A missing or misleading explanation can itself be a workflow issue.
2. Identify the suite and affected module builds, external client, provider/model version if known, action ID, and guide/schema version. Describe installation state and prerequisites using public identifiers. Mark unknown values explicitly.
3. Describe the smallest safe reproduction with synthetic inputs, the expected and observed results, and whether the issue repeated. Record the visible error or structured error code, effect on saved work, and available recovery. Separate observations from suspected causes. For a partial or uncertain write, preserve the result and report uncertainty before retrying.
4. Show the user the draft and exact attachment/redaction manifest. Use synthetic examples and bounded error excerpts. Omit credentials, private endpoints, local paths, images, captions, prompts, full chat transcripts, and tool payloads by default. Keep Local Only material outside the report. Let the user edit or cancel.
5. With the user's approval, save via the existing Feedback workflow. Return the local report ID and save result. For browser filing, copy the reviewed text, choose **Open GitHub Feedback…**, paste the report and submit on GitHub. The reviewed ZIP is optional.
6. If the user prefers agent-assisted filing through an already authenticated external client such as Codex or `gh`, preview the repository, its visibility, the title including the stable report ID, the exact body and any attachments. Obtain explicit approval for that submission and use the client's authentication. Return the created issue URL alongside the local report ID. On cancellation or failure keep the offline report available. If submission may have succeeded, check for the stable report ID before retrying. Maintainers match the stable fingerprint against existing reports and record the disposition separately.

## Bundled guide directions

`tools/assistant_reporting.json` is the machine-readable source of these directions. `tools/assistant_guides.py` embeds it as `reporting` in every generated `help/assistant/actions.json` and in every entry of the Manager's `suite_index`, and renders the directions into each `help/assistant/README.md` under **Reporting a problem**. An offline client can read the same directions from the installed guides without network access.

## Supported local Feedback entry points

All of these reuse one shared form, schema version 2 report, exact privacy manifest, stable report ID and content fingerprint, tracked duplicate matching, and optional verified review ZIP. None of them uploads or transmits automatically.

| Entry point | Where | Scope |
| --- | --- | --- |
| `Help → Feedback…` | Help menu and Setup page | Full shared form, adaptive prompts for bug / difficult workflow / improvement, privacy review, local save and optional ZIP. |
| `Report a Bug…` | Error and recovery surfaces | Same form with the active page/workflow context. |
| `Feedback…` | Modal dialogs | Same form bound to the active dialog context, preserving the underlying workflow state. |
| `Help → Export Collected Feedback…` | Help menu and Setup page | Feedback Archive dialog for reviewing and exporting previously saved local reports without changing their evidence. |
| Feedback Ready actions | After local save | **Copy Package Path** and **Open Folder** for the reviewed ZIP; **Open GitHub Feedback…** copies the readable report and opens the public feedback form. |
| Repository-local development inbox | Private development builds only | Clearly labelled ignored folder for maintainer tooling; never offered in packaged/public builds and never assumed by an external client. |

The default destination is an ignored `feedback` folder beside the running application with a recoverable override. A failed optional ZIP or unavailable destination never discards a valid saved report.

## Structured draft for external clients

An external client drafts structured fields, shows the exact draft and privacy manifest, and asks the user to approve or cancel before saving. Field names stay stable across guide schema 1 and report schema 2; unknown values are marked explicitly.

```json
{
  "classification": "bug | workflow | feature | expected_unavailable",
  "goal": "synthetic user goal",
  "first_divergence": "first step that differed from the guide",
  "environment": {
    "suite_version": "known version or Unknown",
    "module_id": "public component ID or Unknown",
    "module_version": "known version or Unknown",
    "external_client": "CLI or harness name",
    "provider_model_version": "known or Unknown",
    "action_id": "stable catalog action ID or Unknown",
    "guide_schema_version": 1,
    "installation_state": "public identifiers only",
    "prerequisites": "public identifiers only"
  },
  "reproduction": {"synthetic_inputs": [], "steps": [], "repeated": false},
  "expected_result": "...",
  "observed_result": "...",
  "impact": {"saved_work_effect": "...", "error_code_or_message": "...", "recovery": "..."},
  "evidence": {"observation_count": 1, "attachments": [], "redactions": [], "suspected_cause_separated": true},
  "privacy_manifest": {"included": [], "excluded_by_default": [], "optional_attachments": []}
}
```

Map `bug`, `workflow` and `feature` onto the existing form's `feedback_type` values (`bug`, `workflow`, `feature`) and its neutral versioned fields (`summary`, `current_context`, `desired_result`, `steps_or_example`). An `expected_unavailable` classification means a documented missing component or prerequisite: explain Manager setup rather than filing a report, unless the missing or misleading explanation itself is the workflow issue. Return `local_save` (`report_id`, `content_fingerprint`, `saved_directory`, `duplicate_of_report_id`, `zip_path`, `zip_error`) and keep the reviewed local report as the default outcome.

### Filing routes

- **Reviewed local report (default).** Save via `core/bug_report.py` (`prepare_bug_report`, `save_bug_report`, `export_bug_report_zip`); no network activity. Preserve both originals when a duplicate fingerprint matches and record `duplicate_of_report_id` separately.
- **Copy report → Open GitHub Feedback….** Copy `human_readable()` text, open the public `feedback.yml` form with the stable report ID in the title, paste the text, and optionally attach the matching `CollectiGen_Report_CBR-*.zip`. Text alone is sufficient; the user submits in the browser.
- **Agent-assisted filing.** Reuse an already authenticated external client such as Codex or `gh`. Preview `destination_repository`, `visibility`, `title` including the stable report ID, exact `body`, and `attachments`; obtain explicit approval for that exact submission. Keep GitHub credentials with that client; CollectiGen never requests, stores, or transmits them. Record the returned issue URL against the local report ID in separate tracking without rewriting immutable evidence. On cancellation or failure keep the offline report; after an uncertain submission check the destination for the stable report ID before retrying.

## Synthetic examples

**Bug.** **Classification:** Bug. **Goal:** Review an incomplete synthetic image. **Environment:** Synthetic Organizer fixture, external CLI, exact build unknown. **Steps:** Call the ingest review read action on fixture image A with a bounded synthetic error event. **Expected:** The incomplete state is reported with no write. **Observed:** The action returned a structured error and no write occurred; repeated once. **Impact:** No saved work changed. **Evidence:** One bounded observation, no attachments. **Recovery:** Retry the read after reviewing prerequisites. Cause unknown.

**Confusing workflow.** **Classification:** Difficult workflow. **Goal:** Resume a remix after installing Generate. **Environment:** Synthetic Organizer fixture, Generate initially absent, external CLI. Exact build unknown. **Steps:** Select fixture image A, choose Remix, finish setup, and return to Organizer. **Expected:** Continue remix opens a draft for A. **Observed:** Setup completed, but the return screen offered no next action. **Impact:** The user had to find the image again. **Evidence:** One observation, no attachments. **Recovery:** Reselecting A reopened the draft. Cause unknown.

**Expected unavailable feature.** **Classification:** Expected unavailable. **Goal:** Start a training run with no configured trainer. **Environment:** Synthetic Organizer fixture, Train absent, external CLI. **Observed:** Manager reports `setup_required`. **Expected:** Documented missing component. **Outcome:** Direct the user to Manager setup; do not prepare a bug report.

See the [support bundle contract](SUPPORT_BUNDLES.md) for the existing local reporting and export path.
