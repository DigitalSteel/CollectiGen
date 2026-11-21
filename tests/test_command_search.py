from core.command_search import SearchEntry, rank_commands


def _keys(entries, query, **kwargs):
    return [entry.key for entry in rank_commands(entries, query, **kwargs)]


def test_exact_prefix_and_token_matches_have_stable_relevance():
    entries = [
        SearchEntry("prefix", "Models and runtime"),
        SearchEntry("token", "Manage local models"),
        SearchEntry("exact", "Models"),
        SearchEntry("keyword", "Installed resources", keywords=("models",)),
    ]
    assert _keys(entries, "models") == ["exact", "prefix", "token", "keyword"]


def test_multiword_requires_every_word_without_inventing_synonyms():
    entries = [
        SearchEntry("both", "Free AI memory", keywords=("loaded models",)),
        SearchEntry("one", "Memory policy"),
        SearchEntry("unrelated", "Release notes"),
    ]
    assert _keys(entries, "memory model") == ["both"]
    assert _keys(entries, "vram") == []
    assert _keys([SearchEntry("internal-vram-id", "Memory policy")], "vram") == []


def test_conservative_typos_include_transposition_and_duplicate_letter():
    entries = [
        SearchEntry("settings", "Settings"),
        SearchEntry("setup", "Setup"),
        SearchEntry("selection", "Selection"),
    ]
    assert _keys(entries, "settigns") == ["settings"]
    assert _keys(entries, "setttings") == ["settings"]
    assert _keys(entries, "stone") == []


def test_unicode_casefold_and_capitalisation_are_normalised():
    entries = [SearchEntry("street", "Straße Settings")]
    assert _keys(entries, "STRASSE") == ["street"]
    assert _keys(entries, "settings") == ["street"]


def test_context_breaks_similar_ties_without_defeating_exact_match():
    entries = [
        SearchEntry("setup-refresh", "Refresh library", context="Setup"),
        SearchEntry("dataset-refresh", "Refresh library", context="Dataset"),
        SearchEntry("exact", "Refresh", context="Setup"),
    ]
    assert _keys(entries, "refresh", context="Dataset") == [
        "exact", "dataset-refresh", "setup-refresh",
    ]


def test_results_are_deterministic_and_bounded():
    entries = [SearchEntry(str(index), "Open workspace") for index in range(150)]
    assert _keys(entries, "open", limit=500) == [str(index) for index in range(100)]
    assert _keys(entries, "open", limit=3) == ["0", "1", "2"]
    assert _keys(entries, "x" * 257) == []
    assert _keys(entries, " ".join(f"word{index}" for index in range(13))) == []
