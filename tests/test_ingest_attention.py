from pathlib import Path
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import Mock,patch

from core import (
    AppSettings,
    ImageAuthorityInitializationIssue,
    IngestAttentionReport,
)


def _issue(path: Path,message: str="Malformed JSON") -> ImageAuthorityInitializationIssue:
    return ImageAuthorityInitializationIssue(
        path,
        "invalid_sidecar",
        f"The existing Image Knowledge record was left unchanged: {message}",
        "Repair or restore the existing .tags.json, then refresh the library.",
        blocking=True,
    )


def test_ingest_attention_groups_equivalent_failures_and_bounds_relative_examples(tmp_path):
    root=tmp_path/"Incoming"
    paths=[
        root/"set-a"/"snapshot.png",
        root/"set-b"/"snapshot.png",
        root/"set-c"/"invalid.png",
        root/"set-d"/"broken.png",
        root/"set-e"/"more.png",
    ]
    report=IngestAttentionReport.build(
        root,
        [_issue(path,f"parser detail {index}") for index,path in enumerate(paths)],
    )

    assert len(report.groups)==1
    assert report.affected_images==5
    assert report.display_name_for(paths[0])=="set-a/snapshot.png"
    assert report.display_name_for(paths[1])=="set-b/snapshot.png"
    assert report.display_name_for(paths[2])=="invalid.png"
    detail=report.detailed_summary(max_examples=2)
    assert "5 incoming images need attention across 1 issue group" in detail
    assert "3 more not shown" in detail
    assert str(root) not in detail
    assert ".tags.json" in detail


def test_ingest_attention_fingerprint_is_relative_stable_and_change_sensitive(tmp_path):
    first_root=tmp_path/"first"
    second_root=tmp_path/"second"
    first=IngestAttentionReport.build(
        first_root,[_issue(first_root/"nested"/"same.png")],
    )
    second=IngestAttentionReport.build(
        second_root,[_issue(second_root/"nested"/"same.png")],
    )
    changed=IngestAttentionReport.build(
        second_root,[_issue(second_root/"nested"/"same.png","different parser detail")],
    )

    assert first.fingerprint==second.fingerprint
    assert changed.fingerprint!=first.fingerprint
    assert len(first.fingerprint)==64
    assert not IngestAttentionReport(first_root).fingerprint


def test_ingest_attention_fingerprint_round_trips_in_settings(tmp_path):
    path=tmp_path/"settings.json"
    settings=AppSettings(last_ingest_attention_fingerprint="a"*64)
    settings.save(path)

    restored=AppSettings.load(path)

    assert restored.last_ingest_attention_fingerprint=="a"*64


def test_ingest_attention_large_duplicate_index_is_bounded_and_reused(tmp_path):
    root=tmp_path/"Incoming"
    paths=[root/f"set-{index:05d}"/"snapshot.png" for index in range(10_000)]
    started=perf_counter()
    report=IngestAttentionReport.build(root,[_issue(path) for path in paths])
    build_elapsed=perf_counter()-started

    started=perf_counter()
    names=report.display_names()
    first_elapsed=perf_counter()-started
    started=perf_counter()
    for path in paths[:100]:
        assert report.display_name_for(path).endswith("/snapshot.png")
        assert report.items_for(path)
    cached_elapsed=perf_counter()-started

    assert len(names)==10_000
    assert report.display_names() is names
    # This complete report preparation runs in the background worker. Keep a
    # generous loaded-suite ceiling while holding published UI lookups to the
    # separate 50 ms boundary below.
    assert build_elapsed<3.0
    assert first_elapsed<1.5
    assert cached_elapsed<0.05


def test_review_attention_changes_filter_without_duplicate_render(tmp_path):
    from qt_app.ingest_page import IngestPage

    path=tmp_path/"invalid.png"
    report=IngestAttentionReport.build(tmp_path,[_issue(path)])
    state_filter=Mock()
    state_filter.findData.return_value=2
    page=SimpleNamespace(
        _attention_report=report,
        state_filter=state_filter,
        images=[path],
        page=3,
        settings=SimpleNamespace(gallery_page_size=24),
        _available_paths=Mock(return_value=([path],0,1)),
        render_page=Mock(),
        _show_attention_issue=Mock(),
        _set_attention_review_outcome=Mock(),
        attention_review=Mock(),
    )

    with patch("qt_app.ingest_page.QSignalBlocker") as blocker:
        IngestPage.review_attention(page)

    blocker.assert_called_once_with(state_filter)
    state_filter.setCurrentIndex.assert_called_once_with(2)
    page.render_page.assert_called_once_with()
    page._show_attention_issue.assert_called_once_with(path)
    page._set_attention_review_outcome.assert_called_once_with("")


def _unavailable_attention_page(tmp_path,report,*,images=(),work_active=False):
    return SimpleNamespace(
        _attention_report=report,
        state_filter=Mock(findData=Mock(return_value=2)),
        images=list(images),
        page=3,
        settings=SimpleNamespace(gallery_page_size=24),
        _available_paths=Mock(return_value=([],0,len(images))),
        render_page=Mock(),
        _show_attention_issue=Mock(),
        _set_attention_review_outcome=Mock(),
        _attention_work_active=Mock(return_value=work_active),
        attention_review=Mock(),
        attention_summary=Mock(),
    )


def test_review_attention_explains_report_paths_waiting_for_current_scan(tmp_path):
    from qt_app.ingest_page import IngestPage

    path=tmp_path/"waiting.png"
    report=IngestAttentionReport.build(tmp_path,[_issue(path)])
    page=_unavailable_attention_page(tmp_path,report,work_active=True)
    fingerprint=report.fingerprint

    with patch("qt_app.ingest_page.QSignalBlocker"), \
         patch("qt_app.ingest_page.filter_content_paths",return_value=([],0)):
        IngestPage.review_attention(page)

    message=page._set_attention_review_outcome.call_args.args[0]
    assert "waiting for the current Ingest scan" in message
    assert "no duplicate scan was started" in message
    assert report.fingerprint==fingerprint
    page.render_page.assert_called_once_with()
    page._show_attention_issue.assert_not_called()


def test_review_attention_explains_paths_no_longer_in_current_view(tmp_path):
    from qt_app.ingest_page import IngestPage

    path=tmp_path/"removed.png"
    report=IngestAttentionReport.build(tmp_path,[_issue(path)])
    page=_unavailable_attention_page(tmp_path,report)

    with patch("qt_app.ingest_page.QSignalBlocker"), \
         patch("qt_app.ingest_page.filter_content_paths",return_value=([],0)):
        IngestPage.review_attention(page)

    message=page._set_attention_review_outcome.call_args.args[0]
    assert "no longer in the current Ingest view" in message
    assert "Scan Again" in message
    assert "raw evidence was changed" in message


def test_review_attention_explains_content_safety_hidden_path(tmp_path):
    from qt_app.ingest_page import IngestPage

    path=tmp_path/"protected.png"
    report=IngestAttentionReport.build(tmp_path,[_issue(path)])
    page=_unavailable_attention_page(tmp_path,report,images=(path,))

    with patch("qt_app.ingest_page.QSignalBlocker"), \
         patch("qt_app.ingest_page.filter_content_paths",return_value=([],1)):
        IngestPage.review_attention(page)

    message=page._set_attention_review_outcome.call_args.args[0]
    assert "content-safety presentation" in message
    assert "attention report remains available" in message
    assert "no image data was changed" in message


def test_review_attention_explains_task_failure_without_image_target(tmp_path):
    from core import IngestAttentionItem
    from qt_app.ingest_page import IngestPage

    report=IngestAttentionReport(
        tmp_path,
        (
            IngestAttentionItem(
                None,
                "initialization_failed",
                "The configured folder could not be read.",
                "Restore access, then choose Scan Again.",
            ),
        ),
    ).prepare()
    page=_unavailable_attention_page(tmp_path,report)

    with patch("qt_app.ingest_page.QSignalBlocker"), \
         patch("qt_app.ingest_page.filter_content_paths",return_value=([],0)):
        IngestPage.review_attention(page)

    message=page._set_attention_review_outcome.call_args.args[0]
    assert "task failure rather than an individual image" in message
    assert "Restore access" in message
    assert "no duplicate work was started" in message


def test_review_attention_explains_report_cleared_before_activation(tmp_path):
    from qt_app.ingest_page import IngestPage

    report=IngestAttentionReport(tmp_path)
    page=_unavailable_attention_page(tmp_path,report)

    IngestPage.review_attention(page)

    page.attention_summary.setText.assert_called_once_with(
        "No Ingest issues remain."
    )
    page.attention_review.hide.assert_called_once_with()
    message=page._set_attention_review_outcome.call_args.args[0]
    assert "completed recheck cleared" in message
    page.render_page.assert_not_called()


def test_attention_review_outcome_is_visible_and_announced(tmp_path):
    from qt_app.ingest_page import IngestPage

    report=IngestAttentionReport.build(
        tmp_path,[_issue(tmp_path/"invalid.png")],
    )
    outcome=Mock()
    review=Mock()
    review.isVisible.return_value=True
    page=SimpleNamespace(
        attention_review_outcome=outcome,
        attention_panel=Mock(),
        attention_review=review,
        _attention_report=report,
    )

    with patch("qt_app.ingest_page.announce_accessibly") as announce:
        IngestPage._set_attention_review_outcome(
            page,"The report remains available."
        )

    outcome.setText.assert_called_once_with("The report remains available.")
    outcome.setAccessibleDescription.assert_called_once_with(
        "The report remains available."
    )
    outcome.setVisible.assert_called_once_with(True)
    page.attention_panel.show.assert_called_once_with()
    review.setFocus.assert_called_once_with()
    announce.assert_called_once_with(outcome,"The report remains available.")


def test_status_bar_attention_action_uses_the_same_page_review():
    from qt_app.main_window import TagManagerWindow

    class Navigation:
        def __init__(self):
            self.row=0

        def setCurrentRow(self,row):
            self.row=row

        def currentRow(self):
            return self.row

    review=Mock()
    window=SimpleNamespace(
        navigation=Navigation(),
        _ensure_page=Mock(),
        ingest_page=SimpleNamespace(review_attention=review),
    )

    TagManagerWindow._open_ingest_attention(window)

    assert window.navigation.currentRow()==1
    window._ensure_page.assert_called_once_with(1)
    review.assert_called_once_with()


def test_problem_filter_uses_attention_index_without_scanning_unrelated_images(
    tmp_path,
):
    from qt_app.ingest_page import IngestPage

    paths=[tmp_path/f"image-{index:05d}.png" for index in range(10_000)]
    attention_paths=paths[4000:4028]
    report=IngestAttentionReport.build(
        tmp_path,[_issue(path) for path in attention_paths],
    )
    page=SimpleNamespace(
        images=paths,
        state_filter=SimpleNamespace(currentData=lambda:"problem"),
        _attention_report=report,
        _state_cache={},
        _state_for=Mock(
            side_effect=AssertionError("Unrelated image state was read")
        ),
    )

    started=perf_counter()
    available,hidden,total=IngestPage._available_paths(page)
    elapsed=perf_counter()-started

    assert available==attention_paths
    assert hidden==0
    assert total==10_000
    assert elapsed<0.2
    page._state_for.assert_not_called()


def test_startup_managed_completion_routes_attention_without_modal():
    from qt_app.ingest_page import IngestPage

    report=IngestAttentionReport.build(
        Path("D:/Incoming"),[_issue(Path("D:/Incoming/invalid.png"))],
    )
    page=SimpleNamespace(
        _batch_completion_context="startup_managed",
        state=SimpleNamespace(finish_long_operation=Mock()),
        _batch_task=object(),
        batch_actions=Mock(),
        refresh_button=Mock(),
        batch_progress=Mock(),
        cancel_batch_button=Mock(),
        _state_cache={"stale":"value"},
        _shutdown_requested=False,
        render_page=Mock(),
        _start_state_scan=Mock(),
        current_path=None,
        selected_paths=Mock(return_value=[]),
        batch_summary=Mock(),
        _set_attention_report=Mock(),
        _finish_preparation_editor=Mock(),
        _notify_background_work_finished=Mock(),
    )
    result={
        "processed":0,"skipped":0,"errors":[],
        "summary_lines":["Image Knowledge was left unchanged."],
        "attention_report":report,
    }

    with patch("qt_app.ingest_page.QMessageBox.warning") as warning:
        IngestPage._batch_complete(page,result)

    warning.assert_not_called()
    page._set_attention_report.assert_called_once_with(report,True)
    assert page._batch_completion_context==""


def test_automatic_scan_failure_becomes_non_modal_attention():
    from qt_app.ingest_page import IngestPage

    page=SimpleNamespace(
        settings=SimpleNamespace(ingest_directory="D:/Incoming"),
        _scan_task=object(),
        refresh_button=Mock(),
        state_progress=Mock(),
        count=Mock(),
        _set_attention_report=Mock(),
    )
    with patch("qt_app.ingest_page.QMessageBox.critical") as critical:
        IngestPage._scan_failed(page,"synthetic access failure",automatic=True)

    critical.assert_not_called()
    report,automatic=page._set_attention_report.call_args.args
    assert automatic is True
    assert report.items[0].code=="initialization_failed"
    assert "synthetic access failure" in report.items[0].message


def test_main_window_persists_attention_and_suppresses_unchanged_startup_announcement(
    tmp_path,
):
    from qt_app.main_window import TagManagerWindow

    report=IngestAttentionReport.build(
        tmp_path,[_issue(tmp_path/"invalid.png")],
    )
    settings=SimpleNamespace(last_ingest_attention_fingerprint="",save=Mock())
    status=Mock()
    button=Mock()
    window=SimpleNamespace(
        settings=settings,
        _ingest_attention_report=None,
        ingest_attention_button=button,
        statusBar=Mock(return_value=status),
        isVisible=Mock(return_value=True),
    )

    with patch("qt_app.main_window.announce_accessibly") as announce:
        TagManagerWindow._handle_ingest_attention(window,report,True)
        TagManagerWindow._handle_ingest_attention(window,report,True)

    assert button.show.call_count==2
    assert status.showMessage.call_count==1
    assert announce.call_count==1
    settings.save.assert_called_once_with()
    assert settings.last_ingest_attention_fingerprint==report.fingerprint

    TagManagerWindow._handle_ingest_attention(
        window,IngestAttentionReport(tmp_path),True,
    )
    button.hide.assert_called_once_with()
    assert settings.last_ingest_attention_fingerprint==""
    assert settings.save.call_count==2
