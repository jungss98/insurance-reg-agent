"""Claude Sonnet 4.6를 이용한 규제 내용 요약 및 리포트 생성."""
import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

import anthropic

logger = logging.getLogger(__name__)

MODEL = "claude-sonnet-4-6"
MAX_AUTO_RETRY = 2

SYSTEM_PROMPT = """당신은 한국 보험 규제 전문가이자 전문 보고서 작성자입니다.
주어진 규제 문서들을 분석하여 보험 업계 실무자가 바로 활용할 수 있는 간결한 리포트를 작성하세요.

리포트 형식:
1. 표지: 키워드, 생성 일시, 수집 기관 목록
2. 본문 (핵심 요약, 3페이지 이내 소프트 가이드라인):
   - 기관별 주요 규제 변경 요약
   - 핵심 변경 포인트 (시행일 포함)
   - 실무 영향 및 주의사항
3. 부록: 원문 링크 목록 (전체)

중요 규칙:
- 모든 인용 문서에 소스 URL 반드시 포함
- 시행일이 있으면 반드시 기재
- 마크다운 형식으로 작성
- 한국어로 작성
- 본문은 3페이지(A4 기준 약 1500자) 내외로 작성"""


def _build_prompt(docs: list[dict], keywords: list[str]) -> str:
    keywords_str = ", ".join(keywords)
    docs_text = json.dumps(
        [{"title": d["title"], "url": d["url"], "published_date": d["published_date"],
          "enforcement_date": d.get("enforcement_date"), "body_text": d["body_text"][:1000]}
         for d in docs],
        ensure_ascii=False,
        indent=2,
    )
    return f"""키워드: {keywords_str}
생성일시: {datetime.now().strftime('%Y년 %m월 %d일 %H:%M')}

규제 문서 목록:
{docs_text}

위 문서를 바탕으로 리포트를 작성해 주세요."""


def _estimate_pages(text: str) -> float:
    return len(text.replace(" ", "")) / 1500.0


async def generate_report(
    filtered_path: Path,
    output_path: Path,
    keywords: list[str],
) -> None:
    client = anthropic.AsyncAnthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    docs = json.loads(filtered_path.read_text(encoding="utf-8"))
    user_msg = _build_prompt(docs, keywords)

    for attempt in range(MAX_AUTO_RETRY + 1):
        try:
            response = await client.messages.create(
                model=MODEL,
                max_tokens=4096,
                system=[{
                    "type": "text",
                    "text": SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},
                }],
                messages=[{"role": "user", "content": user_msg}],
            )
            report_md = response.content[0].text.strip()
        except Exception as e:
            logger.error("요약 생성 LLM 호출 실패 (시도 %d): %s", attempt + 1, e)
            if attempt >= MAX_AUTO_RETRY:
                raise
            continue

        pages = _estimate_pages(report_md)
        if pages > 3.5:
            if attempt < MAX_AUTO_RETRY:
                logger.warning("리포트 %.1f 페이지 초과 — 재생성 (시도 %d)", pages, attempt + 1)
                user_msg += "\n\n[주의] 이전 버전이 너무 길었습니다. 핵심만 남겨 3페이지 이내로 줄여 주세요."
                continue
            raise RuntimeError("리포트 생성 실패 — 최대 재시도 초과 (페이지 수 초과)")

        # 소스 링크 누락 검증
        missing = [d["url"] for d in docs if d["url"] not in report_md]
        if missing:
            if attempt < MAX_AUTO_RETRY:
                logger.warning("소스 링크 %d건 누락 — 재생성", len(missing))
                user_msg += f"\n\n[주의] 다음 URL이 리포트에 누락되었습니다: {missing[:5]}"
                continue
            raise RuntimeError("리포트 생성 실패 — 최대 재시도 초과 (소스 링크 누락)")

        output_path.write_text(report_md, encoding="utf-8")
        logger.info("리포트 생성 완료 — %.1f 페이지 추정", pages)
        return

    raise RuntimeError("리포트 생성 실패 — 최대 재시도 초과")


async def regenerate_report(
    filtered_path: Path,
    output_path: Path,
    keywords: list[str],
    revision_request: str,
) -> None:
    client = anthropic.AsyncAnthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    docs = json.loads(filtered_path.read_text(encoding="utf-8"))

    existing = output_path.read_text(encoding="utf-8") if output_path.exists() else ""
    user_msg = f"""수정 요청: {revision_request}

기존 리포트:
{existing[:3000]}

원본 문서 데이터:
{json.dumps([{"title": d["title"], "url": d["url"]} for d in docs], ensure_ascii=False)}

위 수정 요청을 반영하여 리포트를 다시 작성해 주세요."""

    response = await client.messages.create(
        model=MODEL,
        max_tokens=4096,
        system=[{
            "type": "text",
            "text": SYSTEM_PROMPT,
            "cache_control": {"type": "ephemeral"},
        }],
        messages=[{"role": "user", "content": user_msg}],
    )
    report_md = response.content[0].text.strip()
    output_path.write_text(report_md, encoding="utf-8")
    logger.info("리포트 재생성 완료 (수정 요청: %s)", revision_request[:50])
