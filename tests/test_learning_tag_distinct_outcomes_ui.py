"""F13 retained controlled outcome tests with an explicit Qt error boundary.

The existing fixture substitutes the writer/reloader and runs no native pool,
actual recovery, reset or user-data operation. It is source custody evidence.
"""
import sys,traceback
import pytest
from test_learning_tag_task_delivery_ui import delivery
from test_learning_tag_request_preparation_ui import prepared
from test_learning_original_tag_record_ui import records
from test_learning_original_tag_panel_ui import original_panel
from test_learning_tag_task_delivery_ui import (
    test_failed_or_stale_result_keeps_custody_through_recovery_without_writer_replay as failure_case,
    test_completion_display_error_retains_known_synthetic_success as known_case,
    test_manual_uncertain_result_warning_keeps_original_review_boundary as uncertain_case,
)


@pytest.fixture(autouse=True)
def no_unhandled_qt_callbacks(monkeypatch):
    errors=[]
    monkeypatch.setattr(sys,'excepthook',lambda kind,value,tb:errors.append(''.join(traceback.format_exception(kind,value,tb))))
    yield
    assert not errors,errors


@pytest.mark.parametrize('failure',['worker','mismatch','recovery-error','stale-recovery'])
def test_failed_or_stale_outcome_retains_source_custody(delivery,failure):
    failure_case(delivery,failure)


def test_known_saved_outcome_survives_display_error(delivery):
    known_case(delivery)


def test_uncertain_manual_outcome_keeps_original_review(delivery):
    uncertain_case(delivery)
