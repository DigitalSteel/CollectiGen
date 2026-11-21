import json

import pytest

from core.generation_recipes import make_manual_recipe
from core.swarm_setup_file_import import read_swarm_setup_file, translate_text_setup_to_swarm


@pytest.mark.parametrize("value", [-0.0, 0.0, 0])
def test_zero_cfg_round_trips_without_prompt_sharing(tmp_path, value):
    recipe = make_manual_recipe("Zero CFG", [], settings={"cfg_scale": value})
    payload = translate_text_setup_to_swarm(recipe)
    assert payload["Zero CFG"]["param_map"] == {"cfgscale": "0"}
    path = tmp_path / "swarm.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    selected, = read_swarm_setup_file(path).presets
    assert selected.settings == {"cfg_scale": 0}
    assert not selected.held_fields
