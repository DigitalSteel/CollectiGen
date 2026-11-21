---
name: collectigen-navigate
description: Locate CollectiGen implementation owners, shared services, contracts, and tests before code searches. Use for unfamiliar feature work or ownership questions; skip when exact owners are already known.
---

# CollectiGen navigation

Choose the closest workflow below and read only that reference. Entries are
repository-relative paths; `path.py::Symbol` identifies a definition to find
with a targeted search, not a line number or an import to execute.

| Task concerns | Read |
| --- | --- |
| Startup, pages, commands, shared widgets, jobs and progress | [Shell and shared UI](references/shell.md) |
| Ingest, Dataset, search, preparation, moves, duplicates and recovery | [Library workflow](references/library.md) |
| Image editor, Metadata, Tags, System Knowledge, review and rules | [Knowledge and review](references/knowledge.md) |
| Training, model inventory/acquisition, generation and image derivatives | [Training, models and generation](references/creation.md) |
| Roadmap, verification, packaging or agent tooling | [Development tools](references/development.md) |

Follow the mapped entry point into its immediate consumers and tests. Search
those named files first, then the relevant directory if the map is incomplete.
For a known symbol, use `rg -n` with its definition/name; return a small excerpt
instead of whole large modules. Stop expanding once ownership is established.
Read a second reference only when the task crosses that workflow boundary.

Maps are navigation hints, not product status, exhaustive call graphs, or test
plans. Current source and canonical contracts win. For implementation, use the
existing roadmap slice and verification planner for scope and checks; a narrow
read-only ownership lookup does not itself trigger either tool. Keep inspection
within the repository's authorized code/docs: no live libraries, Local Only,
user data, outputs, installed resources, or vendored runtime inventories.

## Maintain with the change

When making navigation-relevant changes, apply the
[repository maintenance rule](../../../AGENTS.md#review-and-handoff) before
handoff and before an authorized commit. Update only affected map rows
when entry points, ownership/relationships, contracts, or test locations change;
keep code and navigation updates in the same commit. Edit this skill's body
only when routing or procedure changes. Routine internal changes need no map edit.

Use exact file paths in backticks, optionally with a Python class/function
definition after `::` (a method may use `Class.method`). Keep descriptions short;
link to canonical contracts instead of repeating policy or completion evidence.
New areas belong in the closest reference, or a new linked reference when that
keeps unrelated tasks from loading extra detail.

Run `.venv\Scripts\python.exe tools\codebase_map.py` after navigation-relevant
changes. For new, explicitly task-owned source files that are not tracked yet,
repeat `--allow-untracked <exact-source-path>` as needed. The read-only validator
checks mapped files and definitions without importing application code. It does
not prove descriptions, complete coverage, behavior, or token savings; review
the affected ownership relationships against the change as well.
