"""ASSIST-10: bundled assistant reporting directions and structured draft."""

from __future__ import annotations

import json

from tools.assistant_guides import (
    GUIDE_PATH,
    MARKDOWN_PATH,
    load_catalog,
    load_reporting,
    render_guides,
)


def _manifests():
    catalog = load_catalog()
    return [
        {"module_id" if component != "collectigen.suite-manager" else "app_id": component,
         "software_version": "0.0.0-synthetic"}
        for component in catalog["components"]
    ]


def test_reporting_directions_bundled_in_every_guide_and_suite_index():
    catalog = load_catalog()
    reporting = load_reporting()
    assert len(catalog["components"]) == 5
    assert len(reporting["directions"]) == 6
    for manifest in _manifests():
        guides = render_guides(manifest, catalog, reporting)
        guide = json.loads(guides[GUIDE_PATH])
        assert guide["reporting"] == reporting
        if guide["component_id"] == "collectigen.suite-manager":
            assert len(guide["suite_index"]) == 5
            for entry in guide["suite_index"].values():
                assert entry["reporting_directions"] == reporting["directions"]
                assert entry["reporting"] == "reporting"
                assert entry["guide_path"] == GUIDE_PATH
        readme = guides[MARKDOWN_PATH]
        assert "## Reporting a problem" in readme
        assert "### Supported local Feedback entry points" in readme
        assert "### Structured report draft for external clients" in readme
        assert "Help → Feedback…" in readme
        assert "CollectiGen_Report_CBR-*.zip" not in readme or "reviewed ZIP" in readme


def test_structured_draft_reuses_existing_local_report_contract():
    reporting = load_reporting()
    draft = reporting["structured_draft"]
    names = {field["name"] for field in draft["fields"]}
    assert {
        "classification", "goal", "first_divergence", "environment", "reproduction",
        "expected_result", "observed_result", "impact", "evidence", "privacy_manifest",
        "local_save", "filing_preview", "submission_result",
    } <= names
    assert reporting["supported_reuse"]["schema_version"] == 2
    assert reporting["supported_reuse"]["feedback_types"] == ["bug", "workflow", "feature"]
    assert "content_fingerprint" in reporting["supported_reuse"]["fingerprint"]
    assert "privacy-manifest.json" in reporting["supported_reuse"]["privacy_manifest"]
    assert reporting["supported_reuse"]["reviewed_export"].startswith("CollectiGen_Report_CBR-")
    assert reporting["filing_routes"]["reviewed_local_report"]["default"] is True
    assert reporting["filing_routes"]["reviewed_local_report"]["network_activity"] == "none"
    assert reporting["filing_routes"]["copy_report_open_github_feedback"]["text_alone_supported"] is True
    assert reporting["filing_routes"]["copy_report_open_github_feedback"]["optional_reviewed_zip"].startswith(
        "CollectiGen_Report_CBR-"
    )


def test_agent_assisted_filing_keeps_credentials_with_external_client():
    route = load_reporting()["filing_routes"]["agent_assisted_filing"]
    assert "already authenticated external client" in route["authentication"]
    assert "does not request, store, or transmit" in route["authentication"]
    assert set(route["required_preview"]) == {
        "destination_repository", "visibility", "title", "body", "attachments",
    }
    assert "Explicit user approval" in route["approval"]
    assert "stable report ID" in route["uncertain_submission"]
    assert "issue URL" in route["result"]


def test_public_reporting_directions_have_no_private_paths_or_credentials():
    raw = json.dumps(load_reporting(), ensure_ascii=False).casefold()
    for forbidden in ("c:\\", "c:/", "token", "secret", "password", "private key", "ghp_"):
        assert forbidden not in raw
