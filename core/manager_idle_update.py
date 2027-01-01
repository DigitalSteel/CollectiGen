"""Coalesce Manager's idle update check for opted-in components.

The Manager lifecycle calls :meth:`IdleUpdateCheck.run` when the window is
genuinely idle: it is shown, no application is open, no close is pending and no
panel is already working. Each opted-in component then gets at most one stock
release check per idle episode.

This module only decides *whether to start the existing check*. It never
downloads, reviews, installs, restarts or rolls anything back, and it does not
block: the panel submits its normal stock discovery to the existing executor
and returns immediately. Following through to an update stays the stock
panel's job, using the same signed channel and the same safe-forward decision
as an explicit check.

Scope guards mirror ``core.manager_forward_update``:

- Manual (the default) never starts an idle check.
- An exact pin wins; unreadable policy waits for the user.
- Only the supported adapters with an admitted forward install are checked.
  Suite Manager stays out: its stock path restarts Manager.
- A running app, a pending setup or an already busy panel is left alone.
- A first install is not an automatic install. The check may observe that no
  app is installed; the follow decision then refuses and nothing is applied.
"""
from dataclasses import dataclass

from core.manager_forward_update import panel_supports_follow

READY = 'idle-check'


@dataclass(frozen=True)
class IdleCheckPlan:
    """One component's idle-check decision at one observed moment."""

    key: str
    allowed: bool
    reason: str


def idle_check_plan(policy, panel, key):
    """Decide whether this component may take an idle release check now."""
    if not getattr(policy, 'readable', False):
        return IdleCheckPlan(key, False, 'policy-unreadable')
    if getattr(policy, 'pin', None):
        return IdleCheckPlan(key, False, 'pinned')
    if not getattr(policy, 'follow_latest', False):
        return IdleCheckPlan(key, False, 'manual')
    if not panel_supports_follow(key, panel):
        return IdleCheckPlan(key, False, 'adapter-disabled')
    if (getattr(panel, 'future', None) is not None
            or getattr(panel, 'close_held', False)
            or getattr(panel, 'closing', False)
            or getattr(panel, 'confirming', False)):
        return IdleCheckPlan(key, False, 'busy')
    observed = getattr(panel, 'installed', None)
    if observed is not None and (getattr(observed, 'pending', False)
            or getattr(observed, 'connection_pending', False)):
        return IdleCheckPlan(key, False, 'setup-pending')
    owner = getattr(getattr(panel, 'service', None), 'native_owner', None)
    if observed is not None and (getattr(observed, 'phase', None) == 'activated'
            or (owner is not None and getattr(owner, 'close_held', False))):
        return IdleCheckPlan(key, False, 'app-running')
    return IdleCheckPlan(key, True, READY)


class IdleUpdateCheck:
    """One coalesced idle pass at a time, one stock check per episode.

    ``note_activity`` starts a new episode after a user action, a fresh show or
    an application closing. Duplicate idle notifications within an episode are
    ignored, both while a check is in flight and after it settled, so a periodic
    lifecycle tick cannot turn this into a polling loop.
    """

    def __init__(self, store):
        self.store = store
        self._started = set()
        self._in_flight = set()
        self.last_reason = ''

    @property
    def in_flight(self):
        return frozenset(self._in_flight)

    def note_activity(self):
        """A foreground change means a later idle moment may check again."""
        self._started.clear()

    def run(self, panels, *, reason='idle'):
        """Start at most one stock check per eligible component.

        Returns a tuple of :class:`IdleCheckPlan` for every component that was
        offered, whether it was started or skipped. Never blocks on the work.
        """
        results = []
        for key, pair in panels.items():
            panel = pair[1] if isinstance(pair, tuple) else pair
            if panel is None:
                continue
            if key in self._started or key in self._in_flight:
                # A duplicate idle notification is not new work, even while the
                # first stock check is still in flight.
                results.append(IdleCheckPlan(key, False, 'coalesced'))
                continue
            policy = self.store.read(key)
            plan = idle_check_plan(policy, panel, key)
            if not plan.allowed:
                results.append(plan)
                continue
            self._in_flight.add(key)
            self._started.add(key)
            panel.idle_check_settled = lambda key=key: self._settled(key)
            try:
                started = panel.refresh_releases(from_idle_check=True)
            except Exception:
                started = False
            if not started:
                self._settled(key)
                results.append(IdleCheckPlan(key, False, 'check-unavailable'))
                continue
            results.append(plan)
        self.last_reason = reason
        return tuple(results)

    def _settled(self, key):
        self._in_flight.discard(key)
