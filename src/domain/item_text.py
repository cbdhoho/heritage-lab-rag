"""국보 1건 → 색인 텍스트 (F2001, PLANNING §3.1, 도메인 종속).

빈 필드는 줄째 생략한다("없음" 같은 문자열을 넣지 않음 — 검색 노이즈).
"""
from __future__ import annotations

# 임베딩 입력 한도 대비 설명 본문 상한 (문자). 초과 시 잘라낸다 (§3.1).
MAX_DESCRIPTION_CHARS = 6000


def build_index_text(h: dict) -> str:
    """heritage dict → 색인용 단일 텍스트."""
    name = h.get("name", "")
    hanja = h.get("name_hanja", "")
    title = f"[국보] {name}" + (f" ({hanja})" if hanja else "")

    sido = h.get("sido", "")
    sigungu = h.get("sigungu", "")
    address = h.get("address", "")
    loc = " ".join(x for x in (sido, sigungu) if x)
    if address:
        loc = (loc + f" ({address})").strip()

    owner = h.get("owner", "")
    admin = h.get("admin", "")
    if owner and admin:
        owner_admin = f"{owner} / {admin}"
    else:
        owner_admin = owner or admin

    desc = h.get("description", "") or ""
    if len(desc) > MAX_DESCRIPTION_CHARS:
        desc = desc[:MAX_DESCRIPTION_CHARS].rstrip() + " …"

    # (라벨, 값) — 값이 비면 해당 줄 생략
    rows = [
        ("분류", h.get("category", "")),
        ("시대", h.get("era", "")),
        ("소재지", loc),
        ("소유자/관리자", owner_admin),
        ("지정일", h.get("designated_date", "")),
        ("수량", h.get("quantity", "")),
        ("설명", desc),
    ]
    lines = [title]
    lines += [f"{label}: {value}" for label, value in rows if value]
    return "\n".join(lines)
