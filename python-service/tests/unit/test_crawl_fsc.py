"""금융위원회 크롤러 단위 테스트."""
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest
from bs4 import BeautifulSoup

from scripts.crawl_fsc import FSCCrawler, crawl_fsc


def _make_fsc_html(items: list[dict]) -> str:
    lis = ""
    for it in items:
        lis += f'<li><a class="subject" href="{it["href"]}">{it["title"]}</a><span class="date">{it["date"]}</span></li>'
    return f"<ul class='board_list'>{lis}</ul>"


def _make_detail_html(body: str) -> str:
    return f"<div class='board_view_cont'>{body}</div>"


@pytest.fixture
def fsc_config():
    return {
        "name": "금융위원회",
        "base_url": "https://www.fsc.go.kr",
        "list_url": "https://www.fsc.go.kr/no010101",
        "list_selector": "ul.board_list li",
        "title_selector": "a.subject",
        "date_selector": "span.date",
        "detail_selector": "div.board_view_cont",
        "js_required": False,
        "request_delay": 0,
        "date_format": "%Y.%m.%d",
        "doc_types": ["감독규정"],
    }


class TestFSCCrawler:
    def test_collects_recent_documents(self, fsc_config):
        recent_date = (datetime.now() - timedelta(days=10)).strftime("%Y.%m.%d")
        list_html = _make_fsc_html([{"href": "/detail/1", "title": "규정 개정", "date": recent_date}])
        detail_html = _make_detail_html("규정 상세 내용입니다.")

        crawler = FSCCrawler(fsc_config)
        with patch.object(crawler, "get_page") as mock_get:
            mock_get.side_effect = [
                BeautifulSoup(list_html, "lxml"),
                BeautifulSoup(detail_html, "lxml"),
                None,  # page 2 → break
            ]
            results = crawler.crawl()

        assert len(results) == 1
        assert results[0]["title"] == "규정 개정"
        assert results[0]["agency"] == "금융위원회"

    def test_stops_on_old_date(self, fsc_config):
        recent_date = (datetime.now() - timedelta(days=10)).strftime("%Y.%m.%d")
        old_date = "2019.05.01"
        list_html = _make_fsc_html([
            {"href": "/detail/1", "title": "최신 규정", "date": recent_date},
            {"href": "/detail/2", "title": "오래된 규정", "date": old_date},
        ])
        detail_html = _make_detail_html("내용")

        crawler = FSCCrawler(fsc_config)
        with patch.object(crawler, "get_page") as mock_get:
            mock_get.side_effect = [
                BeautifulSoup(list_html, "lxml"),
                BeautifulSoup(detail_html, "lxml"),
            ]
            results = crawler.crawl()

        # 오래된 항목 만나면 즉시 반환 — 최신 1건만
        assert len(results) == 1

    def test_skips_item_without_title_or_date(self, fsc_config):
        html = "<ul class='board_list'><li><span class='date'>2026.01.01</span></li></ul>"
        crawler = FSCCrawler(fsc_config)
        with patch.object(crawler, "get_page") as mock_get:
            mock_get.side_effect = [BeautifulSoup(html, "lxml"), None]
            results = crawler.crawl()
        assert len(results) == 0

    def test_handles_fetch_failure(self, fsc_config):
        crawler = FSCCrawler(fsc_config)
        with patch.object(crawler, "get_page", return_value=None):
            results = crawler.crawl()
        assert results == []


def test_crawl_fsc_function(fsc_config):
    crawler_cls_path = "scripts.crawl_fsc.FSCCrawler"
    with patch(crawler_cls_path) as MockCls:
        mock_instance = MagicMock()
        mock_instance.crawl.return_value = [{"title": "테스트"}]
        MockCls.return_value = mock_instance
        result = crawl_fsc(fsc_config)
    assert result == [{"title": "테스트"}]
