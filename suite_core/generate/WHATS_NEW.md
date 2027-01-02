# CollectiGen Generate 0.1.3-alpha.1

January 2, 2027 · Alpha

- **Review the exact saved request behind an opened result.** Opening a verified
  result now shows the saved request that produced it: prompt, negative prompt,
  goal, model and hash, size, seed, steps, CFG, sampler and scheduler, read
  only from that result's saved record. The Request tab's live draft is left
  alone, and a missing or unreadable saved record is reported instead of being
  replaced by the current draft.
- **Review a saved request's model reference.** The saved request explains how
  its model reference resolves: a missing identity, one exact registered
  checkpoint by full SHA-256, a name that matches several checkpoints, a hash
  that is not registered locally, or a reference that cannot be checked
  without a registry. A bare file name is never treated as an exact identity,
  and the review does not replay the request or claim an exact reproduction.
- **Compare a local image with a saved reference.** The opened result's saved
  request block now has an explicit **Compare a Local PNG…** action. It reads
  only the file you choose, under the same 4 MiB, single-frame PNG and
  16-megapixel limits used for reference inputs, and reports match, differ or
  cannot compare. A comparison needs the saved reference's recorded identity;
  without one, or if the file cannot be read, the action says so and changes
  nothing. Cancelling the picker leaves everything alone; the saved request,
  receipt and draft are never edited, and the chosen path is not written into
  the record.

## Known limitations

- The saved-request review and comparison were exercised on packaged archive
  modules with synthetic data only; installing and updating through Manager,
  and an authenticated native Generate launch, were not performed in this
  landing.
- The comparison is reference evidence only; it never reshuffles a generation
  or replaces a replay. Real model execution, output quality and video
  generation remain unqualified.

# CollectiGen Generate 0.1.2-alpha.1

- Include the offline assistant workflow guide and action catalog.
- Prepare a module package for verification with both Suite Manager versions.

Engineering preview. Installation and recovery qualification remains pending.

# CollectiGen Generate 0.1.1-alpha.1

November 18, 2026 · Alpha

- Preserve exact whole seeds written in decimal or exponent notation, including
  JSON numbers, seed strings and infotext variation seeds. New reads keep those
  values exact in the display and saved record.
- Use Manager 0.8.0-alpha.1 with launcher 0.1.1 to review and confirm the
  update from Generate 0.1.0-alpha.1.

## Previous alpha

November 17, 2026 · Alpha

- Generate has its own application window, installed and opened from Suite
  Manager's Applications section.
- Create image and video requests, save drafts and reopen your work. Closing a
  modified image request saves it and finishes the normal Close operation.
- Existing requests, resources and saved work remain in the Suite workspace.
  Manager waits for the workflow to finish before allowing shared changes.
- Manager handles installation, updates, shared settings and connections.
  Updates and restarts remain explicit choices.

Use Manager 0.8.0-alpha.1 with launcher 0.1.1 from the complete Suite distribution.
See README.md for startup and recovery guidance. Compatible backend resources
are still required. Real model execution, output quality and video generation
have not been qualified by the synthetic workflow checks for this release.
