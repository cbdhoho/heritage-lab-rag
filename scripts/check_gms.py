"""Phase 0 — GMS(OpenAI 호환 API) 연결 확인.

.env의 OPENAI_API_KEY / OPENAI_BASE_URL을 읽어서
  1) 사용 가능한 모델 목록 조회 (GET {base}/models)
  2) config.yaml의 chat_model로 채팅 1회
  3) config.yaml의 embedding_model로 임베딩 1회
를 시도한다. 모델명이 비어 있으면 1)까지만 수행하고 후보를 출력한다.

사용법:  python scripts/check_gms.py
"""
import os
import sys

try:
    from dotenv import load_dotenv
    from openai import OpenAI
    import yaml
except ImportError as e:
    print(f"[설치 필요] {e}. 먼저:  pip install -r requirements.txt")
    sys.exit(1)

load_dotenv()
api_key = os.getenv("OPENAI_API_KEY", "").strip()
base_url = os.getenv("OPENAI_BASE_URL", "").strip()

# OpenAI SDK는 OPENAI_BASE_URL 환경변수를 자동으로 읽는다. 빈 문자열이 설정돼 있으면
# 프로토콜 없는 URL로 요청해 실패하므로, 비어 있으면 환경변수 자체를 제거해 기본 엔드포인트를 쓰게 한다.
if not base_url:
    os.environ.pop("OPENAI_BASE_URL", None)

if not api_key:
    print("[오류] .env에 OPENAI_API_KEY가 없습니다.")
    print("       .env.example을 복사해 .env를 만들고 값을 채우세요.")
    sys.exit(1)

# OPENAI_BASE_URL이 비어 있으면 순정 OpenAI 엔드포인트를 사용(= 임시 OpenAI 키로 개발 가능).
# GMS로 전환할 때는 .env의 이 값만 GMS 엔드포인트로 바꾸면 된다.
print(f"BASE_URL = {base_url or '(기본 OpenAI 엔드포인트)'}")
print(f"API_KEY  = {'*' * 6}{api_key[-4:]}  (뒤 4자리만 표시)\n")

client = OpenAI(api_key=api_key, base_url=base_url or None)

# 1) 모델 목록
print("=== 1) 사용 가능한 모델 목록 ===")
try:
    models = client.models.list()
    ids = sorted(m.id for m in models.data)
    for mid in ids:
        print(f"  - {mid}")
except Exception as e:
    print(f"  (models.list 실패: {e})")
    ids = []

# config.yaml의 모델명
cfg = {}
try:
    with open("config.yaml", encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
except FileNotFoundError:
    pass
chat_model = (cfg.get("llm", {}) or {}).get("chat_model", "")
embed_model = (cfg.get("llm", {}) or {}).get("embedding_model", "")

if not chat_model or not embed_model:
    print("\n[안내] config.yaml의 llm.chat_model / llm.embedding_model이 비어 있습니다.")
    print("       위 목록에서 채팅·임베딩 모델명을 골라 config.yaml에 적은 뒤 다시 실행하세요.")
    sys.exit(0)

# 2) 채팅
print(f"\n=== 2) 채팅 호출: {chat_model} ===")
try:
    r = client.chat.completions.create(
        model=chat_model,
        messages=[{"role": "user", "content": "한 단어로만 답해: 대한민국의 수도는?"}],
        temperature=0,
    )
    print(f"  응답: {r.choices[0].message.content!r}  ✅")
except Exception as e:
    print(f"  채팅 실패: {e}")

# 3) 임베딩
print(f"\n=== 3) 임베딩 호출: {embed_model} ===")
try:
    r = client.embeddings.create(model=embed_model, input="석굴암")
    vec = r.data[0].embedding
    print(f"  차원={len(vec)}  앞 3개={vec[:3]}  ✅")
except Exception as e:
    print(f"  임베딩 실패: {e}")

print("\n완료.")
