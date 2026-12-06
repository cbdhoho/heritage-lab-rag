"""F2005 검증 — data/raw 기준으로 heritage_docs 재색인 (청크 설정 비교용).

외부 재수집 없이 저장된 원문(data/raw)만으로 다시 청킹·색인한다.
config.yaml의 chunk_size/chunk_overlap을 바꾼 뒤 실행하면 청크 수 변화를 확인할 수 있다.

사용법:  python scripts/reindex_docs.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import config
from src.rag import collector
from src.store import vectorstore


def main() -> None:
    heritage_json = config.resolve_path("heritage_json")
    id_to_name = {}
    if heritage_json.exists():
        for r in json.loads(heritage_json.read_text(encoding="utf-8")):
            id_to_name[r["id"]] = r["name"]

    cache = collector.load_cache()
    if not cache:
        print("[안내] 수집 캐시가 비어 있습니다. 먼저 질문을 실행해 문서를 수집하세요.")
        return

    before = vectorstore.count(vectorstore.DOCS_COLLECTION)
    print(f"재색인 전 heritage_docs 청크 수: {before}")
    print(f"현재 설정 — chunk_size={config.get('chunking.chunk_size')}, "
          f"chunk_overlap={config.get('chunking.chunk_overlap')}")

    # 깨끗한 비교를 위해 컬렉션을 비우고 다시 채운다
    vectorstore.reset_collection(vectorstore.DOCS_COLLECTION)

    pairs = 0   # (heritage, doc) 재색인 수
    for heritage_id, queries in cache.items():
        name = id_to_name.get(heritage_id, heritage_id)
        done: set[str] = set()
        for query, info in queries.items():
            for doc_id in info.get("doc_ids", []):
                if doc_id in done:
                    continue
                doc = collector.load_raw(doc_id)
                if not doc:
                    continue
                collector._index_doc(doc, heritage_id, name, query)
                done.add(doc_id)
                pairs += 1

    after = vectorstore.count(vectorstore.DOCS_COLLECTION)
    print(f"재색인한 (국보,문서) 조합: {pairs}개")
    print(f"재색인 후 heritage_docs 청크 수: {after}")


if __name__ == "__main__":
    main()
