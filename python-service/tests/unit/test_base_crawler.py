"""base_crawler 유틸리티 함수 단위 테스트."""
from datetime import datetime, timedelta

import pytest

from scripts.base_crawler import is_within_lookback, sanitize_text


class TestIsWithinLookback:
    def test_recent_date_is_included(self):
        recent = (datetime.now() - timedelta(days=30)).strftime("%Y.%m.%d")
        assert is_within_lookback(recent, "%Y.%m.%d") is True

    def test_old_date_is_excluded(self):
        old = "2019.05.01"
        assert is_within_lookback(old, "%Y.%m.%d") is False

    def test_boundary_date_is_included(self):
        # 딱 6개월 전(180일)도 포함
        boundary = (datetime.now() - timedelta(days=179)).strftime("%Y.%m.%d")
        assert is_within_lookback(boundary, "%Y.%m.%d") is True

    def test_empty_string_returns_false(self):
        assert is_within_lookback("", "%Y.%m.%d") is False

    def test_none_returns_false(self):
        assert is_within_lookback(None, "%Y.%m.%d") is False

    def test_invalid_format_returns_false(self):
        assert is_within_lookback("invalid-date", "%Y.%m.%d") is False

    def test_dash_format(self):
        recent = (datetime.now() - timedelta(days=10)).strftime("%Y-%m-%d")
        assert is_within_lookback(recent, "%Y-%m-%d") is True


class TestSanitizeText:
    def test_strips_html_tags(self):
        assert sanitize_text("<p>텍스트</p>") == "텍스트"

    def test_strips_script_tag(self):
        result = sanitize_text("<script>alert('xss')</script>내용")
        assert "<script>" not in result
        assert "내용" in result

    def test_plain_text_unchanged(self):
        assert sanitize_text("순수 텍스트") == "순수 텍스트"

    def test_empty_string(self):
        assert sanitize_text("") == ""
