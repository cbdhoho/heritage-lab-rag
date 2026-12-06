"""로깅 — 상세 오류는 화면이 아니라 로그 파일로 (NF2004)."""
from __future__ import annotations

import logging

from src.config import ROOT


def get_logger() -> logging.Logger:
    logger = logging.getLogger("heritagelab")
    if not logger.handlers:
        logs_dir = ROOT / "logs"
        logs_dir.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(logs_dir / "app.log", encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger
