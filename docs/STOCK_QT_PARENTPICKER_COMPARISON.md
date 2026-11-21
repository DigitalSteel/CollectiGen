# Parented static stock picker — SUITE-06D2D2C3A1B

Evaluate complete, 2026-10-27: the stock parented native directory picker
returned Cancel and its creator exited normally with code 0. The historical
Reader failure was not reproduced in this source-only comparison.

## Scope and result

Reused the project Python 3.13.15 / PySide6 and Qt 6.11.2 runtime, the same
literal empty synthetic folder, isolated profile/environment and original-handle
supervision from [the prior comparison](STOCK_QT_PICKER_COMPARISON.md).
Changed parent/API composition to `QFileDialog.getExistingDirectory(parent,
title, explicit_empty_folder, ShowDirsOnly)`. The explicit initial directory,
project runtime and unpackaged host still differ from the archived Reader.
No CollectiGen modules or archived executables ran in this probe.

The visible Open control displayed a native dialog as screenshot region 1,
949 by 535 pixels. Region-relative Cancel at 887,503 returned an empty string;
the parent visibly reported “Picker returned Cancel. Finish probe.” The visible
Finish control closed the parent; event records contain window_close and
application_exit, and the retained creator reports code 0, forced false.
No catalog or folder was selected. The synthetic subject remains empty.
Both stdout and stderr are empty. Runtime, script, event, creator and capture
SHA-256 pins are in [the receipt](patches/SUITE-06D2D2C3A1B-comparison.json).

The accessibility result was null in this run; input used freshly inspected
screenshots only. Native field editing and selection were not tested. No repeated
input, recovery action, force stop, dependency change, download or installation
was necessary. The historical failed fixture was neither accessed nor modified.

## Interpretation and UI review

Parented static composition alone does not reproduce the failure here. Together
with the prior asynchronous comparison, this supports using screenshot-region
targeting for the next admitted trial. It does not identify the historical cause
or justify a production picker replacement. Timer dispatch is not used as a
native modal liveness verdict; visible return and original-handle exit are the
bounded outcome evidence.

New User Workflow Test: the diagnostic explains its empty synthetic scope and
Open/Cancel/Finish sequence, and visibly names the cancellation result. The native
dialog showed an empty list with “No items match your search,” generic Windows
wording that could be mistaken for a search failure. Reviewed/not planned in this
diagnostic: changing the stock operating-system picker is outside its purpose.
No CollectiGen product journey, novice/1080p acceptance, saved completion,
schema-7 refusal, first-write safety, recovery or usable rollback pair is claimed.
No application source changed, so product UI journey and packaging gates remain
with their existing owners rather than being marked passed by this probe.

Verification: event/creator assertions, matching runtime fields, empty-folder
and zero-length output checks passed. The owned-path planner selected no test
modules or visual scopes; the JSON receipt was an unknown documentation path.
The checkpoint wrapper stopped before checks because its internal Git call
lacked this checkout's safe.directory override. That dispatch failure is not
a test failure or pass. The exact two-document structural audit passed; scoped
diff checks and evidence-pin readback provide the documentation checkpoint.
No global Git settings or managed dependencies were changed to work around it.

## Next narrow step

**SUITE-06D2D2C3A1C — Plan a fresh native refusal trial.** Reconcile the frozen
C3A subject/control and archived admission pins with corrected screenshot input,
exact creator/custody ownership and a finite stop condition. Enumerate fresh
fixture paths and first-write/readback guards, qualify any runtime mismatch,
and state which launch/acquisition/recovery authority applies before execution.
The plan ends with a concrete admission checklist; it launches nothing and
does not reuse, repair or reset the failed fixture. Native execution remains
under C3A after admission; no new product mechanism is justified by this result.

Product fit: distinguish entry friction from catalog safety using stock Qt,
while preserving user authority, failed evidence and recovery boundaries.
This is a private documentation checkpoint; no build or public push is needed.
