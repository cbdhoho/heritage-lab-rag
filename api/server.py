"""F2013 — FastAPI 백엔드 (화면/서버 분리).

요청·응답 형식:
  GET  /api/heritages            → [{id, name, era, sido, sigungu}]
  POST /api/ask  {heritage_id, question}
       → {answer, no_citation, evidence:[{n, title, source_type, source_label, source_url}]}
  GET  /api/guide/{heritage_id}  → 관람 가이드 (answer + evidence)
정적 프론트엔드(web/)는 "/"에 마운트한다.

실행:  python -m uvicorn api.server:app --reload --port 8600
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import config
from src.applog import get_logger

log = get_logger()
from src.rag.retriever import source_label
from src.services import guide as guide_svc
from src.services import qa

app = FastAPI(title="국보 해설사 API", version="0.1")


@app.exception_handler(Exception)
async def _unhandled(request: Request, exc: Exception):
    # 상세 오류는 로그로, 클라이언트에는 안전한 문구만 (NF2004)
    log.exception("API 오류: %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "서버 처리 중 오류가 발생했습니다."})


def _load_records() -> list[dict]:
    p = config.resolve_path("heritage_json")
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


_RECORDS = _load_records()
_BY_ID = {r["id"]: r for r in _RECORDS}


class AskRequest(BaseModel):
    heritage_id: str
    question: str


def _evidence_payload(used_contexts: list[dict]) -> list[dict]:
    return [{
        "n": c["n"],
        "title": c.get("doc_title", ""),
        "source_type": c["source_type"],
        "source_label": source_label(c["source_type"]),
        "source_url": c.get("source_url", ""),
    } for c in used_contexts]


@app.get("/api/heritages")
def list_heritages() -> list[dict]:
    return [{"id": r["id"], "name": r["name"], "era": r.get("era", ""),
             "sido": r.get("sido", ""), "sigungu": r.get("sigungu", "")}
            for r in _RECORDS]


@app.post("/api/ask")
def ask(req: AskRequest) -> dict:
    h = _BY_ID.get(req.heritage_id)
    if not h:
        raise HTTPException(status_code=404, detail="국보를 찾을 수 없습니다.")
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="질문이 비어 있습니다.")
    res = qa.answer_question(h, req.question.strip())
    return {
        "answer": res.answer,
        "no_citation": res.no_citation,
        "collected_titles": res.collect.collected_titles,
        "evidence": _evidence_payload(res.used_contexts),
    }


@app.get("/api/guide/{heritage_id}")
def guide(heritage_id: str) -> dict:
    h = _BY_ID.get(heritage_id)
    if not h:
        raise HTTPException(status_code=404, detail="국보를 찾을 수 없습니다.")
    res = guide_svc.make_guide(h)
    return {
        "answer": res.answer,
        "no_citation": res.no_citation,
        "evidence": _evidence_payload(res.used_contexts),
    }


# 정적 프론트엔드 (맨 마지막에 마운트: /api 라우트가 우선)
app.mount("/", StaticFiles(directory=str(ROOT / "web"), html=True), name="web")
