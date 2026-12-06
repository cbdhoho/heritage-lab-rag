"""한국어 위키백과 (MediaWiki API) — 후보 검색·본문·원문 URL (F2004, 도메인 비종속 수집기).

NF2006 외부 API 예절:
  - 모든 요청에 연락처를 포함한 User-Agent (WIKI_CONTACT)
  - 순차 호출 + 요청 간 최소 간격(request_interval_sec)
  - 실패 시 지수 백오프 재시도(max_retries), 429/503은 Retry-After 준수
라이선스: CC BY-SA 4.0 — 근거 표시 시 문서 URL을 함께 노출한다.
"""
from __future__ import annotations

import html
import re
import time

import requests

from src import config

API_URL = "https://ko.wikipedia.org/w/api.php"


def _user_agent() -> str:
    return f"HeritageLab/0.1 (student project; {config.wiki_contact()})"


def _interval() -> float:
    return float(config.get("collection.request_interval_sec", 1.0))


def _max_retries() -> int:
    return int(config.get("collection.max_retries", 3))


_session: requests.Session | None = None


def _get_session() -> requests.Session:
    global _session
    if _session is None:
        _session = requests.Session()
        _session.headers.update({"User-Agent": _user_agent()})
    return _session


def _request(params: dict) -> dict:
    params = {**params, "format": "json", "formatversion": "2"}
    sess = _get_session()
    interval = _interval()
    retries = _max_retries()
    last_exc: Exception | None = None
    for attempt in range(retries):
        try:
            r = sess.get(API_URL, params=params, timeout=30)
            if r.status_code in (429, 503):
                wait = float(r.headers.get("Retry-After", interval * (2 ** attempt)))
                time.sleep(wait)
                continue
            r.raise_for_status()
            time.sleep(interval)  # 다음 요청 전 최소 간격
            return r.json()
        except requests.RequestException as e:
            last_exc = e
            time.sleep(interval * (2 ** attempt))
    raise RuntimeError(f"위키백과 요청 실패({retries}회): {params}") from last_exc


def _strip_html(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html.unescape(s or ""))).strip()


def search(query: str, limit: int = 5) -> list[dict]:
    """검색어로 후보 문서 목록. [{id, title, snippet}] (id는 'wiki-{pageid}')."""
    data = _request({
        "action": "query", "list": "search",
        "srsearch": query, "srlimit": limit,
    })
    out = []
    for item in data.get("query", {}).get("search", []):
        out.append({
            "id": f"wiki-{item['pageid']}",
            "pageid": item["pageid"],
            "title": item["title"],
            "snippet": _strip_html(item.get("snippet", "")),
        })
    return out


def fetch_page(pageid: int) -> dict | None:
    """pageid로 본문·제목·원문 URL 수집. {doc_id, title, text, url, source_type}."""
    data = _request({
        "action": "query",
        "prop": "extracts|info",
        "explaintext": "1",
        "inprop": "url",
        "pageids": pageid,
    })
    pages = data.get("query", {}).get("pages", [])
    if not pages:
        return None
    p = pages[0]
    if p.get("missing") or not p.get("extract"):
        return None
    return {
        "doc_id": f"wiki-{p['pageid']}",
        "title": p["title"],
        "text": p["extract"],
        "url": p.get("fullurl", f"https://ko.wikipedia.org/?curid={p['pageid']}"),
        "source_type": "wikipedia",
    }
