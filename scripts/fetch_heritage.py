"""F2001 — 국보 메타데이터 수집 → data/heritage.json.

국가유산 검색 API 목록(국보 전체, 페이지 순회) → 각 건 상세 조회 → 정제·location_type 분류.
원본 응답 재호출 없이 재색인할 수 있도록 JSON으로 저장한다 (PLANNING §3.3).

사용법:  python scripts/fetch_heritage.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import config
from src.domain import heritage_loader as hl
from src.domain.item_text import build_index_text


def main() -> None:
    out_path = config.resolve_path("heritage_json")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    print("국가유산 검색 API에서 국보 목록 수집 중…")
    listing = hl.iter_list()
    print(f"  목록 {len(listing)}건 수신. 상세 조회 시작…")

    def collect(targets: list[dict], tag: str) -> tuple[list[dict], list[dict]]:
        ok, fail = [], []
        for i, it in enumerate(targets, 1):
            try:
                h = hl.fetch_detail(it["ctcd"], it["asno"])
                if h.lat is None:   # 좌표는 상세에 없으면 목록 값으로 보완
                    h.lat = it.get("lat")
                if h.lng is None:
                    h.lng = it.get("lng")
                ok.append(h.as_dict())
            except Exception as e:  # noqa: BLE001 — 개별 실패는 건너뛰고 계속
                fail.append({**it, "_err": str(e)})
            if i % 50 == 0 or i == len(targets):
                print(f"  [{tag}] 진행 {i}/{len(targets)}")
        return ok, fail

    records, failed = collect(listing, "1차")
    if failed:
        print(f"\n1차 실패 {len(failed)}건 → 재시도(일시적 오류 대응)…")
        retried, failed = collect(failed, "재시도")
        records.extend(retried)
    failures = [(it.get("name", "?"), it.get("_err", "")) for it in failed]

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)

    # --- 요약 ---
    print(f"\n저장: {out_path}  ({len(records)}건)")
    if failures:
        print(f"상세 조회 실패 {len(failures)}건:")
        for name, err in failures[:10]:
            print(f"  - {name}: {err}")

    print("\n=== 대분류(gcodeName) × location_type 분포 (§3.2 확정 근거) ===")
    cross: Counter = Counter((r["gcode"], r["location_type"]) for r in records)
    for g in sorted({r["gcode"] for r in records}):
        f = cross[(g, "fixed")]
        c = cross[(g, "collection")]
        print(f"  {g or '(빈값)':<12} fixed {f:>3} / collection {c:>3}")
    loc_dist = Counter(r["location_type"] for r in records)
    print("  " + "-" * 36)
    for lt, n in loc_dist.most_common():
        print(f"  합계 {lt:<10} {n:>4}건")

    missing_coord = sum(1 for r in records if r["lat"] is None or r["lng"] is None)
    print(f"\n좌표 없는 항목: {missing_coord}건")

    # 색인 텍스트 샘플 1건 (완료 확인용: §3.1 속성이 모두 들어갔는지)
    if records:
        print("\n=== 색인 텍스트 샘플 (1건) ===")
        print(build_index_text(records[0]))


if __name__ == "__main__":
    main()
