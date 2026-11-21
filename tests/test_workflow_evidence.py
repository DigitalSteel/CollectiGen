from __future__ import annotations

import ast
import json
from pathlib import Path
from copy import deepcopy
from queue import Empty, SimpleQueue
import runpy
from threading import Thread
import time
import xml.etree.ElementTree as ET

import pytest

from tools.test_evidence import build_test_evidence
from tools.workflow_evidence import (
    ROOT,SCOPE_SPECS,ScopeSpec,_declared_names,_focused_visual_inventory,
    _full_visual,_full_visual_inventory,_navigation_check_names,
    _private_maintainer_available,compose_workflow_evidence,main,
)


def _visual_wait_helper(*, clock=time):
    """Load only the polling helper, without importing the visual runner."""
    runner=ROOT/"qt_visual_test.py"
    tree=ast.parse(runner.read_text(encoding="utf-8"),filename=str(runner))
    helper=next(
        node for node in tree.body
        if isinstance(node,ast.FunctionDef)
        and node.name=="wait_for_dataset_inspection"
    )
    namespace={"time":clock,"json":json}
    exec(compile(ast.fix_missing_locations(ast.Module(
        body=[helper],type_ignores=[]
    )),str(runner),"exec"),namespace)
    return namespace["wait_for_dataset_inspection"],helper


class _InspectionDataset:
    def __init__(self,state):
        self.state=dict(state)

    def inspection_background_state(self):
        return dict(self.state)


class _QueuedEventPump:
    def __init__(self):
        self.pending=SimpleQueue()
        self.process_events_calls=0

    def processEvents(self):
        self.process_events_calls+=1
        while True:
            try:
                self.pending.get_nowait()()
            except Empty:
                return


class _SyntheticClock:
    def __init__(self):
        self.now=0.0
        self.sleeps=[]

    def perf_counter(self):
        return self.now

    def sleep(self,seconds):
        self.sleeps.append(seconds)
        self.now+=seconds


def _fixture(tmp_path: Path):
    for relative in (
        "qt_visual_test.py","tools/Profile-QtNavigation.py",
        "tools/Profile-LargeLibrary.py","tools/workflow_evidence.py",
        "tools/test_evidence.py","core/source.py",
    ):
        path=tmp_path/relative; path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(f"# {relative}\n",encoding="utf-8")
    specs={
        "full_visual":ScopeSpec("qt_visual_test.py",2,lambda _report,_runner:[]),
        "navigation":ScopeSpec("tools/Profile-QtNavigation.py",2,lambda _report,_runner:[]),
    }
    reports={}
    for scope,spec in specs.items():
        reports[scope]={
            "schema_version":2,"status":"passed",
            "evidence":build_test_evidence(tmp_path,"test",tmp_path/spec.runner),
        }
        reports[scope]["evidence"]["git_head"]="fixture-head"
    return specs,reports


def _compose(tmp_path,specs,reports,required=None):
    return compose_workflow_evidence(
        root=tmp_path,milestone="private-alpha",
        required_scopes=required or list(specs),reports=reports,
        application_version="test",scope_specs=specs,
    )


def test_composition_accepts_independent_current_runner_identities(tmp_path):
    specs,reports=_fixture(tmp_path)

    result=_compose(tmp_path,specs,reports)

    assert result["status"]=="passed"
    assert reports["full_visual"]["evidence"]["runner_sha256"] != reports["navigation"]["evidence"]["runner_sha256"]
    assert len(result["scope_results"]["full_visual"]["content_sha256"])==64
    assert result["scope_results"]["full_visual"]["evidence"]["application_version"]=="test"


def test_missing_or_failed_required_scope_cannot_pass(tmp_path):
    specs,reports=_fixture(tmp_path)
    missing=dict(reports); missing.pop("navigation")
    failed={name:dict(report) for name,report in reports.items()}
    failed["navigation"]["status"]="failed"

    assert _compose(tmp_path,specs,missing)["status"]=="failed"
    assert _compose(tmp_path,specs,failed)["status"]=="failed"


def test_stale_relevant_source_cannot_pass(tmp_path):
    specs,reports=_fixture(tmp_path)
    (tmp_path/"core/source.py").write_text("# changed\n",encoding="utf-8")

    result=_compose(tmp_path,specs,reports)

    assert result["status"]=="failed"
    assert any("stale source_fingerprint" in error for error in result["errors"])


def test_runtime_dependency_identity_mismatch_cannot_pass(tmp_path):
    specs,reports=_fixture(tmp_path)
    reports["navigation"]["evidence"]["environment_identity"]={
        **reports["navigation"]["evidence"]["environment_identity"],
        "dependencies":{"PySide6":"stale","Pillow":"stale"},
    }

    result=_compose(tmp_path,specs,reports)

    assert result["status"]=="failed"
    assert any("stale environment_identity" in error for error in result["errors"])


def test_unsupported_report_or_evidence_schema_cannot_pass(tmp_path):
    specs,reports=_fixture(tmp_path)
    reports["full_visual"]["schema_version"]=99
    reports["navigation"]["evidence"]["evidence_schema_version"]=99

    result=_compose(tmp_path,specs,reports)

    assert result["status"]=="failed"
    assert any("unsupported report schema" in error for error in result["errors"])
    assert any("unsupported evidence schema" in error for error in result["errors"])


def test_docs_only_git_change_does_not_invalidate_source_evidence(tmp_path):
    specs,reports=_fixture(tmp_path)
    for report in reports.values():
        report["evidence"]["git_head"]="documentation-only-new-head"
    docs=tmp_path/"docs/ROADMAP.md"; docs.parent.mkdir(parents=True)
    docs.write_text("documentation changed\n",encoding="utf-8")

    result=_compose(tmp_path,specs,reports)

    assert result["status"]=="passed"


def test_cli_returns_nonzero_and_writes_failed_missing_scope_report(tmp_path):
    output=tmp_path/"composition.json"

    return_code=main([
        "--milestone","private-alpha","--required-scope","full_visual",
        "--output-json",str(output),
    ])

    assert return_code==1
    assert '"status": "failed"' in output.read_text(encoding="utf-8")


def test_production_visual_validators_require_exact_runner_inventory_and_fields():
    runner=ROOT/"qt_visual_test.py"
    available=_private_maintainer_available(ROOT)
    private_views=list(_declared_names(runner,"PRIVATE_MAINTAINER_VIEWS"))
    full_names=_full_visual_inventory(runner,False)
    full={
        "scope":"full","extended":False,"issue_count":0,
        "missing_views":[],"unexpected_views":[],
        "expected_screens":list(full_names),
        "test_capabilities":{"private_maintainer_promotion":available},
        "omitted_private_maintainer_views":[] if available else private_views,
        "screens":[{"name":name,"issues":[]} for name in full_names],
    }
    assert SCOPE_SPECS["full_visual"].validate(full,runner)==[]

    truncated=dict(full); truncated.pop("missing_views")
    truncated["screens"]=full["screens"][:1]
    errors=SCOPE_SPECS["full_visual"].validate(truncated,runner)
    assert "missing_views is not a list" in errors
    assert any("inventory" in error for error in errors)

    training_names=_focused_visual_inventory(runner,"training_candidate_plan")
    training={
        "scope":"training_candidate_plan","issue_count":0,
        "requested_screens":list(training_names),
        "test_capabilities":{"private_maintainer_promotion":available},
        "omitted_private_maintainer_views":[] if available else private_views,
        "screens":[{"name":name,"issues":[]} for name in training_names],
    }
    assert SCOPE_SPECS["training_candidate"].validate(training,runner)==[]
    training["screens"].append({"name":training_names[0],"issues":[]})
    assert any("unique" in error for error in SCOPE_SPECS["training_candidate"].validate(training,runner))


def test_public_export_visual_contract_omits_only_declared_private_view(tmp_path):
    runner=tmp_path/"qt_visual_test.py"
    runner.write_bytes((ROOT/"qt_visual_test.py").read_bytes())
    expected=_full_visual_inventory(runner,False)
    training=_focused_visual_inventory(runner,"training_candidate_plan")
    private_views=list(_declared_names(runner,"PRIVATE_MAINTAINER_VIEWS"))
    assert len(expected)==194
    assert len(training)==43
    assert not _private_maintainer_available(tmp_path)
    report={
        "scope":"full","extended":False,"issue_count":0,
        "missing_views":[],"unexpected_views":[],"expected_screens":list(expected),
        "test_capabilities":{"private_maintainer_promotion":False},
        "omitted_private_maintainer_views":private_views,
        "screens":[{"name":name,"issues":[]} for name in expected],
    }
    assert _full_visual(report,runner)==[]

    report["screens"]=[report["screens"][0]]
    assert any("inventory" in error for error in _full_visual(report,runner))


def test_current_runner_inventory_contains_194_full_and_43_training_and_5_impact():
    runner=ROOT/"qt_visual_test.py"

    full=_full_visual_inventory(runner,False)
    assert len(full)==194
    assert {"1080p_generate","1080p_training"}.issubset(full)
    extended=_full_visual_inventory(runner,True)
    assert len(extended)==212
    assert {"1440p_or_scaled_4k_generate","4k_native_training"}.issubset(extended)
    assert len(_focused_visual_inventory(runner,"training_candidate_plan"))==43
    assert len(_focused_visual_inventory(runner,"preparation_impact"))==5


def test_full_visual_inventory_rejects_nonliteral_or_ambiguous_workspace_names(tmp_path):
    source=(ROOT/"qt_visual_test.py").read_text(encoding="utf-8")
    declaration='    workspace_names=("dashboard"'
    assert declaration in source
    runner=tmp_path/"qt_visual_test.py"

    runner.write_text(source.replace(declaration,
                                     '    workspace_names=unknown + ("dashboard"',1),
                      encoding="utf-8")
    with pytest.raises(ValueError):
        _full_visual_inventory(runner,False)

    runner.write_text(source.replace(declaration,
                                     '    workspace_names=("other",)\n'+declaration,1),
                      encoding="utf-8")
    with pytest.raises(ValueError,match="ambiguous"):
        _full_visual_inventory(runner,False)


def test_dataset_inspection_wait_yields_python_and_delivers_background_result():
    from PySide6.QtCore import QObject,Signal,Slot
    from PySide6.QtWidgets import QApplication

    wait,_helper=_visual_wait_helper()
    app=QApplication.instance() or QApplication([])
    path="synthetic/selected.png"
    dataset=_InspectionDataset({
        "state":"details_running","details_path":"","error":"",
    })

    class Delivery(QObject):
        ready=Signal(str)

    class Receiver(QObject):
        @Slot(str)
        def accept(self,value):
            dataset.state.update({"state":"ready","details_path":value})

    delivery=Delivery()
    receiver=Receiver()
    delivery.ready.connect(receiver.accept)

    def complete_in_background():
        for _ in range(32):
            (ROOT/"version.py").exists()
        delivery.ready.emit(path)

    worker=Thread(target=complete_in_background)
    worker.start()
    try:
        wait(app,dataset,path,"Synthetic details",timeout=1.0)
    finally:
        worker.join(timeout=1)

    assert not worker.is_alive()
    assert dataset.inspection_background_state()["details_path"]==path


@pytest.mark.parametrize("state",[
    {"state":"failed","details_path":"","error":"controlled failure"},
    {"state":"details_running","details_path":"","error":""},
    {"state":"ready","details_path":"synthetic/other.png","error":""},
])
def test_dataset_inspection_wait_preserves_failed_stalled_and_wrong_path_diagnostics(state):
    clock=_SyntheticClock()
    wait,_helper=_visual_wait_helper(clock=clock)
    app=_QueuedEventPump()
    dataset=_InspectionDataset(state)

    with pytest.raises(RuntimeError) as raised:
        wait(app,dataset,"synthetic/selected.png","Synthetic details",timeout=.03)

    message=str(raised.value)
    assert message.startswith("Synthetic details did not complete within 0.0s.")
    reported=json.loads(message.split("Background state: ",1)[1])
    assert reported==state
    if state["state"]!="failed":
        assert clock.sleeps and set(clock.sleeps)=={.01}
        assert app.process_events_calls>=2
    else:
        assert clock.sleeps==[]
        assert app.process_events_calls==0


def test_training_journey_rejects_missing_failed_stale_or_over_budget_evidence(tmp_path):
    runner=ROOT/"tools/Profile-TrainingJourney.py"
    module=runpy.run_path(str(runner))
    suite=ET.Element("testsuite")
    for node in module["JOURNEY_NODE_IDS"]:
        path,name=node.split("::")
        case=ET.SubElement(suite,"testcase",classname=path[:-3].replace("/","."),name=name,time="0.1")
        properties=ET.SubElement(case,"properties")
        ET.SubElement(properties,"property",name="search_to_usable_ms",value="200")
        ET.SubElement(properties,"property",name="input_to_progress_ms",value="10")
    xml=tmp_path/"results.xml"; ET.ElementTree(suite).write(xml)
    checks,errors=module["junit_checks"](xml)
    assert not errors and all(check["status"]=="passed" for check in checks)
    report={"profile_scope":"training_journey","checks":checks,
            "scale":{"source_image_counts":[2,14],"candidate_counts":[10000,20000],"maximum_rows":100,"maximum_previews":1},
            "test_module_sha256":module["test_module_hashes"]()}
    validate=SCOPE_SPECS["training_journey"].validate
    assert validate(report,runner)==[]
    for kind in ("missing","failed","stale","budget","nan"):
        broken=deepcopy(report)
        if kind=="missing":broken["checks"].pop()
        elif kind=="failed":broken["checks"][0]["status"]="failed"
        elif kind=="stale":broken["test_module_sha256"]={}
        else:broken["checks"][0]["measurements"]["search_to_usable_ms"]="1000" if kind=="budget" else "nan"
        assert validate(broken,runner),kind
    ET.SubElement(suite[0],"skipped")
    ET.ElementTree(suite).write(xml)
    assert module["junit_checks"](xml)[0][0]["status"]=="failed"
    suite.append(deepcopy(suite[0])); ET.ElementTree(suite).write(xml)
    assert module["junit_checks"](xml)[1]


def test_production_navigation_validator_requires_exact_boolean_check_names():
    runner=ROOT/"tools/Profile-QtNavigation.py"
    names=_navigation_check_names(runner)
    report={"checks":{name:True for name in names}}

    assert SCOPE_SPECS["navigation"].validate(report,runner)==[]
    report["checks"].pop(names[0])
    report["checks"]["invented_pass"]=True

    assert any("exactly match" in error for error in SCOPE_SPECS["navigation"].validate(report,runner))


def _profile_check(name: str,required: bool,scale: dict):
    return {
        "name":name,"required":required,
        "status":"passed" if required else "not_measured",
        "measurement":{"value":0,"unit":"count","sample_count":1},
        "limit":{"operator":"==","value":0,"unit":"count"} if required else None,
        "scale":scale,"environment":{"fixture":"synthetic"},
    }


def test_production_large_validator_rejects_arbitrary_nonrequired_and_malformed_checks():
    runner=ROOT/"tools/Profile-LargeLibrary.py"
    expected=_declared_names(runner,"LARGE_SCALE_CHECK_NAMES")
    required=set(_declared_names(runner,"LARGE_SCALE_REQUIRED_CHECK_NAMES"))
    scale={"images":10_000,"tags":20_000,"review_tasks":10_000}
    report={
        "profile_scope":"large_scale","qa_gate":True,"scale":scale,
        "checks":[_profile_check(name,name in required,scale) for name in expected],
    }
    assert SCOPE_SPECS["large_scale"].validate(report,runner)==[]

    report["checks"]=[{"name":"invented","required":False,"status":"passed"}]
    errors=SCOPE_SPECS["large_scale"].validate(report,runner)
    assert any("exactly match" in error for error in errors)
    assert any("invalid measurement" in error for error in errors)

    report["checks"]=["malformed"]
    assert "check 0 is not an object" in SCOPE_SPECS["large_scale"].validate(report,runner)


def test_production_aut04_validator_requires_its_exact_mandatory_checks():
    runner=ROOT/"tools/Profile-LargeLibrary.py"
    expected=_declared_names(runner,"AUT04_CHECK_NAMES")
    required=set(_declared_names(runner,"AUT04_REQUIRED_CHECK_NAMES"))
    scale={"images":10_000}
    report={
        "profile_scope":"aut04","scale":scale,
        "checks":[_profile_check(name,name in required,scale) for name in expected],
    }

    assert SCOPE_SPECS["aut04"].validate(report,runner)==[]
    report["checks"][0]["required"]=False
    assert any("invalid required state" in error for error in SCOPE_SPECS["aut04"].validate(report,runner))
