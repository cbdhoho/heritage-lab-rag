"""설정 기반 청킹 (F2005). chunk_size / chunk_overlap은 config.yaml에서만 조정."""
from __future__ import annotations

from langchain_text_splitters import RecursiveCharacterTextSplitter

from src import config


def get_splitter() -> RecursiveCharacterTextSplitter:
    return RecursiveCharacterTextSplitter(
        chunk_size=int(config.get("chunking.chunk_size", 1000)),
        chunk_overlap=int(config.get("chunking.chunk_overlap", 200)),
        separators=["\n\n", "\n", ". ", " ", ""],
    )


def split_text(text: str) -> list[str]:
    return [c for c in get_splitter().split_text(text or "") if c.strip()]
