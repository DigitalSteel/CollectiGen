# Tag chip appearance contract

Roadmap owner: `TAGUI-02`

This contract extends the shared [UI and data design](UI_AND_DATA_DESIGN.md),
completed `TAGUI-01` chip component, and the `KUX-02` focused Tag Details editor.
It governs presentation only. Category membership, sensitivity, confidence,
review state, Image Knowledge, captions, Metadata, and raw evidence remain the
authority they already are.

## Effective style

One shared resolver supplies every SDXL Tag chip surface with four channels:

1. **Left accent** — the existing semantic category accent.
2. **Inner border** — the complete chip border inside application state cues.
3. **Background**.
4. **Text**.

Each channel resolves independently through theme fallback, category preference,
matching ordered conditional rules, and finally a tag-specific override. An
unset channel inherits rather than copying a resolved color. The resolver returns
both the color and its source so the UI can explain why it is active. Results are
cached by stable tag/category identity, appearance-profile revision, theme, and
the exact authoritative fields used by enabled rules.

Selection, keyboard focus, workflow status, and confidence use an outer state
indicator that appearance settings cannot replace or imitate. High-contrast
mode may visibly substitute safe palette colors when a preference would make
content unreadable. Category, sensitivity, and state remain present in text,
tooltips, and accessible names regardless of color.

## Focused editing

Tag Details has one **Colors** tab containing a live chip preview and only the
optional per-channel override for that exact stable Tag ID. It explains each
effective inherited source and links to the shared workspace, but it must not
embed category defaults, sensitivity rules, profile transfer, or cleanup. This
keeps a record editor limited to decisions owned by that record.

The Tag Encyclopedia owns one canonical **Manage Tag Colors…** workspace:

- **Category defaults — _path_** edits shared defaults for the selected stable
  category ID. Category Details opens this same workspace with its category
  already selected.
- **Sensitivity color rules** manages bounded global presentation rules and
  shows precedence plus an affected-count preview.
- Profile import/export and stale stable-ID cleanup appear once in this shared
  workspace rather than being repeated inside every Tag Details window.

Changing category context preserves the selected category/rule scope. The
shared workspace never exposes an exact-tag override, and the exact-tag editor
never exposes shared policy controls.

When no conditional rule exists, that scope is a compact empty state: explain
that no sensitivity-based color override is active and show only the primary
**Add Rule** action. Do not display an empty rule canvas, enabled-looking
condition fields, or inactive color controls. Once rules exist, keep the ordered
list bounded and reveal the selected rule's conditions and color channels.

The first rule condition is exact reviewed sensitivity rating. For example,
**Sensitivity is Explicit → Text color #FF0000** reads the current tag rating at
render time. It never changes, guesses, or duplicates that rating. Conditions
and targets use enumerated controls rather than executable expressions. Rules
have stable IDs, enabled state, explicit order, duplicate/contradiction checks,
and persisted Undo/Redo.

Color controls provide **Use inherited/theme color**, an exact `#RRGGBB` field,
a native picker, a visible swatch, effective-source text, contrast measurement,
and an optional safe automatic-text choice. Preview states include ordinary,
selected, focused, and relevant workflow/confidence outlines so customization
cannot be approved only in an unrealistically neutral state.

## Persistence and recovery

Extended appearance is a versioned user-owned presentation profile keyed by
stable tag and category IDs. It is separate from System Knowledge and Image
Knowledge. The existing semantic category accent and its inherited color policy
remain in layered category records; presentation may override how that accent is
drawn without altering its meaning.

Validated changes save automatically as one profile transaction with a stale
guard, backup, atomic replacement, read-back comparison, exact rollback, and an
inline retryable error. Unknown future fields survive. Missing or deleted stable
IDs are reported as stale profile references and can be reviewed or removed;
renames do not break bindings. Profile import/export is deliberate and previewed,
and never writes image files, sidecars, captions, Metadata, or sensitivity facts.

## Verification

Focused checks cover channel precedence and partial inheritance, exact
sensitivity matching, rule order and contradictions, state-outline separation,
stable-ID rename/deletion behavior, unknown-field preservation, stale-save and
rollback faults, Undo/Redo, contrast warnings and automatic text, all shared chip
surfaces, keyboard and screen-reader state, and light/dark/system high-contrast
and color-blind themes. Visual evidence includes the Colors tab and at least one
mixed category/rule/tag override. A synthetic 20,000-tag profile must demonstrate
bounded cached resolution without one editor or rule-evaluation object per tag.
