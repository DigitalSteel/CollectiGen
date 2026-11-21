"""Field-only preference publication through the original native settings writer."""
from dataclasses import dataclass
import json
from pathlib import Path

from .settings import AppSettings, DEFAULT_SETTINGS_PATH, _settings_writer, _clean_tag_convenience_values
from .history_configuration import MAX_SETTINGS_BYTES


@dataclass(frozen=True)
class TagPreferenceIntent:
    expected_favorites: tuple[str, ...]
    expected_recent: tuple[str, ...]
    favorites: tuple[str, ...]
    recent: tuple[str, ...]

    def __post_init__(self):
        for field, limit in ((self.expected_favorites, 100), (self.expected_recent, 30),
                             (self.favorites, 100), (self.recent, 30)):
            if (type(field) is not tuple or any(type(v) is not str for v in field)
                    or tuple(_clean_tag_convenience_values(list(field), limit=limit)) != field):
                raise ValueError('Recent/favorite Tag preferences need bounded canonical values.')


class TagPreferenceFailure(ValueError):
    def __init__(self, message, *, retryable=False):
        super().__init__(message)
        self.retryable = retryable


def publish_tag_preferences(intent, *, path=DEFAULT_SETTINGS_PATH):
    """Worker-only native merge. No shared AppSettings instance crosses threads.

    A missing saved profile is a hold, not permission to initialize unrelated
    defaults. Same-field concurrent changes require reload; other fields survive.
    """
    if type(intent) is not TagPreferenceIntent:
        raise TypeError('An immutable Tag preference intent is required.')
    path = Path(path)
    with _settings_writer(path):
        if not path.exists():
            raise TagPreferenceFailure('Save the application settings before saving recent Tags.')
        with path.open('rb') as stream:
            raw = stream.read(MAX_SETTINGS_BYTES + 1)
        if len(raw) > MAX_SETTINGS_BYTES:
            raise TagPreferenceFailure('Settings exceed the supported size. Review settings before retrying.')
        current = AppSettings._from_bytes(raw)
        payload = json.loads(raw.decode('utf-8'))
        actual = (tuple(current.favorite_sdxl_tags), tuple(current.recent_sdxl_tags))
        desired = (intent.favorites, intent.recent)
        if actual == desired:
            return intent  # Explicit retry after known success: no duplicate write/history.
        if actual != (intent.expected_favorites, intent.expected_recent):
            raise TagPreferenceFailure('Recent or favorite Tags changed elsewhere. Reopen the editor before saving them.')
        payload['favorite_sdxl_tags'] = list(intent.favorites)
        payload['recent_sdxl_tags'] = list(intent.recent)
        try:
            current._save_locked(path, _patch_payload=payload)
        except Exception as exc:
            try:
                unchanged = path.read_bytes() == raw
            except OSError:
                unchanged = False
            raise TagPreferenceFailure(
                'Recent Tags were not confirmed saved. ' + str(exc), retryable=unchanged) from exc
        return intent
