from types import SimpleNamespace
from unittest.mock import Mock, patch


def _comparison():
    return {
        "schema_version":1,
        "configuration":{
            "generation":{
                "num_beams":4,
                "max_new_tokens":256,
                "do_sample":False,
            },
            "compared_modes":["bf16","nf4"],
        },
        "samples":[
            {
                "sample_number":1,
                "captions":{
                    "bf16":"The BF16 caption for sample one.",
                    "nf4":"The NF4 caption for sample one.",
                },
            },
            {
                "sample_number":2,
                "captions":{
                    "bf16":"The BF16 caption for sample two.",
                    "nf4":"The NF4 caption for sample two.",
                },
            },
        ],
    }


def _token_limit_comparison():
    return {
        "schema_version":1,
        "comparison_kind":"token_limit",
        "variants":["tokens_256","tokens_100"],
        "variant_labels":{
            "tokens_256":"Up to 256 tokens",
            "tokens_100":"Up to 100 tokens",
        },
        "configuration":{
            "generation":{
                "num_beams":4,
                "quantization":"nf4",
                "do_sample":False,
            },
            "compared_token_limits":[256,100],
        },
        "samples":[{
            "sample_number":1,
            "captions":{
                "tokens_256":"The longer controlled caption.",
                "tokens_100":"The shorter controlled caption.",
            },
        }],
    }


def test_quality_dialog_blinds_each_sample_until_modes_are_revealed(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtGui import QColor, QImage
    from PySide6.QtWidgets import QApplication
    from qt_app.gallery import set_content_safety_policy
    from qt_app.joy_quality_dialog import JoyCaptionQualityDialog

    app=QApplication.instance() or QApplication([])
    paths=[]
    for index,color in enumerate(("red","blue"),1):
        path=tmp_path/f"sample-{index}.png"
        image=QImage(120,80,QImage.Format_RGB32)
        image.fill(QColor(color))
        assert image.save(str(path))
        paths.append(path)
    set_content_safety_policy(None)
    settings=SimpleNamespace(
        gallery_blur_unknown=False,
        gallery_hidden_ratings=[],
        gallery_content_level="explicit",
    )
    dialog=JoyCaptionQualityDialog(
        paths,_comparison(),settings,
        mode_orders=[("nf4","bf16"),("bf16","nf4")],
    )
    dialog.show()
    app.processEvents()

    assert dialog.sample_status.text()=="Sample 1 of 2"
    assert dialog.caption_groups[0].title()=="Caption A"
    assert dialog.caption_texts[0].toPlainText().startswith("The NF4")
    assert "sample-1" not in dialog.sample_status.text()
    assert "Checking" not in dialog.preview.protection_status.text()

    dialog.reveal_button.click()
    assert dialog.caption_groups[0].title()=="Caption A — 4-bit NF4"
    assert dialog.caption_groups[1].title()=="Caption B — Full BF16"
    assert not dialog.reveal_button.isEnabled()

    dialog.next_button.click()
    assert dialog.sample_status.text()=="Sample 2 of 2"
    assert dialog.caption_groups[0].title()=="Caption A"
    assert dialog.caption_texts[0].toPlainText().startswith("The BF16")
    assert dialog.reveal_button.isEnabled()

    dialog.prepare_for_privacy_capture()
    assert all(
        "hidden for privacy" in text.toPlainText()
        for text in dialog.caption_texts
    )
    dialog.close()
    app.processEvents()


def test_quality_dialog_blinds_token_limits_and_reveals_plain_labels(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtGui import QColor, QImage
    from PySide6.QtWidgets import QApplication
    from qt_app.gallery import set_content_safety_policy
    from qt_app.joy_quality_dialog import JoyCaptionQualityDialog

    app=QApplication.instance() or QApplication([])
    path=tmp_path/"sample.png"
    image=QImage(120,80,QImage.Format_RGB32)
    image.fill(QColor("green"))
    assert image.save(str(path))
    set_content_safety_policy(None)
    settings=SimpleNamespace(
        gallery_blur_unknown=False,
        gallery_hidden_ratings=[],
        gallery_content_level="explicit",
    )
    dialog=JoyCaptionQualityDialog(
        [path],_token_limit_comparison(),settings,
        mode_orders=[("tokens_100","tokens_256")],
    )
    dialog.show()
    app.processEvents()

    assert dialog.caption_groups[0].title()=="Caption A"
    assert dialog.caption_texts[0].toPlainText().startswith("The shorter")
    assert dialog.reveal_button.text()=="Reveal Limits"
    assert "4-bit NF4" in dialog.configuration.text()
    assert "256 versus 100" in dialog.configuration.text()

    dialog.reveal_button.click()
    assert dialog.caption_groups[0].title()=="Caption A — Up to 100 tokens"
    assert dialog.caption_groups[1].title()=="Caption B — Up to 256 tokens"
    assert dialog.reveal_button.text()=="Limits Revealed"
    dialog.close()
    app.processEvents()


def test_quality_dialog_rejects_mismatched_private_sample_scope(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.joy_quality_dialog import JoyCaptionQualityDialog

    QApplication.instance() or QApplication([])
    settings=SimpleNamespace(gallery_blur_unknown=False)
    comparison=_comparison()
    comparison["samples"]=comparison["samples"][:1]

    try:
        JoyCaptionQualityDialog(
            [tmp_path/"one.png",tmp_path/"two.png"],
            comparison,settings,
        )
    except ValueError as exc:
        assert "no longer matches" in str(exc)
    else:
        raise AssertionError("Mismatched sample scope was accepted")


def test_setup_quality_comparison_warns_before_image_selection(tmp_path):
    from PySide6.QtWidgets import QMessageBox
    from qt_app.pages import SetupPage

    settings=SimpleNamespace(
        joycaption_num_beams=4,
        joycaption_max_new_tokens=256,
        joycaption_do_sample=False,
    )
    service=Mock()
    service.capability_ready.return_value=True
    page=SimpleNamespace(
        _benchmark_task=None,
        _joy_benchmark_task=None,
        _joy_quality_task=None,
        settings=settings,
        _dirty_sections=set(),
        _nf4_component_ready=lambda _service:True,
        _joy_quality_confirmation_text=SetupPage._joy_quality_confirmation_text,
        open_dependencies=Mock(),
    )

    with patch("qt_app.pages.DependencyService",return_value=service), \
         patch(
             "qt_app.pages.QMessageBox.question",
             return_value=QMessageBox.No,
         ) as question, \
         patch("qt_app.pages.QFileDialog.getOpenFileNames") as chooser:
        SetupPage.compare_joy_quality(page)

    prompt=question.call_args.args[2]
    assert "Full BF16 and one with 4-bit NF4" in prompt
    assert "same saved instructions" in prompt
    assert "many minutes or longer" in prompt
    assert "exist only for the review window" in prompt
    chooser.assert_not_called()


def test_setup_length_quality_comparison_warns_before_image_selection():
    from PySide6.QtWidgets import QMessageBox
    from qt_app.pages import SetupPage

    settings=SimpleNamespace(
        joycaption_num_beams=4,
        joycaption_max_new_tokens=256,
        joycaption_min_new_tokens=30,
        joycaption_do_sample=False,
    )
    service=Mock()
    service.capability_ready.return_value=True
    page=SimpleNamespace(
        _benchmark_task=None,
        _joy_benchmark_task=None,
        _joy_quality_task=None,
        settings=settings,
        _dirty_sections=set(),
        _nf4_component_ready=lambda _service:True,
        _joy_length_quality_confirmation_text=(
            SetupPage._joy_length_quality_confirmation_text
        ),
        open_dependencies=Mock(),
    )

    with patch("qt_app.pages.DependencyService",return_value=service), \
         patch(
             "qt_app.pages.QMessageBox.question",
             return_value=QMessageBox.No,
         ) as question, \
         patch("qt_app.pages.QFileDialog.getOpenFileNames") as chooser:
        SetupPage.compare_joy_length_quality(page)

    prompt=question.call_args.args[2]
    assert "saved maximum of 256 generated tokens" in prompt
    assert "100-token limit normally used by TagGUI" in prompt
    assert "same saved model" in prompt
    assert "loads once" in prompt
    assert "exist only for the review window" in prompt
    chooser.assert_not_called()


def test_setup_length_quality_rejects_noncomparable_saved_limits():
    from qt_app.pages import SetupPage

    settings=SimpleNamespace(
        joycaption_max_new_tokens=100,
        joycaption_min_new_tokens=30,
        joycaption_do_sample=False,
    )
    service=Mock()
    service.capability_ready.return_value=True
    page=SimpleNamespace(
        _benchmark_task=None,
        _joy_benchmark_task=None,
        _joy_quality_task=None,
        settings=settings,
        _dirty_sections=set(),
        _nf4_component_ready=lambda _service:True,
        joy_tokens=object(),
        _focus_ai_setting=Mock(),
        open_dependencies=Mock(),
    )

    with patch("qt_app.pages.DependencyService",return_value=service), \
         patch("qt_app.pages.QMessageBox.information") as information, \
         patch("qt_app.pages.QMessageBox.question") as question:
        SetupPage.compare_joy_length_quality(page)

    assert "above 100" in information.call_args.args[2]
    page._focus_ai_setting.assert_called_once_with(page.joy_tokens)
    question.assert_not_called()


def test_setup_length_quality_starts_the_nf4_token_limit_comparison(tmp_path):
    from PySide6.QtWidgets import QMessageBox
    from qt_app.pages import SetupPage

    path=tmp_path/"sample.png"
    settings=SimpleNamespace(
        joycaption_max_new_tokens=256,
        joycaption_min_new_tokens=30,
        joycaption_num_beams=4,
        joycaption_do_sample=False,
    )
    service=Mock()
    service.capability_ready.return_value=True
    backend=Mock()
    page=SimpleNamespace(
        _benchmark_task=None,
        _joy_benchmark_task=None,
        _joy_quality_task=None,
        settings=settings,
        _dirty_sections=set(),
        _nf4_component_ready=lambda _service:True,
        _joy_length_quality_confirmation_text=(
            SetupPage._joy_length_quality_confirmation_text
        ),
        _benchmark_samples=lambda values,_limit:[path] if values else [],
        _joy_quality_backend=Mock(return_value=backend),
        _start_joy_quality_comparison=Mock(),
        open_dependencies=Mock(),
    )

    with patch("qt_app.pages.DependencyService",return_value=service), \
         patch(
             "qt_app.pages.QMessageBox.question",
             return_value=QMessageBox.Yes,
         ), \
         patch(
             "qt_app.pages.QFileDialog.getOpenFileNames",
             return_value=([str(path)],""),
         ):
        SetupPage.compare_joy_length_quality(page)

    page._joy_quality_backend.assert_called_once_with(
        service,quantization="nf4",
    )
    page._start_joy_quality_comparison.assert_called_once_with(
        [path],backend,
        comparison_method="compare_token_limits",
        operation_status="Comparing 256- and 100-token caption quality",
        progress_title="NF4 caption length limits",
        progress_detail="Preparing 256- versus 100-token comparison",
    )


def test_setup_quality_comparison_rejects_random_sampling(tmp_path):
    from qt_app.pages import SetupPage

    settings=SimpleNamespace(joycaption_do_sample=True)
    service=Mock()
    service.capability_ready.return_value=True
    page=SimpleNamespace(
        _benchmark_task=None,
        _joy_benchmark_task=None,
        _joy_quality_task=None,
        settings=settings,
        _dirty_sections=set(),
        _nf4_component_ready=lambda _service:True,
        joy_sample=object(),
        _focus_ai_setting=Mock(),
        open_dependencies=Mock(),
    )

    with patch("qt_app.pages.DependencyService",return_value=service), \
         patch("qt_app.pages.QMessageBox.information") as information, \
         patch("qt_app.pages.QMessageBox.question") as question:
        SetupPage.compare_joy_quality(page)

    assert "confound" in information.call_args.args[2]
    page._focus_ai_setting.assert_called_once_with(page.joy_sample)
    question.assert_not_called()


def test_setup_quality_completion_discards_paths_after_temporary_review():
    from qt_app.pages import SetupPage

    settings=SimpleNamespace(save=Mock())
    progress=Mock()
    header=Mock()
    page=SimpleNamespace(
        _joy_quality_task=object(),
        _joy_quality_progress=progress,
        _joy_quality_samples=("private-one.png","private-two.png"),
        _finish_operation=Mock(),
        settings=settings,
        header=header,
    )
    dialog=Mock()
    with patch(
        "qt_app.pages.JoyCaptionQualityDialog",return_value=dialog,
    ) as dialog_class:
        SetupPage._joy_quality_complete(page,_comparison())

    progress.close.assert_called_once()
    page._finish_operation.assert_called_once_with(
        "setup_quality_comparison"
    )
    assert page._joy_quality_task is None
    assert page._joy_quality_samples==()
    dialog_class.assert_called_once_with(
        ("private-one.png","private-two.png"),
        _comparison(),settings,page,
    )
    dialog.exec.assert_called_once()
    settings.save.assert_not_called()
    assert "discarded" in header.set_status.call_args.args[0]


def test_setup_quality_cancellation_discards_scope_and_finishes_operation():
    from qt_app.pages import SetupPage

    progress=Mock()
    header=Mock()
    state=Mock()
    task=Mock()
    page=SimpleNamespace(
        _joy_quality_task=task,
        _joy_quality_progress=progress,
        _joy_quality_samples=("private.png",),
        _finish_operation=Mock(),
        header=header,
        state=state,
    )

    SetupPage._cancel_joy_quality(page)
    task.cancel.assert_called_once()
    state.request_long_operation_cancel.assert_called_once_with(
        "setup_quality_comparison"
    )

    SetupPage._joy_quality_cancelled(page)
    assert page._joy_quality_task is None
    assert page._joy_quality_samples==()
    progress.close.assert_called_once()
    page._finish_operation.assert_called_once_with(
        "setup_quality_comparison"
    )
    assert "no results were kept" in header.set_status.call_args.args[0]
