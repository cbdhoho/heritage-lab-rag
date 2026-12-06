"""F2014 — similarity vs MMR 검색 비교.

같은 질문에 대해 두 검색 방식의 근거 목록을 나란히 뽑아 docs/mmr_comparison.md로 저장.
MMR은 후보를 fetch_k개 가져와 다양성(lambda) 기준으로 k개를 고른다.

사용법:  python scripts/compare_search.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import config
from src.rag import collector, retriever
from src.llm import get_chat

QUESTION = "석굴암의 구조와 조각은 어떤 특징이 있나?"


def _rows(contexts: list[dict]) -> str:
    out = []
    for c in contexts:
        label = retriever.source_label(c["source_type"])
        snippet = c["text"][:50].replace("\n", " ")
        out.append(f"| {c['n']} | {label} | `{c['chunk_id']}` | {snippet}… |")
    return "\n".join(out)


def main() -> None:
    recs = json.loads(config.resolve_path("heritage_json").read_text(encoding="utf-8"))
    h = next(r for r in recs if "석굴암" in r["name"])

    # 비교 전 문서가 색인돼 있도록 수집 보장
    collector.ensure_documents(get_chat(), h, QUESTION)

    sim = retriever.retrieve(h["id"], QUESTION, search_type="similarity")
    mmr = retriever.retrieve(h["id"], QUESTION, search_type="mmr")

    sim_ids = [c["chunk_id"] for c in sim]
    mmr_ids = [c["chunk_id"] for c in mmr]
    only_sim = [i for i in sim_ids if i not in mmr_ids]
    only_mmr = [i for i in mmr_ids if i not in sim_ids]

    md = f"""# similarity vs MMR 검색 비교 (F2014)

- 대상 국보: **{h['name']}**
- 질문: **{QUESTION}**
- 설정: `doc_top_k={config.get('retrieval.doc_top_k')}`, `mmr_fetch_k={config.get('retrieval.mmr_fetch_k')}`, `mmr_lambda={config.get('retrieval.mmr_lambda')}`

## similarity 근거 목록
| # | 출처 | 청크 ID | 본문 앞부분 |
|---|---|---|---|
{_rows(sim)}

## MMR 근거 목록
| # | 출처 | 청크 ID | 본문 앞부분 |
|---|---|---|---|
{_rows(mmr)}

## 차이
- similarity에만 있는 청크: {only_sim or '없음'}
- MMR에만 있는 청크: {only_mmr or '없음'}

MMR은 유사도 상위에서 **내용이 겹치는 청크를 덜어내고 다양성을 확보**하므로, 유사도만으로는
상위에 몰리던 비슷한 조각 대신 서로 다른 부분을 다룬 청크가 근거에 들어온다.
"""
    out = ROOT / "docs" / "mmr_comparison.md"
    out.write_text(md, encoding="utf-8")
    print(f"저장: {out}")
    print(f"similarity 청크: {sim_ids}")
    print(f"MMR 청크:        {mmr_ids}")
    print(f"MMR에만: {only_mmr} / similarity에만: {only_sim}")


if __name__ == "__main__":
    main()
