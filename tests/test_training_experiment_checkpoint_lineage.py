"""Synthetic qualification for TRN-08 checkpoint lineage in the two-run comparison.

Fixtures are hand-built retained-contract dictionaries. No training run, package
store or GUI is exercised; the test pins how recorded lineage is read, rendered
and surfaced as a compared field.
"""
from types import SimpleNamespace
import unittest

import core.training_experiments as experiments
from core.training_experiments import (TrainingExperimentReview, TrainingExperiments,
    checkpoint_lineage, checkpoint_lineage_summary)

BASE = "sha256:" + "a" * 64
OTHER = "sha256:" + "b" * 64
RECEIPT = "c" * 64


def contract(mode, previous, base_id=BASE):
    return {
        "resources": {"base": {"id": base_id, "path": "C:/models/base.safetensors"}},
        "continuation": {"mode": mode, "contract": {"profile": "p"}, "previous": previous},
    }


def configuration(base_id=BASE):
    return {"target": {"base_model_id": base_id},
            "optimization_request": {"seed": 7}}


class LineageReadTest(unittest.TestCase):
    def test_fresh_run_records_no_previous_checkpoint(self):
        lineage = checkpoint_lineage(contract("fresh", None), configuration())
        self.assertEqual(lineage["state"], "fresh")
        self.assertEqual(lineage["base_id"], BASE)
        self.assertEqual((lineage["step"], lineage["epoch"]), (0, 0))
        self.assertIsNone(lineage["checkpoint_receipt_sha256"])
        self.assertEqual(checkpoint_lineage_summary(lineage), "Fresh · base sha256:aaaaaaaaaaaa…")

    def test_resumed_run_reports_exact_previous_checkpoint(self):
        previous = {"checkpoint_receipt_sha256": RECEIPT, "step": 1200, "epoch": 3}
        lineage = checkpoint_lineage(contract("resume", previous), configuration())
        self.assertEqual(lineage["state"], "resume")
        self.assertEqual((lineage["step"], lineage["epoch"]), (1200, 3))
        self.assertEqual(lineage["checkpoint_receipt_sha256"], RECEIPT)
        self.assertEqual(checkpoint_lineage_summary(lineage),
            "Resumed · step 1,200 · epoch 3 · checkpoint sha256:cccccccccccc…")

    def test_absent_lineage_is_missing_not_inferred(self):
        lineage = checkpoint_lineage({"resources": {"base": {"id": BASE}}}, configuration())
        self.assertEqual(lineage["state"], "missing")
        self.assertEqual(checkpoint_lineage_summary(lineage), "Not recorded")

    def test_non_contract_value_is_missing(self):
        self.assertEqual(checkpoint_lineage(None, configuration())["state"], "missing")

    def test_conflicting_base_identity_is_ambiguous(self):
        lineage = checkpoint_lineage(contract("fresh", None), configuration(OTHER))
        self.assertEqual(lineage["state"], "ambiguous")
        self.assertIn("conflicts", checkpoint_lineage_summary(lineage))

    def test_fresh_with_previous_checkpoint_is_ambiguous(self):
        previous = {"checkpoint_receipt_sha256": RECEIPT, "step": 5, "epoch": 1}
        self.assertEqual(checkpoint_lineage(contract("fresh", previous), configuration())["state"],
            "ambiguous")

    def test_incomplete_resume_record_is_ambiguous(self):
        previous = {"checkpoint_receipt_sha256": "short", "step": 5, "epoch": 1}
        self.assertEqual(checkpoint_lineage(contract("resume", previous), configuration())["state"],
            "ambiguous")

    def test_unknown_mode_is_ambiguous(self):
        self.assertEqual(checkpoint_lineage(contract("hybrid", None), configuration())["state"],
            "ambiguous")


class _Index:
    def snapshot(self):
        return (), 7


class _Service(TrainingExperiments):
    def __init__(self, reviews):
        self.index = _Index()
        self._pending = list(reviews)

    def review(self, run_id, expected_revision, *, should_cancel=None):
        return self._pending.pop(0)


def review(value, configuration):
    return TrainingExperimentReview(
        SimpleNamespace(record=SimpleNamespace(run_id="run"), plan=None, value=value),
        {"goal": "g"}, configuration, "f" * 64,
        checkpoint_lineage(value, configuration))


class ComparisonWiringTest(unittest.TestCase):
    def setUp(self):
        self._saved_outcome = experiments._outcome
        experiments._outcome = lambda review_value, should_cancel=None: SimpleNamespace(
            indexed_phase="completed", process_state="exited", exit_code=0,
            trial_status="none")

    def tearDown(self):
        experiments._outcome = self._saved_outcome

    def test_fresh_versus_resumed_is_a_reported_difference(self):
        fresh = review(contract("fresh", None), configuration())
        previous = {"checkpoint_receipt_sha256": RECEIPT, "step": 1200, "epoch": 3}
        resumed = review(contract("resume", previous), configuration())
        comparison = _Service([fresh, resumed]).compare(("a", "b"), 7)
        self.assertIn("Checkpoint lineage", comparison.differences)

    def test_identical_lineage_is_not_a_difference(self):
        first = review(contract("fresh", None), configuration())
        second = review(contract("fresh", None), configuration())
        comparison = _Service([first, second]).compare(("a", "b"), 7)
        self.assertNotIn("Checkpoint lineage", comparison.differences)


if __name__ == "__main__":
    unittest.main()
