"""F2015 — RAG 사용 전후 답변 품질 비교.

대표 질문(§1.3)에 대해 RAG 없이(LLM 단독) / RAG 있이(근거 기반) 답을 각각 받아
사실 정확성·근거 제시·모르는 것 처리 기준으로 docs/rag_comparison.md에 정리한다.

사용법:  python scripts/compare_rag.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from langchain_core.messages import HumanMessage, SystemMessage

from src import config
from src.llm import get_chat
from src.services import qa

# (질문, 대상 국보 찾을 키워드)
QUESTIONS = [
    ("석굴암은 언제, 누가 만들기 시작했나?", "석굴암"),
    ("숭례문 화재 이후 복원은 어떤 과정을 거쳐 언제 끝났나?", "숭례문"),
    ("훈민정음 해례본은 현재 어디에 소장되어 있나?", "훈민정음"),
    ("불국사 다보탑과 석가탑은 구조가 어떻게 다른가?", "다보탑"),
    ("성덕대왕신종의 다른 이름과 그 이름이 붙은 유래는?", "성덕대왕신종"),
    ("석굴암 본존불의 정확한 무게는 몇 kg인가?", "석굴암"),  # 문서에 없음
]


def no_rag_answer(chat, question: str) -> str:
    resp = chat.invoke([
        SystemMessage(content="당신은 대한민국 국가유산 해설사입니다. 질문에 간결히 답하세요."),
        HumanMessage(content=question),
    ])
    return resp.content if isinstance(resp.content, str) else str(resp.content)


def main() -> None:
    recs = json.loads(config.resolve_path("heritage_json").read_text(encoding="utf-8"))
    chat = get_chat()

    sections = []
    for q, kw in QUESTIONS:
        h = next((r for r in recs if kw in r["name"]), None)
        if not h:
            continue
        print(f"처리 중: {q[:30]}… ({h['name']})")
        plain = no_rag_answer(chat, q)
        res = qa.answer_question(h, q)
        cited = ", ".join(f"[근거 {c['n']}]" for c in res.used_contexts) or "없음"

        sections.append(f"""### Q. {q}
- 대상 국보: **{h['name']}**

**RAG 없음 (LLM 단독)**
> {plain.strip()}

**RAG 있음 (근거 기반)**
> {res.answer.strip()}

- 인용 근거: {cited}
- 모르는 것 처리: {'"확인되지 않습니다"로 답함' if res.no_citation else '근거로 답함'}
""")

    md = ("# RAG 사용 전후 품질 비교 (F2015)\n\n"
          "대표 질문에 대해 RAG 없이(LLM 단독)와 RAG 있이(근거 기반)를 비교한다.\n"
          "기준: ① 사실 정확성 ② 근거 제시 여부 ③ 모르는 것을 모른다고 답하는지.\n\n"
          "## 요약\n"
          "- RAG 없음: 그럴듯하지만 출처 없이 단정 → 사실 오류·환각 위험. 모르는 것도 지어낼 수 있음.\n"
          "- RAG 있음: 근거 목록의 내용만 사용하고 `[근거 n]`을 제시. 문서에 없으면 "
          "\"확인되지 않습니다\"로 답해 환각을 막음.\n\n"
          + "\n".join(sections))
    out = ROOT / "docs" / "rag_comparison.md"
    out.write_text(md, encoding="utf-8")
    print(f"\n저장: {out}")


if __name__ == "__main__":
    main()
