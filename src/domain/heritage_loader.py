"""국가유산청 검색 Open API — 국보 메타데이터 로드·파싱·분류 (F2001, 도메인 종속).

NF2005: 도메인(국가유산)에 묶인 코드는 이 디렉터리(src/domain/)에만 둔다.
API 필드·구조는 PLANNING.md §2.1 참고 (Phase 0 실제 응답으로 확인).
"""
from __future__ import annotations

import html
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, asdict

import requests

LIST_URL = "https://www.khs.go.kr/cha/SearchKindOpenapiList.do"
DETAIL_URL = "https://www.khs.go.kr/cha/SearchKindOpenapiDt.do"
# 사용자용 공식 상세 페이지 (국가유산포털). VdkVgwKey 형식은 Phase 1에서 1·2호로 검증.
DETAIL_PAGE_URL = "https://www.heritage.go.kr/heri/cul/culSelectDetail.do"

KIND_CODE_NATIONAL_TREASURE = "11"  # 종목코드: 국보

# location_type 분류 (PLANNING §3.2, Phase 1 실제 분포로 확정)
#  - 대분류 '유적건조물'(건축·석탑·석굴·성 80건)은 제자리 유산 → fixed
#  - '유물'이지만 이름에 '마애'가 든 암벽 조각(7건)은 옮길 수 없는 야외 고정물 → fixed
#  - 나머지(기록유산 서적, 박물관 소장 유물·회화·공예·금속불상 등)는 소장처 기준 → collection
FIXED_GCODES = {"유적건조물"}
FIXED_NAME_KEYWORDS = ("마애",)

_USER_AGENT = "HeritageLab/0.1 (student project)"


@dataclass
class Heritage:
    id: str
    kind_code: str
    name: str
    name_hanja: str
    category: str          # 대>중>소 분류를 묶은 문자열
    gcode: str             # 대분류 (location_type 판정 근거)
    era: str
    sido: str
    sigungu: str
    address: str
    owner: str
    admin: str
    designated_date: str
    quantity: str
    description: str
    image_url: str
    lat: float | None
    lng: float | None
    location_type: str     # "fixed" | "collection"
    source_url: str

    def as_dict(self) -> dict:
        return asdict(self)


# --- 텍스트 정리 ---

def clean_text(s: str | None) -> str:
    """HTML 엔티티·태그 제거 + 연속 공백(개행 포함) 정리 (PLANNING §3.1)."""
    if not s:
        return ""
    s = html.unescape(s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def _f(v: str | None) -> float | None:
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _fmt_date(s: str) -> str:
    """YYYYMMDD → YYYY-MM-DD (8자리 숫자가 아니면 원문 유지)."""
    s = (s or "").strip()
    return f"{s[:4]}-{s[4:6]}-{s[6:8]}" if len(s) == 8 and s.isdigit() else s


def classify_location_type(gcode: str | None, name: str | None = "") -> str:
    if (gcode or "").strip() in FIXED_GCODES:
        return "fixed"
    if any(kw in (name or "") for kw in FIXED_NAME_KEYWORDS):
        return "fixed"
    return "collection"


def _detail_page_url(kdcd: str, ctcd: str, asno: str) -> str:
    """국가유산포털 상세 페이지 URL. VdkVgwKey = {kdcd},{지정번호:04d}0000,{ctcd}."""
    try:
        num = int(asno[:6])
    except (ValueError, TypeError):
        num = 0
    vdk = f"{kdcd},{num:04d}0000,{ctcd}"
    asno8 = asno[:8]
    return (
        f"{DETAIL_PAGE_URL}?ccbaKdcd={kdcd}&ccbaAsno={asno8}"
        f"&ccbaCtcd={ctcd}&VdkVgwKey={vdk}"
    )


# --- HTTP (NF2006: 재시도·호출 간격) ---

def _request(url: str, params: dict, *, max_retries: int = 3,
             interval_sec: float = 0.3, timeout: int = 30) -> str:
    headers = {"User-Agent": _USER_AGENT}
    last_exc: Exception | None = None
    for attempt in range(max_retries):
        try:
            r = requests.get(url, params=params, headers=headers, timeout=timeout)
            r.raise_for_status()
            r.encoding = "utf-8"
            time.sleep(interval_sec)
            return r.text
        except requests.RequestException as e:
            last_exc = e
            time.sleep(interval_sec * (2 ** attempt))  # 지수 백오프
    raise RuntimeError(f"요청 실패({max_retries}회): {url} {params}") from last_exc


def _text(node: ET.Element | None, tag: str) -> str:
    if node is None:
        return ""
    el = node.find(tag)
    return clean_text(el.text if el is not None else "")


# --- 목록 ---

def fetch_list_page(page_index: int, page_unit: int = 100) -> tuple[int, list[dict]]:
    """국보 목록 1페이지. (전체건수, [{asno, ctcd, name, lat, lng}, ...]) 반환."""
    xml_text = _request(LIST_URL, {
        "ccbaKdcd": KIND_CODE_NATIONAL_TREASURE,
        "pageUnit": page_unit,
        "pageIndex": page_index,
    })
    root = ET.fromstring(xml_text)
    total = int((root.findtext("totalCnt") or "0").strip() or 0)
    items = []
    for item in root.findall("item"):
        # 지정해제(ccbaCncl=Y) 항목은 제외
        if _text(item, "ccbaCncl") == "Y":
            continue
        items.append({
            "asno": _text(item, "ccbaAsno"),
            "ctcd": _text(item, "ccbaCtcd"),
            "name": _text(item, "ccbaMnm1"),
            "lat": _f(_text(item, "latitude")),
            "lng": _f(_text(item, "longitude")),
        })
    return total, items


def iter_list() -> list[dict]:
    """국보 목록 전체를 페이지 순회로 수집."""
    first_total, first = fetch_list_page(1)
    results = list(first)
    page_unit = 100
    pages = (first_total + page_unit - 1) // page_unit
    for p in range(2, pages + 1):
        _, items = fetch_list_page(p, page_unit)
        results.extend(items)
    return results


# --- 상세 ---

def fetch_detail(ctcd: str, asno: str,
                 kdcd: str = KIND_CODE_NATIONAL_TREASURE) -> Heritage:
    xml_text = _request(DETAIL_URL, {
        "ccbaKdcd": kdcd, "ccbaCtcd": ctcd, "ccbaAsno": asno,
    })
    root = ET.fromstring(xml_text)
    item = root.find("item")

    # 좌표는 상세(result 직속) 우선, 없으면 목록에서 받은 값으로 보완
    lat = _f(_text(root, "latitude"))
    lng = _f(_text(root, "longitude"))

    gcode = _text(item, "gcodeName")
    category = " > ".join(
        x for x in (gcode, _text(item, "bcodeName"),
                    _text(item, "mcodeName"), _text(item, "scodeName")) if x
    )

    return Heritage(
        id=f"{kdcd}-{ctcd}-{asno}",
        kind_code=kdcd,
        name=_text(item, "ccbaMnm1"),
        name_hanja=_text(item, "ccbaMnm2"),
        category=category,
        gcode=gcode,
        era=_text(item, "ccceName"),
        sido=_text(item, "ccbaCtcdNm"),
        sigungu=_text(item, "ccsiName"),
        address=_text(item, "ccbaLcad"),
        owner=_text(item, "ccbaPoss"),
        admin=_text(item, "ccbaAdmin"),
        designated_date=_fmt_date(_text(item, "ccbaAsdt")),
        quantity=_text(item, "ccbaQuan"),
        description=_text(item, "content"),
        image_url=_text(item, "imageUrl"),
        lat=lat,
        lng=lng,
        location_type=classify_location_type(gcode, _text(item, "ccbaMnm1")),
        source_url=_detail_page_url(kdcd, ctcd, asno),
    )
