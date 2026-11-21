"""Qualify the synthetic Dataset-to-training journey and exact recovery paths."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from tools.test_evidence import build_test_evidence,claim_output_directory,evidence_identity,file_sha256
from version import VERSION


JOURNEY_CHECK_NAMES=(
    "dataset_search_selection","dataset_matching_pages","canonical_edit_return_draft_package",
    "cancel_and_exact_retry","stale_plan","stale_context","late_cancellation",
    "changed_library","shutdown","review_bounds_10000","review_bounds_20000",
    "refresh_reuse_10000","refresh_reuse_20000","explicit_discard","typed_group_navigation",
)
JOURNEY_NODE_IDS=(
    "tests/test_training_correction_journey_ui.py::test_dataset_search_selection_hands_exact_scope_to_training_review[selected]",
    "tests/test_training_correction_journey_ui.py::test_dataset_search_selection_hands_exact_scope_to_training_review[matching]",
    "tests/test_training_correction_journey_ui.py::test_training_review_corrects_descriptions_returns_and_preserves_exact_draft_scope",
    "tests/test_training_candidate_review_ui.py::test_refresh_cancel_holds_package_and_draft_until_exact_retry",
    "tests/test_training_candidate_review_ui.py::test_obsolete_refresh_delivery_retains_prior_plan_and_hold[plan]",
    "tests/test_training_candidate_review_ui.py::test_obsolete_refresh_delivery_retains_prior_plan_and_hold[context]",
    "tests/test_training_candidate_review_ui.py::test_obsolete_refresh_delivery_retains_prior_plan_and_hold[late_cancel]",
    "tests/test_training_candidate_review_ui.py::test_obsolete_refresh_delivery_retains_prior_plan_and_hold[dataset]",
    "tests/test_training_candidate_review_ui.py::test_obsolete_refresh_delivery_retains_prior_plan_and_hold[shutdown]",
    "tests/test_training_candidate_plan_ui.py::test_large_training_review_search_jump_and_override_keep_frozen_scope[10000]",
    "tests/test_training_candidate_plan_ui.py::test_large_training_review_search_jump_and_override_keep_frozen_scope[20000]",
    "tests/test_training_candidate_refresh.py::test_large_refresh_reuses_untouched_candidates_with_linear_group_lookup[10000]",
    "tests/test_training_candidate_refresh.py::test_large_refresh_reuses_untouched_candidates_with_linear_group_lookup[20000]",
    "tests/test_training_candidate_review_ui.py::test_pending_refresh_close_requires_explicit_discard",
    "tests/test_training_candidate_review_ui.py::test_layer_header_activation_selects_finding_without_opening_an_editor",
)


def test_module_hashes(root=ROOT):
    return {name:file_sha256(root/name) for name in sorted({node.split("::")[0] for node in JOURNEY_NODE_IDS})}


def junit_checks(path):
    expected={node.split("::")[0][:-3].replace("/",".")+"."+node.split("::")[1]:name
              for name,node in zip(JOURNEY_CHECK_NAMES,JOURNEY_NODE_IDS,strict=True)}
    cases={}; errors=[]
    try:
        document=ET.parse(path)
        for case in document.findall(".//testcase"):
            key=case.get("classname","")+"."+case.get("name","")
            if key in cases:errors.append("Duplicate journey test result")
            cases[key]=case
        if set(cases)!=set(expected):errors.append("Journey test inventory does not match exactly")
    except (OSError,ET.ParseError) as exc:
        errors.append(f"Journey test results unavailable: {type(exc).__name__}")
    checks=[]
    for key,name in expected.items():
        case=cases.get(key)
        passed=case is not None and not any(case.find(tag) is not None for tag in ("failure","error","skipped"))
        properties={item.get("name"):item.get("value") for item in case.findall("./properties/property")} if case is not None else {}
        checks.append({"name":name,"status":"passed" if passed else "failed","required":True,
                       "measurement":{"value":passed,"unit":"test_pass","sample_count":1},
                       "limit":{"operator":"equals","value":True,"unit":"test_pass"},
                       "test_node_id":JOURNEY_NODE_IDS[JOURNEY_CHECK_NAMES.index(name)],
                       "test_elapsed_seconds":float(case.get("time",0)) if case is not None else None,
                       "measurements":properties})
    return checks,errors


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    options=parser.parse_args(argv)
    output=claim_output_directory(options.output)
    runner=Path(__file__).resolve()
    evidence=build_test_evidence(ROOT,VERSION,runner)
    modules=test_module_hashes()
    xml_path=output/"journey-tests.xml"
    with (output/"pytest.txt").open("w",encoding="utf-8") as log:
        result=subprocess.run([sys.executable,"-B","-m","pytest","-q",*JOURNEY_NODE_IDS,
                               "-o","junit_family=xunit1",f"--junitxml={xml_path}"],
                              cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,timeout=180)
    checks,errors=junit_checks(xml_path)
    if result.returncode:errors.append("Required journey tests did not all pass")
    if modules!=test_module_hashes() or evidence_identity(evidence)!=evidence_identity(build_test_evidence(ROOT,VERSION,runner)):
        errors.append("Journey inputs changed while testing")
    report={"schema_version":2,"profile_scope":"training_journey",
            "status":"passed" if not errors and all(check["status"]=="passed" for check in checks) else "failed",
            "evidence":evidence,"test_module_sha256":modules,
            "scale":{"source_image_counts":[2,14],"candidate_counts":[10000,20000],"maximum_rows":100,"maximum_previews":1},
            "checks":checks,"errors":errors,
            "limitations":["Two linked synthetic UI legs: real Dataset search/selection/planning, and canonical edit/return/draft/package preview.",
                           "Dialog text inputs and environmental shell callbacks are supplied by the test; image saves, candidate refresh, drafts and package preview use real services.",
                           "Only the named input measurements are UI timings. Test durations include setup and assertions and are not interaction latency.",
                           "Large candidate fixtures are synthetic records, not a 20,000-image disk throughput or human usability study."]}
    path=output/"training-journey.json"
    path.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"status":report["status"],"checks":len(checks),"report":str(path)}))
    return 0 if report["status"]=="passed" else 1


if __name__=="__main__":raise SystemExit(main())
