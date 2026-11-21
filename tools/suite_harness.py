"""Audit suite-wide harness routing without executing applications or claiming acceptance.

Reuse the canonical pytest suites and UI-journey validator. This is a coverage
index, not another test engine, roadmap or source of qualification status.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import test_suites, ui_journey_contract

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / 'tools/suite-harness.json'
LEVELS = {'source', 'source_entry', 'native', 'packaged', 'visual', 'hardware', 'recovery', 'scale', 'offline', 'public_release'}
MODES = {'source_fixture','source_entry','semantic_driver','visual_runner','explicit_qualifier','planning_only','live_recipe_needed','package_producer','release_gate'}
ID = re.compile(r'^[a-z][a-z0-9-]*$')


def source_file(root, relative):
    """Read only an explicit first-party code/document reference, never a live zone."""
    if not isinstance(relative,str) or '\\' in relative or ':' in relative:
        raise ValueError('canonical source reference required')
    p=PurePosixPath(relative)
    if p.is_absolute() or '..' in p.parts or '.' in p.parts or not p.parts:
        raise ValueError('unsafe source reference')
    if p.parts[0] not in {'tools','tests','suite_core','docs'} and relative!='qt_visual_test.py' and not re.fullmatch(r'test_[a-z0-9_]+\.py',relative):
        raise ValueError('reference outside first-party harness boundary')
    if any(x in p.parts for x in {'Training','Output','.tmp','logs','backups','data','trainer-sources','trainer-tokenizers'}):
        raise ValueError('runtime/private/vendor references are not harness definitions')
    path=root
    for part in p.parts:
        path=path/part
        if path.is_symlink() or path.is_junction():raise ValueError('redirected source reference')
    if path.suffix not in {'.py','.json','.ps1','.md'} or not path.is_file():
        raise ValueError('missing source definition')
    return path


def _unique(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('duplicate JSON key')
        result[key]=value
    return result


def component_manifests(root):
    """Only first-party immediate suite children; never traverse linked/runtime trees."""
    result=[]
    for folder in (root/'suite_core').iterdir():
        if folder.is_symlink() or folder.is_junction() or not folder.is_dir():continue
        manifest=folder/'MODULE_MANIFEST.json'
        if manifest.is_symlink() or manifest.is_junction():continue
        if manifest.is_file():result.append(manifest.relative_to(root).as_posix())
    return sorted(result)


def audit(root=ROOT, catalog=CATALOG):
    root=Path(root).absolute();catalog=Path(catalog)
    if catalog.stat().st_size>256_000:raise ValueError('catalog size bound')
    payload=json.loads(catalog.read_text(encoding='utf-8-sig'),object_pairs_hook=_unique)
    errors=[]
    if not isinstance(payload,dict) or set(payload)!={'schema_version','aspects','areas'} or payload.get('schema_version')!=1:
        raise ValueError('unsupported harness catalog')
    aspects=payload['aspects']; areas=payload['areas']
    if not isinstance(aspects,list) or not aspects or len(set(aspects))!=len(aspects) or not all(isinstance(x,str) and ID.fullmatch(x) for x in aspects):
        raise ValueError('unique aspect IDs required')
    if not isinstance(areas,list) or not 1<=len(areas)<=100:raise ValueError('bounded area inventory required')
    modules=test_suites.canonical_test_modules(root)
    selections={name:test_suites.suite_modules_from_inventory(name,modules) for name in test_suites.SUITES}
    errors.extend(test_suites.validate_suite_manifest(root))
    manifest=root/'docs/UI_JOURNEYS.json'
    journey_report=ui_journey_contract.audit_manifest(manifest,root=root)
    errors.extend(journey_report.errors)
    journeys=json.loads(manifest.read_text(encoding='utf-8-sig'))['journeys']
    by_id={j['id']:j for j in journeys}
    used_suites=set(); used_journeys=Counter(); used_aspects=set(); seen=set(); reports=[]; used_components=Counter(); gaps=[]
    components=set(component_manifests(root))
    required={'id','title','roadmap_ids','suites','journeys','aspects','gates','limitations','components'}
    roadmap=(root/'docs/ROADMAP.md').read_text(encoding='utf-8')
    roadmap_ids=set(re.findall(r'^\s*-\s+\[[ xX]\]\s+\*\*([A-Z][A-Z0-9]*-[A-Z0-9]+)\s+—',roadmap,re.MULTILINE))
    for area in areas:
        if not isinstance(area,dict) or set(area)!=required:
            errors.append('area fields do not match schema');continue
        key=area['id']
        if not isinstance(key,str) or not ID.fullmatch(key) or key in seen:
            errors.append('invalid or duplicate area ID');continue
        seen.add(key)
        if not isinstance(area['title'],str) or not area['title'].strip():errors.append(f'{key}: title required')
        for field in ('roadmap_ids','suites','journeys','aspects','limitations','components'):
            value=area[field]
            if not isinstance(value,list) or not all(isinstance(x,str) and x for x in value) or len(set(value))!=len(value):
                raise ValueError(f'{key}: unique string lists required for {field}')
        if not area['suites'] or not area['roadmap_ids'] or not area['aspects'] or not area['limitations']:
            errors.append(f'{key}: owner, source harness, aspects and evidence limits required')
        for component in area['components']:
            used_components[component]+=1
            if component not in components:errors.append(f'{key}: unknown component manifest {component}')
            else:
                try:source_file(root,component)
                except (OSError,ValueError) as error:errors.append(f'{key}: {component}: {error}')
        for owner in area['roadmap_ids']:
            if owner not in roadmap_ids:errors.append(f'{key}: unknown roadmap owner {owner}')
        selected=set()
        for name in area['suites']:
            if name not in test_suites.SUITES:
                errors.append(f'{key}: unknown named test suite {name}');continue
            used_suites.add(name)
            selected.update(selections[name])
        if not selected:errors.append(f'{key}: source harness selects no tests')
        for name in area['journeys']:
            used_journeys[name]+=1
            if name not in by_id:errors.append(f'{key}: unknown UI journey {name}')
        for name in area['aspects']:
            used_aspects.add(name)
            if name not in aspects:errors.append(f'{key}: unknown aspect {name}')
        if not isinstance(area['gates'],list) or not area['gates']:raise ValueError(f'{key}: evidence gates required')
        levels=set()
        for gate in area['gates']:
            if not isinstance(gate,dict) or set(gate)!={'level','harnesses','requires','mode'}:
                raise ValueError(f'{key}: gate fields invalid')
            level=gate['level']
            if level not in LEVELS or level in levels:errors.append(f'{key}: unknown or duplicate evidence level')
            levels.add(level)
            if gate['mode'] not in MODES:errors.append(f'{key}: unsupported harness execution mode')
            if level=='hardware' and gate['mode']=='source_fixture':errors.append(f'{key}: a source fixture cannot be a hardware executor')
            if gate['mode'] in {'planning_only','live_recipe_needed'}:
                gaps.append({'area':key,'level':level,'mode':gate['mode'],'roadmap_ids':area['roadmap_ids'],'requires':gate['requires']})
            if not isinstance(gate['requires'],str) or not gate['requires'].strip():errors.append(f'{key}: explicit gate inputs required')
            if not isinstance(gate['harnesses'],list) or not gate['harnesses']:raise ValueError(f'{key}: harness definitions required')
            for path in gate['harnesses']:
                try:source_file(root,path)
                except (ValueError,OSError) as error:errors.append(f'{key}: {path}: {error}')
        if 'source' not in levels:errors.append(f'{key}: source evidence gate required')
        states=Counter(by_id[j]['automation']['status'] for j in area['journeys'] if j in by_id)
        reports.append({'id':key,'title':area['title'],'roadmap_ids':area['roadmap_ids'],
            'source_test_modules':len(selected),'journeys':len(area['journeys']),
            'journey_states':dict(states),'gates':area['gates'],'limitations':area['limitations'],
            'execution_status':'not_run_by_audit','release_qualification':'not_assessed'})
    errors.extend(f'Named suite has no harness area: {s}' for s in sorted(set(test_suites.SUITES)-used_suites))
    errors.extend(f'UI journey has no harness area: {j}' for j in sorted(set(by_id)-set(used_journeys)))
    errors.extend(f'UI journey has multiple accountable areas: {j}' for j,n in sorted(used_journeys.items()) if n>1)
    errors.extend(f'Test aspect has no owner: {a}' for a in sorted(set(aspects)-used_aspects))
    errors.extend(f'Component has no harness area: {c}' for c in sorted(components-set(used_components)))
    errors.extend(f'Component has multiple accountable areas: {c}' for c,n in sorted(used_components.items()) if n>1)
    return {'schema_version':1,'status':'failed' if errors else 'passed','meaning':'harness routing and reference integrity only',
        'catalog_sha256':hashlib.sha256(catalog.read_bytes()).hexdigest(),
        'canonical_test_modules':len(modules),'named_suites':len(test_suites.SUITES),
        'ui_journeys':len(by_id),'components':len(components),'journey_states':journey_report.states,'areas':reports,'errors':errors,
        'execution_status':'not_run_by_audit','release_qualification':'not_assessed','harness_adaptation_gaps':gaps}


def plan(area_id, *, root=ROOT, catalog=CATALOG):
    report=audit(root,catalog)
    if report['errors']:raise ValueError('Fix harness routing errors before selecting a run')
    payload=json.loads(Path(catalog).read_text(encoding='utf-8-sig'))
    selected=[a for a in payload['areas'] if a['id']==area_id]
    if len(selected)!=1:raise ValueError('Select exactly one known harness area')
    area=selected[0]
    modules=sorted(set().union(*(set(test_suites.suite_test_modules(n,Path(root))) for n in area['suites'])))
    return {'area':area_id,'source_command':[sys.executable,'-B','tools/test_suites.py','run',*area['suites']],
        'test_modules':modules,'test_module_count':len(modules),'gates':area['gates'],
        'limitations':area['limitations'],'execution_status':'not_run_by_plan'}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=ROOT)
    p.add_argument('--catalog',type=Path,default=CATALOG)
    p.add_argument('--area',help='Plan one named area using the existing suite runner')
    p.add_argument('--json',action='store_true')
    p.add_argument('--require-journeys-passing',action='store_true',help='Fail if existing goal-led journeys are still partial/planned; does not qualify releases')
    p.add_argument('--require-executable-gates',action='store_true',help='Fail for declared planning-only or missing live recipes; still does not assert execution passed')
    a=p.parse_args(argv)
    try:
        result=plan(a.area,root=a.root,catalog=a.catalog) if a.area else audit(a.root,a.catalog)
    except (OSError,ValueError,KeyError,TypeError) as error:
        print(json.dumps({'status':'failed','errors':[str(error)]}));return 2
    if a.require_journeys_passing:
        review=audit(a.root,a.catalog)
        if any(review['journey_states'].get(x,0) for x in ('partial','planned')):
            result['required_journey_gate']='incomplete'
            result['status']='failed'
    if a.require_executable_gates:
        review=audit(a.root,a.catalog)
        if review['harness_adaptation_gaps']:
            result['required_executor_gate']='incomplete'
            result['status']='failed'
    if a.json:print(json.dumps(result,indent=2))
    elif a.area:
        print(f"{a.area}: {result['test_module_count']} source test modules. Run separately through tools/test_suites.py.")
        print('Native/package/hardware gates require their explicit inputs; no execution occurred.')
    else:
        print(f"Harness index {result['status']}: {len(result['areas'])} areas; {result['named_suites']} suites; {result['canonical_test_modules']} test modules; {result['ui_journeys']} journeys.")
        print('Journey automation:',result['journey_states'])
        print('Pending harness adaptations:',len(result['harness_adaptation_gaps']))
        for error in result['errors']:print(' -',error)
        print('Routing validity is not execution, visual acceptance or release qualification.')
    return 0 if result.get('status')!='failed' else 1


if __name__=='__main__':raise SystemExit(main())
