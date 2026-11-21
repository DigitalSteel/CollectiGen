"""Explicit original editor paths; context values do not load native services."""
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class KnowledgeEditorContext:
    defaults: Path
    user: Path
    categories: Path
    patterns: Path
    relationships: Path
    consumer_policies: Path
    standalone: bool = False
    app_root: Path | None = None

    @classmethod
    def original(cls):
        from .paths import (APP_ROOT, DEFAULTS_DIR, USER_DATA_DIR, CATEGORIES_PATH,
                            PATTERNS_PATH, RELATIONSHIPS_PATH, CONSUMER_POLICIES_PATH)
        return cls(DEFAULTS_DIR, USER_DATA_DIR, CATEGORIES_PATH, PATTERNS_PATH,
                   RELATIONSHIPS_PATH, CONSUMER_POLICIES_PATH, app_root=APP_ROOT)

    @classmethod
    def selected(cls, session):
        session.require_editor_ready()
        defaults, user = session.root / "data/defaults", session.root / "data/user"
        return cls(defaults, user, user / "categories.json", user / "patterns.json",
                   user / "relationships.json", user / "consumer_policies.json", True, session.root)
