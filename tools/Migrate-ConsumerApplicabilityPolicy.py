#!/usr/bin/env python3
"""Preview, apply, or verify KM-06 shipped consumer-policy authority."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.consumer_policies import (  # noqa: E402
    ConsumerPolicyStore,
    apply_consumer_policy_migration,
    build_consumer_policy_migration_plan,
    recover_interrupted_consumer_policy_writes,
)


def _plan():
    return build_consumer_policy_migration_plan(
        matrix_path=ROOT / "tools" / "km05-consumer-applicability-matrix.json",
        identity_review_path=(
            ROOT
            / "tools"
            / "tag-identity-reviews"
            / "km04_identity_reconciliation_001.json"
        ),
        defaults_dir=ROOT / "data" / "defaults",
        target_path=ROOT / "data" / "defaults" / "consumer_policies.json",
        user_path=ROOT / "data" / "user" / "consumer_policies.json",
    )


def _summary(plan) -> str:
    return (
        f"{plan.default_count:,} relationship-kind decisions, "
        f"{plan.compatibility_subject_count:,} exact compatibility subjects, "
        f"{len(plan.payload.get('policies', ())):,} total policy records"
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Compile the accepted KM-05 matrix into the reviewed KM-06 "
            "consumer-policy registry."
        )
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preview", action="store_true")
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--apply", action="store_true")
    parser.add_argument(
        "--expected-plan-fingerprint",
        default="",
        help="Required with --apply; copy the exact value from --preview.",
    )
    options = parser.parse_args()
    backup_root=ROOT / "logs" / "consumer-policy-migration-backups"
    recovered=recover_interrupted_consumer_policy_writes(
        backup_root,
        allowed_targets=(ROOT/"data"/"defaults"/"consumer_policies.json",),
    )
    if recovered:
        print(
            f"Recovered {len(recovered):,} interrupted consumer-policy "
            "migration transaction(s) before continuing."
        )
    plan = _plan()
    summary = _summary(plan)
    if options.preview:
        print(f"KM-06 policy migration preview: {summary}.")
        print(f"Plan fingerprint: {plan.plan_fingerprint}")
        print(f"Target: {plan.target_path}")
        return 0
    if options.check:
        if not plan.target_path.is_file():
            print("Shipped consumer-policy authority is missing.")
            return 1
        current = ConsumerPolicyStore(
            plan.target_path, expected_layer="default"
        ).payload()
        if current != plan.payload:
            print("Shipped consumer-policy authority has drifted from KM-05 evidence.")
            return 1
        print(f"Shipped KM-06 consumer-policy authority is current: {summary}.")
        return 0
    if not options.expected_plan_fingerprint:
        parser.error("--apply requires --expected-plan-fingerprint from --preview")
    manifest = apply_consumer_policy_migration(
        plan,
        expected_plan_fingerprint=options.expected_plan_fingerprint,
        backup_root=backup_root,
    )
    saved = json.loads(plan.target_path.read_text(encoding="utf-8"))
    if saved != plan.payload:
        raise RuntimeError("Consumer-policy migration failed exact read-back verification.")
    print(f"Saved and verified {summary}. Recovery manifest: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
