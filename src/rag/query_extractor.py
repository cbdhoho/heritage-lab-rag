"""프롬프트 1 — 검색어 추출 (F2003).

코드 측 보장: LLM 출력과 무관하게 국보 명칭을 항상 검색어 목록 맨 앞에 둔다.
실패 시: 국보 명칭 하나만으로 진행.
"""
from __future__ import annotations

from src import config
from src.rag import jsonio, prompts


def _dedupe(seq: list[str]) -> list[str]:
    seen, out = set(), []
    for q in seq:
        q = q.strip()
        if q and q not in seen:
            seen.add(q)
            out.append(q)
    return out


def extract_queries(chat, heritage: dict, question: str) -> list[str]:
    name = (heritage.get("name") or "").strip()
    user = prompts.QUERY_EXTRACT_USER.format(
        heritage_summary=prompts.heritage_summary(heritage),
        question=question,
    )
    result = jsonio.invoke_json(chat, prompts.QUERY_EXTRACT_SYSTEM, user)

    llm_queries = [str(q) for q in result] if isinstance(result, list) else []
    max_q = int(config.get("collection.max_queries", 4))
    # 국보 명칭을 항상 맨 앞에 강제 포함
    return _dedupe([name, *llm_queries])[:max_q]
