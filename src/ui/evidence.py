"""근거 목록 렌더링 (F2008)."""
from __future__ import annotations

import streamlit as st

from src.rag.retriever import source_label


def render_evidence(used_contexts: list[dict], *, no_citation: bool) -> None:
    if no_citation or not used_contexts:
        st.info("이 답변에는 인용된 근거가 없습니다.")
        return
    with st.expander(f"답변에 사용한 근거 {len(used_contexts)}건", expanded=True):
        for c in used_contexts:
            label = source_label(c["source_type"])
            url = c.get("source_url") or ""
            link = f"[원문]({url})" if url else ""
            st.markdown(f"**[근거 {c['n']}]** {c.get('doc_title','')} · {label} · {link}")
