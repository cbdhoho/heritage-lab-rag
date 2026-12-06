"""[근거 n] 파싱 → 실제 인용된 근거만 추출 (F2008)."""
from __future__ import annotations

import re

_CITE = re.compile(r"\[근거\s*(\d+)\]")


def used_citations(answer: str) -> list[int]:
    """답변 본문에서 인용된 근거 번호(중복 제거, 등장 순)."""
    seen, out = set(), []
    for m in _CITE.finditer(answer or ""):
        n = int(m.group(1))
        if n not in seen:
            seen.add(n)
            out.append(n)
    return out


def filter_used(contexts: list[dict], answer: str) -> list[dict]:
    """답변에 실제 인용된 근거만 남긴다. 인용 0개면 빈 리스트."""
    used = set(used_citations(answer))
    return [c for c in contexts if c.get("n") in used]
