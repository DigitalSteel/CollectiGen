# Reporting a problem from an assistant workflow

Use these instructions when a CollectiGen workflow fails, gives a misleading result, or leaves the user unsure how to continue. Use the module's **Report a Bug** action or **Feedback** form where available. An external client can prepare the same text for the user to review in that form.

1. Record the user's goal and the first step that diverged. Classify an unexpected result as a bug, an unclear but working route as a difficult workflow, and a requested new capability as an improvement. A documented missing component is expected. A missing or misleading explanation can itself be a workflow issue.
2. Identify the suite and affected module builds, external client, provider/model version if known, action ID, and guide/schema version. Describe installation state and prerequisites using public identifiers. Mark unknown values explicitly.
3. Describe the smallest safe reproduction with synthetic inputs, the expected and observed results, and whether the issue repeated. Record the visible error or structured error code, effect on saved work, and available recovery. Separate observations from suspected causes. For a partial or uncertain write, preserve the result and report uncertainty before retrying.
4. Show the user the draft and exact attachment/redaction manifest. Use synthetic examples and bounded error excerpts. Omit credentials, private endpoints, local paths, images, captions, prompts, full chat transcripts, and tool payloads by default. Keep Local Only material outside the report. Let the user edit or cancel.
5. With the user's approval, save via the existing Feedback workflow. Return the local report ID and save result. For browser filing, copy the reviewed text, choose **Open GitHub Feedback…**, paste the report and submit on GitHub. The reviewed ZIP is optional.
6. If the user prefers agent-assisted filing through an already authenticated external client such as Codex or `gh`, preview the repository, its visibility, the title including the stable report ID, the exact body and any attachments. Obtain explicit approval for that submission and use the client's authentication. Return the created issue URL alongside the local report ID. On cancellation or failure keep the offline report available. If submission may have succeeded, check for the stable report ID before retrying. Maintainers match the stable fingerprint against existing reports and record the disposition separately.

## Synthetic example

**Classification:** Difficult workflow. **Goal:** Resume a remix after installing Generate. **Environment:** Synthetic Organizer fixture, Generate initially absent, external CLI. Exact build unknown.

**Steps:** Select fixture image A, choose Remix, finish setup, and return to Organizer. **Expected:** Continue remix opens a draft for A. **Observed:** Setup completed, but the return screen offered no next action. **Impact:** The user had to find the image again. **Evidence:** One observation, no attachments. **Recovery:** Reselecting A reopened the draft. Cause unknown.

See the [support bundle contract](SUPPORT_BUNDLES.md) for the existing local reporting and export path.
