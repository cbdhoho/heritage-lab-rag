"""F2011 — 조건 기반 국보 탐색.

자연어 조건 → heritage_meta 후보 유사도 검색 → LLM 선별 → 카드용 결과.
"""
from __future__ import annotations

from src import config
from src.llm import get_chat
from src.rag import jsonio, prompts
from src.store import vectorstore


def search_items(condition: str) -> list[dict]:
    k = int(config.get("condition_search.candidate_k", 20))
    store = vectorstore.get_store(vectorstore.META_COLLECTION)
    hits = store.similarity_search(condition, k=k)

    candidates = []
    for d in hits:
        m = d.metadata
        candidates.append({
            "id": m.get("heritage_id"),
            "name": m.get("name", ""),
            "era": m.get("era", ""),
            "sido": m.get("sido", ""),
            "sigungu": m.get("sigungu", ""),
            "category": m.get("category", ""),
        })
    if not candidates:
        return []

    cand_text = "\n".join(
        f'- id={c["id"]} | {c["name"]} | 시대:{c["era"]} | 소재:{c["sido"]} {c["sigungu"]} | 분류:{c["category"]}'
        for c in candidates
    )
    user = prompts.CONDITION_USER.format(condition=condition, candidates=cand_text)
    result = jsonio.invoke_json(get_chat(), prompts.CONDITION_SYSTEM, user)

    valid = {c["id"]: c for c in candidates}
    out = []
    if isinstance(result, dict):
        for m in result.get("matches", []):
            cid = m.get("id") if isinstance(m, dict) else None
            if cid in valid and cid not in {o["id"] for o in out}:  # 환각/중복 제거
                out.append({**valid[cid], "reason": m.get("reason", "")})
    return out
