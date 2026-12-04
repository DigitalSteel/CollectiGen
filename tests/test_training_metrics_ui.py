from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from core.training_metrics import TrainingMetric, TrainingMetricsSnapshot
from qt_app.training_metrics_widget import TrainingMetricsWidget, downsample_extrema


@pytest.fixture(scope="module")
def app():
    instance = QApplication.instance() or QApplication([])
    yield instance


def snapshot(*, completed=False, gap=False, elapsed=True):
    rows = [TrainingMetric(1, "running", 1, 1, .5, 2.0 if elapsed else None,
                           None, 0, 0, "c" * 64),
            TrainingMetric(3 if gap else 2, "completed" if completed else "running",
                           20 if completed else 4, 2, .2, 8.0 if elapsed else None,
                           None, 15 if completed else 2, 1 if gap else 0, "d" * 64)]
    return TrainingMetricsSnapshot("a" * 64, "b" * 64, 20, tuple(rows), "e" * 64)


def test_empty_partial_gap_and_completed_copy(app):
    widget = TrainingMetricsWidget()
    widget.resize(720, 380)
    widget.show()
    app.processEvents()
    assert "No training measurements" in widget.status.text()
    widget.set_history(snapshot(gap=True))
    assert "not observed" in widget.status.text()
    assert "partial" in widget.status.text()
    assert "held-out validation" in widget.explanation.text()
    assert widget.canvas.loss and widget.canvas.pace
    widget.set_history(snapshot(completed=True))
    assert "result verification is separate" in widget.status.text()
    widget.set_history(snapshot(elapsed=False))
    assert not widget.canvas.pace
    widget.grab()  # Exercise both painter panels under the actual Qt backend.
    widget.close()


def test_extrema_sampling_retains_peak_trough_order_and_bound():
    points = tuple((index, float(index % 7)) for index in range(10_000))
    sampled = downsample_extrema(points, 2_000)
    assert len(sampled) <= 2_000
    assert sampled[0] == points[0] and sampled[-1] == points[-1]
    assert sampled == tuple(sorted(sampled, key=lambda item: item[0]))
    assert 0.0 in {value for _, value in sampled}
    assert 6.0 in {value for _, value in sampled}
