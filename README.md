# 보험 규제 모니터링 에이전트

보험 업계 실무자가 키워드를 입력하면, 한국 정부·감독기관의 최신 규제 변경 내용을 자동 수집·요약하여 PDF 리포트로 제공하는 에이전트입니다.

---

## 주요 기능

- 5개 기관(금융위원회, 금융감독원, 금융보안원, 생명보험협회, 개인정보보호위원회) 병렬 크롤링
- 최근 6개월 이내 규제 변경 자동 선별 (기관 게시일 OR 시행일 기준)
- Claude Haiku 4.5 기반 키워드 관련성 필터링
- Claude Sonnet 4.6 기반 규제 내용 요약
- Human-in-the-Loop(HIL) 2회 검토 후 PDF 리포트 생성
- 웹 UI에서 SSE 실시간 진행 상태 확인

---

## 기술 스택

| 영역 | 기술 |
|------|------|
| 크롤링·LLM·PDF | Python 3.11+, FastAPI, requests, BeautifulSoup4, aiohttp, Playwright |
| LLM | Claude Haiku 4.5 (선별), Claude Sonnet 4.6 (요약) — Anthropic Python SDK |
| 백엔드·워크플로우 | Spring Boot 3.x (Java 17+), Spring MVC |
| 웹 UI | HTML / JavaScript, Marked.js, SSE |
| 컨테이너 | Docker Compose (Python FastAPI + Spring Boot) |

---

## 워크플로우

```
[사용자] 키워드 입력
        │
        ▼
[Step 1] 멀티사이트 크롤링 (5개 기관 병렬)
        │
        ▼
[Step 2] 키워드 관련성 선별 (Claude Haiku)
        │
        ▼
[Step 3] ◆ HIL #1 — 소스 검토 및 승인
        │
        ▼
[Step 4] 규제 내용 요약 (Claude Sonnet)
        │
        ▼
[Step 5] ◆ HIL #2 — 리포트 검토 및 승인
        │
        ▼
[Step 6] PDF 변환 및 다운로드
```

---

## 폴더 구조

```
/insurance-reg-agent
  ├── CLAUDE.md                    # Claude Code 구현 가이드
  ├── docker-compose.yml
  ├── /python-service              # 크롤링·LLM·PDF 서비스
  │   ├── main.py
  │   ├── site_config.yaml         # 기관별 URL 패턴·CSS 셀렉터
  │   └── /scripts
  │       ├── crawl_fsc.py         # 금융위원회
  │       ├── crawl_fss.py         # 금융감독원
  │       ├── crawl_fsec.py        # 금융보안원
  │       ├── crawl_klia.py        # 생명보험협회
  │       ├── crawl_pipc.py        # 개인정보보호위원회
  │       ├── crawl_runner.py      # 병렬 실행
  │       ├── relevance_filter.py  # 관련성 선별
  │       ├── report_generator.py  # 요약·리포트 생성
  │       └── pdf_exporter.py      # HTML → PDF 변환
  ├── /backend                     # Spring Boot 워크플로우 서버
  ├── /output                      # 세션별 산출물 (Docker named volume)
  └── /web                         # 웹 UI
```

---

## 산출물 파일

| 파일 | 설명 |
|------|------|
| `step1_raw_crawl.json` | 기관별 원문 수집 결과 |
| `step2_filtered.json` | 키워드 관련 문서 필터링 결과 (소스 링크 포함) |
| `step4_report.md` | PDF 변환 전 마크다운 리포트 |
| `report_final.pdf` | 최종 PDF (핵심 요약 3페이지 + 원문 링크 부록) |
| `crawl_error.log` | 크롤링 실패 기관 로그 |

---

## 시작하기

### 사전 요구사항

- Docker & Docker Compose
- Anthropic API 키

### 실행

```bash
# 환경변수 설정
cp .env.example .env
# ANTHROPIC_API_KEY=<your-key> 를 .env에 입력

# 서비스 시작
docker-compose up --build
```

브라우저에서 `http://localhost:8080` 접속 후 키워드를 입력합니다.

---

## 보안

- API 키는 `.env` 파일로 관리 (소스코드 하드코딩 금지, `.gitignore` 등록 필수)
- 공개된 기관 웹사이트 데이터만 수집 (로그인 필요 페이지 접근 금지)
- 기관 사이트 과부하 방지를 위해 요청 간 딜레이 적용 (기관당 1.5~2초)
- CI 파이프라인: `bandit`(Python SAST), `pip-audit`(의존성 CVE 점검)

---

## 상세 설계

[insurance_regulation_agent_design.md](insurance_regulation_agent_design.md) 참조
