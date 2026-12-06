"""Chat / Embedding 클라이언트 생성 (OpenAI 호환 엔드포인트).

키·엔드포인트는 src.config를 통해 .env에서만 읽는다 (NF2003). 도메인 비종속.
"""
from __future__ import annotations

from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from src import config


def get_embeddings() -> OpenAIEmbeddings:
    return OpenAIEmbeddings(
        model=config.get("llm.embedding_model"),
        api_key=config.openai_api_key(),
        base_url=config.openai_base_url(),
    )


def get_chat(temperature: float | None = None) -> ChatOpenAI:
    temp = config.get("llm.temperature", 0.2) if temperature is None else temperature
    return ChatOpenAI(
        model=config.get("llm.chat_model"),
        temperature=temp,
        api_key=config.openai_api_key(),
        base_url=config.openai_base_url(),
    )
