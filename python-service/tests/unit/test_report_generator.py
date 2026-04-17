"""report_generator 단위 테스트 — LLM Mock 사용."""
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from scripts.report_generator import generate_report, regenerate_report, _estimate_pages


@pytest.fixture
def filtered_path(tmp_path, sample_filtered):
    path = tmp_path / "filtered.json"
    path.write_text(json.dumps(sample_filtered, ensure_ascii=False))
    return path


@pytest.fixture
def output_path(tmp_path):
    return tmp_path / "report.md"


def _mock_response(text: str) -> MagicMock:
    resp = MagicMock()
    resp.content = [MagicMock(text=text)]
    return resp


class TestEstimatePages:
    def test_short_text_is_under_1_page(self):
        assert _estimate_pages("짧은 텍스트") < 1

    def test_1500_chars_is_1_page(self):
        text = "가" * 1500
        assert abs(_estimate_pages(text) - 1.0) < 0.01


class TestGenerateReport:
    @pytest.mark.asyncio
    async def test_successful_generation(self, filtered_path, output_path, sample_filtered):
        report_text = "# 리포트\n" + "내용 " * 100 + \
            f"\n{sample_filtered[0]['url']}\n{sample_filtered[1]['url']}"

        with patch("scripts.report_generator.anthropic.AsyncAnthropic") as MockClient:
            mock_client = AsyncMock()
            mock_client.messages.create = AsyncMock(return_value=_mock_response(report_text))
            MockClient.return_value = mock_client

            await generate_report(filtered_path, output_path, ["실손보험"])

        assert output_path.exists()
        assert output_path.read_text() == report_text

    @pytest.mark.asyncio
    async def test_regenerates_when_too_long(self, filtered_path, output_path, sample_filtered):
        long_report = "가" * 6000  # 4페이지 이상
        short_report = "# 리포트\n요약\n" + \
            f"{sample_filtered[0]['url']}\n{sample_filtered[1]['url']}"
        responses = [_mock_response(long_report), _mock_response(short_report)]
        call_count = [0]

        async def mock_create(**kwargs):
            r = responses[min(call_count[0], len(responses) - 1)]
            call_count[0] += 1
            return r

        with patch("scripts.report_generator.anthropic.AsyncAnthropic") as MockClient:
            mock_client = AsyncMock()
            mock_client.messages.create = mock_create
            MockClient.return_value = mock_client

            await generate_report(filtered_path, output_path, ["실손보험"])

        assert call_count[0] == 2  # 재생성 1회

    @pytest.mark.asyncio
    async def test_regenerates_when_source_link_missing(self, filtered_path, output_path, sample_filtered):
        report_missing_link = "# 리포트\n링크 없는 내용\n" + sample_filtered[0]["url"]
        report_with_all_links = "# 리포트\n" + "\n".join(d["url"] for d in sample_filtered)
        responses = [_mock_response(report_missing_link), _mock_response(report_with_all_links)]
        call_count = [0]

        async def mock_create(**kwargs):
            r = responses[min(call_count[0], len(responses) - 1)]
            call_count[0] += 1
            return r

        with patch("scripts.report_generator.anthropic.AsyncAnthropic") as MockClient:
            mock_client = AsyncMock()
            mock_client.messages.create = mock_create
            MockClient.return_value = mock_client

            await generate_report(filtered_path, output_path, ["실손보험"])

        assert call_count[0] == 2

    @pytest.mark.asyncio
    async def test_raises_after_max_retry(self, filtered_path, output_path):
        long_report = "가" * 7000

        with patch("scripts.report_generator.anthropic.AsyncAnthropic") as MockClient:
            mock_client = AsyncMock()
            mock_client.messages.create = AsyncMock(return_value=_mock_response(long_report))
            MockClient.return_value = mock_client

            with pytest.raises(RuntimeError, match="최대 재시도"):
                await generate_report(filtered_path, output_path, ["키워드"])


class TestRegenerateReport:
    @pytest.mark.asyncio
    async def test_revision_request_is_passed(self, filtered_path, output_path, sample_filtered):
        existing_report = "# 기존 리포트\n내용"
        output_path.write_text(existing_report, encoding="utf-8")
        new_report = "# 수정된 리포트\n새 내용"

        captured = {}

        async def capture_create(**kwargs):
            captured["messages"] = kwargs.get("messages", [])
            return _mock_response(new_report)

        with patch("scripts.report_generator.anthropic.AsyncAnthropic") as MockClient:
            mock_client = AsyncMock()
            mock_client.messages.create = capture_create
            MockClient.return_value = mock_client

            await regenerate_report(filtered_path, output_path, ["키워드"], "더 자세히 써주세요")

        assert output_path.read_text() == new_report
        user_content = captured["messages"][0]["content"]
        assert "더 자세히 써주세요" in user_content
