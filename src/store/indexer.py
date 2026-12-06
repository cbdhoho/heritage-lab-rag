"""색인 upsert + ID 규칙 (F2002/F2005).

- 청크 ID를 명시해 upsert하므로 재색인 시 덮어쓰기만 발생(건수 불변) → 멱등.
- Chroma 메타데이터는 str/int/float/bool만 허용하므로 None/리스트 값은 제거한다.
"""
from __future__ import annotations

from typing import Any

from langchain_core.documents import Document
from langchain_chroma import Chroma


def clean_metadata(meta: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in meta.items():
        if v is None:
            continue
        if isinstance(v, (str, int, float, bool)):
            out[k] = v
        else:
            out[k] = str(v)
    return out


def upsert(store: Chroma, docs: list[Document], ids: list[str],
           batch_size: int = 100) -> None:
    """ids를 명시해 문서를 upsert(재실행 시 덮어쓰기)."""
    assert len(docs) == len(ids), "docs와 ids 길이가 다릅니다."
    for d in docs:
        d.metadata = clean_metadata(d.metadata)
    for i in range(0, len(docs), batch_size):
        store.add_documents(documents=docs[i:i + batch_size], ids=ids[i:i + batch_size])
