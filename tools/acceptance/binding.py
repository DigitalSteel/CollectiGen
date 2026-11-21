"""Create a frozen binding from a fresh original-supervisor observation, without UI I/O."""
import argparse
import json
from pathlib import Path

from tools.acceptance.runner import binding_checked, digest, guarded, require


def from_supervisor(status_path, scope_name, program_relative):
    status_path=Path(status_path).absolute()
    require(status_path.stat().st_size <= 1_000_000, 'supervisor_status_bound')
    status=json.loads(status_path.read_bytes())
    scopes=[s for s in status['scopes'] if s['name']==scope_name]
    require(len(scopes)==1,'original_scope_required')
    scope=scopes[0]; live=scope['latest'];root=Path(scope['root'])
    program=guarded(root,program_relative)
    witnesses={int(pid):w for pid,w in live.get('member_witnesses',{}).items() if int(pid) in live.get('job_members',[])}
    original=live['root_identity']
    if original['pid'] in live.get('job_members',[]):
        witnesses[original['pid']]={'program':original['program'],'creation_filetime':original['created_100ns']}
    matches=[(pid,w) for pid,w in witnesses.items() if Path(w['program'])==program]
    require(len(matches)==1,'one_live_original_process_required')
    pid,w=matches[0]
    result={'root':str(root),'pid':pid,'executable':w['program'],'created_filetime':w['creation_filetime'],
        'sentinel_sha256':digest(guarded(root,'Data/qualification-sentinel.json')),
        'supervisor':{'status_path':str(status_path),'scope_name':scope_name,'scope_token':live['scope'],'root_identity':original}}
    binding_checked(result)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--status',required=True,type=Path)
    p.add_argument('--scope',required=True)
    p.add_argument('--program-relative',required=True)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args(); result=from_supervisor(a.status,a.scope,a.program_relative)
    with a.output.open('x',encoding='utf-8') as stream:
        json.dump(result,stream,indent=2)


if __name__=='__main__': main()
