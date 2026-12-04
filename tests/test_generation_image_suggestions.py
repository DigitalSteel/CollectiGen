"""Synthetic proposal-only image suggestions; no model or live library access."""
from types import SimpleNamespace
from unittest.mock import Mock

from PIL import Image
import pytest

import core.generation_image_suggestions as suggestions


@pytest.fixture
def source(tmp_path):
    path = tmp_path / "synthetic.png"
    Image.new("RGB", (16, 12), "blue").save(path)
    path.with_suffix(".tags.json").write_bytes(b'{"synthetic": true}')
    return path


def caption_backend(text="A blue rectangle.", model_id="synthetic/captioner"):
    return SimpleNamespace(
        analyze_with_cancellation=Mock(return_value=SimpleNamespace(
            plain_language=text, model_id=model_id,
            raw_output={"must_not_escape": "raw private output"},
        )),
        release=Mock(),
    )


def install_backend(monkeypatch, backend, ready=True):
    dependencies = Mock()
    dependencies.capability_ready.return_value = ready
    monkeypatch.setattr(suggestions, "DependencyService", Mock(return_value=dependencies))
    factory = Mock(return_value=backend)
    monkeypatch.setattr(suggestions, "configured_plain_language_backend", factory)
    return dependencies, factory


def test_caption_stays_unclassified_and_writes_nothing(source):
    before = {path.name: path.read_bytes() for path in source.parent.iterdir()}
    backend = caption_backend()
    result = suggestions.suggest_image_setup_parts(
        source, object(), selected_kinds=("character", "style"), backend=backend,
    )
    assert result.proposals == (suggestions.ImageSetupProposal(
        "other", "A blue rectangle.", "Local AI suggestion (uncertain)", "synthetic/captioner",
    ),)
    assert "Unclassified" in result.notes[0]
    assert "reassign or reject" in result.notes[0]
    assert "raw private output" not in repr(result)
    assert {path.name: path.read_bytes() for path in source.parent.iterdir()} == before
    backend.release.assert_not_called()


def test_owned_backend_checks_readiness_and_releases(source, monkeypatch):
    backend = caption_backend()
    dependencies, factory = install_backend(monkeypatch, backend)
    settings = object()
    suggestions.suggest_image_setup_parts(source, settings, selected_kinds=["scene"])
    dependencies.capability_ready.assert_called_once_with("joy")
    factory.assert_called_once_with(settings)
    backend.release.assert_called_once_with()


def test_instruction_capable_backend_returns_separate_uncertain_purpose_proposals(source, monkeypatch):
    prompts = []
    backend = SimpleNamespace(supports_purpose_prompts=True, release=Mock())
    def analyze(_path, _cancelled, *, prompt_override):
        prompts.append(prompt_override)
        return SimpleNamespace(plain_language=f"Suggestion {len(prompts)}", model_id="synthetic/joy")
    backend.analyze_with_cancellation = Mock(side_effect=analyze)
    install_backend(monkeypatch, backend)
    result = suggestions.suggest_image_setup_parts(
        source, object(), selected_kinds=("character", "scene", "pose", "style"),
    )
    assert [part.kind for part in result.proposals] == ["character", "scene", "pose", "style"]
    assert [part.text for part in result.proposals] == ["Suggestion 1", "Suggestion 2", "Suggestion 3", "Suggestion 4"]
    assert len(set(prompts)) == 4
    assert all("uncertain" in part.source_label for part in result.proposals)
    assert "not verified" in result.notes[0]
    backend.release.assert_called_once_with()


def test_caption_only_backend_keeps_requested_purposes_unclassified(source, monkeypatch):
    backend = caption_backend()
    backend.supports_purpose_prompts = False
    install_backend(monkeypatch, backend)
    result = suggestions.suggest_image_setup_parts(source, object(),
        selected_kinds=("character", "scene", "pose", "style"))
    assert [part.kind for part in result.proposals] == ["other"]
    backend.analyze_with_cancellation.assert_called_once()
    assert backend.analyze_with_cancellation.call_args.kwargs == {}


def test_joy_purpose_instruction_is_request_scoped(source, tmp_path):
    from core.ai_interrogation import JoyCaptionBackend
    messages = []
    class Pipeline:
        processor = SimpleNamespace(apply_chat_template=lambda items, **_kwargs: (
            messages.extend(items) or "formatted prompt"))
        def __call__(self, **_kwargs):
            return "synthetic output"
    backend = JoyCaptionBackend(tmp_path / "synthetic-model", prompt="Saved ordinary caption instruction")
    backend._load = Mock(return_value=Pipeline())
    backend._text = Mock(return_value="visible pose")
    result = backend.analyze_with_cancellation(source, None,
        prompt_override="Describe visible pose only")
    assert result.prompt == "Describe visible pose only"
    assert messages[-1]["content"] == "Describe visible pose only"
    assert backend.prompt == "Saved ordinary caption instruction"
    assert backend._grounded_prompt() == "Saved ordinary caption instruction"


def test_multi_purpose_cancellation_publishes_no_partial_proposals(source, monkeypatch):
    stopped = [False]
    backend = SimpleNamespace(supports_purpose_prompts=True, release=Mock())
    def analyze(_path, _cancelled, *, prompt_override):
        stopped[0] = True
        return SimpleNamespace(plain_language=prompt_override, model_id="synthetic/joy")
    backend.analyze_with_cancellation = Mock(side_effect=analyze)
    install_backend(monkeypatch, backend)
    with pytest.raises(InterruptedError):
        suggestions.suggest_image_setup_parts(source, object(),
            selected_kinds=("character", "scene"), cancelled=lambda: stopped[0])
    assert backend.analyze_with_cancellation.call_count == 1
    backend.release.assert_called_once_with()


def test_unavailable_backend_does_not_load_model(source, monkeypatch):
    backend = caption_backend()
    _, factory = install_backend(monkeypatch, backend, ready=False)
    with pytest.raises(RuntimeError, match="continue editing the setup manually"):
        suggestions.suggest_image_setup_parts(source, object(), selected_kinds=["pose"])
    factory.assert_not_called()
    backend.analyze_with_cancellation.assert_not_called()


@pytest.mark.parametrize("kinds", [[], ["model"], ["pose", "pose"], "style", [None]])
def test_invalid_goals_do_not_run_analysis(source, kinds):
    backend = caption_backend()
    with pytest.raises(ValueError, match="goals"):
        suggestions.suggest_image_setup_parts(source, object(), selected_kinds=kinds, backend=backend)
    backend.analyze_with_cancellation.assert_not_called()


@pytest.mark.parametrize("value", ["https://invalid.test/image.png", "//server/share/image.png",
                                  "\\\\server\\share\\image.png", "", ["one.png", "two.png"]])
def test_nonlocal_or_multiple_sources_are_refused(value):
    backend = caption_backend()
    with pytest.raises(ValueError, match="local"):
        suggestions.suggest_image_setup_parts(value, object(), selected_kinds=["other"], backend=backend)
    backend.analyze_with_cancellation.assert_not_called()


def test_non_image_is_refused_before_inference(tmp_path):
    source = tmp_path / "not-image.png"
    source.write_bytes(b"not an image")
    backend = caption_backend()
    with pytest.raises(ValueError, match="readable image"):
        suggestions.suggest_image_setup_parts(source, object(), selected_kinds=["other"], backend=backend)
    backend.analyze_with_cancellation.assert_not_called()


def test_cancellation_before_start_never_acquires_backend(source, monkeypatch):
    backend = caption_backend()
    dependencies, factory = install_backend(monkeypatch, backend)
    with pytest.raises(InterruptedError):
        suggestions.suggest_image_setup_parts(source, object(), selected_kinds=["other"], cancelled=lambda: True)
    dependencies.capability_ready.assert_not_called()
    factory.assert_not_called()


@pytest.mark.parametrize("raises", [False, True])
def test_cancellation_during_inference_releases_owned_backend(source, monkeypatch, raises):
    stopped = [False]
    backend = caption_backend()
    def analyze(path, cancelled):
        assert path == source and not cancelled()
        stopped[0] = True
        if raises:
            raise InterruptedError("cancelled by backend")
        return SimpleNamespace(plain_language="Discard this late result", model_id="synthetic")
    backend.analyze_with_cancellation.side_effect = analyze
    install_backend(monkeypatch, backend)
    with pytest.raises(InterruptedError):
        suggestions.suggest_image_setup_parts(
            source, object(), selected_kinds=["scene"], cancelled=lambda: stopped[0],
        )
    backend.release.assert_called_once_with()


def test_changed_source_discards_result_and_releases(source, monkeypatch):
    backend = caption_backend()
    result = backend.analyze_with_cancellation.return_value
    def mutate(path, _cancelled):
        Image.new("RGB", (16, 12), "red").save(path)
        return result
    backend.analyze_with_cancellation.side_effect = mutate
    install_backend(monkeypatch, backend)
    with pytest.raises(ValueError, match="selected image changed"):
        suggestions.suggest_image_setup_parts(source, object(), selected_kinds=["style"])
    backend.release.assert_called_once_with()


@pytest.mark.parametrize("text,model_id,match", [
    ("", "synthetic", "no usable text"),
    ("x" * 4097, "synthetic", "text limit"),
    ("caption", "", "model attribution"),
])
def test_invalid_output_does_not_publish(source, monkeypatch, text, model_id, match):
    backend = caption_backend(text, model_id)
    install_backend(monkeypatch, backend)
    with pytest.raises(ValueError, match=match):
        suggestions.suggest_image_setup_parts(source, object(), selected_kinds=["other"])
    backend.release.assert_called_once_with()


def test_inference_failure_releases_owned_backend(source, monkeypatch):
    backend = caption_backend()
    backend.analyze_with_cancellation.side_effect = RuntimeError("synthetic failure")
    install_backend(monkeypatch, backend)
    with pytest.raises(RuntimeError, match="synthetic failure"):
        suggestions.suggest_image_setup_parts(source, object(), selected_kinds=["other"])
    backend.release.assert_called_once_with()


def test_release_failure_does_not_hide_cancellation(source, monkeypatch):
    backend = caption_backend()
    backend.analyze_with_cancellation.side_effect = InterruptedError("safe cancellation")
    backend.release.side_effect = RuntimeError("release failure")
    install_backend(monkeypatch, backend)
    with pytest.raises(InterruptedError, match="safe cancellation"):
        suggestions.suggest_image_setup_parts(source, object(), selected_kinds=["other"])
    backend.release.assert_called_once_with()


def test_image_limits_refuse_analysis(source, monkeypatch):
    backend = caption_backend()
    monkeypatch.setattr(suggestions, "MAX_IMAGE_BYTES", 1)
    with pytest.raises(ValueError, match="64 MiB"):
        suggestions.suggest_image_setup_parts(source, object(), selected_kinds=["other"], backend=backend)
    backend.analyze_with_cancellation.assert_not_called()


def test_backend_without_cancellation_is_refused(source):
    backend = SimpleNamespace(analyze=Mock())
    with pytest.raises(ValueError, match="does not support cancellation"):
        suggestions.suggest_image_setup_parts(source, object(), selected_kinds=["other"], backend=backend)
    backend.analyze.assert_not_called()
