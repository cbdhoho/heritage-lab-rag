"""국보 해설사 (Heritage Lab) — Streamlit 진입점 (F2009~F2012 + 지도)."""
from __future__ import annotations

import json

import streamlit as st

from src import config
from src.applog import get_logger
from src.services import course as course_svc
from src.services import guide as guide_svc
from src.services import qa
from src.store import vectorstore
from src.ui import map3d
from src.ui.chat import render_history
from src.ui.evidence import render_evidence
from src.ui.sidebar import render_sidebar

st.set_page_config(page_title="국보 해설사", page_icon="🏛️", layout="wide")
log = get_logger()

# 사용자에게 보일 안전한 오류 문구 (상세는 로그로 — NF2004)
ERR_MSG = "처리 중 오류가 발생했습니다. 잠시 후 다시 시도해 주세요."


@st.cache_data
def load_records() -> list[dict]:
    p = config.resolve_path("heritage_json")
    if not p.exists():
        return []
    return json.loads(p.read_text(encoding="utf-8"))


def safe_meta_count() -> int:
    try:
        return vectorstore.count(vectorstore.META_COLLECTION)
    except Exception:  # noqa: BLE001
        return 0


def main() -> None:
    ss = st.session_state
    ss.setdefault("histories", {})      # heritage_id -> [turns]
    ss.setdefault("guides", {})         # heritage_id -> QAResult
    ss.setdefault("courses", {})        # heritage_id -> CourseResult

    st.title("🏛️ 국보 해설사")
    st.caption("국가유산청 공공데이터와 한국어 위키백과를 근거로 답하는 국보 RAG 서비스")

    records = load_records()
    meta_count = safe_meta_count()
    key_ok = bool(config.openai_api_key())

    # --- 안내 상태 (§12.1) ---
    if not records or meta_count == 0:
        st.warning(
            "색인이 없습니다. 먼저 아래를 실행하세요:\n\n"
            "```\npython scripts/fetch_heritage.py\npython scripts/build_meta_index.py\n```"
        )
        st.stop()
    if not key_ok:
        st.warning("LLM API 키가 설정되지 않았습니다. `.env`의 `OPENAI_API_KEY`를 확인하세요.")

    by_id = {r["id"]: r for r in records}
    selected_id = render_sidebar(records, by_id, meta_count, key_ok)
    h = by_id[selected_id]
    history = ss["histories"].setdefault(selected_id, [])

    # --- 메인 헤더 ---
    left, right = st.columns([3, 1])
    with left:
        st.header(f'{h["name"]} ({h.get("era","")})')
        st.caption(f'{h.get("category","")} · {h.get("sido","")} {h.get("sigungu","")}')
    with right:
        if h.get("image_url"):
            try:
                st.image(h["image_url"], width="stretch")
            except Exception:  # noqa: BLE001
                pass

    tab_qa, tab_guide, tab_course, tab_map = st.tabs(
        ["💬 질의응답", "🧭 관람 가이드", "🗺️ 탐방 코스", "🌏 3D 지도"]
    )

    # --- 질의응답 (F2009) ---
    with tab_qa:
        render_history(history)
        with st.form(key=f"qa_form_{selected_id}", clear_on_submit=True):
            question = st.text_input("질문", placeholder="예: 석굴암은 언제, 누가 만들기 시작했나?")
            submitted = st.form_submit_button("질문하기", disabled=not key_ok)
        if submitted and question.strip():
            try:
                with st.status("문서 수집·답변 생성 중…", expanded=True) as status:
                    st.write("관련 외부 문서를 찾는 중…")
                    res = qa.answer_question(h, question.strip(), history=history)
                    if res.collect.collected_titles:
                        st.write("수집한 문서: " + ", ".join(res.collect.collected_titles))
                    elif res.collect.skipped_queries:
                        st.write("이미 수집된 문서를 사용합니다.")
                    else:
                        st.write("외부 문서를 찾지 못해 국보 메타데이터만으로 답합니다.")
                    status.update(label="완료", state="complete")
            except Exception:  # noqa: BLE001 — 상세는 로그로, 화면엔 안전 문구
                log.exception("answer_question 실패 (heritage=%s)", selected_id)
                st.error(ERR_MSG)
            else:
                history.append({
                    "question": question.strip(), "answer": res.answer,
                    "used_contexts": res.used_contexts, "no_citation": res.no_citation,
                })
                st.rerun()

    # --- 관람 가이드 (F2010 ①) ---
    with tab_guide:
        if st.button("관람 가이드 생성", disabled=not key_ok, key="guide_btn"):
            try:
                with st.status("관람 포인트 정리 중…"):
                    ss["guides"][selected_id] = guide_svc.make_guide(h)
            except Exception:  # noqa: BLE001
                log.exception("make_guide 실패 (heritage=%s)", selected_id)
                st.error(ERR_MSG)
        g = ss["guides"].get(selected_id)
        if g:
            st.markdown(g.answer)
            render_evidence(g.used_contexts, no_citation=g.no_citation)

    # --- 탐방 코스 + 지도 (F2010 ②) ---
    with tab_course:
        if st.button("탐방 코스 만들기", disabled=not key_ok, key="course_btn"):
            try:
                with st.status("코스 계산·해설 생성 중…"):
                    ss["courses"][selected_id] = course_svc.make_course(h, records)
            except Exception:  # noqa: BLE001
                log.exception("make_course 실패 (heritage=%s)", selected_id)
                st.error(ERR_MSG)
        c = ss["courses"].get(selected_id)
        if c:
            if c.message:
                st.info(c.message)
            if c.stops:
                mode = "탐방 코스 (가까운 순)" if c.mode == "course" else "같은 소장처의 다른 국보"
                st.subheader(mode)
                for i, s in enumerate(c.stops, 1):
                    extra = f" · 직전 {s.dist_km}km / 누적 {s.cum_km}km" if c.mode == "course" else ""
                    st.markdown(f"{i}. **{s.name}**{extra}")
                if c.narration:
                    st.markdown("---")
                    st.markdown(c.narration)
                    render_evidence(c.used_contexts, no_citation=not c.used_contexts)
            map3d.render_selected_map(h, course=c)
        else:
            map3d.render_selected_map(h)

    # --- 3D 지도 전체 개요 ---
    with tab_map:
        st.caption("🔴 고정 위치 국보 · 🔵 소장처별 소장 유물 수(기둥 높이)")
        map3d.render_overview_map(records)

    st.divider()
    st.caption("데이터 출처 — 국가유산청 국가유산 검색 Open API, 한국어 위키백과(CC BY-SA 4.0)")


if __name__ == "__main__":
    main()
