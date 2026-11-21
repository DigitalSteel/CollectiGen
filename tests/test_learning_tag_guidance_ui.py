"""F14 one existing guide and original Help/F1/Find/Return source workflow."""
import json
from pathlib import Path
import pytest
from qt_app.help_content import TAG_DETAILS_HELP
from test_learning_explicit_automation_handoff_ui import harness,original_harness,no_unhandled_qt_callbacks
from test_learning_tag_details_factory_ui import test_factory_exact_help_f1_offline_find_and_return as original_guide_case
from test_learning_focused_help_ui import library
from test_learning_guided_review_completion_ui import guided_source_font

ROOT=Path(__file__).resolve().parents[1]


def test_existing_topic_matches_one_exact_help_authority():
    data=json.loads((ROOT/'resources/learning/bundled_topics.json').read_bytes())
    topics=[t for t in data['topics'] if t['topic_id']=='learning:tag-details']
    assert len(topics)==1 and topics[0]['contexts']==['tag-details']
    assert topics[0]['body']==TAG_DETAILS_HELP and topics[0]['revision']=='3'
    assert data['revision']=='104'


def test_guide_distinguishes_current_save_and_uncertain_outcomes():
    for text in ['appearance profile','Manage Shared Colors','Save Allowed Values','Discard Tag Draft','may have completed','Retry Return to Image','Finishing reading alone does not save it','physical retirement']:
        assert text in TAG_DETAILS_HELP,text


@pytest.mark.parametrize('theme',['light','dark'])
def test_original_help_find_and_return_preserve_draft(harness,library,guided_source_font,theme):
    original_guide_case(harness,library,guided_source_font,theme)
