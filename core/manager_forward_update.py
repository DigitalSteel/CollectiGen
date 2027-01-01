"""Decide whether opt-in follow-latest may use the existing stock forward path.

This module is pure: no file, network, Qt or installation access. It only says
whether the already-authorized stock update path may start without another
per-update confirmation at the moment the user asked for a check. The stock
installation owner still performs every download, signature check, staging
step, cancellation check and refusal; nothing here widens trust or channels.

Scope:
- Only forward updates of an installed app. A first install stays manual.
- Only at an explicit, user-present check or a Manager idle moment. No timer
  or background scheduler is added; the idle pass is coalesced.
- Never while the panel is busy, a setup is pending, or the app is running.
- An exact pin always wins. Manual remains the default.
- Suite Manager has no safe hook: its stock path closes Manager and hands off
  to the launcher, which is a restart. That adapter stays disabled.
"""
from dataclasses import dataclass

# Components whose stock install path replaces files while Manager stays open
# and does not require restarting Manager itself.
SUPPORTED_ADAPTERS = frozenset({
    'collectigen.generate', 'collectigen.train',
    'collectigen.media-organizer', 'collectigen.tag-encyclopedia',
})

ADAPTER_DISABLED_REASON = (
    'Suite Manager updates close Manager and hand off to the launcher, which is '
    'a restart. Follow latest stays off for Manager; use Update and restart.')


@dataclass(frozen=True)
class AdapterState:
    """What the Manager already observed about one component, nothing more."""
    available: str | None
    installed: str | None
    busy: bool = False
    pending: bool = False
    app_running: bool = False
    supported: bool = True


@dataclass(frozen=True)
class ForwardDecision:
    allowed: bool
    reason: str
    explanation: str
    opted_in: bool


def safe_forward_opportunity(policy, state):
    """Return a decision for one component at one observed moment."""
    opted_in = bool(getattr(policy, 'follow_latest', False))
    if not getattr(policy, 'readable', False):
        return ForwardDecision(False, 'policy-unreadable',
            'Version policy cannot be read. Updates wait for you.', opted_in)
    pin = getattr(policy, 'pin', None)
    if pin:
        return ForwardDecision(False, 'pinned',
            f'Pinned to {pin}. An exact pin wins over following latest.', opted_in)
    if not opted_in:
        return ForwardDecision(False, 'manual',
            'Manual checks. Updates wait for your confirmation.', False)
    if not state.supported:
        return ForwardDecision(False, 'adapter-disabled', ADAPTER_DISABLED_REASON, True)
    if state.available is None:
        return ForwardDecision(False, 'no-offer',
            'No verified newer version is offered on this channel.', True)
    if state.installed is None:
        return ForwardDecision(False, 'first-install-manual',
            'Follow latest applies to updates of an installed app. A first install stays manual.', True)
    if state.available == state.installed:
        return ForwardDecision(False, 'current',
            f'{state.installed} is already installed.', True)
    if state.busy:
        return ForwardDecision(False, 'busy',
            'Another Manager operation is running. Updates wait for a safe moment.', True)
    if state.pending:
        return ForwardDecision(False, 'setup-pending',
            'Setup needs attention. Finish or recover it before following latest.', True)
    if state.app_running:
        return ForwardDecision(False, 'app-running',
            'The app is open or finishing setup. Close it normally, then check again. '
            'Nothing is stopped or replaced while it runs.', True)
    return ForwardDecision(True, 'safe-forward',
        f'Following latest: {state.installed} to {state.available} through the same signed channel.', True)


def panel_supports_follow(key, panel):
    """True only for a stock module panel with an admitted forward install."""
    service = getattr(panel, 'service', None)
    return (key in SUPPORTED_ADAPTERS
        and not getattr(panel, 'recovery_only', False)
        and bool(getattr(service, 'install_available', False))
        and not getattr(service, 'qualification_only', False)
        and getattr(service, 'candidate_admission', None) is None)


def adapter_state_for_panel(panel, key):
    """Read the observed state of a stock acquisition panel without mutating it."""
    observed = getattr(panel, 'installed', None)
    stale = bool(getattr(panel, 'observation_stale', False))
    selection = observed.selected if observed is not None and not stale else None
    service = getattr(panel, 'service', None)
    owner = getattr(service, 'native_owner', None)
    running = bool(observed is not None and (
        observed.phase == 'activated'
        or (owner is not None and getattr(owner, 'close_held', False))))
    offer = getattr(panel, 'offer', None)
    return AdapterState(
        available=(offer.release.software_version if offer is not None else None),
        installed=(selection.version if selection is not None else None),
        busy=bool(panel.close_held or getattr(panel, 'closing', False)),
        pending=bool(getattr(panel, 'publication_pending', False) or (observed is not None
            and (observed.pending or observed.connection_pending))),
        app_running=running,
        supported=panel_supports_follow(key, panel))
