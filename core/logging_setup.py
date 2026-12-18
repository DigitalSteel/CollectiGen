from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


def configure_logging(root: str | Path, *, name: str = 'tagmanager') -> logging.Logger:
    root_path = Path(root)
    log_dir = root_path / 'logs'
    log_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    target=(log_dir / 'tagmanager.log').resolve()
    existing=next(
        (
            handler
            for handler in logger.handlers
            if isinstance(handler,RotatingFileHandler)
            and Path(getattr(handler,"baseFilename","")).resolve()==target
        ),
        None,
    )
    if existing is None:
        handler = RotatingFileHandler(
            target, maxBytes=2_000_000, backupCount=5, encoding='utf-8'
        )
        handler.setFormatter(logging.Formatter('%(asctime)s | %(levelname)s | %(message)s'))
        logger.addHandler(handler)
    logger.propagate=False
    return logger
