"""Existing generated creation entry with a visible pre-Create consequence."""
import pytest
from test_learning_tag_created_delivery_ui import created_chain
from test_learning_tag_task_delivery_ui import delivery
from test_learning_tag_request_preparation_ui import prepared
from test_learning_original_tag_record_ui import records
from test_learning_original_tag_panel_ui import original_panel
from test_learning_guided_review_completion_ui import guided_source_font
from test_learning_tag_outcome_clarity_ui import configure
import test_learning_tag_create_dialog_ui as original


@pytest.mark.parametrize('theme',['light','dark'])
def test_original_creation_explains_separate_image_save(created_chain,tmp_path,monkeypatch,theme,guided_source_font):
    o=created_chain;errors=configure(o,theme,monkeypatch);capture=original.capture;seen=[]
    def inspect(widget,group,name):
        if name=='00_ready':
            label=widget.tag_authority_summary;text=label.text()
            assert label.isVisible() and 'not created yet' in text
            assert 'Create saves reusable Tag knowledge.' in text
            assert 'Adding it to an image needs a separate image Save.' in text
            assert 'Character Knowledge, Allowed Details and appearance' not in text
            assert label.wordWrap() and label.height()>=label.fontMetrics().height()
            seen.append(text)
        capture(widget,group,name)
    monkeypatch.setattr(original,'capture',inspect)
    original.test_original_create_entry_modal_delivery_and_source_draft(o,tmp_path,monkeypatch,theme,guided_source_font)
    assert len(seen)==1 and not errors,errors
