"""Persist Manager's per-installation update policy outside replaceable apps.

Two preferences are stored per component. An exact pin always wins: while a pin
is set the component follows nothing. Follow latest is an explicit opt-in that
defaults to off and only permits the existing stock forward update path at a
safe moment, which ``core.manager_forward_update`` decides. This module never
downloads, installs, restarts or rolls anything back.
"""
from dataclasses import dataclass
from pathlib import Path

from suite_core.discovery.component_release_signature import _json, _version
from suite_core.discovery.component_staging import atomic, guard, require

COMPONENTS = frozenset({
    'collectigen.suite-manager', 'collectigen.generate', 'collectigen.train',
    'collectigen.media-organizer', 'collectigen.tag-encyclopedia',
})
SCHEMA = 2


@dataclass(frozen=True)
class VersionPolicy:
    pin: str | None = None
    readable: bool = True
    follow_latest: bool = False

    @property
    def allows_update(self):
        return self.readable and self.pin is None

    @property
    def follows_latest(self):
        """Opted-in following, inactive while an exact pin is set."""
        return self.readable and self.pin is None and self.follow_latest

    @property
    def update_hold(self):
        if not self.readable:
            return 'Version policy cannot be read. Restore its settings before updating.'
        return f'Pinned to {self.pin}. Unpin in Manage versions before updating.' if self.pin else ''

    @property
    def preference_text(self):
        if not self.readable:
            return 'Version policy cannot be read. Updates wait for you.'
        if self.pin:
            return f'Pinned to {self.pin}. Unpin to follow latest compatible again.'
        return ('Following latest compatible at a safe moment.'
                if self.follow_latest else 'Manual checks. Updates wait for your confirmation.')


class VersionPolicyStore:
    def __init__(self, data_root):
        self.root = Path(data_root) / 'Manager' / 'version-policy'

    def _path(self, component):
        require(component in COMPONENTS, 'unknown version policy component')
        return self.root / (component + '.json')

    def read(self, component):
        path = self._path(component)
        try:
            guard(path)
            try:
                with path.open('rb') as stream:
                    raw = stream.read(1025)
            except FileNotFoundError:
                return VersionPolicy()
            require(len(raw) <= 1024, 'version policy size')
            value = _json(raw, 'version policy')
            require(type(value) is dict, 'version policy identity')
            schema = value.get('schema')
            require(type(schema) is int and schema in (1, SCHEMA), 'version policy identity')
            expected = {'schema', 'component', 'pin'} if schema == 1 else {
                'schema', 'component', 'pin', 'follow_latest'}
            require(set(value) == expected and value['component'] == component,
                    'version policy identity')
            pin = value['pin']
            if pin is not None:
                _version(pin)
            follow = False if schema == 1 else value['follow_latest']
            require(type(follow) is bool, 'version policy follow flag')
            return VersionPolicy(pin, follow_latest=follow)
        except (ValueError, OSError):
            return VersionPolicy(readable=False)

    def pin(self, component, version):
        _version(version)
        current = self.read(component)
        self._save(component, version, current.follow_latest)

    def unpin(self, component):
        current = self.read(component)
        self._save(component, None, current.follow_latest)

    def set_follow_latest(self, component, enabled):
        require(type(enabled) is bool, 'version policy follow flag')
        current = self.read(component)
        self._save(component, current.pin, enabled)

    def _save(self, component, pin, follow_latest):
        current = self.read(component)
        require(current.readable, 'Unreadable version policy; no change was saved.')
        require(current.pin is None or pin is None or current.pin == pin,
                'Unpin the previous version explicitly before pinning another one.')
        path = self._path(component)
        guard(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic(path, {'schema': SCHEMA, 'component': component, 'pin': pin,
                      'follow_latest': follow_latest})
        saved = self.read(component)
        require((saved.pin, saved.follow_latest) == (pin, follow_latest),
                'Version policy could not be verified after saving.')
