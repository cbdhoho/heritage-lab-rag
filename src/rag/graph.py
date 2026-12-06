"""LangGraph — retrieve → generate 2노드 (F2007).

retrieve: 근거 검색·병합 (retriever)
generate: 근거 번호·출처 유형 라벨 부여 후 프롬프트 3으로 답변 생성
"""
from __future__ import annotations

from typing import TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph

from src.llm import get_chat
from src.rag import citations, prompts, retriever

HISTORY_TURNS = 3


class QAState(TypedDict, total=False):
    heritage_id: str
    question: str
    history: list[dict]          # [{"question":..., "answer":...}, ...] 같은 국보
    contexts: list[dict]         # {n, chunk_id, text, doc_title, source_url, source_type}
    answer: str
    used_citations: list[int]


def format_evidence(contexts: list[dict]) -> str:
    blocks = []
    for c in contexts:
        label = retriever.source_label(c["source_type"])
        src = c.get("source_url") or "국가유산청"
        title = c.get("doc_title", "")
        blocks.append(f"[근거 {c['n']}] ({label}) {title} — {src}\n{c['text']}")
    return "\n\n".join(blocks) if blocks else "(근거 없음)"


def format_history(history: list[dict] | None) -> str:
    if not history:
        return ""
    recent = history[-HISTORY_TURNS:]
    lines = ["[이전 대화]"]
    for turn in recent:
        q = turn.get("question", "")
        a = turn.get("answer", "")
        lines.append(f"Q: {q}\nA: {a}")
    return "\n".join(lines) + "\n\n"


def _retrieve_node(state: QAState) -> dict:
    return {"contexts": retriever.retrieve(state["heritage_id"], state["question"])}


def _generate_node(state: QAState) -> dict:
    contexts = state.get("contexts", [])
    user = prompts.ANSWER_USER.format(
        evidence=format_evidence(contexts),
        history_block=format_history(state.get("history")),
        question=state["question"],
    )
    resp = get_chat().invoke([
        SystemMessage(content=prompts.ANSWER_SYSTEM),
        HumanMessage(content=user),
    ])
    answer = resp.content if isinstance(resp.content, str) else str(resp.content)
    return {"answer": answer, "used_citations": citations.used_citations(answer)}


def build_graph():
    g = StateGraph(QAState)
    g.add_node("retrieve", _retrieve_node)
    g.add_node("generate", _generate_node)
    g.add_edge(START, "retrieve")
    g.add_edge("retrieve", "generate")
    g.add_edge("generate", END)
    return g.compile()


_graph = None


def get_graph():
    global _graph
    if _graph is None:
        _graph = build_graph()
    return _graph


def get_mermaid() -> str:
    return get_graph().get_graph().draw_mermaid()
