from __future__ import annotations

import argparse
import ast
import hashlib
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping


ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0,str(ROOT))

from tools.test_evidence import (  # noqa: E402
    EVIDENCE_SCHEMA_VERSION, build_test_evidence,
)
from version import VERSION  # noqa: E402


COMPOSITION_SCHEMA_VERSION=1


@dataclass(frozen=True)
class ScopeSpec:
    runner: str
    report_schema: int
    validate: Callable[[dict,Path], list[str]]


def _parse_runner(path: Path) -> ast.AST:
    return ast.parse(path.read_text(encoding="utf-8"),filename=str(path))


def _assigned_report_key(statement: ast.stmt,key: str):
    if not isinstance(statement,(ast.Assign,ast.AnnAssign)):
        return None
    targets=statement.targets if isinstance(statement,ast.Assign) else [statement.target]
    value=statement.value
    for target in targets:
        if (isinstance(target,ast.Subscript) and isinstance(target.value,ast.Name)
                and target.value.id=="report"):
            try:
                if ast.literal_eval(target.slice)==key: return value
            except (ValueError,TypeError):
                pass
    return None


def _literal_strings(node: ast.AST) -> tuple[str,...]:
    value=ast.literal_eval(node)
    if not isinstance(value,(tuple,list,set)) or not value or not all(
        isinstance(item,str) and item for item in value
    ):
        raise ValueError("runner inventory is not a nonempty literal string collection")
    return tuple(value)


def _focused_visual_inventory(runner: Path,scope: str) -> tuple[str,...]:
    tree=_parse_runner(runner)
    for node in ast.walk(tree):
        if not isinstance(node,ast.If): continue
        declared_scope=requested=None
        for statement in node.body:
            scope_node=_assigned_report_key(statement,"scope")
            requested_node=_assigned_report_key(statement,"requested_screens")
            if scope_node is not None:
                try: declared_scope=ast.literal_eval(scope_node)
                except (ValueError,TypeError): pass
            if requested_node is not None: requested=requested_node
        if declared_scope==scope and requested is not None:
            return _literal_strings(requested)
    raise ValueError(f"runner does not declare requested screens for {scope}")


def _full_visual_inventory(runner: Path,extended: bool) -> tuple[str,...]:
    tree=_parse_runner(runner); names=set(); roles=None
    profiles=extended_profiles=None
    main_functions=[node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=="main"]
    if len(main_functions)!=1:
        raise ValueError("runner main function is missing or ambiguous")
    workspace_stores=[node for node in ast.walk(main_functions[0])
                      if isinstance(node,ast.Name) and node.id=="workspace_names"
                      and isinstance(node.ctx,ast.Store)]
    workspace_assignments=[node for node in ast.walk(main_functions[0])
                           if isinstance(node,ast.Assign)
                           and any(isinstance(target,ast.Name) and target.id=="workspace_names"
                                   for target in node.targets)]
    if len(workspace_stores)!=1 or len(workspace_assignments)!=1:
        raise ValueError("runner workspace names are missing or ambiguous")
    workspace_roles=_literal_strings(workspace_assignments[0].value)
    for node in ast.walk(tree):
        if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute):
            if isinstance(node.func.value,ast.Name) and node.func.value.id=="expected_names":
                if node.func.attr=="add" and len(node.args)==1:
                    value=ast.literal_eval(node.args[0])
                    if isinstance(value,str): names.add(value)
                elif node.func.attr=="update" and len(node.args)==1:
                    names.update(_literal_strings(node.args[0]))
        if isinstance(node,ast.Assign) and any(
            isinstance(target,ast.Name) and target.id=="expected_names"
            for target in node.targets
        ) and isinstance(node.value,ast.SetComp):
            for generator in node.value.generators:
                source=generator.iter
                if isinstance(source,ast.Call) and isinstance(source.func,ast.Name) and source.func.id=="enumerate":
                    roles=_literal_strings(source.args[0])
                elif isinstance(generator.target,ast.Name) and generator.target.id=="name":
                    if not isinstance(source,ast.Name) or source.id!="workspace_names":
                        raise ValueError("runner workspace inventory has an unexpected source")
                    roles=workspace_roles
        if isinstance(node,ast.Assign) and any(
            isinstance(target,ast.Name) and target.id=="profiles" for target in node.targets
        ):
            try: declared=ast.literal_eval(node.value)
            except (ValueError,TypeError): declared=None
            if (isinstance(declared,tuple) and declared and all(
                    isinstance(item,tuple) and len(item)==3 and isinstance(item[0],str)
                    for item in declared)):
                profiles=tuple(item[0] for item in declared)
        if (isinstance(node,ast.AugAssign) and isinstance(node.target,ast.Name)
                and node.target.id=="profiles"):
            try: declared=ast.literal_eval(node.value)
            except (ValueError,TypeError): declared=None
            if (isinstance(declared,tuple) and declared and all(
                    isinstance(item,tuple) and len(item)==3 and isinstance(item[0],str)
                    for item in declared)):
                extended_profiles=tuple(item[0] for item in declared)
    if not roles or not names or not profiles or (extended and not extended_profiles):
        raise ValueError("runner full visual inventory could not be derived")
    if extended: profiles+=extended_profiles
    names.update(f"{profile}_{role}" for profile in profiles for role in roles)
    if not _private_maintainer_available(runner.parent):
        names.difference_update(_declared_names(runner,"PRIVATE_MAINTAINER_VIEWS"))
    return tuple(sorted(names))


def _validate_screens(report: dict,expected: tuple[str,...]) -> list[str]:
    screens=report.get("screens"); errors=[]
    if not isinstance(screens,list): return ["screens is not a list"]
    names=[]
    for index,screen in enumerate(screens):
        if not isinstance(screen,dict):
            errors.append(f"screen {index} is not an object"); continue
        name=screen.get("name")
        if not isinstance(name,str) or not name:
            errors.append(f"screen {index} has no valid name")
        else: names.append(name)
        if not isinstance(screen.get("issues"),list):
            errors.append(f"screen {index} issues is not a list")
        elif screen["issues"]:
            errors.append(f"screen {index} contains layout issues")
    if len(names)!=len(set(names)): errors.append("screen names are not unique")
    if set(names)!=set(expected) or len(names)!=len(expected):
        errors.append("screen inventory does not exactly match the runner declaration")
    return errors


def _private_maintainer_available(root: Path) -> bool:
    return (
        (root/"core/knowledge_promotion.py").is_file()
        and (root/"qt_app/knowledge_promotion_dialog.py").is_file()
    )


def _validate_visual_capability(report: dict,runner: Path) -> list[str]:
    try: private_views=_declared_names(runner,"PRIVATE_MAINTAINER_VIEWS")
    except (OSError,SyntaxError,ValueError) as exc:
        return [f"private view declaration unavailable: {exc}"]
    available=_private_maintainer_available(runner.parent)
    capabilities=report.get("test_capabilities")
    errors=[]
    if not isinstance(capabilities,dict) or capabilities.get(
        "private_maintainer_promotion"
    ) is not available:
        errors.append("private maintainer capability does not match source availability")
    expected_omitted=[] if available else list(private_views)
    if report.get("omitted_private_maintainer_views")!=expected_omitted:
        errors.append("omitted private maintainer views do not match source availability")
    return errors


def _full_visual(report: dict,runner: Path) -> list[str]:
    errors=[]
    try: expected=_full_visual_inventory(runner,report.get("extended") is True)
    except (OSError,SyntaxError,ValueError) as exc:
        return [f"runner inventory unavailable: {exc}"]
    if report.get("scope")!="full": errors.append("scope is not full")
    for key in ("missing_views","unexpected_views"):
        if not isinstance(report.get(key),list): errors.append(f"{key} is not a list")
        elif report[key]: errors.append(f"{key} is not empty")
    if type(report.get("issue_count")) is not int or report["issue_count"]!=0:
        errors.append("issue_count is not integer zero")
    if report.get("expected_screens")!=list(expected):
        errors.append("expected_screens does not exactly match the runner declaration")
    return errors+_validate_visual_capability(report,runner)+_validate_screens(report,expected)


def _training_candidate(report: dict,runner: Path) -> list[str]:
    errors=[]
    try: expected=_focused_visual_inventory(runner,"training_candidate_plan")
    except (OSError,SyntaxError,ValueError) as exc:
        return [f"runner inventory unavailable: {exc}"]
    if report.get("scope")!="training_candidate_plan":
        errors.append("scope is not training_candidate_plan")
    requested=report.get("requested_screens")
    if not isinstance(requested,list) or tuple(requested)!=expected:
        errors.append("requested_screens does not exactly match the runner declaration")
    if type(report.get("issue_count")) is not int or report["issue_count"]!=0:
        errors.append("issue_count is not integer zero")
    return errors+_validate_visual_capability(report,runner)+_validate_screens(report,expected)


def _declared_names(runner: Path,name: str) -> tuple[str,...]:
    tree=_parse_runner(runner)
    for node in ast.walk(tree):
        if isinstance(node,(ast.Assign,ast.AnnAssign)):
            targets=node.targets if isinstance(node,ast.Assign) else [node.target]
            if any(isinstance(target,ast.Name) and target.id==name for target in targets):
                return _literal_strings(node.value)
    raise ValueError(f"runner does not declare {name}")


def _navigation_check_names(runner: Path) -> tuple[str,...]:
    tree=_parse_runner(runner); candidates=[]
    for node in ast.walk(tree):
        if not isinstance(node,ast.Assign) or not any(
            isinstance(target,ast.Name) and target.id=="checks" for target in node.targets
        ) or not isinstance(node.value,ast.Dict): continue
        keys=[]
        for key in node.value.keys:
            try: value=ast.literal_eval(key)
            except (ValueError,TypeError): break
            if not isinstance(value,str): break
            keys.append(value)
        else:
            if keys: candidates.append(tuple(keys))
    if not candidates: raise ValueError("runner does not declare navigation checks")
    return max(candidates,key=len)


def _navigation(report: dict,runner: Path) -> list[str]:
    try: expected=_navigation_check_names(runner)
    except (OSError,SyntaxError,ValueError) as exc:
        return [f"runner checks unavailable: {exc}"]
    checks=report.get("checks")
    if not isinstance(checks,dict): return ["navigation checks is not an object"]
    errors=[]
    if set(checks)!=set(expected) or len(checks)!=len(expected):
        errors.append("navigation check names do not exactly match the runner declaration")
    invalid=[str(name) for name,value in checks.items() if type(value) is not bool or value is not True]
    if invalid: errors.append("navigation checks are not boolean true: "+", ".join(sorted(invalid)))
    return errors


def _structured_checks(report: dict,runner: Path,prefix: str) -> list[str]:
    try:
        expected=_declared_names(runner,f"{prefix}_CHECK_NAMES")
        required=set(_declared_names(runner,f"{prefix}_REQUIRED_CHECK_NAMES"))
    except (OSError,SyntaxError,ValueError) as exc:
        return [f"runner checks unavailable: {exc}"]
    checks=report.get("checks")
    if not isinstance(checks,list) or not checks:
        return ["structured profiler checks is not a nonempty list"]
    errors=[]; names=[]
    for index,check in enumerate(checks):
        if not isinstance(check,dict):
            errors.append(f"check {index} is not an object"); continue
        name=check.get("name")
        if not isinstance(name,str) or not name:
            errors.append(f"check {index} has no valid name"); continue
        names.append(name); is_required=name in required
        if type(check.get("required")) is not bool or check["required"]!=is_required:
            errors.append(f"{name} has invalid required state")
        status=check.get("status")
        if status not in {"passed","failed","not_measured","not_applicable"}:
            errors.append(f"{name} has invalid status")
        elif is_required and status!="passed":
            errors.append(f"{name} required status is not passed")
        measurement=check.get("measurement")
        if (not isinstance(measurement,dict) or "value" not in measurement
                or not isinstance(measurement.get("unit"),str) or not measurement.get("unit")):
            errors.append(f"{name} has invalid measurement")
        elif type(measurement.get("sample_count")) is not int or measurement["sample_count"]<1:
            errors.append(f"{name} has invalid sample_count")
        limit=check.get("limit")
        if is_required and (not isinstance(limit,dict) or not isinstance(limit.get("operator"),str)
                            or not isinstance(limit.get("unit"),str) or "value" not in limit):
            errors.append(f"{name} has invalid required limit")
        if check.get("scale")!=report.get("scale"): errors.append(f"{name} has invalid scale")
        environment=check.get("environment")
        if not isinstance(environment,dict) or not environment:
            errors.append(f"{name} has invalid environment")
        if not is_required and status=="failed":
            errors.append(f"{name} optional status is failed")
    if len(names)!=len(set(names)): errors.append("profiler check names are not unique")
    if set(names)!=set(expected) or len(names)!=len(expected):
        errors.append("profiler check names do not exactly match the runner declaration")
    return errors


def _large_scale(report: dict,runner: Path) -> list[str]:
    errors=[]
    if report.get("profile_scope")!="large_scale" or report.get("qa_gate") is not True:
        errors.append("report is not the QA large-scale scope")
    expected={"images":10_000,"tags":20_000,"review_tasks":10_000}
    if report.get("scale")!=expected: errors.append("large-scale counts are not exact")
    return errors+_structured_checks(report,runner,"LARGE_SCALE")


def _aut04(report: dict,runner: Path) -> list[str]:
    errors=[]
    if report.get("profile_scope")!="aut04": errors.append("report is not AUT-04 scope")
    scale=report.get("scale")
    if not isinstance(scale,dict) or scale.get("images")!=10_000:
        errors.append("AUT-04 scope is not exactly 10,000 images")
    return errors+_structured_checks(report,runner,"AUT04")


def _training_journey(report: dict,runner: Path) -> list[str]:
    errors=[]
    names=_declared_names(runner,"JOURNEY_CHECK_NAMES")
    nodes=_declared_names(runner,"JOURNEY_NODE_IDS")
    if report.get("profile_scope")!="training_journey":errors.append("wrong training journey scope")
    if report.get("scale")!={"source_image_counts":[2,14],"candidate_counts":[10000,20000],"maximum_rows":100,"maximum_previews":1}:
        errors.append("training journey scale is not exact")
    checks=report.get("checks")
    if not isinstance(checks,list):return errors+["training journey checks are missing"]
    if [check.get("name") for check in checks if isinstance(check,dict)]!=list(names):
        errors.append("training journey checks do not match the declared inventory")
    for check,name,node in zip(checks,names,nodes):
        if not isinstance(check,dict) or check.get("status")!="passed" or check.get("test_node_id")!=node:
            errors.append(f"{name} did not pass its declared test")
        elif (check.get("required") is not True
              or check.get("measurement")!={"value":True,"unit":"test_pass","sample_count":1}
              or check.get("limit")!={"operator":"equals","value":True,"unit":"test_pass"}):
            errors.append(f"{name} has invalid acceptance evidence")
    root=runner.resolve().parents[1]
    modules={node.split("::")[0] for node in nodes}
    expected={name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in modules}
    if report.get("test_module_sha256")!=expected:errors.append("training journey test modules are stale")
    by_name={check["name"]:check for check in checks if isinstance(check,dict) and isinstance(check.get("name"),str)}
    for name,key,limit in (("dataset_search_selection","search_to_usable_ms",1000),
                           ("dataset_matching_pages","search_to_usable_ms",1000),
                           ("canonical_edit_return_draft_package","input_to_progress_ms",250)):
        try:value=float(by_name[name]["measurements"][key])
        except (KeyError,TypeError,ValueError):value=float("nan")
        if not math.isfinite(value) or not 0<=value<limit:errors.append(f"{key} is missing or exceeds its budget")
    return errors


SCOPE_SPECS: Mapping[str,ScopeSpec]={
    "full_visual":ScopeSpec("qt_visual_test.py",2,_full_visual),
    "training_candidate":ScopeSpec("qt_visual_test.py",2,_training_candidate),
    "navigation":ScopeSpec("tools/Profile-QtNavigation.py",2,_navigation),
    "large_scale":ScopeSpec("tools/Profile-LargeLibrary.py",2,_large_scale),
    "aut04":ScopeSpec("tools/Profile-LargeLibrary.py",2,_aut04),
    "training_journey":ScopeSpec("tools/Profile-TrainingJourney.py",2,_training_journey),
}


def report_evidence(report: dict) -> dict:
    keys=(
        "evidence_schema_version","application_version","git_head",
        "source_fingerprint_sha256","runner_sha256","environment_identity",
    )
    nested=report.get("evidence")
    if isinstance(nested,dict): return {key:nested.get(key) for key in keys}
    return {key:report.get(key) for key in keys}


def validate_report_identity(report: dict,root: Path,application_version: str,
                             runner: Path) -> list[str]:
    evidence=report_evidence(report)
    if (type(evidence.get("evidence_schema_version")) is not int
            or evidence["evidence_schema_version"]!=EVIDENCE_SCHEMA_VERSION):
        return ["unsupported evidence schema"]
    current=build_test_evidence(root,application_version,runner)
    errors=[]
    if not isinstance(evidence.get("git_head"),str) or not evidence["git_head"]:
        errors.append("invalid git_head provenance")
    for key in (
        "application_version","source_fingerprint_sha256","runner_sha256",
        "environment_identity",
    ):
        if evidence.get(key)!=current.get(key): errors.append(f"stale {key}")
    return errors


def compose_workflow_evidence(*,root: Path,milestone: str,
                              required_scopes: list[str],reports: Mapping[str,dict],
                              application_version: str=VERSION,
                              scope_specs: Mapping[str,ScopeSpec]=SCOPE_SPECS,
                              report_content_sha256: Mapping[str,str]|None=None) -> dict:
    errors=[]; results={}
    if not milestone.strip(): errors.append("milestone is empty")
    if not required_scopes: errors.append("no required scopes were declared")
    if len(set(required_scopes))!=len(required_scopes):
        errors.append("required scopes contain duplicates")
    for scope in required_scopes:
        spec=scope_specs.get(scope)
        report=reports.get(scope)
        scope_errors=[]
        if spec is None:
            scope_errors.append("unsupported scope")
        elif report is None:
            scope_errors.append("required report is missing")
        elif not isinstance(report,dict):
            scope_errors.append("report is not a JSON object")
        else:
            if (type(report.get("schema_version")) is not int
                    or report["schema_version"]!=spec.report_schema):
                scope_errors.append("unsupported report schema")
            if report.get("status")!="passed": scope_errors.append("report status is not passed")
            try:
                scope_errors.extend(validate_report_identity(
                    report,root,application_version,root/spec.runner,
                ))
                scope_errors.extend(spec.validate(report,root/spec.runner))
            except (AttributeError,TypeError,ValueError,OSError,SyntaxError) as exc:
                scope_errors.append(f"validator rejected malformed report: {exc}")
        digest=(report_content_sha256 or {}).get(scope)
        if digest is None and isinstance(report,dict):
            digest=hashlib.sha256(json.dumps(
                report,sort_keys=True,ensure_ascii=False,separators=(",",":"),
            ).encode("utf-8")).hexdigest()
        if digest is not None and (
            not isinstance(digest,str) or len(digest)!=64
            or any(character not in "0123456789abcdef" for character in digest)
        ):
            scope_errors.append("report content SHA-256 is invalid")
        results[scope]={
            "status":"failed" if scope_errors else "passed",
            "content_sha256":digest,
            "evidence":report_evidence(report) if isinstance(report,dict) else {},
            "errors":scope_errors,
        }
        errors.extend(f"{scope}: {error}" for error in scope_errors)
    extras=sorted(set(reports)-set(required_scopes))
    return {
        "schema_version":COMPOSITION_SCHEMA_VERSION,
        "status":"failed" if errors else "passed",
        "milestone":milestone,"required_scopes":list(required_scopes),
        "scope_results":results,"extra_scopes":extras,"errors":errors,
        "evidence":build_test_evidence(
            root,application_version,root/"tools"/"workflow_evidence.py",
        ),
    }


def _pairs(values: list[str],label: str) -> dict[str,str]:
    result={}
    for value in values:
        if "=" not in value: raise ValueError(f"{label} must use NAME=VALUE")
        name,item=value.split("=",1)
        if not name or not item or name in result: raise ValueError(f"invalid duplicate {label}: {name}")
        result[name]=item
    return result


def _unique_json_object(pairs):
    result={}
    for key,value in pairs:
        if key in result: raise ValueError(f"duplicate JSON object key: {key}")
        result[key]=value
    return result


def main(arguments=None) -> int:
    parser=argparse.ArgumentParser(description="Compose independently generated workflow evidence.")
    parser.add_argument("--milestone",required=True)
    parser.add_argument("--required-scope",action="append",default=[])
    parser.add_argument("--report",action="append",default=[],metavar="SCOPE=JSON")
    parser.add_argument("--output-json",type=Path)
    options=parser.parse_args(arguments)
    try:
        paths=_pairs(options.report,"report")
        raw_reports={name:Path(path).read_bytes() for name,path in paths.items()}
        reports={name:json.loads(content.decode("utf-8"),object_pairs_hook=_unique_json_object)
                 for name,content in raw_reports.items()}
        report_hashes={name:hashlib.sha256(content).hexdigest()
                       for name,content in raw_reports.items()}
    except (ValueError,OSError,UnicodeDecodeError,json.JSONDecodeError) as exc:
        parser.error(str(exc))
    result=compose_workflow_evidence(
        root=ROOT,milestone=options.milestone,
        required_scopes=options.required_scope,reports=reports,
        report_content_sha256=report_hashes,
    )
    payload=json.dumps(result,indent=2)+"\n"
    if options.output_json:
        options.output_json.parent.mkdir(parents=True,exist_ok=True)
        options.output_json.write_text(payload,encoding="utf-8")
    print(payload,end="")
    return 0 if result["status"]=="passed" else 1


if __name__=="__main__":
    raise SystemExit(main())
