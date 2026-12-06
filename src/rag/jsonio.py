"""LLM JSON 출력 파싱 — 파싱 실패 시 1회 재요청, 그래도 실패하면 호출 측이 기본값 처리 (§5)."""
from __future__ import annotations

import json
import re
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage


def extract_json(text: str) -> Any:
    """코드펜스/잡설이 섞인 LLM 출력에서 JSON 값을 뽑아낸다."""
    if text is None:
        raise ValueError("빈 응답")
    s = text.strip()
    s = re.sub(r"^```(?:json)?\s*", "", s)
    s = re.sub(r"\s*```$", "", s).strip()
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        m = re.search(r"(\{.*\}|\[.*\])", s, re.DOTALL)
        if m:
            return json.loads(m.group(1))
        raise


def invoke_json(chat, system: str, user: str, *, retries: int = 1) -> Any | None:
    """system/user 프롬프트로 채팅 호출 후 JSON 파싱. 실패 시 재요청, 최종 실패면 None."""
    messages = [SystemMessage(content=system), HumanMessage(content=user)]
    last_text = ""
    for attempt in range(retries + 1):
        try:
            resp = chat.invoke(messages)
            last_text = resp.content if isinstance(resp.content, str) else str(resp.content)
            return extract_json(last_text)
        except Exception:  # noqa: BLE001
            if attempt < retries:
                messages.append(HumanMessage(
                    content="방금 출력이 올바른 JSON이 아니었습니다. 설명 없이 JSON만 다시 출력하세요."
                ))
            else:
                return None
    return None
