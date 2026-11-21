# Project Codex configuration

`.codex/config.toml` is project-scoped. Codex loads project configuration only for a trusted project; treat configuration edits as applying to newly started tasks, not as proof that an already-running task reloaded them. The repository test validates syntax and intended values but cannot observe the app's effective runtime settings.

Verify runtime behavior opportunistically on the next real task that benefits from delegation: confirm the task is attached to this trusted project and that no more than two subagents are active concurrently. Do not create synthetic subagents solely to test the cap. If effective settings are not exposed, record runtime activation as **unverified** rather than inferring it from the file or defaults.
