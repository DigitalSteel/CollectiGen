from types import MethodType, SimpleNamespace
from unittest.mock import Mock

import pytest


pytestmark = pytest.mark.usefixtures("qt_test_scope")


def test_merge_retains_donor_scope_without_rebuilding_hidden_tag_list():
    from qt_app.knowledge_page import KnowledgePage

    page = SimpleNamespace(
        _tag_view_cache=None, tag_scope_page=None,
        state=SimpleNamespace(events=SimpleNamespace(publish=Mock())),
        data_changed=SimpleNamespace(emit=Mock()),
        content_sensitivity_changed=SimpleNamespace(emit=Mock()),
        _reload_modifier_roles=Mock(), _refresh_review_views=Mock(),
        refresh_tags=Mock(), _queue_identity_dependency_refresh=Mock(),
    )
    KnowledgePage._routine_change_saved(page, {
        "kind": "tag_identity_merge", "tag_ids": ("survivor",),
        "identity_groups": (("Keep", "Donor", "Old alias"),),
        "matching_scope": {
            "stable_ids": ("survivor", "donor"),
            "source_names": ("Keep", "Donor", "Old alias"),
        },
    })
    page._queue_identity_dependency_refresh.assert_called_once_with(
        ("survivor", "donor"), ("Keep", "Donor", "Old alias"),
        workspace_current=True,
    )
    page.state.events.publish.assert_not_called()
    page.data_changed.emit.assert_not_called()
    page.refresh_tags.assert_not_called()
    page.content_sensitivity_changed.emit.assert_called_once_with({
        "tag_ids": ("survivor", "donor"),
        "identity_groups": (("Keep", "Donor", "Old alias"),),
    })


@pytest.mark.parametrize("coverage", ["current", "empty", "stale", "failed"])
def test_merge_cached_name_refresh_preserves_workspace_and_safe_fallback(
    monkeypatch, tmp_path, coverage,
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from core.dataset_index import DatasetIndex
    from core.derived_refresh import DerivedRefreshCoordinator
    import qt_app.knowledge_page as module

    app = QApplication.instance() or QApplication([])
    index = DatasetIndex(tmp_path, tmp_path / "index")
    matching = tmp_path / "matching.png"
    unrelated = tmp_path / "unrelated.png"
    for path, names in ((matching, ["Old alias"]), (unrelated, ["Other"])):
        path.write_bytes(b"synthetic")
        index.put(path, names)
    monkeypatch.setattr(index, "all_records", Mock(side_effect=AssertionError(
        "A merge must query cached names without enumerating the catalog",
    )))
    if coverage == "failed":
        monkeypatch.setattr(index, "query_evidence_groups", Mock(side_effect=OSError("unavailable")))
    elif coverage == "stale":
        token = index.evidence_snapshot_token()
        monkeypatch.setattr(index, "evidence_snapshot_token", Mock(side_effect=[token, token, ("changed", 9, 2)]))
    tasks = []
    monkeypatch.setattr(module, "QThreadPool", SimpleNamespace(
        globalInstance=lambda: SimpleNamespace(start=tasks.append),
    ))
    page = SimpleNamespace(
        state=SimpleNamespace(dataset=SimpleNamespace(index=index),
                              events=SimpleNamespace(publish=Mock())),
        scoped_data_changed=SimpleNamespace(emit=Mock()),
        data_changed=SimpleNamespace(emit=Mock()),
        _queue_category_workspace_refresh=Mock(),
        _release_category_refresh_callbacks=module.KnowledgePage._release_category_refresh_callbacks,
    )
    page._changed = MethodType(module.KnowledgePage._changed, page)
    names = ("Absent name",) if coverage == "empty" else ("Keep", "Donor", "Old alias")
    module.KnowledgePage._queue_identity_dependency_refresh(
        page, ("survivor", "donor"), names, workspace_current=True,
    )
    page.state.events.publish.assert_not_called()
    assert len(tasks) == 1
    tasks[0].run()
    app.processEvents()
    payload = page.state.events.publish.call_args.kwargs
    exact = coverage in {"current", "empty"}
    assert payload == {
        "dependency_kind": "tag_identity", "complete": exact,
        "tag_ids": ("survivor", "donor"),
        "images": (str(matching),) if coverage == "current" else (),
    }
    page._queue_category_workspace_refresh.assert_not_called()
    assert not page._identity_refresh_tasks
    if exact:
        page.scoped_data_changed.emit.assert_called_once_with(payload)
        page.data_changed.emit.assert_not_called()
    else:
        page.scoped_data_changed.emit.assert_not_called()
        page.data_changed.emit.assert_called_once_with()
    coordinator = SimpleNamespace(
        _stable_ids=DerivedRefreshCoordinator._stable_ids, request=Mock(),
    )
    DerivedRefreshCoordinator._knowledge_changed(coordinator, **payload)
    args, kwargs = coordinator.request.call_args
    if exact:
        assert args == (payload["images"],)
        assert kwargs["dependency_tag_ids"] == ("survivor", "donor")
    else:
        assert args == (None,)
