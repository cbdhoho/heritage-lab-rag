"""ChromaDB 벡터스토어 — 컬렉션 생성·조회·건수 (명세 2.3, F2002/F2005).

컬렉션 2개(PLANNING §4):
  - heritage_meta : 국보 1건 = 청크 1개 (RAG 1)
  - heritage_docs : 외부 문서 청크 (RAG 2)
둘 다 같은 persist_directory(설정값)를 공유한다. 도메인 비종속.
"""
from __future__ import annotations

from functools import lru_cache

from langchain_chroma import Chroma

from src import config
from src.llm import get_embeddings

META_COLLECTION = "heritage_meta"
DOCS_COLLECTION = "heritage_docs"


@lru_cache(maxsize=None)
def get_store(collection_name: str) -> Chroma:
    return Chroma(
        collection_name=collection_name,
        embedding_function=get_embeddings(),
        persist_directory=str(config.resolve_path("chroma_dir")),
    )


def count(collection_name: str) -> int:
    return get_store(collection_name)._collection.count()


def reset_collection(collection_name: str) -> None:
    """컬렉션을 비운다(재색인 비교용). 삭제 후 캐시를 지워 다음 조회 때 재생성."""
    try:
        get_store(collection_name).delete_collection()
    except Exception:  # noqa: BLE001 — 없으면 무시
        pass
    get_store.cache_clear()
