from types import SimpleNamespace

from core import app_state as module
from core import relationship_workspace as workspace_module
from core.events import EventBus


class _Record:
    def __init__(self,*,sensitivity="general"):
        self.id="blue-eyes"
        self.sensitivity=sensitivity
        self.seen_count=5

    def to_dict(self):
        return {
            "id":self.id,"display":"Blue Eyes","seen_count":self.seen_count,
            "first_seen":"old","last_seen":"new",
            "content_sensitivity":{"rating":self.sensitivity},
            "relations":{"parent":"legacy","implies":["legacy-target"]},
        }


class _CategoryRecord:
    def to_dict(self,*,include_category_base_projection=True):
        return {"id":"appearance","base_tag_policy":"legacy"}


class _Categories:
    def __init__(self,*_paths):
        self.categories={"appearance":_CategoryRecord()}
        self.base=("blue-eyes","appearance","direct")

    def load(self):
        pass

    def effective_base_tag(self,_category_id):
        return self.base

    def effective_ordering(self,_category_id):
        return ("core",1,True,"appearance")

    def effective_semantic_role(self,_category_id):
        return "appearance"


class _Relationship:
    def __init__(self,*,applicability="all"):
        self.id="constraint-a"
        self.applicability=applicability

    def to_dict(self):
        return {
            "id":self.id,"kind":"scoped_constraint",
            "applicability":self.applicability,
        }


class _Workspace:
    def __init__(self,*_args,**_kwargs):
        self.effective=[_Relationship()]


class _Knowledge:
    def __init__(self,*,reload_change=None):
        self.record=_Record()
        self.tags={self.record.id:self.record}
        self.merge_rules={}
        self.removed_tag_ids=set()
        self.merged_tag_ids={}
        self._categories=None
        self._app_relationship_workspace=_Workspace()
        self._reload_change=reload_change
        self.aliases=("Blue Eyes","Azure Eyes")
        self.semantic=("face",("portrait",))

    def load(self):
        if self._reload_change=="observation":
            self.record.seen_count+=1
            return
        if self._reload_change=="sensitivity":
            self.record.sensitivity="sensitive"

    def effective_aliases(self,_record):
        return self.aliases

    def effective_semantic_ids(self,_record):
        return self.semantic

    def apply_category_ordering(self,_categories):
        pass


class _Reviews:
    def __init__(self):
        self.loads=0

    def load(self):
        self.loads+=1


def _state(knowledge):
    return SimpleNamespace(knowledge=knowledge,reviews=_Reviews(),events=EventBus())


def _configure_noop(*_args,**_kwargs):
    return None


def test_persistent_reload_skips_knowledge_event_for_unchanged_authority(monkeypatch):
    monkeypatch.setattr(module,"CategoryRegistry",_Categories)
    monkeypatch.setattr(workspace_module,"RelationshipWorkspaceService",_Workspace)
    monkeypatch.setattr(module,"_configure_category_base_authority",_configure_noop)
    monkeypatch.setattr(module,"_configure_alias_authority",_configure_noop)
    monkeypatch.setattr(module,"_configure_semantic_authority",_configure_noop)
    state=_state(_Knowledge(reload_change="observation"))
    published=[]
    state.events.subscribe("knowledge_changed",lambda **payload:published.append(payload))
    reviews=[]
    state.events.subscribe("reviews_changed",lambda **payload:reviews.append(payload))

    module.AppState.refresh_persistent_data(state)

    assert published==[]
    assert reviews==[{}]
    assert state.reviews.loads==1


def test_persistent_reload_publishes_for_sensitivity_authority_change(monkeypatch):
    monkeypatch.setattr(module,"CategoryRegistry",_Categories)
    monkeypatch.setattr(workspace_module,"RelationshipWorkspaceService",_Workspace)
    monkeypatch.setattr(module,"_configure_category_base_authority",_configure_noop)
    monkeypatch.setattr(module,"_configure_alias_authority",_configure_noop)
    monkeypatch.setattr(module,"_configure_semantic_authority",_configure_noop)
    state=_state(_Knowledge(reload_change="sensitivity"))
    published=[]
    state.events.subscribe("knowledge_changed",lambda **payload:published.append(payload))

    module.AppState.refresh_persistent_data(state)

    assert published==[{}]


def test_persistent_reload_snapshot_includes_effective_relationship_authority():
    knowledge=_Knowledge()
    categories=_Categories()
    workspace=knowledge._app_relationship_workspace
    before=module._persistent_semantic_authority_snapshot(
        knowledge,categories,workspace=workspace,
    )

    knowledge.aliases=("Blue Eyes","Cerulean Eyes")
    assert module._persistent_semantic_authority_snapshot(
        knowledge,categories,workspace=workspace,
    )!=before
    knowledge.aliases=("Blue Eyes","Azure Eyes")
    knowledge.semantic=("face",("subject",))
    assert module._persistent_semantic_authority_snapshot(
        knowledge,categories,workspace=workspace,
    )!=before
    knowledge.semantic=("face",("portrait",))
    categories.base=("blue-eyes","appearance","inherited")
    assert module._persistent_semantic_authority_snapshot(
        knowledge,categories,workspace=workspace,
    )!=before
    categories.base=("blue-eyes","appearance","direct")
    workspace.effective[0].applicability="matching_tags_only"
    assert module._persistent_semantic_authority_snapshot(
        knowledge,categories,workspace=workspace,
    )!=before


def test_legacy_archive_ids_and_fingerprints_survive_separate_processes(tmp_path):
    import json,os,subprocess,sys
    from core.tag_database import TagDatabase
    archive={"removed_tags":[{"id":"retired","display":"retired tag","category":"appearance"}],
        "removed_at":"2026-01-01T00:00:00Z","source":"legacy fixture","unknown":{"keep":[1,2]}}
    payload={"tags":[],"removed_tag_ids":["retired"],
        "removed_tag_archives":[archive,archive,{**archive,"id":"explicit-id"}]}
    path=tmp_path/"knowledge.json";raw=json.dumps(payload).encode("utf-8");path.write_bytes(raw)
    code='''
import json,sys
from core.tag_database import TagDatabase
from core.automation_rules import AutomationEngine
from core.conflict_rules import ConflictRuleEngine
from core.image_authority_initialization import _rules_fingerprint
from core.workflow_semantic_proof import WorkflowSemanticProof
from core.image_record import ImageRecord
from core.annotation import ImageAnnotation
knowledge=TagDatabase(sys.argv[1]);engine=AutomationEngine({},knowledge,ConflictRuleEngine())
record=ImageRecord("synthetic.png",auto_load=False)
record.annotation=ImageAnnotation("synthetic.png",sdxl_tags=["retired tag"])
proof=WorkflowSemanticProof(knowledge,None,None,(),engine=engine).build(record)
print(json.dumps({"ids":list(knowledge.removed_tag_archives),"rules":_rules_fingerprint(engine,knowledge),"proof":proof},sort_keys=True))
'''
    results=[]
    for seed in ("11","823"):
        result=subprocess.run([sys.executable,"-B","-c",code,str(path)],
            env={**os.environ,"PYTHONHASHSEED":seed},capture_output=True,text=True,check=True,timeout=30)
        results.append(json.loads(result.stdout))
    assert results[0]==results[1]
    ids=results[0]["ids"];assert len(ids)==len(set(ids))==3 and ids[2]=="explicit-id"
    assert ids[0].startswith("legacy-") and ids[1]==ids[0]+"-2"
    assert path.read_bytes()==raw
    # The next ordinary verified save persists these IDs and all recovery data.
    knowledge=TagDatabase(path);knowledge.save();reloaded=TagDatabase(path)
    assert list(reloaded.removed_tag_archives)==sorted(ids)
    assert all(item.extras["unknown"]=={"keep":[1,2]} for item in reloaded.removed_tag_archives.values())
    assert all(item.removed_tags==archive["removed_tags"] for item in reloaded.removed_tag_archives.values())


def test_legacy_archive_fallback_does_not_replace_an_explicit_recovery_id(tmp_path):
    import json
    from core.tag_database import RemovedTagArchive,TagDatabase
    legacy={"removed_tags":[{"id":"retired","display":"retired tag"}],"reason":"synthetic"}
    explicit=RemovedTagArchive.from_dict(legacy).id
    path=tmp_path/"knowledge.json"
    path.write_text(json.dumps({"removed_tag_archives":[legacy,{**legacy,"id":explicit},legacy]}),encoding="utf-8")
    first=TagDatabase(path);second=TagDatabase(path)
    assert set(first.removed_tag_archives)=={explicit,explicit+"-2",explicit+"-3"}
    assert first._payload()==second._payload()


def test_conflicting_explicit_archive_ids_do_not_discard_recovery_or_loaded_state(tmp_path):
    import json,pytest
    from core.tag_database import TagDatabase
    path=tmp_path/"knowledge.json";knowledge=TagDatabase(path)
    tag=knowledge.add_known_tag("blue eyes",category="appearance");knowledge.save()
    first={"id":"same-id","reason":"first recovery","removed_tags":[]}
    second={"id":"same-id","reason":"different recovery","removed_tags":[]}
    raw=json.dumps({"removed_tag_archives":[first,second]}).encode("utf-8");path.write_bytes(raw)
    with pytest.raises(ValueError,match="conflicting duplicate archive IDs"):
        knowledge.load()
    assert knowledge.find("blue eyes").id==tag.id and path.read_bytes()==raw
    path.write_text(json.dumps({"removed_tag_archives":[first,first]}),encoding="utf-8")
    assert len(TagDatabase(path).removed_tag_archives)==1


def test_vocabulary_refresh_uses_only_indexed_matching_names_and_stable_ids():
    import json
    from unittest.mock import Mock
    record=SimpleNamespace(id='new-tag')
    knowledge=SimpleNamespace(find=lambda name:record)
    old={'tags':[{'id':'new-tag','category':'effects'},{'id':'other'}],
         'categories':[], 'relationships':[]}
    new={**old,'tags':[{'id':'new-tag','category':'effects','priority':100},{'id':'other'}]}
    index=SimpleNamespace(
        evidence_snapshot_token=lambda:('synthetic',1,2),
        query_evidence_groups=Mock(return_value=(('synthetic/matching.png',),{})),
    )
    result=module._vocabulary_refresh_dependency(
        knowledge,index,['New Tag'],json.dumps(old),json.dumps(new),
    )
    assert result=={'dependency_kind':'tag_identity','complete':True,
                    'tag_ids':('new-tag',),'images':('synthetic/matching.png',)}
    index.query_evidence_groups.assert_called_once_with((('new tag',),),False)
    # A concurrent unrelated authority change must retain the recovery path.
    new['relationships']=[{'id':'unrelated-change'}]
    assert module._vocabulary_refresh_dependency(
        knowledge,index,['New Tag'],json.dumps(old),json.dumps(new),
    )=={}


def test_vocabulary_refresh_does_not_trust_unavailable_or_changed_index():
    import json
    from unittest.mock import Mock
    knowledge=SimpleNamespace(find=lambda name:SimpleNamespace(id='new-tag'))
    snapshot=json.dumps({'tags':[{'id':'new-tag'}]})
    index=SimpleNamespace(evidence_snapshot_token=Mock(side_effect=[('cache',1,2),('cache',2,2)]),
                         query_evidence_groups=Mock(return_value=((),{})))
    assert module._vocabulary_refresh_dependency(knowledge,index,['new'],snapshot,snapshot)=={}
    index.evidence_snapshot_token=Mock(return_value=('cache',1,2))
    index.query_evidence_groups.return_value=None
    assert module._vocabulary_refresh_dependency(knowledge,index,['new'],snapshot,snapshot)=={}
    assert module._vocabulary_refresh_dependency(knowledge,index,[],snapshot,snapshot)=={}
    assert module._vocabulary_refresh_dependency(knowledge,index,['new'],None,snapshot)=={}


def test_vocabulary_reload_publishes_scope_even_when_in_memory_save_is_current(monkeypatch):
    from unittest.mock import Mock
    monkeypatch.setattr(module,'CategoryRegistry',_Categories)
    monkeypatch.setattr(workspace_module,'RelationshipWorkspaceService',_Workspace)
    monkeypatch.setattr(module,'_configure_category_base_authority',_configure_noop)
    monkeypatch.setattr(module,'_configure_alias_authority',_configure_noop)
    monkeypatch.setattr(module,'_configure_semantic_authority',_configure_noop)
    state=_state(_Knowledge(reload_change='observation'))
    state.knowledge.find=lambda name:state.knowledge.record
    state.dataset=SimpleNamespace(index=SimpleNamespace(
        evidence_snapshot_token=lambda:('synthetic',1,2),
        query_evidence_groups=Mock(return_value=(('synthetic/matching.png',),{})),
    ))
    published=[]
    state.events.subscribe('knowledge_changed',lambda **payload:published.append(payload))
    module.AppState.refresh_persistent_data(state,vocabulary_names=('Blue Eyes',))
    assert len(published)==1 and published[0]['complete'] is True
    assert published[0]['images']==('synthetic/matching.png',)
