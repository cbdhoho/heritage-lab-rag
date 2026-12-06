"""사이드바 — 국보 선택, 조건 기반 탐색(F2011), 색인/수집 현황 (F2009/F2012)."""
from __future__ import annotations

import streamlit as st

from src.applog import get_logger
from src.rag import collector
from src.services import item_search

log = get_logger()


def _label(r: dict) -> str:
    return f'{r["name"]} ({r["era"]})' if r.get("era") else r["name"]


def render_sidebar(records: list[dict], by_id: dict, meta_count: int,
                   key_ok: bool) -> str:
    ss = st.session_state

    st.sidebar.subheader("국보 선택")

    # --- 조건 기반 탐색 (F2011) ---
    with st.sidebar.expander("🔎 이런 국보 찾아줘 (조건 탐색)"):
        cond = st.text_input("조건 (자연어)", key="cond_input",
                             placeholder="예: 경북에 있는 신라 석탑")
        if st.button("검색", disabled=not key_ok, key="cond_btn") and cond.strip():
            try:
                with st.spinner("조건에 맞는 국보 선별 중…"):
                    ss["search_results"] = item_search.search_items(cond.strip())
            except Exception:  # noqa: BLE001 — 상세는 로그로 (NF2004)
                log.exception("조건 탐색 실패 (cond=%s)", cond)
                st.error("조건 탐색 중 오류가 발생했습니다. 잠시 후 다시 시도해 주세요.")
        results = ss.get("search_results")
        if results is not None:
            if not results:
                st.warning("조건에 맞는 국보를 찾지 못했습니다. 조건을 바꿔보세요.")
            for r in results:
                if st.button(f'➡ {_label(r)}', key=f'pick_{r["id"]}'):
                    ss["selected_id"] = r["id"]
                    st.rerun()
                if r.get("reason"):
                    st.caption(r["reason"])

    # --- 국보 선택 박스 ---
    ids = [r["id"] for r in records]
    cur = ss.get("selected_id", ids[0])
    if cur not in by_id:
        cur = ids[0]
    sel = st.sidebar.selectbox(
        "국보", options=ids, index=ids.index(cur),
        format_func=lambda i: _label(by_id[i]),
    )
    ss["selected_id"] = sel
    h = by_id[sel]

    # --- 선택 국보 메타 ---
    st.sidebar.divider()
    st.sidebar.metric("국보 메타데이터 색인", f"{meta_count}건")
    st.sidebar.markdown(
        f"**시대** {h.get('era','-')}  \n"
        f"**소재지** {h.get('sido','')} {h.get('sigungu','')}  \n"
        f"**관리자** {h.get('admin','-')}"
    )

    # --- 이 국보로 수집된 문서 (F2012) ---
    cache = collector.load_cache().get(sel, {})
    doc_ids = {d for q in cache.values() for d in q.get("doc_ids", [])}
    st.sidebar.caption(f"수집된 문서 {len(doc_ids)}건")
    for did in doc_ids:
        raw = collector.load_raw(did)
        if raw:
            st.sidebar.caption(f"· {raw['title']}")

    return sel
