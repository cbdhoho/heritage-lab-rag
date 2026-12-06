"""국가유산청 궁궐·종묘 해설 API — 두 번째 외부 문서 출처 (심화 F2016, 도메인 종속).

공개 XML 엔드포인트(인증키 불필요):
  목록: gogungListOpenApi.do?gung_number={1~5}
  (상세: gogungDetailOpenApi.do?serial_number=&gung_number=&detail_code= — 다국어/영상 포함)

위키백과(긴 백과 문서)와 달리 해설 API는 **궁궐 구성요소 단위의 짧은 해설**이라,
항목=1청크로 색인한다(출처별 청킹 차이, F2016). 근거에는 "궁궐·종묘 해설" 라벨이 붙는다.

궁 번호: 1 경복궁 · 2 창덕궁 · 3 창경궁 · 4 덕수궁 · 5 종묘
샘플: data/samples/palace_list_gung1.xml
"""
from __future__ import annotations

import html
import re
import time
import xml.etree.ElementTree as ET

import requests

from src import config

LIST_URL = "https://www.heritage.go.kr/heri/gungDetail/gogungListOpenApi.do"
SOURCE_TYPE = "palace_api"

GUNG_MAP = {"경복궁": 1, "창덕궁": 2, "창경궁": 3, "덕수궁": 4, "종묘": 5}


def _user_agent() -> str:
    return f"HeritageLab/0.1 (student project; {config.wiki_contact()})"


def _clean(s: str | None) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(s or ""))).strip()


def gung_number_for(heritage_name: str) -> int | None:
    for kw, num in GUNG_MAP.items():
        if kw in (heritage_name or ""):
            return num
    return None


def _request(gung_number: int) -> str:
    interval = float(config.get("collection.request_interval_sec", 1.0))
    retries = int(config.get("collection.max_retries", 3))
    last: Exception | None = None
    for attempt in range(retries):
        try:
            r = requests.get(LIST_URL, params={"gung_number": gung_number},
                             headers={"User-Agent": _user_agent()}, timeout=30)
            r.raise_for_status()
            r.encoding = "utf-8"
            time.sleep(interval)
            return r.text
        except requests.RequestException as e:
            last = e
            time.sleep(interval * (2 ** attempt))
    raise RuntimeError(f"궁궐·종묘 해설 API 실패({retries}회): gung_number={gung_number}") from last


def fetch_list(gung_number: int) -> list[dict]:
    """해당 궁의 해설 항목 전체. [{doc_id, title, text, url, source_type, detail_code}]."""
    root = ET.fromstring(_request(gung_number))
    out = []
    for li in root.findall("list"):
        serial = (li.findtext("serial_number") or "").strip()
        detail = (li.findtext("detail_code") or "").strip()
        title = _clean(li.findtext("contents_kor"))
        text = _clean(li.findtext("explanation_kor"))
        if not text:
            continue
        out.append({
            "doc_id": f"palace-{gung_number}-{serial}",
            "title": title,
            "text": text,
            "url": _clean(li.findtext("link")) or _clean(li.findtext("imgUrl")) or LIST_URL,
            "source_type": SOURCE_TYPE,
            "detail_code": detail,
        })
    return out


def docs_for_heritage(heritage_name: str) -> list[dict]:
    """국보가 궁궐·종묘 구성요소면 관련 해설 항목을 문서로 반환.

    매칭: 국보 명칭의 마지막 토큰(예: '경복궁 근정전'→'근정전')이 해설 항목 제목에 포함.
    """
    gung = gung_number_for(heritage_name)
    if gung is None:
        return []
    component = (heritage_name or "").split()[-1]
    if not component:
        return []
    try:
        items = fetch_list(gung)
    except Exception:  # noqa: BLE001 — 이 소스만 건너뜀
        return []
    return [it for it in items if component in it["title"]]
