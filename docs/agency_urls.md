# 수집 대상 기관 URL 목록

> 사이트 개편 시 `site_config.yaml`의 셀렉터와 URL을 함께 갱신하세요.

---

## 1. 금융위원회 (FSC)

| 항목 | 값 |
|------|-----|
| 기관 코드 | `fsc` |
| 기관명 | 금융위원회 |
| 목록 URL | https://www.fsc.go.kr/no010101 |
| JS 렌더링 필요 | 아니오 |
| 수집 문서 유형 | 법률, 시행령, 시행규칙, 감독규정, 행정지도, 비조치의견서, 법령해석 |

---

## 2. 금융감독원 (FSS)

| 항목 | 값 |
|------|-----|
| 기관 코드 | `fss` |
| 기관명 | 금융감독원 |
| 목록 URL | https://www.fss.or.kr/fss/bbs/B0000188/list.do?menuNo=200218 |
| JS 렌더링 필요 | 아니오 |
| 수집 문서 유형 | 감독행정, 법령해석, 비조치의견서, 행정지도 |

---

## 3. 금융보안원 (FSEC)

| 항목 | 값 |
|------|-----|
| 기관 코드 | `fsec` |
| 기관명 | 금융보안원 |
| 목록 URL | https://www.fsec.or.kr/user/bbs/fsec/37/316/bbsList.do |
| JS 렌더링 필요 | 예 (Playwright) |
| 수집 문서 유형 | 보안기준, 가이드라인, 안내서 |

---

## 4. 생명보험협회 (KLIA)

| 항목 | 값 |
|------|-----|
| 기관 코드 | `klia` |
| 기관명 | 생명보험협회 |
| 목록 URL | https://www.klia.or.kr/consumer/lawRegulation/listView.do |
| JS 렌더링 필요 | 예 (Playwright) |
| 수집 문서 유형 | 자율규제, 협회규정, 가이드라인 |

---

## 5. 개인정보보호위원회 (PIPC)

| 항목 | 값 |
|------|-----|
| 기관 코드 | `pipc` |
| 기관명 | 개인정보보호위원회 |
| 목록 URL | https://www.pipc.go.kr/np/cop/bbs/selectBoardList.do?bbsId=BS074 |
| JS 렌더링 필요 | 아니오 |
| 수집 문서 유형 | 개인정보보호법, 고시, 가이드라인, 표준안 |

---

## 사이트 개편 대응 가이드

1. `site_config.yaml`에서 해당 기관의 `list_url`, `list_selector`, `title_selector`, `date_selector`, `detail_selector` 수정
2. `js_required` 플래그로 Playwright 전환 여부 결정
3. `date_format`을 새 날짜 형식에 맞게 업데이트 (`%Y.%m.%d` 또는 `%Y-%m-%d`)
4. 단위 테스트 (`tests/unit/test_crawl_*.py`) 업데이트 후 확인
