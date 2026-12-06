"""검색어 → 후보 → 선별 → 수집 → 색인 + 캐시 (F2004/F2005, NF2002).

그래프 바깥의 수집 단계(services/qa.py에서 호출). 외부 호출을 줄이기 위해:
  - 같은 (heritage_id, query) 조합은 다시 검색/수집하지 않는다 (캐시).
  - 문서 원문은 data/raw/{doc_id}.json에 저장해 재색인 시 재수집하지 않는다.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date

from langchain_core.documents import Document

from src import config
from src.domain.sources import palace_api, wikipedia
from src.rag import doc_selector, query_extractor
from src.store import chunking, indexer, vectorstore


# --- 캐시 / 원문 저장 ---

def _cache_path():
    return config.resolve_path("cache_file")


def _raw_path(doc_id: str):
    return config.resolve_path("raw_dir") / f"{doc_id}.json"


def load_cache() -> dict:
    p = _cache_path()
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {}


def save_cache(cache: dict) -> None:
    p = _cache_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")


def save_raw(doc: dict) -> None:
    p = _raw_path(doc["doc_id"])
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")


def load_raw(doc_id: str) -> dict | None:
    p = _raw_path(doc_id)
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return None


@dataclass
class CollectResult:
    queries: list[str] = field(default_factory=list)
    skipped_queries: list[str] = field(default_factory=list)   # 캐시로 건너뜀
    candidate_count: int = 0
    collected_titles: list[str] = field(default_factory=list)  # 이번에 새로 색인
    external_calls: int = 0                                    # 외부 호출 횟수


def _index_doc(doc: dict, heritage_id: str, heritage_name: str, query: str,
               single_chunk: bool = False) -> int:
    """문서 1건을 청킹해 heritage_docs에 upsert. 색인한 청크 수 반환.

    single_chunk=True이면 분할하지 않고 1청크로 색인한다 (F2016: 해설 API처럼
    항목이 짧은 출처는 항목=1청크로 두는 편이 자연스럽다).
    """
    chunks = [doc["text"]] if single_chunk else chunking.split_text(doc["text"])
    collected_at = date.today().isoformat()
    docs, ids = [], []
    for seq, chunk in enumerate(chunks):
        meta = {
            "heritage_id": heritage_id,
            "heritage_name": heritage_name,
            "doc_id": doc["doc_id"],
            "doc_title": doc["title"],
            "source_url": doc["url"],
            "source_type": doc["source_type"],
            "query": query,
            "collected_at": collected_at,
            "chunk_index": seq,
        }
        docs.append(Document(page_content=chunk, metadata=meta))
        ids.append(f"{heritage_id}:{doc['doc_id']}:{seq}")
    if docs:
        indexer.upsert(vectorstore.get_store(vectorstore.DOCS_COLLECTION), docs, ids)
    return len(docs)


def ensure_documents(chat, heritage: dict, question: str) -> CollectResult:
    heritage_id = heritage["id"]
    heritage_name = heritage["name"]
    res = CollectResult()

    cache = load_cache()
    h_cache = cache.setdefault(heritage_id, {})

    # 1) 검색어 추출 (국보 명칭 강제 포함)
    res.queries = query_extractor.extract_queries(chat, heritage, question)

    # 2) 캐시에 없는 검색어만 위키 검색 → 후보 수집
    candidates: dict[str, dict] = {}   # id -> candidate (중복 제거)
    cand_per_q = int(config.get("collection.candidates_per_query", 5))
    already_collected = {d for q in h_cache.values() for d in q.get("doc_ids", [])}

    for q in res.queries:
        if q in h_cache:
            res.skipped_queries.append(q)
            continue
        try:
            hits = wikipedia.search(q, limit=cand_per_q)
            res.external_calls += 1
        except Exception:  # noqa: BLE001
            hits = []
        for h in hits:
            candidates.setdefault(h["id"], h)
    res.candidate_count = len(candidates)

    # 검색을 돌린 검색어들 (캐시에 기록할 대상)
    searched_queries = [q for q in res.queries if q not in res.skipped_queries]
    if not searched_queries:
        return res  # 전부 캐시 → 외부 호출 0

    # 3) 후보 선별 (국보 자체 문서 강제 포함)
    max_docs = int(config.get("collection.max_docs_per_query", 2))
    cand_list = list(candidates.values())
    selected_ids = doc_selector.select_docs(
        chat, heritage_name, question, cand_list, max_docs,
    ) if cand_list else []
    id_to_cand = {c["id"]: c for c in cand_list}

    # 4) 선별 문서 본문·URL 수집 → raw 저장 → 청킹 → 색인
    newly_collected: list[str] = []
    for did in selected_ids:
        if did in already_collected:
            continue  # 같은 국보에 이미 수집된 문서
        cand = id_to_cand.get(did)
        if not cand:
            continue
        doc = load_raw(did)
        if doc is None:
            try:
                doc = wikipedia.fetch_page(cand["pageid"])
                res.external_calls += 1
            except Exception:  # noqa: BLE001
                doc = None
            if doc:
                save_raw(doc)
        if not doc:
            continue
        self_query = cand.get("title", question)
        _index_doc(doc, heritage_id, heritage_name, self_query)
        newly_collected.append(did)
        res.collected_titles.append(doc["title"])

    # 4b) (F2016) 궁궐·종묘 해설 API — 국보가 궁궐/종묘 구성요소면 두 번째 출처로 결합.
    #     해설은 항목이 짧아 1항목=1청크로 색인(위키의 설정 청킹과 다른 방식).
    #     이미 이 국보에 palace 문서를 수집했으면 다시 호출하지 않는다(NF2002).
    if not any(d.startswith("palace-") for d in already_collected):
        pdocs = palace_api.docs_for_heritage(heritage_name)
        if pdocs:
            res.external_calls += 1  # 목록 1회 호출
        for pdoc in pdocs:
            if pdoc["doc_id"] in newly_collected:
                continue
            save_raw(pdoc)
            _index_doc(pdoc, heritage_id, heritage_name, heritage_name, single_chunk=True)
            newly_collected.append(pdoc["doc_id"])
            res.collected_titles.append(f'[궁궐·종묘 해설] {pdoc["title"]}')

    # 5) 캐시 기록: 검색한 검색어마다 collected_at + 이번 수집 doc_ids
    collected_at = date.today().isoformat()
    for q in searched_queries:
        h_cache[q] = {"collected_at": collected_at, "doc_ids": newly_collected}
    save_cache(cache)

    return res
