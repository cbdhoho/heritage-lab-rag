# 데이터 출처와 이용 조건 (NF2007)

본 서비스(국보 해설사 / Heritage Lab)가 사용하는 데이터·문서의 출처와 이용 조건을 기록한다.
Phase 0에서 실제 호출로 확인한 사항은 ✅로 표시한다.

| 출처 | 용도 | 접근 방식 | 인증키 | 이용 조건 |
|---|---|---|---|---|
| 국가유산청 국가유산 검색 Open API | 국보 메타데이터 (F2001) | 목록 `SearchKindOpenapiList.do` / 상세 `SearchKindOpenapiDt.do` (XML) | ✅ 불필요 | 공공저작물 — 출처 표시. 공공누리 유형 재확인 |
| 한국어 위키백과 (MediaWiki API) | 외부 문서 (F2004) | `https://ko.wikipedia.org/w/api.php` | 불필요 | CC BY-SA 4.0 — 문서 URL로 출처 표시 |
| 국가유산청 궁궐·종묘 해설 API | 두 번째 외부 문서 출처 (심화 F2016) | `gogungListOpenApi.do?gung_number={1~5}` (XML) | ✅ 불필요 | 공공저작물 — 출처 표시 |
| 브이월드 WebGL 3D 지도 (국토교통부) | 3D 지도 (심화 F2013) | 인증키 발급(개발키 3개월) | 발급 필요 | 이용약관 확인 (localhost 사용 가능 여부) |

## 국가유산청 검색 API (✅ Phase 0 확인)

- 베이스: `https://www.khs.go.kr/cha/`
- 국보 종목코드 `ccbaKdcd=11`, **총 372건** (`<totalCnt>`)
- **인증키 불필요** — 공개 Open API
- 목록/상세 실제 필드명은 `PLANNING.md §2.1` 참고. 원본 샘플: `data/samples/khs_list_sample.xml`, `khs_detail_sample.xml`
- 출처 표기: 화면 하단 "데이터: 국가유산청 국가유산 검색 Open API"

## 한국어 위키백과 (✅ Phase 0 확인)

- API: `https://ko.wikipedia.org/w/api.php`
- 사용 액션: `list=search`(후보), `prop=extracts&explaintext=1`(본문), `prop=info&inprop=url`(원문 URL)
- **예절(NF2006)**: 모든 요청에 `User-Agent: HeritageLab/0.1 (student project; <WIKI_CONTACT>)` 헤더. 순차 호출 + 최소 간격(기본 1.0초), 실패 시 지수 백오프(최대 3회), 429/503은 `Retry-After` 준수.
- 라이선스: **CC BY-SA 4.0** — 근거 표시 시 문서 제목 + 원문 URL을 함께 노출. 샘플: `data/samples/wiki_search_sample.json`, `wiki_extract_sample.json`

## 국가유산청 궁궐·종묘 해설 API (✅ 심화 F2016, 키 불필요)

- 목록: `https://www.heritage.go.kr/heri/gungDetail/gogungListOpenApi.do?gung_number={1~5}` (XML)
  - 궁 번호: 1 경복궁 · 2 창덕궁 · 3 창경궁 · 4 덕수궁 · 5 종묘
  - 항목 필드: `serial_number`, `detail_code`, `contents_kor`(국가유산명), `explanation_kor`(해설), `imgUrl`
- 궁궐/종묘 구성요소인 국보(근정전·경회루·인정전·명정전·종묘 정전)에 두 번째 출처로 결합.
- 샘플: `data/samples/palace_list_gung1.xml`. 출처 표기: "궁궐·종묘 해설".

## API 키 관리 (NF2003)

- 모든 키는 `.env`에만 저장(`.gitignore` 처리). 저장소에는 `.env.example`만 커밋.
- 제출 전 `grep`으로 소스·문서에 키 잔존 여부 점검.
