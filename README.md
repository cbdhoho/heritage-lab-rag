# 🏛️ 국보 해설사 (Heritage Lab)

> RAG 기반 도메인 지식 서비스
> 도메인: 대한민국 국보 (국가유산청 공공데이터 + 한국어 위키백과)

국보를 고르면, **공식 메타데이터와 외부 문서를 근거로** 질문에 답하고 관람 가이드·탐방 코스를
안내하는 서비스. 모든 답변은 실제 인용한 근거(제목·출처 종류·원문 링크)를 함께 제시한다.

## 개요

- **항목 메타데이터**: 국가유산청 국가유산 검색 Open API로 **국보 369건** 로드 (인증키 불필요)
- **외부 문서**: 한국어 위키백과 (CC BY-SA 4.0)
- **RAG**: 두 ChromaDB 컬렉션(`heritage_meta`, `heritage_docs`) + LangGraph(retrieve→generate)
- **UI**: Streamlit (질의응답 · 관람 가이드 · 탐방 코스 · pydeck 3D 지도)

## 실행 방법

### 1) 사전 준비
```bash
pip install -r requirements.txt
cp .env.example .env          # Windows: copy .env.example .env
```
`.env`에 OpenAI 호환 키를 채운다 (OpenAI 또는 호환 엔드포인트):
```
OPENAI_API_KEY=sk-...
OPENAI_BASE_URL=            # GMS 등 사용 시에만. 순정 OpenAI면 비워 둔다
WIKI_CONTACT=your-email@example.com
```

### 2) 데이터 준비 및 색인
```bash
python scripts/check_gms.py        # (선택) LLM 연결·모델 확인
python scripts/fetch_heritage.py   # 국보 메타데이터 수집 → data/heritage.json
python scripts/build_meta_index.py # 메타데이터 색인 (heritage_meta)
```

### 3) 앱 실행
```bash
python -m streamlit run app.py
```

## 기능

### 필수 기능 (F2001 ~ F2012)
| 번호 | 기능 | 설명 |
|---|---|---|
| F2001 | 메타데이터 적재 | 국보 369건 로드, 1건을 단일 색인 텍스트로 구성 |
| F2002 | 메타데이터 색인 (RAG 1) | `heritage_meta`에 국보 ID로 upsert (재실행해도 건수 불변) |
| F2003 | 검색어 추출 (프롬프트 1) | 해설사 역할, JSON 배열, 국보 명칭 항상 포함 |
| F2004 | 외부 문서 수집 (프롬프트 2) | 위키 후보 검색 → 선별 → 본문·URL 수집, 국보 자체 문서 항상 포함, 수집 캐시 |
| F2005 | 외부 문서 색인 (RAG 2) | 설정 기반 청킹 → `heritage_docs`, 청크 ID `국보ID:문서ID:순번` |
| F2006 | 근거 검색·병합 | 메타 청크 항상 포함 + 국보로 좁힌 문서 검색, 병합·중복 제거, Top-k 설정 |
| F2007 | 근거 기반 답변 (프롬프트 3) | LangGraph retrieve/generate 2노드, 근거 없으면 "확인되지 않습니다" |
| F2008 | 근거 표시 | `[근거 n]` 파싱 → 인용된 근거만 제목·출처 종류·원문 링크 표시 |
| F2009 | 항목 선택·질의응답 | 사이드바 국보 선택, 국보별 대화 기록 분리 |
| F2010 | 도메인 특화 기능 | ① 관람 가이드 ② 탐방 코스(코드가 거리·순서 계산, LLM 해설) |
| F2011 | 조건 기반 탐색 | 자연어 조건 → 후보 검색 → LLM 선별 → 카드 선택 시 대화 이동 |
| F2012 | 진행 상태·안내 | `st.status` 진행 표시, 색인 0건/키 누락/결과 없음 안내 |

### 심화 기능
| 번호 | 기능 | 상태 | 실행 / 산출물 |
|---|---|---|---|
| F2013 | FastAPI + HTML/CSS/JS 프론트엔드 | ✅ 구현·검증 | `python -m uvicorn api.server:app --port 8600` → http://localhost:8600 |
| F2014 | MMR 검색 | ✅ 구현·검증 | `python scripts/compare_search.py` → `docs/mmr_comparison.md` |
| F2015 | RAG 전후 품질 비교 | ✅ 구현·검증 | `python scripts/compare_rag.py` → `docs/rag_comparison.md` |
| F2016 | 여러 문서 출처 결합(궁궐·종묘 해설 API) | ✅ 구현·검증 | 궁궐/종묘 구성요소 국보(근정전·경회루·인정전·명정전·종묘 정전)에서 위키 + 궁궐·종묘 해설 결합. 키 불필요 |

- F2013 백엔드/프론트 분리: 요청·응답 형식은 `api/server.py` 상단 주석 참고. 프론트엔드는 `web/`.
- F2016: 출처 종류를 근거 라벨(국보 메타데이터 / 위키백과 / 궁궐·종묘 해설)로 구분. 위키(긴 백과 문서)는
  설정 청킹, 궁궐·종묘 해설(짧은 항목)은 **항목=1청크**로 두어 출처별 청킹을 다르게 한다.

## 데이터 준비 및 색인 절차 요약

1. `fetch_heritage.py`: 국가유산청 목록(국보, 페이지 순회) → 각 건 상세 조회 → 정제·`location_type` 분류 → `data/heritage.json`
2. `build_meta_index.py`: `heritage.json` → 색인 텍스트 → 임베딩 → `heritage_meta` upsert
3. 질문 시(런타임): 검색어 추출 → 위키 검색·선별·수집 → 청킹 → `heritage_docs` 색인 → retrieve→generate

## 데이터 출처와 이용 조건

- **국가유산청 국가유산 검색 Open API** — 공공저작물, 출처 표시 (인증키 불필요)
- **한국어 위키백과 (MediaWiki API)** — CC BY-SA 4.0, 문서 URL로 출처 표시, User-Agent에 연락처 포함
- 상세: `docs/data_sources.md`

## 프로젝트 구조
`PLANNING.md §8` 참고. 도메인 종속 코드는 `src/domain/`에만 둔다 (NF2005).

## 문서
- `PLANNING.md` — 요구사항 정의 + RAG 파이프라인 설계 + 구현 가이드
- `docs/data_sources.md` — 데이터 출처·이용 조건
- `docs/rag_design.md` — RAG 파이프라인 설계문서
- `docs/verification.md` — 검증 결과
