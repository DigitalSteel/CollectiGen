from copy import deepcopy
from types import SimpleNamespace

import pytest

from core.annotation import GenerationRecord, GenerationResource, GenerationStage
from core.generation_planning import GenerationPlan, load_plan, save_plan, GenerationPlanStaleError
from core.training_evaluation import (
    KEY, create_evaluation, evaluation_cells, review_cell, matched_results,
)


def template():
    model = GenerationResource(id='sha256:'+'a'*64, role='checkpoint', name='Synthetic base',
        hashes={'sha256':'a'*64}, compatibility=['SDXL'])
    return GenerationPlan.create(GenerationRecord(positive_prompt='original', negative_prompt='negative',
        resources=[model], width=512, height=512, seed=42, steps=20, cfg_scale=7.0,
        sampler='euler', scheduler='normal', raw='retained original metadata',
        stages=[GenerationStage(positive_prompt='original', seeds=[42], resource_ids=[model.id])]))


def lora():
    return GenerationResource(id='sha256:'+'b'*64, role='lora', name='Synthetic LoRA',
        hashes={'sha256':'b'*64}, compatibility=['SDXL'])


def test_matrix_keeps_seed_prompt_and_settings_fixed_without_mutating_template():
    source = template(); before = source.to_dict()
    session = create_evaluation(source, prompts=['red cube', 'blue sphere'], seeds=[0,42],
        loras=[lora()], strengths=[.5,1])
    cells = evaluation_cells(session)
    assert len(cells) == 12 and source.to_dict() == before
    assert len({c.key for c in cells}) == 12
    for group in (cells[:3],cells[3:6],cells[6:9],cells[9:]):
        assert len({(c.prompt,c.seed) for c in group}) == 1
        assert len(group[0].plan.request.resources) == 1
        assert group[1].plan.request.resources[-1].weights['model'] == .5
        assert group[2].plan.request.resources[-1].weights['text_encoder'] == 1
        for cell in group:
            assert cell.plan.request.stages[0].seeds == [cell.seed]
            assert cell.plan.request.stages[0].positive_prompt == cell.prompt
            assert cell.plan.request.raw == 'retained original metadata'
            assert not cell.plan.safety_policy['reviewed']
    assert [c.comparison_sha256 for c in evaluation_cells(session)] == [c.comparison_sha256 for c in cells]


@pytest.mark.parametrize('kwargs', [dict(seeds=[-1]),dict(seeds=[True]),dict(seeds=[1,1]),
    dict(prompts=['']),dict(strengths=[float('nan')]),dict(strengths=[0]),
    dict(prompts=['p'+str(n) for n in range(8)], seeds=list(range(8)), loras=[lora()])])
def test_invalid_or_excessive_comparisons_are_held(kwargs):
    values=dict(prompts=['cube'], seeds=[42]); values.update(kwargs)
    with pytest.raises(ValueError): create_evaluation(template(), **values)


@pytest.mark.parametrize(("field", "value", "message"), [
    ("id", int("1" * 32), "evaluation identity is invalid"),
    ("run_id", [], "training run identity is invalid"),
    ("run_id", 123, "training run identity is invalid"),
])
def test_saved_evaluation_refuses_malformed_identity(field, value, message):
    session = create_evaluation(template(), prompts=["cube"], seeds=[42])
    context = session.target_context
    context[KEY][field] = value
    changed = session.revise({"target_context": context})
    with pytest.raises(ValueError, match=message):
        evaluation_cells(changed)


def test_saved_specification_notes_and_cas_reopen(tmp_path):
    session=create_evaluation(template(),prompts=['cube'],seeds=[42])
    path=tmp_path/'evaluation.json'
    digest=save_plan(path,session)
    loaded=load_plan(path)
    updated=review_cell(loaded,evaluation_cells(loaded)[0].key,job_id='gen-'+'c'*32,
        output_sha256='d'*64,favorite=True,notes='Better silhouette; subjective.')
    save_plan(path,updated,expected_digest=digest)
    assert load_plan(path).target_context[KEY]['reviews']
    with pytest.raises(GenerationPlanStaleError): save_plan(path,session,expected_digest=digest)


def test_only_exact_verified_jobs_can_supply_comparison_images():
    session=create_evaluation(template(),prompts=['cube'],seeds=[42])
    cell=evaluation_cells(session)[0]
    original={'job_id':'gen-'+'c'*32,'state':'verified','prepared':{'plan':cell.plan.to_dict()},
              'outputs':[{'sha256':'d'*64}]}
    changed=deepcopy(original); changed['job_id']='gen-'+'e'*32
    changed['prepared']['plan']=cell.plan.revise({'steps':21}).to_dict()
    verified=[]
    service=SimpleNamespace(history=lambda:[original,changed],
        verified_output_paths=lambda receipt:verified.append(receipt['job_id']) or ['synthetic.png'])
    rows=matched_results(session,service)[cell.key]
    assert rows[0]['path']=='synthetic.png' and rows[0]['comparable']
    assert rows[1]['path']=='' and not rows[1]['comparable']
    assert verified==[original['job_id']]
    with pytest.raises(InterruptedError): matched_results(session,service,should_cancel=lambda:True)


def test_unavailable_sample_does_not_hide_verified_sibling_or_allow_resubmission(tmp_path):
    from core.training_evaluation import prepare_missing_batch

    session = create_evaluation(template(), prompts=["cube"], seeds=[42, 43])
    cells = evaluation_cells(session)
    receipts = [
        {"job_id": "gen-" + suffix * 32, "state": "verified",
         "prepared": {"plan": cell.plan.to_dict()}, "outputs": [{"sha256": suffix * 64}]}
        for suffix, cell in zip("ab", cells)
    ]

    def verify(receipt):
        if receipt == receipts[0]:
            raise FileNotFoundError("Synthetic missing output")
        return ["verified.png"]

    service = SimpleNamespace(history=lambda: receipts, verified_output_paths=verify)
    rows = matched_results(session, service)
    assert rows[cells[0].key][0]["state"] == "Check in Generate History"
    assert rows[cells[0].key][0]["path"] == ""
    assert rows[cells[1].key][0]["path"] == "verified.png"
    with pytest.raises(ValueError, match="No unsubmitted samples"):
        prepare_missing_batch(session, service, tmp_path)
    assert not (tmp_path / "experiments").exists()


@pytest.mark.parametrize("cancel_at_start", [True, False])
def test_cancelled_comparison_refresh_does_not_return_results(cancel_at_start):
    session = create_evaluation(template(), prompts=["cube"], seeds=[42])
    cell = evaluation_cells(session)[0]
    cancelled = cancel_at_start
    receipt = {"job_id": "gen-" + "c" * 32, "state": "verified",
               "prepared": {"plan": cell.plan.to_dict()}, "outputs": [{"sha256": "d" * 64}]}

    def history(*, should_cancel):
        assert not cancel_at_start, "Cancelled refresh must skip history"
        assert not should_cancel()
        return [receipt]

    def verify(_receipt, *, should_cancel):
        assert not should_cancel()
        nonlocal cancelled
        cancelled = True
        return ["synthetic.png"]

    service = SimpleNamespace(history=history, verified_output_paths=verify)
    with pytest.raises(InterruptedError, match="Evaluation result check cancelled"):
        matched_results(session, service, should_cancel=lambda: cancelled)


def test_comparison_stop_during_history_read_leaves_receipts_for_retry(tmp_path, monkeypatch):
    from core.generation_execution import GenerationExecutionService

    service = GenerationExecutionService(tmp_path, None)
    session = create_evaluation(template(), prompts=["cube"], seeds=[42])
    cell = evaluation_cells(session)[0]
    paths = []
    for letter in ("a", "b"):
        folder = tmp_path / ("gen-" + letter * 32)
        folder.mkdir()
        path = folder / "receipt.json"
        path.write_bytes(b"{}")
        paths.append(path)
    calls = []

    def read(job_id, *, max_bytes):
        assert max_bytes == 2
        calls.append(job_id)
        return {"job_id": job_id, "state": "failed", "prepared": {"plan": cell.plan.to_dict()}}

    monkeypatch.setattr(service, "_read", read)
    with pytest.raises(InterruptedError, match="Evaluation result check cancelled"):
        matched_results(session, service, should_cancel=lambda: bool(calls))
    assert calls == [paths[0].parent.name]
    assert all(path.read_bytes() == b"{}" for path in paths)
    assert len(matched_results(session, service, should_cancel=lambda: False)[cell.key]) == 2


def test_wrong_training_run_result_cannot_fill_or_suppress_comparison_cell(tmp_path):
    from core.training_evaluation import CELL_KEY, prepare_missing_batch

    session = create_evaluation(template(), prompts=["cube"], seeds=[42], run_id="a" * 32)
    cell = evaluation_cells(session)[0]
    context = cell.plan.target_context
    context[CELL_KEY]["run_id"] = "b" * 32
    wrong_run = cell.plan.revise({"target_context": context})
    malformed = cell.plan.to_dict()
    malformed["target_context"][CELL_KEY] = ["not a comparison marker"]
    receipts = [
        {"job_id": "gen-" + "c" * 32, "state": "verified", "prepared": {"plan": wrong_run.to_dict()}},
        {"job_id": "gen-" + "d" * 32, "state": "verified", "prepared": {"plan": malformed}},
    ]
    service = SimpleNamespace(history=lambda: receipts,
        verified_output_paths=lambda receipt: pytest.fail("Unbound output must not be opened"))

    assert matched_results(session, service) == {cell.key: []}
    group, path, _ = prepare_missing_batch(session, service, tmp_path)
    assert path.is_file()
    assert len(group["candidates"]) == 1
    assert group["candidates"][0]["plan"]["target_context"][CELL_KEY]["run_id"] == "a" * 32


def test_damaged_matching_plan_preserves_sibling_and_prevents_automatic_resubmit(tmp_path):
    from core.training_evaluation import prepare_missing_batch

    session = create_evaluation(template(), prompts=["cube"], seeds=[42, 43])
    first, second = evaluation_cells(session)
    damaged = first.plan.to_dict()
    damaged["digest"] = "0" * 64
    invalid = {"job_id": "gen-" + "a" * 32, "state": "verified", "prepared": {"plan": damaged}}
    valid = {"job_id": "gen-" + "b" * 32, "state": "verified",
             "prepared": {"plan": second.plan.to_dict()}, "outputs": [{"sha256": "c" * 64}]}

    def verify(receipt):
        assert receipt is valid
        return ["verified.png"]

    service = SimpleNamespace(history=lambda: [invalid, valid], verified_output_paths=verify)
    rows = matched_results(session, service)
    assert rows[first.key][0]["state"] == "Check in Generate History"
    assert not rows[first.key][0]["path"]
    assert rows[second.key][0]["path"] == "verified.png"
    with pytest.raises(ValueError, match="No unsubmitted samples"):
        prepare_missing_batch(session, service, tmp_path)


def test_changed_output_is_never_displayed():
    session=create_evaluation(template(),prompts=['cube'],seeds=[42]); cell=evaluation_cells(session)[0]
    def changed(receipt): raise ValueError('Output changed')
    service=SimpleNamespace(history=lambda:[{'job_id':'gen-'+'c'*32,'state':'verified',
        'prepared':{'plan':cell.plan.to_dict()}}],verified_output_paths=changed)
    row = matched_results(session, service)[cell.key][0]
    assert row["state"] == "Check in Generate History"
    assert row["path"] == row["sha256"] == ""


def test_missing_batch_reopens_pending_without_duplicate_and_preserves_identity(tmp_path):
    from core.training_evaluation import prepare_missing_batch, comparison_identity, CELL_KEY
    session=create_evaluation(template(),prompts=['cube','sphere'],seeds=[42])
    service=SimpleNamespace(history=lambda:[])
    group,path,digest=prepare_missing_batch(session,service,tmp_path)
    again,other_path,other_digest=prepare_missing_batch(session,service,tmp_path)
    assert (group,path,digest)==(again,other_path,other_digest)
    assert group['draft_first'] is False and len(group['candidates'])==2
    for row,cell in zip(group['candidates'],evaluation_cells(session)):
        plan=GenerationPlan.from_dict(row['plan'])
        assert comparison_identity(plan)==cell.comparison_sha256
        assert plan.target_context[CELL_KEY]['cell']==cell.key
        assert row['state']=='pending' and not row['job_id']


def test_cancelled_reopen_preserves_existing_comparison_queue(tmp_path, monkeypatch):
    from core import generation_experiments
    from core.training_evaluation import prepare_missing_batch

    session = create_evaluation(template(), prompts=["cube"], seeds=[42])
    service = SimpleNamespace(history=lambda: [])
    original = prepare_missing_batch(session, service, tmp_path)
    path = original[1]
    retained = path.read_bytes()
    cancelled = False
    load_experiment = generation_experiments.load_experiment

    def load_then_cancel(path):
        nonlocal cancelled
        group = load_experiment(path)
        cancelled = True
        return group

    with monkeypatch.context() as patch:
        patch.setattr(generation_experiments, "load_experiment", load_then_cancel)
        with pytest.raises(InterruptedError, match="Comparison queue preparation cancelled"):
            prepare_missing_batch(session, service, tmp_path, should_cancel=lambda: cancelled)

    assert path.read_bytes() == retained
    assert prepare_missing_batch(session, service, tmp_path) == original


def test_missing_batch_skips_submitted_and_reopens_uncertain_without_retry(tmp_path):
    from core.training_evaluation import prepare_missing_batch
    from core.generation_experiments import save_experiment
    session=create_evaluation(template(),prompts=['cube','sphere'],seeds=[42])
    cells=evaluation_cells(session)
    receipt={'job_id':'gen-'+'c'*32,'state':'submitting','prepared':{'plan':cells[0].plan.to_dict()}}
    group,path,digest=prepare_missing_batch(session,SimpleNamespace(history=lambda:[receipt]),tmp_path)
    assert len(group['candidates'])==1
    group['candidates'][0]['state']='submitting'
    save_experiment(path,group,expected_digest=digest)
    reopened,_,_=prepare_missing_batch(session,SimpleNamespace(history=lambda:[]),tmp_path)
    assert reopened['candidates'][0]['state']=='outcome_unknown'
    assert len(reopened['candidates'])==1


@pytest.mark.parametrize("binding", [[], {"cell": []}, {"cell": None}])
def test_malformed_retained_cell_binding_holds_and_preserves_queue(tmp_path, binding):
    from core.generation_experiments import save_experiment
    from core.training_evaluation import CELL_KEY, prepare_missing_batch

    session = create_evaluation(template(), prompts=["cube"], seeds=[42])
    service = SimpleNamespace(history=lambda: [])
    group, path, digest = prepare_missing_batch(session, service, tmp_path)
    candidate = group["candidates"][0]
    plan = GenerationPlan.from_dict(candidate["plan"])
    context = plan.target_context
    context[CELL_KEY] = binding
    candidate["plan"] = plan.revise({"target_context": context}).to_dict()
    save_experiment(path, group, expected_digest=digest)
    original = path.read_bytes()
    service.history = lambda: pytest.fail("A retained queue must be checked before history")

    with pytest.raises(ValueError, match="retained comparison queue does not match"):
        prepare_missing_batch(session, service, tmp_path)

    assert path.read_bytes() == original


def test_missing_batches_are_bounded_and_foreign_retained_settings_fail_closed(tmp_path):
    from core.training_evaluation import prepare_missing_batch
    from core.generation_experiments import save_experiment
    session=create_evaluation(template(),prompts=[f'cube {i}' for i in range(8)],seeds=list(range(8)))
    service=SimpleNamespace(history=lambda:[])
    first,p1,d1=prepare_missing_batch(session,service,tmp_path,batch=0)
    second,p2,_=prepare_missing_batch(session,service,tmp_path,batch=1)
    assert p1!=p2 and len(first['candidates'])==len(second['candidates'])==32
    first['candidates'][0]['plan']=GenerationPlan.from_dict(first['candidates'][0]['plan']).revise({'steps':21}).to_dict()
    save_experiment(p1,first,expected_digest=d1)
    before=p1.read_bytes()
    with pytest.raises(ValueError,match='does not match'):
        prepare_missing_batch(session,service,tmp_path)
    assert p1.read_bytes()==before
    with pytest.raises(InterruptedError):
        prepare_missing_batch(session,service,tmp_path,should_cancel=lambda:True)
