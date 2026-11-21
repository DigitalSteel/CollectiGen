from __future__ import annotations

import argparse
import sys
from pathlib import Path

from public_source import PublicSourceError, audit_private_distribution_completeness


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

def _parser() -> argparse.ArgumentParser:
    parser=argparse.ArgumentParser(description="Review private development knowledge for distribution.")
    parser.add_argument("--check-distribution-ready",action="store_true")
    return parser


def main(argv: list[str]|None=None) -> int:
    args=_parser().parse_args(argv)
    if args.check_distribution_ready:
        try:
            findings=audit_private_distribution_completeness(ROOT)
        except PublicSourceError as exc:
            print(str(exc),file=sys.stderr)
            return 2
        if findings:
            print("Distribution knowledge is incomplete:",file=sys.stderr)
            print("\n".join(findings),file=sys.stderr)
            return 1
        print("Distribution knowledge matches the reviewed shipped defaults.")
        return 0
    from PySide6.QtWidgets import QApplication
    from qt_app.knowledge_promotion_dialog import KnowledgePromotionDialog
    app = QApplication.instance() or QApplication(sys.argv)
    dialog = KnowledgePromotionDialog(ROOT)
    dialog.exec()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
