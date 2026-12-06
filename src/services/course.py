"""F2010 ② 탐방 코스.

- location_type == fixed: 반경 radius_km 안의 다른 fixed 국보를 찾아
  하버사인 거리 + 가까운 순 탐욕 경로로 방문 순서를 **코드가** 정한다.
- location_type == collection: 같은 소장처(관리자)의 다른 국보 목록으로 대체.
- LLM은 정해진 코스의 각 국보를 메타 청크 근거로 한두 줄씩 해설한다 (COURSE 프롬프트).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from langchain_core.messages import HumanMessage, SystemMessage

from src import config
from src.llm import get_chat
from src.rag import citations, prompts, retriever
from src.rag.graph import format_evidence


@dataclass
class CourseStop:
    id: str
    name: str
    lat: float | None
    lng: float | None
    dist_km: float          # 직전 지점으로부터의 거리 (코스 모드)
    cum_km: float           # 출발지로부터 누적


@dataclass
class CourseResult:
    mode: str               # "course"(고정 위치) | "collection_group"(소장처 묶음)
    origin: dict
    stops: list[CourseStop] = field(default_factory=list)
    narration: str = ""
    contexts: list[dict] = field(default_factory=list)
    used_contexts: list[dict] = field(default_factory=list)
    message: str = ""


def haversine_km(lat1, lng1, lat2, lng2) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _greedy_route(origin: dict, pool: list[dict], radius_km: float,
                  max_stops: int) -> list[CourseStop]:
    """출발지에서 가까운 순으로 반경 내 지점을 탐욕적으로 방문."""
    remaining = [r for r in pool if r.get("lat") and r.get("lng")]
    cur_lat, cur_lng = origin["lat"], origin["lng"]
    cum = 0.0
    stops: list[CourseStop] = []
    while remaining and len(stops) < max_stops:
        nxt, ndist = None, None
        for r in remaining:
            d = haversine_km(cur_lat, cur_lng, r["lat"], r["lng"])
            if ndist is None or d < ndist:
                nxt, ndist = r, d
        # 출발지 기준 반경 제한
        if haversine_km(origin["lat"], origin["lng"], nxt["lat"], nxt["lng"]) > radius_km:
            break
        cum += ndist
        stops.append(CourseStop(nxt["id"], nxt["name"], nxt["lat"], nxt["lng"],
                                round(ndist, 1), round(cum, 1)))
        cur_lat, cur_lng = nxt["lat"], nxt["lng"]
        remaining.remove(nxt)
    return stops


def _narrate(origin: dict, stops: list[CourseStop]) -> tuple[str, list[dict], list[dict]]:
    """코스의 각 국보를 메타 청크 근거로 해설."""
    ids = [origin["id"]] + [s.id for s in stops]
    contexts = []
    for hid in ids:
        ctx = retriever.meta_context(hid)
        if ctx:
            contexts.append(ctx)
    for n, c in enumerate(contexts, 1):
        c["n"] = n

    names = [origin["name"]] + [f"{s.name} (직전 {s.dist_km}km)" for s in stops]
    course_text = "\n".join(f"{i}. {nm}" for i, nm in enumerate(names, 1))
    user = prompts.COURSE_USER.format(evidence=format_evidence(contexts), course=course_text)
    resp = get_chat().invoke([
        SystemMessage(content=prompts.COURSE_SYSTEM),
        HumanMessage(content=user),
    ])
    answer = resp.content if isinstance(resp.content, str) else str(resp.content)
    return answer, contexts, citations.filter_used(contexts, answer)


def make_course(heritage: dict, records: list[dict]) -> CourseResult:
    radius = float(config.get("course.radius_km", 30))
    max_stops = int(config.get("course.max_stops", 5))
    res = CourseResult(mode="course", origin=heritage)

    if heritage.get("location_type") == "fixed" and heritage.get("lat") and heritage.get("lng"):
        pool = [r for r in records
                if r["location_type"] == "fixed" and r["id"] != heritage["id"]]
        res.stops = _greedy_route(heritage, pool, radius, max_stops)
        if not res.stops:
            res.message = f"반경 {radius:.0f}km 안에 다른 고정 위치 국보가 없습니다."
            return res
    else:
        res.mode = "collection_group"
        admin = (heritage.get("admin") or "").strip()
        same = [r for r in records
                if r["id"] != heritage["id"] and (r.get("admin") or "").strip() == admin and admin]
        if not same:
            res.message = "같은 소장처의 다른 국보를 찾지 못했습니다."
            return res
        res.stops = [CourseStop(r["id"], r["name"], r.get("lat"), r.get("lng"), 0.0, 0.0)
                     for r in same[:max_stops]]

    res.narration, res.contexts, res.used_contexts = _narrate(heritage, res.stops)
    return res
