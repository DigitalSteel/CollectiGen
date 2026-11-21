# LRN-01G30 — Command discovery reading and deferred dispatch

Plan-only result at 121dc143625ba106da9918a981feae6b9c0ea833,2026-10-30 UTC. Parent LRN-01G.
[Pinned static evidence](LEARNING_COMMAND_SEARCH_PLAN.json). No product edit,
application import/test,UI inspection,native caller or command execution.

Product fit:find an existing command or setting and understand its consequence
before leaving reading. Reuse canonical local command ranking,UiCommand gates,
original actions and shared Learning readers;never create a second command or
settings authority. Command discovery and Help search have different scopes.

## Selection,ownership and existing behavior

Resume after committed G29A source result. RunAIDialog,the four CategoryWorkspace
roles and both CharacterRecordEditor/SourcePicker roles remain dirty;their work
is not adopted. CharacterReferenceDialog has the retained legacy disposition.
CommandSearchDialog is the first remaining clean role in the frozen H1/G15
candidate order. command_bar.py,core/command_search.py and tests/test_command_bar.py
are tracked clean. workspace_commands.py is dirty and reference-only. G16 and
C3A remain item-specific holds;no retained fixtures/probes/Root/Reader trials.

CommandSearchDialog accepts registered UiCommands and immutable SearchEntry
metadata;it never indexes library content. rank_commands is the existing bounded
local label/keyword/context ranker,not semantic QA or Learning full-text search.
The dialog limits ordinary matches to30 minus workspace-scope entries,marks
unavailable commands and shows their reason. Typing and arrow movement select,
not dispatch. Empty results explain shorter/related terms. Do not silently change
ranking,bounds,default selection,availability,or invent an execution guarantee.

The shell WorkspaceCommandController.open_search supplies registered actions,
settings reveals and search-workspace routes. Action,Location and Search workspace
labels distinguish their kinds. Open can dispatch an original action. Existing
DialogCommandController.open_search instead supplies reveal=True wrappers whose
callbacks switch a local section/focus its command;its explicit scope says Open
reveals without running. The dirty shell source is inspected only as a static
caller;neither actual shell nor native page constructors are executed.

UiCommand.available checks explicit/source gates;invoke rechecks immediately
before original callback/action/button/menu dispatch. activate_current currently
checks availability,accepts the palette,then uses stock QTimer.singleShot(0,
command.invoke),so a downstream modal can take focus after palette closure.
This deferred callback is intentional. Preserve close-before-dispatch and the
fresh invoke gate;do not bypass the original action's confirmations or admission.
The palette currently has no exact Help or reading settlement. Once Help is
added,merely calling accept cannot establish closure:notes/search may refuse.
Scheduling invoke after a refused accept would violate the new reading boundary.

Existing tests cover typing-only,disabled reason and Enter refusal,accepted
result before one callback,empty recovery and arrow movement. They are source
intent,not newly executed evidence. The46-topic/revision25 cohort has no body
mentioning Find Commands,command palette,Ctrl+K or Show Location;exact command
discovery guidance is a demonstrated gap,not a presumed article per class.

## G30A frozen executable child

**Phase/dependencies:**Implement/Evaluate after this committed Plan. Depends on
clean command_bar.py,existing Help/Library/Find/Return/lifetime services and
UiCommand gates. Shared Pack/export/native holds block those boundaries,not
generated command-metadata reading tests. Single coordinator,no delegation.

**Owned:**CommandSearchDialog methods/imports in qt_app/command_bar.py only;
qt_app/help_content.py,qt_app/learning_help_search.py,
resources/learning/bundled_topics.json,new tests/test_learning_command_search_ui.py,
and exact directly invalidated clean command tests/corpus-count assertions.
Keep canonical UiCommand,rank_commands,CommandBar/DialogCommandController and
dirty workspace_commands callers unchanged. Reconcile affected roadmap/contract/
evidence/journey/navigation/changelog with source. No managed dependency changes.

**Observable outcome:**Help/F1 opens one command-search decision guide,with
Library/Find/Return. Explain commands/settings versus image/library/Help search,
workspace ranking,kind labels,Open versus Show Location,disabled reasons,empty
results and Ctrl+K/Enter/arrows. Shell actions may run;dialog reveals do not.
One new context/article is justified;retain all46 previous topic objects.

Settle owned guide/library/note/search reading before activation,accept/done,
reject/Escape and title-bar Close. Preserve query,result kind/stable command key,
detail and current availability while reading. After refused closure dispatch
nothing and queue nothing;settle reading then deliberately retry. After accepted
closure deliver exactly one existing deferred invoke. Repeated activation/done
must not queue another callback. Revalidate through UiCommand.invoke at dispatch;
an intervening unavailable command refuses without automatic retry. Closing
without activation invokes nothing. Completion guards must not turn the palette
into a global command blocker or cancel already-owned downstream work.

**Research/reuse first:**stock ContextHelpButton,shared readers,
close_learning_libraries and existing zero-delay callback/gates. No new index,
matching,job/session/dispatch queue,worker,menu/settings protocol or application
controller. Synchronous local ranking needs no invented progress bar. Deliberately
delay the canonical guide-search worker only;native callback duration,job save,
menu authority,thread affinity and actual command outcomes remain unqualified.

**Change-to-check map:**new generated palette UiCommands/callback counters and
fake parent/reveal consumers -> real visible query/selection/Help/F1/Library/
Find/Return/Open/Show Location/Close. Notes and delayed guide search -> refusal
before accepted result/deferred invoke,no queued replay,explicit retry. Gate
change between accepted close and timer delivery -> no command effect. Duplicate
activation -> exactly one callback. Empty/unavailable/reveal/action/search-scope
branches -> correct labels/reasons/preserved choice. Forbid actual main window,
page/catalog/database/native actor construction;no clipboard/live profiles/data.

Preview exact owned paths through stock planner;run affected clean command/search
tests plus generated reading UI/corpus/context/count consumers,not a broad shell
or native suite. Required source checks:visible dark/light1080p Windows views,
retained source/runner/JUnit/capture pins,New User Workflow Test against mature
shared search/G29 reading with explicit primary action hierarchy,actual queued
callback counts and disposable scoped source inverse/forward recovery. Update
journey/map only for this owner and compare unchanged baseline validation findings.
Review full owned diff,documentation audit and diff --check before narrow commit.

**Exit/evidence:**source Implement/Evaluate complete only after connected generated
entry through visible reading and explicit action/reveal/Close completion and
refusal/retry routes pass. Record every retained failed/superseded run accurately.
Test windows show generated metadata only,not user library content. Any actual
native/shell menu/job/persistence/global Close,package/export,full font/accessibility
and independent novice criteria remain incomplete. No source-only test upgrades
those gates. No version bump without a qualified runnable milestone. Deployment,
public export,push and CI retain clean composition/shared Pack/private-completeness
and native gates;no dirty source adoption to bypass them.

193-role accounting after this Plan:9 infrastructure,29 source joins,2 retained
legacy,one G16 hold,one reviewed-open command palette and151 initial reviews.
G30 is Plan complete;G30A is next executable. Full LRN/G/H remains incomplete.


## G30A command-discovery source result — 2026-10-30

Exact Help/F1,Library,Find and Return now explain local registered commands versus
Help/library search,workspace ranking,Action/Location/Search workspace kinds,
Open/Show Location,dialog-local reveal,unavailable reasons and empty recovery.
One additive article/context brings47 topics/revision26/40 contexts;all46 previous
article objects remain identical. Product fit:understand an existing command's
consequence before leaving reading;reuse canonical ranker,UiCommand gates,
original controls,shared readers and zero-delay dispatch,without new authority.

Reading settles before activation and every completion route,then accepted
closure is explicitly witnessed before scheduling the original deferred invoke.
A refusal queues nothing and requires deliberate retry. The delivered/activation
guards prevent repeated callbacks. UiCommand.invoke still rechecks availability
at delivery. Query,stable result key,kind and details survive reading. A fake
action observes Accepted and closed palette;the actual lightweight dialog
controller reveals a generated source button without running it,then an explicit
source-button click invokes its fabricated consumer. Dirty shell caller remains
reference-only. No ranking,UiCommand,controller or original command was modified.

240 final affected tests passed,including23 new generated palette reading/
dispatch cases,existing command-bar/ranker checks and all changed Learning
corpus/context/count consumers. The coarse245-module planner was narrowed by
direct consumers;no arbitrary full shell/native cycle. Initial reading-1 had
32 passes/two failures from a test-only QDialogButtonBox enum reference;fixed
to the enum class. affected-final-1 retained239 passes/one source-reference
separator failure;the article now uses the canonical semicolon-space separator.
Failed XML is retained;affected-final-2 is the final complete selection.

12 Windows source cases retain30 directly inspected dark/light captures at
1920x1080 logical,DPR2,Segoe UI10:action/reveal/search-workspace,Help/Find/Return,
unavailable/empty,actual lightweight dialog reveal,delayed guide search and
physical return without queued command. Search shows phase,scope,Elapsed1s and
moving unknown-total activity;opening refuses until it drains,then explicit retry
reaches the fake callback once. Synchronous ranking has no invented progress.

New User Workflow Test compared the mature shared palette and G29 reading:
result kinds and scope distinguish running an action from revealing its home;
Show Location names the reveal outcome. Explanations and unavailable reasons
remain beside results. Help stays separate from command activation. Final views
show no observed overlap or unreachable footer. The generated reveal parent is
a lightweight fixture,not a normal native window or a new product layout. Full
keyboard/fonts/scales/accessibility and independent novice comprehension remain
unqualified;scripted clicks are not a novice study.

[Partial source review](patches/LRN-01G30A-source-review.json) binds exact final
source/runner/JUnit/captures and disposable raw/patch inverse-forward recovery.
Original Plan/JSON remain historical. Native shell/page entry,menus,jobs,actual
settings/data persistence,global startup/Close,Root/Reader,package,source closure,
private-completeness/export and independent human acceptance remain incomplete.
No version bump,deployment,push or CI;shared Pack and clean-composition gates
retain their holds. No actual catalogs,images,Local Only,retained fixtures,C3A
probes or Root/Reader trial. Shared components and dirty shell were not adopted.

193 roles:9 infrastructure,30 source joins,2 legacy,one G16 hold,zero reviewed-open
palette,151 initial reviews. Full LRN/G/H remains open. Next review the first
clean remaining frozen role against existing guidance;preserve item-specific
holds and do not create unchanged C3A planning children.
