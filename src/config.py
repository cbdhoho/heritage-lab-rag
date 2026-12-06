"""config.yaml + .env 로드 (명세 2.5 / NF2003).

- 모든 설정값은 config.yaml에서 읽는다 (코드에 상수로 박지 않는다).
- API 키·엔드포인트·연락처는 .env에서만 읽는다.
- 빈 OPENAI_BASE_URL 환경변수는 openai SDK가 잘못 해석하므로 제거해 기본 엔드포인트를 쓰게 한다.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

# 프로젝트 루트 = 이 파일의 2단계 상위 (src/config.py → 루트)
ROOT = Path(__file__).resolve().parent.parent

load_dotenv(ROOT / ".env")

# openai SDK는 OPENAI_BASE_URL 환경변수를 자동으로 읽는다. 빈 문자열이면 프로토콜 없는
# URL로 요청해 실패하므로, 비어 있으면 환경변수 자체를 제거한다(기본 OpenAI 엔드포인트 사용).
if not os.environ.get("OPENAI_BASE_URL", "").strip():
    os.environ.pop("OPENAI_BASE_URL", None)


@lru_cache(maxsize=1)
def load_config() -> dict[str, Any]:
    with open(ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def get(path: str, default: Any = None) -> Any:
    """'retrieval.doc_top_k' 처럼 점 경로로 설정값 조회."""
    node: Any = load_config()
    for key in path.split("."):
        if not isinstance(node, dict) or key not in node:
            return default
        node = node[key]
    return node


def resolve_path(config_key: str) -> Path:
    """paths.* 설정값을 프로젝트 루트 기준 절대경로로 변환."""
    rel = get(f"paths.{config_key}")
    if rel is None:
        raise KeyError(f"config.yaml paths.{config_key} 가 없습니다.")
    return (ROOT / rel).resolve()


# --- 환경변수(.env) 접근 ---

def openai_api_key() -> str:
    return os.environ.get("OPENAI_API_KEY", "").strip()


def openai_base_url() -> str | None:
    v = os.environ.get("OPENAI_BASE_URL", "").strip()
    return v or None


def wiki_contact() -> str:
    return os.environ.get("WIKI_CONTACT", "").strip() or "unknown@example.com"


def khs_api_key() -> str:
    return os.environ.get("KHS_API_KEY", "").strip()
