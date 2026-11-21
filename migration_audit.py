from __future__ import annotations

from pathlib import Path

from qt_app.migration_audit import report_text, validate


def main() -> int:
    root = Path(__file__).resolve().parent
    print(report_text())
    problems = validate(root)
    if problems:
        print("\nMigration contract problems:")
        for problem in problems:
            print(f"- {problem}")
        return 1
    print("\nMigration contract is internally consistent.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
