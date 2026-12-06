"""근거 검색 및 병합 (F2006).

  - heritage_meta에서 선택 국보 청크를 ID로 직접 조회 (검색 없이 항상 포함)
  - heritage_docs에서 filter={heritage_id} + 질문 유사도 검색 (doc_top_k, similarity|mmr)
  - 병합: 메타 1건 → 문서 청크 순
  - 중복 제거: 청크 ID 기준 + 본문 정규화 해시 기준
"""
from __future__ import annotations

import hashlib
import re

from src import config
from src.store import vectorstore

SOURCE_LABELS = {
    "heritage_meta": "국보 메타데이터",
    "wikipedia": "위키백과",
    "palace_api": "궁궐·종묘 해설",
}


def _norm_hash(text: str) -> str:
    return hashlib.md5(re.sub(r"\s+", "", text or "").encode("utf-8")).hexdigest()


def _meta_context(heritage_id: str) -> dict | None:
    store = vectorstore.get_store(vectorstore.META_COLLECTION)
    got = store.get(ids=[heritage_id], include=["documents", "metadatas"])
    docs = got.get("documents") or []
    if not docs:
        return None
    meta = (got.get("metadatas") or [{}])[0]
    return {
        "chunk_id": heritage_id,
        "text": docs[0],
        "doc_title": meta.get("name", ""),
        "source_url": meta.get("source_url", ""),
        "source_type": "heritage_meta",
    }


def meta_context(heritage_id: str) -> dict | None:
    """선택 국보의 메타 청크 1건 (course 등에서 근거로 사용)."""
    return _meta_context(heritage_id)


def _doc_contexts(heritage_id: str, question: str,
                  search_type: str | None = None) -> list[dict]:
    store = vectorstore.get_store(vectorstore.DOCS_COLLECTION)
    k = int(config.get("retrieval.doc_top_k", 5))
    search_type = search_type or config.get("retrieval.search_type", "similarity")
    search_kwargs = {"k": k, "filter": {"heritage_id": heritage_id}}
    if search_type == "mmr":
        search_kwargs["fetch_k"] = int(config.get("retrieval.mmr_fetch_k", 20))
        search_kwargs["lambda_mult"] = float(config.get("retrieval.mmr_lambda", 0.5))

    retriever = store.as_retriever(search_type=search_type, search_kwargs=search_kwargs)
    results = retriever.invoke(question)

    out = []
    for d in results:
        m = d.metadata
        chunk_id = f"{m.get('heritage_id')}:{m.get('doc_id')}:{m.get('chunk_index')}"
        out.append({
            "chunk_id": chunk_id,
            "text": d.page_content,
            "doc_title": m.get("doc_title", ""),
            "source_url": m.get("source_url", ""),
            "source_type": m.get("source_type", "wikipedia"),
        })
    return out


def retrieve(heritage_id: str, question: str,
             search_type: str | None = None) -> list[dict]:
    """메타 1건(항상) + 문서 청크를 병합·중복 제거해 번호 매긴 근거 목록 반환.

    search_type을 넘기면 config 값을 무시하고 해당 검색 방식을 쓴다(F2014 비교용).
    """
    merged: list[dict] = []
    meta = _meta_context(heritage_id)
    if meta:
        merged.append(meta)
    merged.extend(_doc_contexts(heritage_id, question, search_type=search_type))

    # 중복 제거: 청크 ID + 본문 정규화 해시
    seen_ids, seen_hashes, deduped = set(), set(), []
    for c in merged:
        h = _norm_hash(c["text"])
        if c["chunk_id"] in seen_ids or h in seen_hashes:
            continue
        seen_ids.add(c["chunk_id"])
        seen_hashes.add(h)
        deduped.append(c)

    # 근거 번호 부여
    for n, c in enumerate(deduped, 1):
        c["n"] = n
    return deduped


def source_label(source_type: str) -> str:
    return SOURCE_LABELS.get(source_type, source_type)
