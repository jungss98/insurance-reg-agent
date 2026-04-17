# 보험 규제 모니터링 에이전트 — 개발 참조 가이드

> 이 문서는 Claude Code 구현 시 참조하는 개발 가이드다. 런타임 워크플로우 오케스트레이터는 Spring Boot다.

---

## 1. 시스템 개요

### 아키텍처

```
[웹 UI] ←→ [Spring Boot :8080] ←HTTP→ [Python FastAPI :8000]
                   │                            │
              (워크플로우 상태)          (크롤링·LLM·PDF)
                   │                            │
              [Docker Volume: /output/]─────────┘
```

- **Python FastAPI** (포트 8000): 크롤링, Claude API 호출(관련성 선별·요약), PDF 생성 전담
- **Spring Boot MVC** (포트 8080): 워크플로우 상태 관리, HIL REST API, 웹 UI 서빙
- **Claude API**: Python에서만 호출. Java SDK 사용 금지
- **Docker Compose**: 두 서비스를 단일 머신에서 실행

### LLM 모델 배정

| 단계 | 모델 | 이유 |
|------|------|------|
| Step 2 관련성 선별 | claude-haiku-4-5 | 빠른 배치 처리 |
| Step 4 요약 생성 | claude-sonnet-4-6 | 고품질 한국어 요약 |

---

## 2. 워크플로우 실행 순서

```
Step 1: 크롤링        → POST /crawl          (Python FastAPI)
Step 2: 관련성 선별   → POST /filter         (Python FastAPI)
Step 3: HIL #1       → Spring Boot HIL 대기
Step 4: 요약 생성     → POST /generate       (Python FastAPI)
Step 5: HIL #2       → Spring Boot HIL 대기
Step 6: PDF 변환      → POST /export-pdf     (Python FastAPI)
```

### 단계별 진입 조건

| 단계 | 진입 조건 |
|------|-----------|
| Step 1 | 사용자 키워드 입력 후 Spring Boot가 `/crawl` 호출 |
| Step 2 | `step1_raw_crawl.json` 생성 확인 후 Spring Boot가 `/filter` 호출 |
| Step 3 | `step2_filtered.json` 생성 후 Spring Boot가 HIL 대기 상태로 전환 |
| Step 4 | HIL #1 사용자 승인 후 Spring Boot가 `/generate` 호출 |
| Step 5 | `step4_report.md` 생성 후 Spring Boot가 HIL 대기 상태로 전환 |
| Step 6 | HIL #2 사용자 승인 후 Spring Boot가 `/export-pdf` 호출 |

---

## 3. Python FastAPI 엔드포인트

| 엔드포인트 | 메서드 | 입력 | 출력 |
|-----------|--------|------|------|
| `/crawl` | POST | `{"session_id": str, "keywords": list[str], "agencies": list[str]?}` | `{"status": "ok", "output_path": str}` |
| `/filter` | POST | `{"session_id": str, "keywords": list[str]}` | `{"status": "ok", "count": int}` |
| `/generate` | POST | `{"session_id": str, "keywords": list[str]}` | `{"status": "ok", "output_path": str}` |
| `/export-pdf` | POST | `{"session_id": str}` | `{"status": "ok", "pdf_path": str}` |
| `/health` | GET | — | `{"status": "healthy"}` |

---

## 4. HIL 처리 방식

### HIL #1 (소스 검토, Step 3)

1. Spring Boot가 `WorkflowSession` 상태를 `HIL_1_PENDING`으로 전환
2. SSE로 UI에 `{"event": "hil_1_ready", "session_id": "..."}` 전송
3. UI가 `step2_filtered.json` 내 소스 목록을 체크박스 형태로 표시
4. 사용자가 체크 해제(제외) 후 승인 버튼 클릭
5. Spring Boot가 `step2_filtered.json` 수정 후 `/generate` 호출
6. 상태를 `STEP_4_RUNNING`으로 전환

### HIL #2 (리포트 검토, Step 5)

1. Spring Boot가 상태를 `HIL_2_PENDING`으로 전환
2. SSE로 UI에 `{"event": "hil_2_ready"}` 전송
3. UI가 `step4_report.md`를 Marked.js로 렌더링
4. 사용자가 수정 요청 입력 시 Spring Boot가 `/generate` (regenerate 모드)로 재호출 (최대 3회)
5. 3회 초과 미승인 시: 현재 버전으로 PDF 생성 + 마크다운 파일 경로 안내
6. 승인 버튼 클릭 시 `/export-pdf` 호출

---

## 5. 세션별 산출물 저장 경로

```
/output/
  index.json                       ← 전체 리포트 이력 인덱스
  {session-id}/
    step1_raw_crawl.json
    step2_filtered.json
    step4_report.md
    report_final.pdf
    crawl_error.log
```

- `session-id` 형식: `{YYYYMMDD}-{uuid4[:8]}`
- 모든 단계는 완료 즉시 파일 저장 (재시작 지점 활용)

---

## 6. 실패 처리 및 에스컬레이션 기준

| 상황 | 처리 |
|------|------|
| 크롤링 기관 **0개** 성공 (전체 실패) | 사용자에게 재시도 안내 (에스컬레이션) — 1개 이상 성공 시 계속 진행 |
| 관련 문서 0건 | 키워드 재입력 요청 (에스컬레이션) |
| Step 4 자동 재생성 2회 실패 | 에스컬레이션 |
| HIL #2 3회 초과 미승인 | 현재 버전으로 PDF 생성 + 수동 편집 안내 |
| LLM JSON 파싱 실패 (마크다운 코드블록 포함) | 코드블록(` ```json `) 자동 제거 후 재파싱; 재파싱도 실패 시 청크 스킵 |
| PDF 생성 실패 | 1회 자동 재시도 후 에스컬레이션 |

---

## 7. 리포트 품질 기준

- 핵심 요약: **3페이지 이내** (소프트 가이드라인 — 초과 시 재생성 트리거)
- 소스 링크: **모든 인용 문서에 URL 필수 포함**
- appendix: 원문 링크 전체 목록 (페이지 제한 없음)
- 언어: 한국어
- PDF 폰트: Noto Sans KR (한국어 CSS 폰트)

---

## 8. Spring Boot ↔ Python FastAPI 연동

- 통신 방식: Docker Compose 내부 네트워크 HTTP (`http://python-service:8000`)
- 클라이언트: `PythonApiClient.java` (`RestTemplate`)
- 타임아웃:
  - RestTemplate read timeout: **600초** (크롤링 포함 전 단계 공통)
  - Spring MVC async request timeout: **600초** (`application.yml`)
  - LLM 호출(`/filter`, `/generate`): **180초**
- 에러 코드: 4xx → 입력 오류 안내, 5xx → 에스컬레이션

---

## 9. 크롤링 구현 상세

### 기관별 CSS 셀렉터 (`site_config.yaml` 기준)

| 기관 | list_selector | title_selector | date_selector | 비고 |
|------|--------------|----------------|---------------|------|
| 금융위원회 (FSC) | `div.board-list-wrap li` | `div.subject a` | — | 날짜는 detail 페이지 `div.day span`에서 추출; `ssl_verify: false` |
| 금융감독원 (FSS) | `table tbody tr` | `td.title a` | `td:nth-child(4)` | date_format: `%Y-%m-%d` |
| 금융보안원 (FSEC) | `table.list_board tbody tr` | `td.title a` | `td.date` | `js_required: true`; 현재 URL 오류로 0건 수집 |
| 생명보험협회 (KLIA) | `table tbody tr` | `td.title a` | td 역순 날짜 검색 | `js_required: true`; Playwright 전용 커스텀 크롤러; onclick `fn_goView` 파싱으로 detail 접근 |
| 개인정보보호위원회 (PIPC) | `table.board tbody tr` | `td.boardTitle a` | `td:nth-child(4)` | date_format: `%Y-%m-%d` |

### `base_crawler.py` 주요 변경사항

- **User-Agent**: Chrome 120 UA (`Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 ...`)
- **SSL 처리**: `_LenientSSLAdapter` — Python 3.14 호환성 문제로 HTTPS 검증 비활성화 (정부 사이트 구형 TLS)
- **재시도 로직**: GET 실패 시 최대 2회 재시도 (3초·6초 backoff)
- **크롤러 스태거 시작**: `crawl_runner.py`에서 기관별 2초 딜레이(`i * 2.0`)로 동시 연결 부하 분산

### `MIN_SUCCESS_COUNT`

`crawl_runner.py`의 `MIN_SUCCESS_COUNT = 1` — 기관 1곳 이상 성공 시 워크플로우 계속 진행

---

## 10. 환경 변수

| 변수 | 설명 | 기본값 |
|------|------|--------|
| `ANTHROPIC_API_KEY` | Claude API 키 | (필수) |
| `PYTHON_SERVICE_URL` | Python FastAPI URL | `http://python-service:8000` |
| `OUTPUT_DIR` | 산출물 저장 경로 | `/output` |
| `LOG_LEVEL` | 로그 레벨 | `INFO` |

---

## 11. 보안 주의사항

- `.env` 파일은 `.gitignore`에 등록 (API 키 노출 금지)
- 크롤링: 공개 페이지만 수집, 로그인 필요 페이지 접근 금지
- 요청 딜레이: 기관당 1초 이상 (과부하 방지)
- HTML 파싱 시 `bleach`로 태그 스트리핑 (XSS 방지)
- Spring Boot에서 `@Valid` + Bean Validation으로 키워드 입력 검증 (최대 200자)
