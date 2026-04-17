"""Claude Haiku 4.5를 이용한 키워드 관련성 선별 (청크 단위)."""
import json
import logging
import os
from pathlib import Path

import anthropic

logger = logging.getLogger(__name__)

CHUNK_SIZE = 8
MODEL = "claude-haiku-4-5"

SYSTEM_PROMPT = """당신은 한국 보험 규제 전문가입니다.
주어진 규제 문서 목록에서 사용자가 제시한 키워드와 관련 있는 문서를 선별하세요.

각 문서에 대해 다음 JSON 형식으로 답하세요:
{
  "results": [
    {
      "index": 0,
      "relevant": true,
      "relevance_score": 0.85,
      "relevance_reason": "실손보험 보장 범위 변경에 직접 관련된 감독규정 개정안"
    }
  ]
}

판단 기준:
- relevant: true이면 리포트에 포함, false이면 제외
- relevance_score: 0.0~1.0 (0.5 이상이면 관련 있음)
- relevance_reason: 관련성 판단 근거를 한 문장으로 명확히 기술
- 키워드와 직접적으로 관련된 문서만 true로 설정하세요"""


async def filter_by_relevance(
    raw_path: Path,
    output_path: Path,
    keywords: list[str],
) -> int:
    client = anthropic.AsyncAnthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    docs = json.loads(raw_path.read_text(encoding="utf-8"))
    keywords_str = ", ".join(keywords)

    filtered: list[dict] = []
    chunks = [docs[i:i + CHUNK_SIZE] for i in range(0, len(docs), CHUNK_SIZE)]

    for chunk_idx, chunk in enumerate(chunks):
        chunk_text = json.dumps(
            [{"index": i, "title": d["title"], "body_text": d["body_text"][:500]}
             for i, d in enumerate(chunk)],
            ensure_ascii=False,
        )
        user_msg = f"키워드: {keywords_str}\n\n문서 목록:\n{chunk_text}"

        try:
            response = await client.messages.create(
                model=MODEL,
                max_tokens=2048,
                system=[{
                    "type": "text",
                    "text": SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},
                }],
                messages=[{"role": "user", "content": user_msg}],
            )
            raw = response.content[0].text.strip()
            if raw.startswith("```"):
                raw = raw.split("```", 2)[1]
                if raw.startswith("json"):
                    raw = raw[4:]
                raw = raw.strip()
            parsed = json.loads(raw)
            results = parsed.get("results", [])
        except json.JSONDecodeError as e:
            logger.error("청크 %d JSON 파싱 실패: %s", chunk_idx, e)
            raw_text = response.content[0].text if response else ""
            logger.error("원문: %s", raw_text[:200])
            continue
        except Exception as e:
            logger.error("청크 %d LLM 호출 실패: %s", chunk_idx, e)
            continue

        for r in results:
            idx = r.get("index", -1)
            if 0 <= idx < len(chunk) and r.get("relevant"):
                doc = dict(chunk[idx])
                doc["relevance_score"] = r.get("relevance_score", 0.5)
                doc["relevance_reason"] = r.get("relevance_reason", "")
                filtered.append(doc)

        logger.info("청크 %d/%d 처리 완료 — 관련 %d건", chunk_idx + 1, len(chunks), len(filtered))

    output_path.write_text(json.dumps(filtered, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(filtered)
