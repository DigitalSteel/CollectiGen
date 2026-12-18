"""Bounded saved-work compatibility evidence for Manage versions.

A version pair is only eligible for a reverse path when the host can present
evidence that the *exact* two releases read and write the same saved records.
This module validates that evidence. It never runs a migration, never opens a
library, never installs or selects a version, and never infers compatibility
from a version number, a release feed or a byte-identical source module.

Evidence is a small JSON document, produced outside the Manager by the release
owner's probe, with this shape::

    {
      "schema": 1,
      "pair": {"component": "...", "platform": "...", "channel": "...",
               "from": {"version": "...", "package_sha256": "..."},
               "to":   {"version": "...", "package_sha256": "..."}},
      "records": [{"id": "image_annotation_sidecar", "schema_version": 6,
                   "forward": "pass", "reverse": "pass",
                   "edits_preserved": "pass", "unknown_fields_preserved": "pass",
                   "reader_sha256": "...", "writer_sha256": "..."}],
      "unsupported": [{"id": "application_migration_state", "reason": "..."}]
    }

Unknown records, unknown fields, schema drift, a claimed migration and any
failed step all fail closed. A missing document is ``unknown``, never
``qualified``.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

EVIDENCE_SCHEMA = 1
MAX_EVIDENCE_BYTES = 256 * 1024

QUALIFIED = 'qualified'
UNSUPPORTED = 'unsupported'
UNKNOWN = 'unknown'
NOT_APPLICABLE = 'not_applicable'

REASON_NOT_VERIFIED = 'Saved-data compatibility for this version pair is not verified.'
REASON_UNKNOWN = 'Saved-data evidence could not be read or is for another pair.'
REASON_OTHER_COMPONENT = 'No saved-data compatibility contract covers this application.'


@dataclass(frozen=True)
class SavedRecord:
    """One saved record a reverse qualification must exercise."""

    id: str
    description: str
    schema_version: int


# Only the Organizer pair has a verified saved-work contract. Other components
# stay unknown until their owners publish the same evidence; a version number
# alone is never evidence.
SUPPORTED_RECORDS = {
    'collectigen.media-organizer': (
        SavedRecord('image_annotation_sidecar', 'Image annotation sidecar', 6),
        SavedRecord('library_profile_registry', 'Named library profile registry', 1),
        SavedRecord('tag_store', 'System Knowledge tag store', 11),
        SavedRecord('generation_prompt_preset', 'Saved generation prompt preset', 1),
    ),
}

RECORD_FIELDS = frozenset({
    'id', 'schema_version', 'forward', 'reverse', 'edits_preserved',
    'unknown_fields_preserved', 'reader_sha256', 'writer_sha256',
})
PAIR_FIELDS = frozenset({'component', 'platform', 'channel', 'from', 'to'})
SIDE_FIELDS = frozenset({'version', 'package_sha256'})
TOP_FIELDS = frozenset({'schema', 'pair', 'records', 'unsupported'})
UNSUPPORTED_FIELDS = frozenset({'id', 'reason'})
STEP_VALUES = frozenset({'pass', 'fail'})


@dataclass(frozen=True)
class RecordVerdict:
    id: str
    status: str
    detail: str = ''


@dataclass(frozen=True)
class SavedWorkCompatibility:
    status: str
    reason: str = ''
    pair: str = ''
    records: tuple[RecordVerdict, ...] = ()
    unsupported: tuple[str, ...] = ()

    @property
    def qualified(self):
        return self.status == QUALIFIED

    @property
    def visible(self):
        """One path-free sentence for the Manage versions dialog."""
        if self.status == QUALIFIED:
            return f'Saved-data compatibility: qualified for {self.pair} ({len(self.records)} record types).'
        if self.status == UNSUPPORTED:
            return f'Saved-data compatibility: unsupported. {self.reason}'
        if self.status == NOT_APPLICABLE:
            return self.reason
        return REASON_NOT_VERIFIED if self.status == UNKNOWN else self.reason


def _record(value, wanted):
    require(isinstance(value, dict), 'evidence record is not an object')
    require(set(value) == RECORD_FIELDS, 'evidence record has unknown or missing fields')
    require(isinstance(value['id'], str) and value['id'] == wanted.id, 'evidence record identity')
    require(type(value['schema_version']) is int, 'evidence record schema type')
    if value['schema_version'] != wanted.schema_version:
        return RecordVerdict(wanted.id, UNSUPPORTED,
                             f'{wanted.description} schema {value["schema_version"]} does not match '
                             f'the qualified schema {wanted.schema_version}.')
    for key in ('forward', 'reverse', 'edits_preserved', 'unknown_fields_preserved'):
        require(type(value[key]) is str and value[key] in STEP_VALUES, 'evidence step value')
        if value[key] != 'pass':
            return RecordVerdict(wanted.id, UNSUPPORTED,
                                 f'{wanted.description} did not pass {key.replace("_", " ")}.')
    for key in ('reader_sha256', 'writer_sha256'):
        require(isinstance(value[key], str) and len(value[key]) == 64
                and all(char in '0123456789abcdef' for char in value[key]), 'evidence digest')
    return RecordVerdict(wanted.id, QUALIFIED)


def _side(value):
    require(isinstance(value, dict) and set(value) == SIDE_FIELDS, 'evidence side identity')
    require(isinstance(value['version'], str) and value['version'], 'evidence side version')
    digest = value['package_sha256']
    require(isinstance(digest, str) and len(digest) == 64
            and all(char in '0123456789abcdef' for char in digest), 'evidence package digest')
    return value['version'], digest


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _pair(value):
    require(isinstance(value, dict) and set(value) == PAIR_FIELDS, 'evidence pair identity')
    component = value['component']
    require(component in SUPPORTED_RECORDS, 'evidence pair component')
    platform = value['platform']
    channel = value['channel']
    require(isinstance(platform, str) and platform and isinstance(channel, str) and channel,
            'evidence pair platform or channel')
    from_version, from_digest = _side(value['from'])
    to_version, to_digest = _side(value['to'])
    require(from_version != to_version, 'evidence pair versions are equal')
    return component, platform, channel, from_version, from_digest, to_version, to_digest


def evaluate(evidence, *, component, from_version, to_version):
    """Return a closed saved-work verdict for one exact version pair.

    ``evidence`` is already-parsed JSON. It is revalidated on every call so a
    caller cannot pass a hand-built object with weaker fields.
    """
    wanted = SUPPORTED_RECORDS.get(component)
    if wanted is None:
        return SavedWorkCompatibility(NOT_APPLICABLE, REASON_OTHER_COMPONENT)
    try:
        require(isinstance(evidence, dict) and set(evidence) == TOP_FIELDS, 'evidence shape')
        require(type(evidence['schema']) is int and evidence['schema'] == EVIDENCE_SCHEMA,
                'evidence schema')
        pair_component, platform, channel, from_seen, from_digest, to_seen, to_digest = _pair(evidence['pair'])
        require(pair_component == component, 'evidence component')
        require(from_seen == from_version and to_seen == to_version, 'evidence does not match this pair')
        require(isinstance(evidence['records'], list) and isinstance(evidence['unsupported'], list),
                'evidence lists')
        exact = f'{component} {from_seen} → {to_seen} ({platform}/{channel}, {from_digest[:12]}… → {to_digest[:12]}…)'

        unsupported = []
        seen = set()
        verdicts = {}
        for item in evidence['records']:
            require(isinstance(item, dict) and isinstance(item.get('id'), str), 'evidence record identity')
            record_id = item['id']
            require(record_id not in seen, 'duplicate evidence record')
            seen.add(record_id)
            match = next((record for record in wanted if record.id == record_id), None)
            if match is None:
                unsupported.append(f'Unknown saved record type “{record_id}” is not qualified.')
                continue
            verdict = _record(item, match)
            verdicts[record_id] = verdict
            if not verdict.status == QUALIFIED:
                unsupported.append(verdict.detail)
        for item in evidence['unsupported']:
            require(isinstance(item, dict) and set(item) == UNSUPPORTED_FIELDS, 'unsupported entry shape')
            require(isinstance(item['id'], str) and item['id'], 'unsupported entry id')
            require(isinstance(item['reason'], str) and item['reason'], 'unsupported entry reason')
            unsupported.append(f'“{item["id"]}” is unsupported: {item["reason"]}')

        for record in wanted:
            if record.id not in seen:
                unsupported.append(f'{record.description} was not exercised for this pair.')
                verdicts[record.id] = RecordVerdict(record.id, UNKNOWN, 'not exercised')

        ordered = tuple(verdicts[record.id] for record in wanted)
        if unsupported:
            return SavedWorkCompatibility(UNSUPPORTED, unsupported[0], exact, ordered, tuple(unsupported))
        return SavedWorkCompatibility(QUALIFIED, '', exact, ordered)
    except (ValueError, KeyError, TypeError):
        return SavedWorkCompatibility(UNKNOWN, REASON_UNKNOWN)


def load_evidence(path):
    """Read a bounded evidence document; missing, oversized or unreadable is unknown."""
    path = Path(path)
    try:
        if path.is_symlink() or not path.is_file():
            return None
        raw = path.read_bytes()
        if len(raw) > MAX_EVIDENCE_BYTES:
            return None
        return json.loads(raw.decode('utf-8'))
    except (OSError, ValueError):
        return None


def evidence_directory(data_root):
    """Host-supplied evidence lives beside the version policy, never in the app."""
    return Path(data_root) / 'Manager' / 'version-policy' / 'saved-work'


def load_summaries(data_root, component, *, limit=4):
    """One path-free status line from the supplied evidence for this component.

    Files are read in name order and bounded by ``limit``. Unreadable or
    foreign files are skipped; their presence never creates a qualified claim.
    """
    limit = max(1, min(int(limit), 8))
    directory = evidence_directory(data_root)
    try:
        if directory.is_symlink() or not directory.is_dir():
            return REASON_NOT_VERIFIED
        paths = sorted(directory.glob('*.json'))[:limit]
    except OSError:
        return REASON_NOT_VERIFIED
    verdicts = []
    for path in paths:
        evidence = load_evidence(path)
        if evidence is None:
            continue
        try:
            pair = evidence['pair']
            if pair['component'] != component:
                continue
            verdict = evaluate(evidence, component=pair['component'],
                               from_version=pair['from']['version'],
                               to_version=pair['to']['version'])
        except (KeyError, TypeError):
            continue
        if verdict.status == NOT_APPLICABLE:
            continue
        verdicts.append(verdict)
    if not verdicts:
        return REASON_NOT_VERIFIED
    qualified = [verdict for verdict in verdicts if verdict.qualified]
    ordered = qualified or verdicts
    return ' '.join(verdict.visible for verdict in ordered[:2])
