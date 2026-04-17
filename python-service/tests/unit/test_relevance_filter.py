"""relevance_filter 단위 테스트 — LLM Mock 사용."""
import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from scripts.relevance_filter import filter_by_relevance, CHUNK_SIZE


def _mock_llm_response(results: list[dict]) -> MagicMock:
    msg = MagicMock()
    msg.content = [MagicMock(text=json.dumps({"results": results}))]
    return msg


@pytest.fixture
def raw_path(tmp_path, sample_raw_crawl):
    path = tmp_path / "raw.json"
    path.write_text(json.dumps(sample_raw_crawl, ensure_ascii=False))
    return path


@pytest.fixture
def output_path(tmp_path):
    return tmp_path / "filtered.json"


@pytest.mark.asyncio
async def test_relevant_docs_are_saved(raw_path, output_path, sample_raw_crawl):
    results = [
        {"index": 0, "relevant": True, "relevance_score": 0.95, "relevance_reason": "직접 관련"},
        {"index": 1, "relevant": True, "relevance_score": 0.80, "relevance_reason": "간접 관련"},
        {"index": 2, "relevant": False, "relevance_score": 0.30, "relevance_reason": "무관"},
    ]
    mock_response = _mock_llm_response(results)

    with patch("scripts.relevance_filter.anthropic.AsyncAnthropic") as MockClient:
        mock_client = AsyncMock()
        mock_client.messages.create = AsyncMock(return_value=mock_response)
        MockClient.return_value = mock_client

        count = await filter_by_relevance(raw_path, output_path, ["실손보험"])

    assert count == 2
    saved = json.loads(output_path.read_text())
    assert len(saved) == 2
    assert saved[0]["relevance_score"] == 0.95
    assert "relevance_reason" in saved[0]


@pytest.mark.asyncio
async def test_returns_zero_when_no_relevant_docs(raw_path, output_path):
    results = [
        {"index": i, "relevant": False, "relevance_score": 0.1, "relevance_reason": "무관"}
        for i in range(3)
    ]
    mock_response = _mock_llm_response(results)

    with patch("scripts.relevance_filter.anthropic.AsyncAnthropic") as MockClient:
        mock_client = AsyncMock()
        mock_client.messages.create = AsyncMock(return_value=mock_response)
        MockClient.return_value = mock_client

        count = await filter_by_relevance(raw_path, output_path, ["관련없는키워드"])

    assert count == 0
    assert json.loads(output_path.read_text()) == []


@pytest.mark.asyncio
async def test_json_parse_failure_skips_chunk(raw_path, output_path):
    bad_response = MagicMock()
    bad_response.content = [MagicMock(text="invalid json {{")]

    with patch("scripts.relevance_filter.anthropic.AsyncAnthropic") as MockClient:
        mock_client = AsyncMock()
        mock_client.messages.create = AsyncMock(return_value=bad_response)
        MockClient.return_value = mock_client

        count = await filter_by_relevance(raw_path, output_path, ["실손보험"])

    assert count == 0  # 파싱 실패 시 빈 결과


@pytest.mark.asyncio
async def test_chunks_are_processed(tmp_path, output_path):
    # CHUNK_SIZE + 1 개 문서 → 청크 2개
    docs = [
        {
            "agency": "기관", "doc_type": "", "title": f"규정 {i}",
            "url": f"https://example.com/{i}", "published_date": "2026-01-01",
            "enforcement_date": None, "body_text": "내용",
        }
        for i in range(CHUNK_SIZE + 1)
    ]
    raw_path = tmp_path / "raw_many.json"
    raw_path.write_text(json.dumps(docs, ensure_ascii=False))

    chunk_call_count = []

    async def mock_create(**kwargs):
        chunk_call_count.append(1)
        msgs = kwargs.get("messages", [])
        content_text = msgs[0]["content"] if msgs else ""
        chunk_docs = json.loads(content_text.split("\n\n문서 목록:\n")[-1])
        results = [{"index": i, "relevant": True, "relevance_score": 0.9, "relevance_reason": "관련"}
                   for i in range(len(chunk_docs))]
        resp = MagicMock()
        resp.content = [MagicMock(text=json.dumps({"results": results}))]
        return resp

    with patch("scripts.relevance_filter.anthropic.AsyncAnthropic") as MockClient:
        mock_client = AsyncMock()
        mock_client.messages.create = mock_create
        MockClient.return_value = mock_client

        count = await filter_by_relevance(raw_path, output_path, ["키워드"])

    assert len(chunk_call_count) == 2  # 청크 2개 처리
    assert count == CHUNK_SIZE + 1


@pytest.mark.asyncio
async def test_cache_control_applied(raw_path, output_path):
    results = [{"index": 0, "relevant": True, "relevance_score": 0.9, "relevance_reason": "관련"}]
    mock_response = _mock_llm_response(results)

    captured_kwargs = {}

    async def capture_create(**kwargs):
        captured_kwargs.update(kwargs)
        return mock_response

    with patch("scripts.relevance_filter.anthropic.AsyncAnthropic") as MockClient:
        mock_client = AsyncMock()
        mock_client.messages.create = capture_create
        MockClient.return_value = mock_client

        await filter_by_relevance(raw_path, output_path, ["키워드"])

    system = captured_kwargs.get("system", [])
    assert any(s.get("cache_control") for s in system)
