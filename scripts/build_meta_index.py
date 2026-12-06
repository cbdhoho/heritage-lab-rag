"""F2002 — 국보 메타데이터 색인 (RAG 1).

data/heritage.json → item_text → 임베딩 → heritage_meta upsert (ID = 국보 ID).
재실행해도 같은 ID로 덮어쓰기만 하므로 청크 수가 늘지 않는다 (멱등).

사용법:  python scripts/build_meta_index.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from langchain_core.documents import Document

from src import config
from src.domain.item_text import build_index_text
from src.store import indexer, vectorstore


def build_documents(records: list[dict]) -> tuple[list[Document], list[str]]:
    docs, ids = [], []
    for r in records:
        meta = {
            "heritage_id": r["id"],
            "name": r["name"],
            "era": r["era"],
            "sido": r["sido"],
            "sigungu": r["sigungu"],
            "category": r["category"],
            "location_type": r["location_type"],
            "lat": r["lat"],
            "lng": r["lng"],
            "source_url": r["source_url"],
            "source_type": "heritage_meta",
        }
        docs.append(Document(page_content=build_index_text(r), metadata=meta))
        ids.append(r["id"])
    return docs, ids


def main() -> None:
    heritage_json = config.resolve_path("heritage_json")
    if not heritage_json.exists():
        print(f"[오류] {heritage_json} 없음. 먼저 python scripts/fetch_heritage.py 실행.")
        sys.exit(1)

    records = json.loads(heritage_json.read_text(encoding="utf-8"))
    print(f"로드: {len(records)}건")

    docs, ids = build_documents(records)
    # ID 중복 점검 (국보 ID는 고유해야 함)
    if len(set(ids)) != len(ids):
        print(f"[경고] 중복 ID 존재: {len(ids) - len(set(ids))}개")

    before = vectorstore.count(vectorstore.META_COLLECTION)
    store = vectorstore.get_store(vectorstore.META_COLLECTION)
    print(f"색인 전 heritage_meta 청크 수: {before}")

    print("임베딩 + upsert 중…")
    indexer.upsert(store, docs, ids)

    after = vectorstore.count(vectorstore.META_COLLECTION)
    print(f"색인 후 heritage_meta 청크 수: {after}")
    print(f"\n로드 건수 {len(records)}  ==  색인 청크 수 {after}  → "
          f"{'일치 ✅' if len(records) == after else '불일치 ❌'}")


if __name__ == "__main__":
    main()
