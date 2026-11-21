import pytest

from core.component_acquisition import ExactOfferHold
from suite_core.discovery import component_staging
from tests.test_encyclopedia_installation import Fixture, no_external_actions
from tests.test_organizer_installation import OrganizerFixture


@pytest.mark.parametrize("factory", (Fixture, OrganizerFixture))
def test_release_withdrawn_after_download_does_not_stage(tmp_path, monkeypatch, factory):
    fixture = factory(tmp_path, monkeypatch)
    fixture.add()
    review = fixture.reviewed()
    settings_before = fixture.settings.read_bytes()
    phases = []
    stage_calls = []

    def observe_phase(phase):
        phases.append(phase)
        if phase == "Verifying the downloaded reader":
            fixture.rows.clear()

    def deny_stage(*args, **kwargs):
        stage_calls.append(True)
        pytest.fail("A withdrawn release must never reach staging")

    from core import encyclopedia_installation
    monkeypatch.setattr(encyclopedia_installation, "stage_and_activate_admitted", deny_stage)
    with pytest.raises(ExactOfferHold, match="reviewed release changed"):
        fixture.service.install(review, confirmed=True, phase_progress=observe_phase)

    assert any(url.endswith(".zip") for url, _, _ in fixture.calls)
    assert not stage_calls
    assert fixture.settings.read_bytes() == settings_before
    assert fixture.service.observe().selected is None
    assert "Saving the reader connection" not in phases
