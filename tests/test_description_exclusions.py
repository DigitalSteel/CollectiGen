from __future__ import annotations

from types import SimpleNamespace

import pytest

from core.description_exclusions import (
    add_description_exclusions,
    restore_description_exclusions,
)


class Settings(SimpleNamespace):
    def __init__(self, values=(), *, fail=False):
        super().__init__(ignored_plain_language_sentences=list(values))
        self.fail = fail
        self.saved = 0

    def save(self):
        self.saved += 1
        if self.fail:
            raise OSError("synthetic settings refusal")


def test_add_normalizes_matches_and_sorts_original_spellings():
    settings = Settings(["Zebra sentence.", "  A quiet room!  "])

    assert add_description_exclusions(
        settings, ["a quiet room", "Blue sky?", "  "]
    )

    assert settings.ignored_plain_language_sentences == [
        "  A quiet room!  ", "Blue sky?", "Zebra sentence."
    ]
    assert settings.saved == 1


def test_add_rolls_back_settings_when_save_fails():
    settings = Settings(["Existing sentence."], fail=True)

    with pytest.raises(OSError, match="synthetic settings refusal"):
        add_description_exclusions(settings, ["New sentence."])

    assert settings.ignored_plain_language_sentences == ["Existing sentence."]


def test_restore_only_selected_normalized_values_and_keeps_new_entries():
    settings = Settings(["Keep this.", "Restore me!", "Added after dialog opened."])

    assert restore_description_exclusions(settings, ["restore me"])

    assert settings.ignored_plain_language_sentences == [
        "Keep this.", "Added after dialog opened."
    ]
    assert settings.saved == 1


def test_restore_rolls_back_settings_when_save_fails():
    settings = Settings(["Restore me."], fail=True)

    with pytest.raises(OSError, match="synthetic settings refusal"):
        restore_description_exclusions(settings, ["restore me"])

    assert settings.ignored_plain_language_sentences == ["Restore me."]
