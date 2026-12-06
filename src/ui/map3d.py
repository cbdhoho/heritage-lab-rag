"""pydeck 3D 지도 (명세 10.2 필수 단계, 인증키 불필요).

- 고정 위치 국보(fixed): 위치에 기둥(ColumnLayer)
- 소장 유물(collection): 소장처별로 묶어 개수 표시
- 탐방 코스: 선(PathLayer)
지도 기울기(pitch) 적용.
"""
from __future__ import annotations

import pydeck as pdk
import streamlit as st


def _view(lat: float, lng: float, zoom: float = 10) -> pdk.ViewState:
    return pdk.ViewState(latitude=lat, longitude=lng, zoom=zoom, pitch=45, bearing=0)


def render_selected_map(heritage: dict, course=None) -> None:
    """선택 국보 중심 지도 + (있으면) 탐방 코스 경로."""
    lat, lng = heritage.get("lat"), heritage.get("lng")
    if not lat or not lng:
        st.info("이 국보는 좌표 정보가 없어 지도를 표시할 수 없습니다.")
        return

    layers = []
    # 선택 국보 (강조 기둥)
    layers.append(pdk.Layer(
        "ColumnLayer",
        data=[{"lat": lat, "lng": lng, "name": heritage["name"], "h": 600}],
        get_position="[lng, lat]", get_elevation="h", elevation_scale=1,
        radius=120, get_fill_color=[220, 60, 60, 200], pickable=True,
    ))

    path_points = [[lng, lat]]
    if course and getattr(course, "stops", None):
        stop_data = [{"lat": s.lat, "lng": s.lng, "name": s.name, "h": 400}
                     for s in course.stops if s.lat and s.lng]
        if stop_data:
            layers.append(pdk.Layer(
                "ColumnLayer", data=stop_data,
                get_position="[lng, lat]", get_elevation="h", elevation_scale=1,
                radius=100, get_fill_color=[60, 120, 220, 200], pickable=True,
            ))
            if getattr(course, "mode", "") == "course":
                path_points += [[s["lng"], s["lat"]] for s in stop_data]
                layers.append(pdk.Layer(
                    "PathLayer",
                    data=[{"path": path_points}],
                    get_path="path", get_width=40,
                    get_color=[255, 160, 0], width_min_pixels=3,
                ))

    st.pydeck_chart(pdk.Deck(
        layers=layers, initial_view_state=_view(lat, lng),
        map_style=None, tooltip={"text": "{name}"},
    ))


def render_overview_map(records: list[dict]) -> None:
    """전체 국보 개요: fixed는 위치 점, collection은 소장처별 묶음 개수."""
    fixed = [{"lat": r["lat"], "lng": r["lng"], "name": r["name"]}
             for r in records if r["location_type"] == "fixed" and r.get("lat") and r.get("lng")]

    # collection을 소장처(좌표) 기준으로 묶어 개수 집계
    groups: dict[tuple, dict] = {}
    for r in records:
        if r["location_type"] != "collection" or not r.get("lat") or not r.get("lng"):
            continue
        key = (round(r["lat"], 4), round(r["lng"], 4))
        g = groups.setdefault(key, {"lat": r["lat"], "lng": r["lng"],
                                    "admin": r.get("admin", ""), "count": 0})
        g["count"] += 1
    coll = list(groups.values())

    layers = [
        pdk.Layer("ScatterplotLayer", data=fixed, get_position="[lng, lat]",
                  get_fill_color=[220, 60, 60, 160], get_radius=1500, pickable=True),
        pdk.Layer("ColumnLayer", data=coll, get_position="[lng, lat]",
                  get_elevation="count", elevation_scale=300, radius=2500,
                  get_fill_color=[60, 120, 220, 180], pickable=True),
    ]
    st.pydeck_chart(pdk.Deck(
        layers=layers,
        initial_view_state=pdk.ViewState(latitude=36.5, longitude=127.8, zoom=5.6, pitch=45),
        map_style=None,
        tooltip={"text": "{name}{admin} ({count})"},
    ))
