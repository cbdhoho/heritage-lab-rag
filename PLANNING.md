# 국보 해설 RAG 서비스 기획서

> RAG 기반 도메인 지식 서비스
> 도메인: 대한민국 국보 (국가유산청 공공데이터)
> 이 문서는 요구사항 정의서 + RAG 파이프라인 설계 + 구현 가이드를 겸한다. 구현 에이전트(Claude Code)는 이 문서를 기준으로 Phase 순서대로 구현한다.

---

## 0. 구현 에이전트에게

1. **Phase 순서대로 진행한다.** 각 Phase 끝의 "완료 확인" 항목을 실제로 실행해서 통과시킨 뒤 다음 Phase로 넘어간다.
2. **⚠️ 확인 필요 표시가 붙은 항목은 추측하지 않는다.** 실제 API 응답·페이지를 확인한 뒤 구현하고, 확인 결과로 이 문서의 해당 부분을 갱신한다.
3. **필수 기능(F2001~F2012)이 모두 동작하기 전에는 심화 기능과 3D 요소에 손대지 않는다.**
4. API 키는 `.env`에만 둔다. 소스코드·커밋·화면 어디에도 남기지 않는다 (`.env.example`만 커밋).
5. 도메인(국가유산)에 묶인 코드는 `src/domain/`에만 둔다. 나머지 모듈은 도메인을 몰라도 동작해야 한다 (NF2005).
6. 라이브러리 버전은 명세서 지정 버전으로 `requirements.txt`에 고정한다 (7장).

---

## 1. 도메인 확정 (명세 2.1)

### 1.1 도메인 개요

- **서비스명(가칭)**: 국보 해설사 (Heritage Lab)
- **한 줄 설명**: 국보를 고르면, 공식 메타데이터와 외부 문서를 근거로 질문에 답하고 관람 가이드·탐방 코스를 안내하는 서비스
- **도메인 선정 배경**: 공공기관이 개방한 공공데이터(국가유산청, 국토교통부 브이월드)만으로 만드는 지식 서비스. 공기업·공공기관 지원 포트폴리오로 연결한다.

### 1.2 도메인 선택 조건 충족 근거

| 조건 | 충족 근거 |
|---|---|
| 항목 메타데이터 약 100건 이상 | 국가유산청 국가유산 검색 Open API의 **국보 전체** (300건대, 정확한 건수는 수집 후 기록) |
| 외부 문서 출처 | ① 한국어 위키백과 (국보 대부분이 개별 문서 보유) ② 국가유산청 궁궐·종묘 해설 API (심화 F2016용) |
| 근거가 필요한 질문 | 아래 1.3 참고. 연도·인물·소장처·복원 이력처럼 LLM이 그럴듯하게 틀리기 쉬운 사실이 많다 |
| 위험 도메인 여부 | 해당 없음 (건강·금융 아님). 면책 안내 문구는 두지 않는다 |

### 1.3 근거 없이 답하면 틀리기 쉬운 질문 (대표 질문, F2015 비교에도 사용)

1. 석굴암은 언제, 누가 만들기 시작했나?
2. 숭례문 화재 이후 복원은 어떤 과정을 거쳐 언제 끝났나?
3. 훈민정음 해례본은 현재 어디에 소장되어 있나?
4. 불국사 다보탑과 석가탑은 구조가 어떻게 다른가?
5. 성덕대왕신종의 다른 이름과 그 이름이 붙은 유래는?
6. (문서에 없는 질문 테스트용) 석굴암 본존불의 정확한 무게는? → "확인되지 않는다"고 답해야 정상

> 정답은 이 문서에 적지 않는다. 검증 단계에서 원문 출처로 확인한다.

---

## 2. 데이터 출처와 이용 조건 (NF2007)

`docs/data_sources.md`로 별도 정리하고 README에도 요약한다.

| 출처 | 용도 | 접근 방식 | 이용 조건 |
|---|---|---|---|
| 국가유산청 국가유산 검색 Open API | 국보 메타데이터 (F2001) | 목록: `https://www.khs.go.kr/cha/SearchKindOpenapiList.do` / 상세: `https://www.khs.go.kr/cha/SearchKindOpenapiDt.do` (XML) | ✅ 인증키 불필요(Phase 0 확인). 공공누리 유형은 국가유산포털 기준 — 출처 표시 조건 재확인 |
| 한국어 위키백과 (MediaWiki API) | 외부 문서 (F2004) | `https://ko.wikipedia.org/w/api.php` | CC BY-SA 4.0 — 출처(문서 URL) 표시 |
| 국가유산청 궁궐·종묘 해설 API | 두 번째 외부 문서 출처 (F2016) | ✅ 공개 XML `gogungListOpenApi.do?gung_number={1~5}` (인증키 불필요, Phase 5 확인) | 공공저작물, 출처 표시 |
| 국가유산 디지털 서비스 3D 데이터 | 3D 모델 뷰어 (선택) | `https://digital.khs.go.kr` | ⚠️ 확인 필요 |
| 브이월드 WebGL 3D 지도 API (국토교통부) | 3D 지도 (심화 F2013 단계) | 인증키 발급 필요, 개발키 3개월 유효 | ⚠️ 이용약관 확인 |

### 2.1 국가유산 검색 API 메모 (✅ Phase 0 실제 응답으로 확인 완료)

**인증키: 불필요.** 국보 종목코드 `ccbaKdcd=11`, 국보 총 **372건**(`totalCnt`). 샘플: `data/samples/khs_list_sample.xml`, `khs_detail_sample.xml`.

- 목록 파라미터: `ccbaKdcd=11`, `pageUnit`, `pageIndex`. 응답은 `<result><totalCnt>…</totalCnt>` + 여러 `<item>`.
- **목록 `<item>` 실제 필드**: `sn`/`no`(순번), `ccmaName`(종목명 "국보"), `ccbaMnm1`(명칭·한글), `ccbaMnm2`(명칭·한자), `ccbaCtcdNm`(시도명), `ccsiName`(시군구), `ccbaAdmin`(관리자), `ccbaKdcd`, `ccbaCtcd`(시도코드), `ccbaAsno`(관리번호·13자리), `ccbaCncl`(지정해제 Y/N), `ccbaCpno`(지정번호 13자리), `longitude`, `latitude`.
- 상세 호출: `ccbaKdcd` + `ccbaCtcd` + `ccbaAsno`(목록의 13자리 값 그대로 전달 → 정상 동작).
- **상세 실제 필드**(`<result>` 직속 + `<item>` 내부): `ccbaKdcd/ccbaAsno/ccbaCtcd/ccbaCpno/longitude/latitude`(result 직속) · `item` 내부 → `ccmaName`, `ccbaMnm1`(한글명), `ccbaMnm2`(한자명), **분류 계층** `gcodeName`(대분류)·`bcodeName`(중)·`mcodeName`(소)·`scodeName`(세), `ccbaQuan`(수량), `ccbaAsdt`(지정일 `YYYYMMDD`), `ccbaCtcdNm`(시도), `ccsiName`(시군구), `ccbaLcad`(소재지 상세, 공백·개행 많아 정리 필요), `ccceName`(시대), `ccbaPoss`(소유자), `ccbaAdmin`(관리자), `ccbaCncl`, `ccbaCndt`, `imageUrl`(대표 이미지), `content`(설명 본문).
- ⚠️ 주의: `ccbaLcad`/`ccbaPoss`/`ccbaAdmin` 값에 들여쓰기·개행 공백이 섞여 있다 → 파싱 후 `strip()` + 공백 정규화 필수.
- 상세 페이지 URL(`source_url`) 규칙: `https://www.khs.go.kr/heritage/selectGeneralSearchDetail.do?ccbaKdcd={11}&ccbaAsno={asno}&ccbaCtcd={ctcd}` (⚠️ Phase 1에서 실제 접속 확인).

### 2.2 위키백과 API 예절 (NF2006)

- 모든 요청에 `User-Agent: HeritageLab/0.1 (student project; 연락처 이메일)` 헤더를 붙인다. 연락처는 `.env`의 `WIKI_CONTACT`에서 읽는다.
- 요청은 순차 처리하고 요청 간 최소 간격을 둔다 (설정값 `request_interval_sec`, 기본 1.0초).
- 실패 시 지수 백오프로 재시도 (기본 최대 3회). 429/503 응답은 `Retry-After`를 따른다.
- 사용 API: `list=search`(후보 검색), `prop=extracts&explaintext=1`(본문), `prop=info&inprop=url`(원문 URL).

---

## 3. 항목 텍스트 설계 (명세 2.2, F2001)

### 3.1 국보 1건 → 색인 텍스트

사용자가 국보를 찾는 기준(이름, 시대, 지역, 종류, 특징)이 모두 들어가야 조건 검색이 걸린다.

```
[국보] {명칭} ({한자 명칭})
분류: {분류 대/중/소}
시대: {시대}
소재지: {시도} {시군구} ({소재지 상세})
소유자/관리자: {소유자} / {관리자}
지정일: {지정일}
수량: {수량}
설명: {설명 본문}
```

- 빈 필드는 줄째 생략한다 ("없음" 같은 문자열을 넣지 않는다 — 검색 노이즈).
- 설명 본문은 HTML 태그·연속 공백을 정리한다.
- 메타데이터는 항목당 **청크 1개**로 색인한다 (본문이 길어도 분할하지 않음). 임베딩 모델 입력 한도를 넘는 경우에만 설명 본문을 잘라낸다.

### 3.2 항목 구분: 고정 위치 vs 소장 유물

국보 중 상당수는 박물관 소장 유물(서적, 불상, 도자기 등)이라 좌표가 소장처로 몰린다. 메타데이터에 `location_type`을 추가한다.

- `fixed`: 건축물·석탑·석굴 등 제자리에 있는 유산 → 지도에 실제 위치로 표시, 탐방 코스 대상
- `collection`: 소장 유물 → 소장처(관리자/소재지) 기준으로 묶어 표시
- ✅ **확정 규칙**(Phase 1, 369건 실제 분포 기준, `src/domain/heritage_loader.classify_location_type`):
  - 대분류 `gcodeName == 유적건조물` → `fixed` (건축·석탑·석굴·성 등 제자리 유산, 80건)
  - `유물`이지만 이름에 `마애` 포함 → `fixed` (암벽 조각이라 이동 불가한 야외 고정물, 7건)
  - 그 외(`기록유산` 서적 89건, 박물관 소장 `유물`·회화·공예·금속불상 등) → `collection`
  - 결과 분포: **fixed 87 / collection 282** (총 369건). 박물관 좌표에 145건이 몰림(소장처)도 이 규칙과 일치.
  - 참고: 박물관으로 옮겨진 석조불상(예: 감산사 석조미륵보살입상 → 국립중앙박물관)은 `유물`이고 이름에 `마애`가 없어 `collection`으로 올바르게 분류됨.

### 3.3 저장 형식

수집한 국보 메타데이터는 `data/heritage.json`에 저장한다 (원본 응답 재호출 없이 재색인 가능하도록).

```json
{
  "id": "11-{ccbaCtcd}-{ccbaAsno}",
  "kind_code": "11",
  "name": "...",
  "name_hanja": "...",
  "category": "...",
  "era": "...",
  "sido": "...",
  "sigungu": "...",
  "address": "...",
  "owner": "...",
  "admin": "...",
  "designated_date": "...",
  "quantity": "...",
  "description": "...",
  "image_url": "...",
  "lat": 0.0,
  "lng": 0.0,
  "location_type": "fixed | collection",
  "source_url": "국가유산포털 상세 페이지 URL"
}
```

---

## 4. 컬렉션과 메타데이터 설계 (명세 2.3)

ChromaDB(PersistentClient, 경로는 설정값)를 쓰고 컬렉션을 두 개로 나눈다.

### 4.1 `heritage_meta` (RAG 1)

| 항목 | 값 |
|---|---|
| 단위 | 국보 1건 = 청크 1개 |
| 청크 ID | 국보 ID (`11-{시도코드}-{관리번호}`) — 고정이므로 재색인 시 덮어쓰기만 발생 (upsert) |
| 메타데이터 | `heritage_id`, `name`, `era`, `sido`, `sigungu`, `category`, `location_type`, `lat`, `lng`, `source_url`, `source_type="heritage_meta"` |

### 4.2 `heritage_docs` (RAG 2)

| 항목 | 값 |
|---|---|
| 단위 | 외부 문서 본문을 청킹한 조각 |
| 청크 ID | `{heritage_id}:{doc_id}:{seq}` — 여러 국보가 같은 문서를 수집해도 서로 덮어쓰지 않음 |
| `doc_id` 규칙 | 위키: `wiki-{pageid}` / 궁궐·종묘 해설: `palace-{원본 식별자}` |
| 메타데이터 | `heritage_id`, `heritage_name`, `doc_id`, `doc_title`, `source_url`, `source_type`(`wikipedia` / `palace_api`), `query`(이 문서를 찾은 검색어), `collected_at`(ISO 날짜), `chunk_index` |

`heritage_id`는 검색 범위를 선택한 국보로 좁히는 필터로 쓰인다. 빠지면 다른 국보의 문서가 근거에 섞이므로 **필수 필드**다.

### 4.3 수집 캐시 (NF2002)

- `data/cache/collected.json`: `{heritage_id: {query: {"collected_at": ..., "doc_ids": [...]}}}`
- 같은 `(heritage_id, query)` 조합은 다시 외부 호출하지 않는다.
- 문서 원문은 `data/raw/{doc_id}.json`에 저장해 재색인 시 재수집하지 않는다.

---

## 5. 프롬프트 설계 (명세 2.4)

모든 프롬프트는 `src/rag/prompts.py`에 모은다. JSON 출력은 파싱 실패 시 1회 재요청하고, 그래도 실패하면 안전한 기본값으로 처리한다 (아래 각 항목의 "실패 시").

### 5.1 프롬프트 1 — 검색어 추출 (F2003)

- **역할**: 국가유산 해설사이자 학예연구사
- **입력**: 선택한 국보의 메타데이터 요약(명칭, 시대, 분류, 소재지), 사용자 질문
- **지시**: 질문에 답하는 데 필요한 외부 문서 검색어를 2~4개 만든다. 국보 자체 명칭 외에 관련 인물, 사건, 건축 양식, 소장처 등.
- **출력 형식**: JSON 배열만 출력 — `["검색어1", "검색어2", ...]`
- **코드 측 보장**: LLM 출력과 무관하게 **국보 명칭을 항상 검색어 목록 맨 앞에 추가**한다 (명세: 항목 자체를 다룬 문서는 항상 검색 대상).
- **실패 시**: 국보 명칭 하나만으로 진행

### 5.2 프롬프트 2 — 후보 문서 선별 (F2004)

- **역할**: 국가유산 자료 조사 담당
- **입력**: 국보 명칭, 사용자 질문, 검색어별 후보 목록 `[{id, title, snippet}]` (본문 없음 — 제목과 요약만)
- **지시**: 질문에 답하는 데 근거가 될 문서만 고른다. 동명이의 문서, 무관한 목록 문서는 버린다. 최대 `max_docs_per_query`개.
- **출력 형식**: `{"selected": ["id1", "id2"], "reason": "한 줄"}`
- **코드 측 보장**:
  - 후보 목록에 없는 id는 버린다 (환각 방지)
  - **국보 자체 문서(제목이 국보 명칭과 일치하거나 가장 근접한 문서)는 선별·길이 등 어떤 제외 규칙보다 우선해 항상 포함**
- **선별을 따로 두는 이유**: 본문을 받기 전에 버릴 문서를 정해 외부 호출 수를 줄인다.
- **실패 시**: 국보 자체 문서만 수집

### 5.3 프롬프트 3 — 답변 생성 (F2007)

- **역할**: 국가유산 해설사
- **입력**: 번호가 매겨진 근거 목록, 대화 기록(같은 국보 내 최근 N턴), 질문
- **근거 블록 형식**:
  ```
  [근거 1] (국보 메타데이터) 석굴암 — 국가유산청
  ...본문...
  [근거 2] (위키백과) 석굴암 — https://ko.wikipedia.org/wiki/...
  ...본문...
  ```
- **제약**:
  - 근거 목록의 내용만 사용한다. 사전 지식으로 보충하지 않는다.
  - 주요 주장마다 `[근거 n]`을 붙인다.
  - 근거에서 확인되지 않는 내용은 추측하지 말고 "제공된 문서에서 확인되지 않습니다"라고 답한다.
  - 근거끼리 내용이 다르면 둘 다 제시하고 출처를 구분한다.
- **출력 형식**: 마크다운 본문 (근거 목록은 코드가 따로 렌더링하므로 답변 끝에 출처 목록을 쓰지 않는다)

### 5.4 서비스 기능용 보조 프롬프트

| 프롬프트 | 용도 | 출력 |
|---|---|---|
| 조건 선별 | F2011 조건 기반 탐색 — 후보 국보 중 조건에 맞는 것만 선별 | `{"matches": [{"id": "...", "reason": "..."}]}` (후보에 없는 id는 코드가 제거) |
| 관람 가이드 | F2010 — 이 국보에서 볼 포인트 3~5개 | 마크다운, `[근거 n]` 필수, 확인되지 않은 내용 금지 |
| 탐방 코스 해설 | F2010 — 코드가 정한 코스(순서·거리)에 대한 해설 | 마크다운, `[근거 n]` 필수 |

---

## 6. 검색 설정 설계 (명세 2.5)

`config.yaml`로 분리한다. 코드에 상수로 박지 않는다.

```yaml
llm:
  chat_model: "⚠️ 사용하는 엔드포인트에서 사용 가능한 모델로 지정"
  embedding_model: "⚠️ 사용하는 엔드포인트에서 사용 가능한 임베딩 모델로 지정"
  temperature: 0.2

chunking:
  chunk_size: 1000      # 위키 문단 2~4개 분량. 한 주제가 잘리지 않을 정도로 시작
  chunk_overlap: 200

retrieval:
  doc_top_k: 5          # 외부 문서 청크 수. 메타 1건은 항상 별도로 포함
  search_type: "similarity"   # similarity | mmr (F2014)
  mmr_fetch_k: 20
  mmr_lambda: 0.5

collection:
  max_queries: 4
  candidates_per_query: 5
  max_docs_per_query: 2
  request_interval_sec: 1.0
  max_retries: 3

condition_search:
  candidate_k: 20

course:
  radius_km: 30
  max_stops: 5

paths:
  chroma_dir: "data/chroma"
  heritage_json: "data/heritage.json"
  raw_dir: "data/raw"
  cache_file: "data/cache/collected.json"
```

검증 단계에서 `chunk_size`(500/1000/1500)와 `doc_top_k`(3/5/8)를 바꿔 근거 목록 변화를 기록한다 (`docs/verification.md`).

---

## 7. 기술 스택

명세서 지정 버전으로 고정한다.

```
langchain==1.3.14
langgraph==1.2.10
langsmith==0.10.17
langchain-core==1.6.0
langchain-openai==1.4.3
langchain-community==0.4.2
langchain-chroma==1.1.0
langchain-text-splitters==1.1.2
chromadb==1.5.9
openai==2.54.0
streamlit==1.62.0
requests==2.34.2
python-dotenv==1.2.3
typing-extensions==4.16.0
pydeck  # Streamlit 3D 지도 — 버전은 streamlit 호환 버전으로 고정
# 심화 F2013 선택 시
fastapi==0.141.1
uvicorn[standard]==0.52.4
pydantic==2.13.5
```

> ⚠️ requests 버전: 명세서 PDF에서 "Requests 2.34.2" 뒤에 쪽 번호가 붙어 "2.34.26"처럼 보인다. 실제 존재하는 버전으로 확인 후 고정한다.

- LLM·임베딩: OpenAI 호환 엔드포인트. `.env`에 `OPENAI_API_KEY`, `OPENAI_BASE_URL`.
- Python 3.10+

`.env.example`:
```
OPENAI_API_KEY=
OPENAI_BASE_URL=
WIKI_CONTACT=your-email@example.com
VWORLD_API_KEY=        # 심화 단계에서만
```

---

## 8. 프로젝트 구조 (NF2005)

```
heritage-lab/
├── app.py                      # Streamlit 진입점
├── config.yaml
├── .env.example
├── requirements.txt
├── README.md
├── PLANNING.md                 # 이 문서
├── data/
│   ├── samples/                # Phase 0 API 원본 응답 샘플
│   ├── heritage.json
│   ├── raw/                    # 수집 문서 원문
│   ├── cache/collected.json
│   ├── chroma/
│   └── models/                 # 3D 모델 (glb, 선택)
├── scripts/
│   ├── fetch_heritage.py       # 국보 메타데이터 수집 → data/heritage.json
│   ├── build_meta_index.py     # heritage_meta 색인
│   ├── reindex_docs.py         # data/raw 기준 heritage_docs 재색인 (청크 설정 비교용)
│   └── compare_rag.py          # F2015 RAG 전후 비교 실행
├── src/
│   ├── config.py               # config.yaml + .env 로드
│   ├── llm.py                  # Chat/Embedding 클라이언트 생성
│   ├── domain/                 # ★ 도메인 종속 코드는 여기에만
│   │   ├── heritage_loader.py  # API 호출, 파싱, location_type 분류
│   │   ├── item_text.py        # 국보 1건 → 색인 텍스트
│   │   └── sources/
│   │       ├── wikipedia.py    # 검색·본문·URL, User-Agent, 재시도
│   │       └── palace_api.py   # 궁궐·종묘 해설 (F2016)
│   ├── store/
│   │   ├── vectorstore.py      # 컬렉션 생성·조회·건수
│   │   ├── chunking.py         # 설정 기반 분할
│   │   └── indexer.py          # upsert, ID 규칙
│   ├── rag/
│   │   ├── prompts.py
│   │   ├── query_extractor.py  # 프롬프트 1
│   │   ├── doc_selector.py     # 프롬프트 2
│   │   ├── collector.py        # 검색어 → 후보 → 선별 → 수집 → 색인, 캐시
│   │   ├── retriever.py        # 메타 고정 포함 + 문서 검색 + 병합·중복 제거
│   │   ├── graph.py            # LangGraph retrieve → generate
│   │   └── citations.py        # [근거 n] 파싱, 사용된 근거만 추출
│   ├── services/
│   │   ├── qa.py               # 수집 + 그래프 실행 오케스트레이션
│   │   ├── item_search.py      # F2011 조건 기반 탐색
│   │   ├── guide.py            # F2010 관람 가이드
│   │   └── course.py           # F2010 탐방 코스 (거리 계산은 코드)
│   └── ui/
│       ├── sidebar.py
│       ├── chat.py
│       ├── evidence.py         # 근거 목록 렌더링
│       ├── map3d.py            # pydeck 3D 지도
│       └── model_viewer.py     # 3D 모델 뷰어 (선택)
├── api/                        # 심화 F2013
│   └── server.py               # FastAPI
├── web/                        # 심화 F2013
│   ├── index.html
│   ├── style.css
│   └── app.js                  # 브이월드 3D 지도, model-viewer
└── docs/
    ├── requirements.md         # 요구사항 정의서 (제출)
    ├── rag_design.md           # RAG 파이프라인 설계문서 (제출)
    ├── data_sources.md
    ├── verification.md         # 검증 결과, 스크린샷 목록
    └── rag_comparison.md       # F2015
```

---

## 9. RAG 파이프라인 흐름

### 9.1 사전 준비 (스크립트)

```
fetch_heritage.py
  국가유산 검색 API 목록(국보, 페이지 순회) → 각 건 상세 조회 → 정제·location_type 분류
  → data/heritage.json
build_meta_index.py
  heritage.json → item_text → 임베딩 → heritage_meta upsert (ID = 국보 ID)
  → 저장된 청크 수 출력 (로드 건수와 일치해야 함)
```

### 9.2 질문 처리 (런타임)

```
[사용자] 국보 선택 + 질문
   │
   ▼
services/qa.py: ensure_documents(heritage, question)      ← 그래프 바깥의 수집 단계
   ├─ 프롬프트 1: 검색어 추출 (+ 국보 명칭 강제 포함)
   ├─ 캐시에 있는 (heritage_id, query)는 건너뜀
   ├─ 위키 검색 → 후보 (제목·요약)
   ├─ 프롬프트 2: 선별 (+ 국보 자체 문서 강제 포함)
   ├─ 선별 문서만 본문·URL 수집 → data/raw 저장
   └─ 청킹 → heritage_docs upsert (ID = heritage_id:doc_id:seq) → 캐시 기록
   │
   ▼
LangGraph (src/rag/graph.py)  — 노드 2개
   retrieve:
     ├─ heritage_meta에서 선택 국보 청크를 ID로 직접 조회 (검색 없이 항상 포함)
     ├─ heritage_docs에서 filter={heritage_id} + 질문 유사도 검색 (doc_top_k, similarity|mmr)
     ├─ 병합: 메타 1건 → 문서 청크 순
     └─ 중복 제거: 청크 ID 기준 + 본문 정규화 해시 기준
   generate:
     ├─ 근거 번호 부여 + 출처 유형 라벨 (국보 메타데이터 / 위키백과 / 궁궐·종묘 해설)
     └─ 프롬프트 3으로 답변 생성
   │
   ▼
citations.py
   답변에서 [근거 n] 추출 → 실제 인용된 근거만 남김
   인용 0개면 "답변에 인용된 근거가 없습니다" 안내 플래그
   │
   ▼
UI: 답변 + "답변에 사용한 근거 N건" (제목 · 출처 유형 · 원문 링크)
```

### 9.3 그래프 상태

```python
class QAState(TypedDict):
    heritage_id: str
    question: str
    history: list[dict]          # 같은 국보 대화 최근 N턴
    contexts: list[dict]         # {n, chunk_id, text, doc_title, source_url, source_type}
    answer: str
    used_citations: list[int]
```

그래프 구조 출력(검증용): `graph.get_graph().draw_mermaid()` 결과를 `docs/rag_design.md`에 첨부한다.

---

## 10. 기능 요구사항

| 번호 | 분류 | 요구사항명 | 상세 (국보 도메인) | 우선순위 |
|---|---|---|---|---|
| F2001 | 데이터 | 항목 메타데이터 적재 | 국가유산 검색 API로 국보 전체를 로드하고 1건을 3.1 형식의 색인 텍스트로 구성 | 필수 |
| F2002 | 색인 | 메타데이터 색인 (RAG 1) | `heritage_meta`에 국보 ID를 청크 ID로 upsert. 재실행 시 건수 불변. 사이드바에 색인 건수 상시 표시 | 필수 |
| F2003 | 프롬프트 | 검색어 추출 (프롬프트 1) | 해설사 역할, JSON 배열 출력, 국보 명칭 항상 포함 | 필수 |
| F2004 | 수집 | 외부 문서 수집 (프롬프트 2) | 위키 후보 검색 → 제목·요약으로 선별 → 본문·URL 수집. 국보 자체 문서 항상 포함. 수집한 검색어 재수집 안 함 | 필수 |
| F2005 | 색인 | 외부 문서 색인 (RAG 2) | 설정 기반 청킹 → `heritage_docs`. 청크에 문서 제목·원문 URL·관련 국보 저장. ID `heritage_id:doc_id:seq` | 필수 |
| F2006 | 검색 | 근거 검색 및 병합 | 메타 청크 항상 포함 + 국보로 범위를 좁힌 문서 유사도 검색, 병합·중복 제거, Top-k 설정화 | 필수 |
| F2007 | 생성 | 근거 기반 답변 (프롬프트 3) | LangGraph retrieve/generate 2노드. 근거에 출처 유형 라벨. 근거 없으면 확인되지 않는다고 답변 | 필수 |
| F2008 | 생성 | 근거 표시 | `[근거 n]` 파싱 → 인용된 근거만 제목·출처 유형·원문 링크로 표시. 인용 0건이면 안내 | 필수 |
| F2009 | UI | 항목 선택 및 질의응답 | 사이드바에서 국보 검색·선택 ("명칭 (시대)" 표기), 국보별 대화 기록 분리 유지 | 필수 |
| F2010 | 서비스 | 도메인 특화 기능 | ① 관람 가이드 ② 탐방 코스 (10.1 참고). 둘 다 근거와 함께 제시 | 필수 |
| F2011 | 서비스 | 조건 기반 항목 탐색 | "경북에 있는 신라 석탑" 같은 자연어 → `heritage_meta` 후보 검색 → LLM 선별 → 카드 → 클릭 시 그 국보 대화로 이동 | 필수 |
| F2012 | UI | 진행 상태 및 안내 | 수집·생성 중 `st.status` 진행 표시, 끝나면 수집 문서 제목 표시. 색인 0건/키 누락/검색 결과 없음 안내 (면책 문구는 비해당) | 필수 |
| F2013 | UI | 프론트엔드 직접 구현 | FastAPI + HTML/CSS/JS. 질문·답변·근거 표시 + 브이월드 3D 지도 | 심화 (선택) |
| F2014 | 검색 | MMR 검색 | `search_type: mmr`, fetch_k 20 → k 5. 같은 질문의 similarity/MMR 근거 비교 표 | 심화 (추천) |
| F2015 | 품질 | RAG 전후 비교 | 1.3의 대표 질문 6개로 RAG 없음/있음 비교 → `docs/rag_comparison.md` | 심화 (추천) |
| F2016 | 수집 | 여러 문서 출처 결합 | 위키백과 + 궁궐·종묘 해설 API. 근거에 출처 종류 표시. 출처별 수집·청킹 차이와 이유 기록 | 심화 (추천) |

### 10.1 도메인 특화 기능 상세 (F2010)

**① 관람 가이드**
- 선택한 국보에 대해 "현장에서 꼭 볼 포인트 3~5개"를 생성한다.
- 근거: 메타 청크 + 질문을 "관람 포인트, 구조, 특징, 양식"으로 고정한 문서 검색 결과
- 설계 이유: 국보는 "무엇을 봐야 하는지"를 모르면 지나치기 쉽다. 일반 Q&A와 같은 파이프라인을 재사용하면서 출력 형식만 다르게 한다.

**② 탐방 코스**
- `location_type == fixed`인 국보를 선택했을 때 반경 `radius_km` 안의 다른 고정 위치 국보를 찾는다.
- 거리 계산(하버사인)과 방문 순서(가까운 순 탐욕 경로)는 **코드가 정한다** (LLM에게 맡기지 않음).
- LLM은 정해진 코스의 각 국보를 메타 청크(+수집된 문서가 있으면 그 문서)를 근거로 한두 줄씩 해설한다.
- 지도에 코스를 표시한다 (10.2).
- 설계 이유: API가 제공하는 좌표를 실제로 활용하는 기능이고, "공공데이터를 조합해 새 가치를 만든다"는 점을 보여준다.
- `collection` 유형 국보를 선택하면 "같은 소장처의 다른 국보" 목록으로 대체한다.

### 10.2 지도와 3D (UI 요소, 필수 기능 이후)

| 단계 | 구현 | 비고 |
|---|---|---|
| 필수 단계 | Streamlit `st.pydeck_chart` — 지도 기울기(pitch) 적용, 고정 위치 국보는 위치에 기둥(ColumnLayer) 또는 점, 소장 유물은 소장처별로 묶어 개수 표시, 탐방 코스는 선(PathLayer/ArcLayer) | 인증키 불필요 |
| 심화 F2013 | 브이월드 WebGL 3D 지도 API (Cesium 기반, 실제 지형·건물 3D) | 브라우저용 키라 페이지 소스에 노출됨 → 도메인 제한 키이며 NF2004의 "비공개 API 키"와 성격이 다르다는 점을 README에 명시 |
| 선택 | 3D 모델 뷰어: 국가유산 디지털 서비스에서 대표 국보 5~10건의 3D 데이터를 받아 용량 축소 후 glb로 변환, `<model-viewer>`로 표시. 데이터 없는 국보는 "3D 자료 없음" | 원본은 GB 단위라 그대로 사용 불가. 이용 조건 ⚠️ 확인 |

우선순위: 3D 지도 > 3D 모델 뷰어 (지도는 F2010·F2011에 직접 쓰이고, 모델 뷰어는 보조 요소).

---

## 11. 비기능 요구사항

| 번호 | 요구사항 | 구현 방법 |
|---|---|---|
| NF2001 | 응답 시간 | 수집 캐시, 문서 원문 로컬 저장, 대표 질문 처리 시간을 `verification.md`에 기록 (첫 질문 / 캐시된 질문 구분) |
| NF2002 | 수집 캐시 | 4.3의 `collected.json` |
| NF2003 | API 키 관리 | `.env` + `.gitignore`, `.env.example`만 커밋, 제출 전 `grep`으로 키 잔존 검사 |
| NF2004 | 내부 정보 비노출 | UI에는 사용자용 오류 문구만 표시, 상세 오류는 로그 파일로. 프롬프트 전문·키·스택트레이스 화면 노출 금지 |
| NF2005 | 모듈 분리 | 8장 구조. 도메인 종속 코드는 `src/domain/`에만 |
| NF2006 | 외부 API 예절 | 2.2 (User-Agent 연락처, 호출 간격, 지수 백오프) |
| NF2007 | 출처와 이용 조건 | `docs/data_sources.md` + README + 화면 하단 출처 표기 |

---

## 12. 화면 설계 (Streamlit, F2009~F2012)

```
┌─ 사이드바 ──────────────────┐ ┌─ 메인 ─────────────────────────────────────┐
│ 국보 선택 (검색 가능 selectbox) │ │ {국보 명칭} ({시대})  대표 이미지             │
│  "석굴암 (통일신라)"          │ │ [질의응답] [관람 가이드] [탐방 코스·지도] [3D]  │
│ ▸ 이런 국보 찾아줘 (F2011)     │ │                                             │
│   자연어 입력 → 결과 카드      │ │ (질의응답 탭)                                 │
│ ─────────────────           │ │  대화 기록 (국보별 분리)                      │
│ 국보 메타데이터 색인: N건       │ │  ┌ st.status: 문서 수집 중… → 수집 문서 제목 ┐  │
│ 시대 / 소재지 / 관리자         │ │  답변 본문 [근거 1] [근거 2]                  │
│ 수집된 문서 N건 (제목 목록)     │ │  ▾ 답변에 사용한 근거 2건                     │
│                             │ │    [근거 1] 석굴암 · 국보 메타데이터 · 원문     │
│                             │ │    [근거 2] 석굴암 · 위키백과 · 원문           │
└─────────────────────────────┘ └─────────────────────────────────────────────┘
하단: 데이터 출처 — 국가유산청, 한국어 위키백과(CC BY-SA 4.0)
```

### 12.1 안내 상태

| 상황 | 표시 |
|---|---|
| `heritage_meta` 0건 | "색인이 없습니다. `python scripts/fetch_heritage.py` → `python scripts/build_meta_index.py`를 먼저 실행하세요." 후 질의 UI 비활성화 |
| API 키 누락 | "LLM API 키가 설정되지 않았습니다. `.env`를 확인하세요." (키 이름만 안내, 값은 절대 표시 안 함) |
| 위키 검색 결과 없음 | "외부 문서를 찾지 못해 국보 메타데이터만으로 답합니다." |
| 인용 근거 0건 | "이 답변에는 인용된 근거가 없습니다." |
| 조건 탐색 결과 없음 | "조건에 맞는 국보를 찾지 못했습니다. 조건을 바꿔보세요." |

---

## 13. 구현 단계 (Phase)

### Phase 0 — 환경과 데이터 확인
- 프로젝트 구조 생성, `requirements.txt`, `.env.example`, `.gitignore`, `config.yaml`
- 국가유산 검색 API: 국보 목록 1페이지 + 상세 1건 호출 → `data/samples/` 저장 → 2.1절 필드명 갱신, 인증키 필요 여부·이용 조건 기록
- 위키 API: "석굴암" 검색·본문 1건 호출 (User-Agent 포함) → 샘플 저장
- GMS로 채팅 1회·임베딩 1회 호출 성공 확인 → 사용 모델명 `config.yaml`에 기록
- **완료 확인**: 세 API 샘플 파일 존재, 2.1절 ⚠️ 해소

### Phase 1 — F2001, F2002
- `fetch_heritage.py`, `item_text.py`, `build_meta_index.py`
- **완료 확인**: 로드 건수 = 색인 청크 수 / 두 번 실행해도 청크 수 불변 / 국보 1건 색인 텍스트 출력에 3.1의 속성이 모두 있음

### Phase 2 — F2003, F2004, F2005
- `wikipedia.py`, `query_extractor.py`, `doc_selector.py`, `collector.py`, `chunking.py`, `indexer.py`
- **완료 확인**: 한 질문에 대해 추출 검색어 목록 / 후보 중 색인된 문서와 버려진 문서 로그 / 같은 질문 재실행 시 외부 호출 0회 / 국보 자체 문서 포함 / `chunk_size` 변경 후 `reindex_docs.py` 실행 시 청크 수 변화

### Phase 3 — F2006, F2007, F2008
- `retriever.py`, `graph.py`, `citations.py`, `services/qa.py`
- **완료 확인**: 그래프 Mermaid 출력이 retrieve→generate 2노드 / `doc_top_k` 변경 시 근거 목록 변화 / 본문 근거 번호와 표시 목록 일치 / 1.3의 6번 질문에 "확인되지 않는다" 답변

### Phase 4 — F2009 ~ F2012 + 지도
- Streamlit UI, 국보별 대화 분리, 조건 탐색, 관람 가이드, 탐방 코스, pydeck 3D 지도, 안내 상태
- **완료 확인**: 4장 검증 항목 4.4 전부 / 색인 삭제 상태·키 제거 상태로 실행해 안내 확인

### Phase 5 — 심화
- 권장 순서: F2016(궁궐·종묘 해설 API) → F2014(MMR + 비교 표) → F2015(`compare_rag.py` + 비교 문서) → F2013(FastAPI + HTML/JS + 브이월드 3D 지도) → 3D 모델 뷰어
- F2016: 해설 API 문서는 위키보다 짧은 항목 단위일 가능성이 높으므로 청킹 방식을 다르게 할지 실제 데이터를 보고 결정하고 이유를 기록 (⚠️ 확인)
- **완료 확인**: 명세 4.5, 4.6

### Phase 6 — 제출물 정리
- `docs/requirements.md`, `docs/rag_design.md` (명세 6장 2)의 항목 전부 포함), `docs/verification.md` (요구사항 대조표, 테스트 결과표, 스크린샷 목록), README
- 제출 전 점검: 명세 4.8 목록, API 키 잔존 검사

---

## 14. 검증 계획 요약 (명세 4장 대응)

| 명세 항목 | 확인 방법 | 증빙 |
|---|---|---|
| 4.1 데이터·색인 | 로드 건수 vs 청크 수, 2회 실행 비교, 색인 텍스트 1건 출력 | 터미널 캡처 |
| 4.2 수집·색인 | 검색어 로그, 선별/폐기 로그, 재질문 시 호출 0회, 청크 설정 변경 비교 | 로그·표 |
| 4.3 답변·근거 | Top-k 비교, 그래프 구조, 근거 번호 일치, 모르는 질문 처리, 인용 0건 안내 | 화면 캡처 |
| 4.4 서비스·화면 | 국보 전환 시 대화 분리, 조건 탐색 정확도, 특화 기능 근거 표시, 진행 상태, 오류 안내 | 화면 캡처 |
| 4.5~4.6 심화 | similarity vs MMR 표, RAG 전후 비교 문서, 출처 종류 표시 | 문서·캡처 |
| 4.7 비기능 | 처리 시간 표, 키 잔존 검사, 화면 노출 점검, 모듈 구조, 호출 규칙, 출처 기록 | 표·코드 캡처 |

---

## 15. 남은 확인 사항 (⚠️ 모음)

- [x] 국가유산 검색 API 실제 필드명(§2.1 갱신), 국보 종목코드(`11`), 인증키(불필요), 총 372건 — Phase 0 확인. 공공누리 유형만 재확인 필요
- [x] 국보 분류 값 → `location_type` 매핑 **확정**(§3.2): `유적건조물` 또는 이름에 `마애` → fixed(87), 그 외 collection(282)
- [x] LLM 채팅·임베딩: OpenAI 호환 `gpt-4o-mini` / `text-embedding-3-small`(1536차원) 사용, `.env`로 주입. GMS 전환 시 `.env` 두 줄만 교체(코드 변경 0)
- [x] requests 고정 버전: `2.34.2` (PyPI 존재·설치 가능 확인)
- [x] 궁궐·종묘 해설 API(F2016): 공개 XML(키 불필요), 목록 `gung_number=1~5`, 필드 `contents_kor/explanation_kor` 확인. 국보 매칭 = 명칭 마지막 토큰이 해설 항목 제목에 포함(근정전·경회루·인정전·명정전·종묘 정전). 1항목=1청크 색인
- [ ] 국가유산 디지털 서비스 3D 데이터 이용 조건, 대표 국보 중 3D 데이터 보유 여부
- [ ] 브이월드 개발키의 localhost 사용 가능 여부와 이용약관
