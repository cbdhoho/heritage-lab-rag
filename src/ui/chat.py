"""대화 기록 렌더링 (F2009 — 국보별 분리는 app.py의 session_state가 관리)."""
from __future__ import annotations

import streamlit as st

from src.ui.evidence import render_evidence


def render_history(history: list[dict]) -> None:
    for turn in history:
        with st.chat_message("user"):
            st.markdown(turn["question"])
        with st.chat_message("assistant"):
            st.markdown(turn["answer"])
            render_evidence(turn.get("used_contexts", []),
                            no_citation=turn.get("no_citation", False))
