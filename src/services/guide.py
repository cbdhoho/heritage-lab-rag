"""F2010 ① 관람 가이드.

메타 청크 + "관람 포인트/구조/특징/양식" 고정 질문으로 검색한 근거를 바탕으로
현장 관람 포인트 3~5개를 생성한다. 일반 Q&A와 같은 수집·검색 파이프라인을 재사용.
"""
from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage

from src.llm import get_chat
from src.rag import citations, collector, prompts, retriever
from src.rag.graph import format_evidence
from src.services.qa import QAResult

GUIDE_QUESTION = "이 국보의 관람 포인트, 구조, 특징, 양식"


def make_guide(heritage: dict) -> QAResult:
    chat = get_chat()
    collect = collector.ensure_documents(chat, heritage, GUIDE_QUESTION)
    contexts = retriever.retrieve(heritage["id"], GUIDE_QUESTION)

    user = prompts.GUIDE_USER.format(
        evidence=format_evidence(contexts),
        heritage_name=heritage["name"],
    )
    resp = chat.invoke([
        SystemMessage(content=prompts.GUIDE_SYSTEM),
        HumanMessage(content=user),
    ])
    answer = resp.content if isinstance(resp.content, str) else str(resp.content)
    used = citations.filter_used(contexts, answer)
    return QAResult(answer, contexts, used, collect, no_citation=(len(used) == 0))
