"""질의응답 오케스트레이션 (F2006~F2008 묶음).

수집(그래프 바깥) → LangGraph(retrieve/generate) → 인용 근거 추출.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from src.llm import get_chat
from src.rag import citations, collector
from src.rag.collector import CollectResult
from src.rag.graph import get_graph


@dataclass
class QAResult:
    answer: str
    contexts: list[dict] = field(default_factory=list)       # 검색된 전체 근거
    used_contexts: list[dict] = field(default_factory=list)  # 답변에 실제 인용된 근거
    collect: CollectResult = field(default_factory=CollectResult)
    no_citation: bool = False


def answer_question(heritage: dict, question: str,
                    history: list[dict] | None = None,
                    collect: CollectResult | None = None) -> QAResult:
    # 수집 단계(이미 수집했다면 collect를 넘겨 재수집 생략 가능)
    if collect is None:
        collect = collector.ensure_documents(get_chat(), heritage, question)

    state = get_graph().invoke({
        "heritage_id": heritage["id"],
        "question": question,
        "history": history or [],
    })
    contexts = state.get("contexts", [])
    answer = state.get("answer", "")
    used = citations.filter_used(contexts, answer)
    return QAResult(
        answer=answer,
        contexts=contexts,
        used_contexts=used,
        collect=collect,
        no_citation=(len(used) == 0),
    )
