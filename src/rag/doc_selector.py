"""프롬프트 2 — 후보 문서 선별 (F2004).

코드 측 보장:
  - 후보 목록에 없는 id는 버린다 (환각 방지).
  - 국보 자체 문서(제목이 국보 명칭과 일치하거나 가장 근접)는 어떤 제외 규칙보다 우선해 항상 포함.
실패 시: 국보 자체 문서만 선별.
"""
from __future__ import annotations

import re

from src.rag import jsonio, prompts


def _norm(s: str) -> str:
    # 공백 제거 + 괄호 안 한자/주석 제거 후 비교용
    s = re.sub(r"\([^)]*\)", "", s or "")
    return re.sub(r"\s+", "", s)


def find_own_doc(candidates: list[dict], heritage_name: str) -> str | None:
    """국보 자체를 다룬 문서 id를 찾는다. 제목이 명칭에 가장 근접한 후보."""
    if not candidates:
        return None
    nname = _norm(heritage_name)
    best_id, best_score = None, 0
    for c in candidates:
        nt = _norm(c["title"])
        if not nt:
            continue
        if nt == nname:
            return c["id"]
        # 포함 관계 기반 점수 (제목이 명칭에 포함되거나 그 반대)
        if nt in nname or nname in nt:
            score = len(nt)
            if score > best_score:
                best_id, best_score = c["id"], score
    return best_id


def select_docs(chat, heritage_name: str, question: str,
                candidates: list[dict], max_docs: int) -> list[str]:
    valid_ids = {c["id"] for c in candidates}
    cand_text = "\n".join(
        f'- id={c["id"]} | 제목: {c["title"]} | 요약: {c["snippet"]}'
        for c in candidates
    )
    user = prompts.DOC_SELECT_USER.format(
        heritage_name=heritage_name, question=question,
        candidates=cand_text, max_docs=max_docs,
    )
    result = jsonio.invoke_json(chat, prompts.DOC_SELECT_SYSTEM, user)

    selected: list[str] = []
    if isinstance(result, dict):
        for sid in result.get("selected", []):
            if sid in valid_ids and sid not in selected:  # 환각 방지
                selected.append(sid)

    # 국보 자체 문서 강제 포함(맨 앞)
    own = find_own_doc(candidates, heritage_name)
    if own and own not in selected:
        selected.insert(0, own)
    return selected
