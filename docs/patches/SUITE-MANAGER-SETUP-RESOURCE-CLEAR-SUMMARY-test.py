from core.generation_saved_work import list_recent_saved_work, save_named_recipe


def test_saved_setup_distinguishes_clear_from_keep(tmp_path):
    clear = {"schema_version": 2, "name": "Clear models", "resources": [], "settings": {}}
    keep = {"schema_version": 2, "name": "Keep models", "settings": {"steps": 20}}
    for recipe in (clear, keep):
        save_named_recipe(tmp_path, recipe)
    summaries = {row["name"]: row["summary"] for row in list_recent_saved_work(tmp_path, "recipes")["items"]}
    assert summaries == {"Clear models": "Clears model components", "Keep models": "0 model components"}
