"""Bulk destination preservation using fresh generated report evidence only."""
import hashlib
import json
import os
from pathlib import Path
import zipfile

import pytest
from core import bug_report as reports


@pytest.fixture
def saved(tmp_path):
    draft=reports.BugReportDraft('Generated archive test','Generated observation',
        'Preserve generated evidence','Generated steps')
    attachment=reports.BugReportAttachment('generated.txt','text/plain',b'Generated attachment',
        'Generated destination fixture',True)
    return reports.save_bug_report(reports.prepare_bug_report(draft,{},(attachment,)),tmp_path/'feedback')


def snapshot(directory):
    return {str(p.relative_to(directory)):p.read_bytes() for p in directory.rglob('*') if p.is_file()}


@pytest.mark.parametrize('relative',['report.md','report.json','privacy-manifest.json',
    'tracking.json','attachments/generated.txt','new-child.zip','attachments/new-child.zip',
    'attachments/../report.md','.'])
def test_refuse_report_contained_destination_before_loader_or_writer(saved,relative,monkeypatch):
    before=snapshot(saved.directory)
    def forbidden(*a,**k):pytest.fail('Unsafe destination must refuse before report loading or writing')
    monkeypatch.setattr(reports,'load_bug_report',forbidden)
    monkeypatch.setattr(reports,'write_verified_zip',forbidden)
    target=saved.directory/relative
    with pytest.raises(reports.BugReportError,match='outside the selected report folders'):
        reports.export_feedback_archive([saved.directory],target)
    assert snapshot(saved.directory)==before


def test_every_selected_report_directory_is_protected(saved,tmp_path):
    second=reports.save_bug_report(reports.prepare_bug_report(reports.BugReportDraft(
        'Generated second report','Second observation','Keep both reports','Second steps'),{}),
        tmp_path/'feedback')
    before=(snapshot(saved.directory),snapshot(second.directory))
    with pytest.raises(reports.BugReportError,match='outside the selected report folders'):
        reports.export_feedback_archive([saved.directory,second.directory],second.directory/'new.zip')
    assert (snapshot(saved.directory),snapshot(second.directory))==before


def test_refuse_existing_outside_artifact_before_loading(saved,tmp_path,monkeypatch):
    target=tmp_path/'previous.zip';target.write_bytes(b'Generated previous artifact')
    before=snapshot(saved.directory)
    monkeypatch.setattr(reports,'load_bug_report',lambda *_:pytest.fail('No report loading for an existing output'))
    with pytest.raises(reports.BugReportError,match='already exists'):
        reports.export_feedback_archive([saved.directory],target)
    assert target.read_bytes()==b'Generated previous artifact' and snapshot(saved.directory)==before


@pytest.mark.parametrize('error',[OSError('Generated inaccessible path'),RuntimeError('Generated alias loop'),ValueError('Generated invalid path')])
def test_unverifiable_destination_fails_closed(saved,tmp_path,monkeypatch,error):
    before=snapshot(saved.directory)
    monkeypatch.setattr(Path,'resolve',lambda *_a,**_k:(_ for _ in ()).throw(error))
    with pytest.raises(reports.BugReportError,match='could not be verified'):
        reports.export_feedback_archive([saved.directory],tmp_path/'new.zip')
    assert not (tmp_path/'new.zip').exists() and snapshot(saved.directory)==before


def test_normal_archive_verifies_and_preserves_all_originals(saved,tmp_path):
    before=snapshot(saved.directory);target=tmp_path/'new.zip'
    result=reports.export_feedback_archive([saved.directory],target)
    assert result.path==target and hashlib.sha256(target.read_bytes()).hexdigest()==result.sha256
    with zipfile.ZipFile(target) as z:
        manifest=json.loads(z.read('feedback-archive-manifest.json'))
        assert manifest['report_count']==1 and manifest['archive_id']==result.archive_id
        for entry in manifest['reports'][0]['files']:
            payload=z.read(entry['name'])
            assert len(payload)==entry['bytes'] and hashlib.sha256(payload).hexdigest()==entry['sha256']
        assert not any(n.endswith('tracking.json') for n in z.namelist())
    assert snapshot(saved.directory)==before


def test_empty_and_duplicate_selection_still_refuse(saved,tmp_path):
    before=snapshot(saved.directory)
    with pytest.raises(reports.BugReportError,match='Select at least one'):
        reports.export_feedback_archive([],tmp_path/'empty.zip')
    with pytest.raises(reports.BugReportError,match='more than once'):
        reports.export_feedback_archive([saved.directory,saved.directory],tmp_path/'duplicate.zip')
    assert not (tmp_path/'empty.zip').exists() and not (tmp_path/'duplicate.zip').exists()
    assert snapshot(saved.directory)==before


def test_resolvable_directory_alias_cannot_target_evidence(saved,tmp_path):
    alias=tmp_path/'generated-alias'
    try:alias.symlink_to(saved.directory,target_is_directory=True)
    except (OSError,NotImplementedError) as exc:pytest.skip('Host did not admit generated directory symlink: '+str(exc))
    before=snapshot(saved.directory)
    with pytest.raises(reports.BugReportError,match='outside the selected report folders'):
        reports.export_feedback_archive([saved.directory],alias/'new.zip')
    assert snapshot(saved.directory)==before


def test_existing_hardlink_alias_cannot_be_replaced(saved,tmp_path):
    alias=tmp_path/'generated-hardlink.zip';source=saved.directory/'report.md'
    try:os.link(source,alias)
    except (OSError,NotImplementedError) as exc:pytest.skip('Host did not admit generated hardlink: '+str(exc))
    before=snapshot(saved.directory);original=source.read_bytes()
    with pytest.raises(reports.BugReportError,match='already exists'):
        reports.export_feedback_archive([saved.directory],alias)
    assert alias.read_bytes()==original and snapshot(saved.directory)==before
