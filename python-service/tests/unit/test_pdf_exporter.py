"""pdf_exporter 단위 테스트."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from scripts.pdf_exporter import _markdown_to_html, HTML_TEMPLATE


class TestMarkdownToHtml:
    def test_h1_conversion(self):
        html = _markdown_to_html("# 제목")
        assert "<h1>제목</h1>" in html

    def test_h2_conversion(self):
        html = _markdown_to_html("## 소제목")
        assert "<h2>소제목</h2>" in html

    def test_h3_conversion(self):
        html = _markdown_to_html("### 소소제목")
        assert "<h3>소소제목</h3>" in html

    def test_bold_conversion(self):
        html = _markdown_to_html("**강조**")
        assert "<strong>강조</strong>" in html

    def test_link_conversion(self):
        html = _markdown_to_html("[링크 텍스트](https://example.com)")
        assert 'href="https://example.com"' in html
        assert "링크 텍스트" in html

    def test_inline_url_becomes_link(self):
        html = _markdown_to_html("참고: https://www.fsc.go.kr/detail/1")
        assert 'href="https://www.fsc.go.kr/detail/1"' in html

    def test_hr_conversion(self):
        html = _markdown_to_html("---")
        assert "<hr>" in html

    def test_bullet_list(self):
        md = "- 항목1\n- 항목2"
        html = _markdown_to_html(md)
        assert "<ul>" in html
        assert "<li>항목1</li>" in html

    def test_paragraph_wrapped(self):
        html = _markdown_to_html("일반 텍스트 문단입니다.")
        assert "<p>" in html


@pytest.mark.asyncio
async def test_export_pdf_calls_playwright(tmp_path, sample_report_md):
    md_path = tmp_path / "report.md"
    md_path.write_text(sample_report_md, encoding="utf-8")
    pdf_path = tmp_path / "report.pdf"

    mock_pdf_content = b"%PDF-1.4 fake"

    mock_page = AsyncMock()
    mock_page.pdf = AsyncMock(side_effect=lambda **kwargs: pdf_path.write_bytes(mock_pdf_content))
    mock_browser = AsyncMock()
    mock_browser.new_page = AsyncMock(return_value=mock_page)
    mock_playwright_ctx = AsyncMock()
    mock_playwright_ctx.chromium.launch = AsyncMock(return_value=mock_browser)

    with patch("playwright.async_api.async_playwright") as mock_pw:
        mock_pw.return_value.__aenter__ = AsyncMock(return_value=mock_playwright_ctx)
        mock_pw.return_value.__aexit__ = AsyncMock(return_value=None)

        from scripts.pdf_exporter import export_pdf
        await export_pdf(md_path, pdf_path)

    mock_page.set_content.assert_awaited_once()
    mock_page.pdf.assert_awaited_once()


def test_html_template_contains_korean_font():
    assert "Noto Sans KR" in HTML_TEMPLATE or "Malgun Gothic" in HTML_TEMPLATE
