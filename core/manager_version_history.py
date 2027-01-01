"""Read-only version history for Manager's Manage versions surface.

The history is built from the stock component transaction journal and, when a
host supplies one, an already-admitted release locator. It never installs,
selects, pins or changes a version, and it never exposes a filesystem path.
Eligibility comes only from explicit reverse pairs the host admits; a published
release or a retained directory is not treated as a rollback offer.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from suite_core.discovery.component_staging import (
    component_origin, component_stage_owner, guard, prior_journal_bytes,
    read_json, require, validate_journal,
)

MAX_TRANSITIONS = 12

REASON_MISSING_PRIOR = 'No verified prior version was recorded for this install.'
REASON_MISSING_PAIR = 'Missing verified reverse pair; a published release is not a rollback offer.'
REASON_UNHEALTHY_PRIOR = 'The previous version was not confirmed healthy, so no verified reverse pair exists.'
REASON_SAVED_DATA = 'Saved-data compatibility for this version is not verified.'
REASON_SNAPSHOT_ONLY = ('Only a pre-upgrade snapshot is retained for this version; restoring it would '
                        'replace edits made after the upgrade, so it is not a reverse path.')
REASON_NO_JOURNAL = 'No verified local version journal is available for this application.'
REASON_LOCATOR_ONLY = 'Listed by the release locator without a verified reverse pair; it cannot be selected from history.'


@dataclass(frozen=True)
class JournalTransition:
    """One verified entry from the stock journal, newest first."""
    from_version: str | None
    to_version: str
    phase: str


@dataclass(frozen=True)
class ReversePair:
    """An explicitly admitted from/to reversal and its saved-data policy."""
    from_version: str
    to_version: str
    saved_data: str = 'code-only'
    note: str = ''


@dataclass(frozen=True)
class HistoryEntry:
    from_version: str | None
    to_version: str
    installed: str | None
    source: str
    available: bool
    reason: str
    saved_data: str = ''


class HistoryUnavailable(Exception):
    """A closed, path-free reason the read-only history cannot be shown."""

    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class VersionHistory:
    installed: str | None
    entries: tuple[HistoryEntry, ...] = ()
    unavailable: str = ''
    pin_note: str = ''

    @property
    def has_entries(self):
        return bool(self.entries)


def read_journal_transitions(root, data_root, component, trust_bytes, *, owner=None, limit=MAX_TRANSITIONS):
    """Read-only version history from the stock verified local journal.

    The caller owns the real installation scope. A missing journal returns an
    empty tuple; an unverifiable journal raises StagingHold so the caller can
    show a closed, path-free reason. ``owner`` is the already-established
    component owner; when omitted it is derived from the original roots.
    """
    require(type(limit) is int and 0 < limit <= MAX_TRANSITIONS, 'bounded_history_limit_required')
    root = Path(root)
    base = root / 'State' / component.value
    guard(base)
    if (base / 'pending-transaction.json').exists():
        raise HistoryUnavailable('An update is in progress; version history will be available after it settles.')
    journal_path = base / 'transaction.json'
    if not journal_path.exists():
        return ()
    component_origin(root, Path(data_root), component)
    if owner is None:
        owner = component_stage_owner(root, Path(data_root), component)
    journal = read_json(journal_path)
    transitions = []
    seen = set()
    while journal is not None and len(transitions) < limit:
        validate_journal(journal, component, owner, trust_bytes)
        require(journal['phase'] in ('healthy', 'activated', 'rolled_back', 'abandoned'),
                'journal_not_settled')
        to_version = journal['target']['version']
        before = journal['before']
        from_version = before['version'] if before else None
        identity = (from_version, to_version)
        if identity in seen:
            break
        seen.add(identity)
        transitions.append(JournalTransition(from_version, to_version, journal['phase']))
        prior = prior_journal_bytes(base, journal, component, owner, trust_bytes)
        if prior is None:
            break
        journal = json.loads(prior)
    return tuple(transitions)


def build_history(component, installed, transitions, *, locator=(), reverse_pairs=(), pin=None,
                  saved_work=None):
    """Assemble a read-only history view without granting any version action.

    ``saved_work`` maps (from_version, to_version) to a Manager saved-work
    verdict. A pair that claims ``saved-data`` is only available when that
    verdict is qualified; a pre-upgrade snapshot stays a backup, never a
    reverse path that would replace later edits.
    """
    pairs = {(pair.from_version, pair.to_version): pair for pair in reverse_pairs}
    verdicts = dict(saved_work or {})
    entries = []
    seen = set()
    for transition in transitions:
        identity = (transition.from_version, transition.to_version)
        if identity in seen:
            continue
        seen.add(identity)
        pair = pairs.get((transition.to_version, transition.from_version))
        if pair is not None and pair.saved_data == 'code-only':
            available = True
            reason = pair.note
            saved_data = pair.saved_data
        elif pair is not None and pair.saved_data == 'saved-work':
            verdict = verdicts.get((transition.to_version, transition.from_version))
            if verdict is not None and getattr(verdict, 'qualified', False):
                available = True
                reason = pair.note
                saved_data = 'saved-work'
            else:
                available = False
                reason = REASON_SAVED_DATA
                saved_data = ''
        elif pair is not None:
            available = False
            reason = (REASON_SNAPSHOT_ONLY if pair.saved_data == 'snapshot'
                      else REASON_SAVED_DATA)
            saved_data = ''
        else:
            available = False
            saved_data = ''
            if transition.from_version is None:
                reason = REASON_MISSING_PRIOR
            elif transition.phase not in ('healthy', 'rolled_back'):
                reason = REASON_UNHEALTHY_PRIOR
            else:
                reason = REASON_MISSING_PAIR
        entries.append(HistoryEntry(transition.from_version, transition.to_version, installed,
                                    'Verified local journal', available, reason, saved_data))
    known = {entry.to_version for entry in entries}
    known.update(entry.from_version for entry in entries if entry.from_version)
    for version in locator:
        if version in known or version == installed:
            continue
        known.add(version)
        entries.append(HistoryEntry(None, version, installed, 'Admitted release locator',
                                    False, REASON_LOCATOR_ONLY))
    unavailable = '' if entries else REASON_NO_JOURNAL
    pin_note = ('An existing version pin (%s) is unchanged by this read-only history.' % pin
                if pin else '')
    return VersionHistory(installed, tuple(entries), unavailable, pin_note)
