"""Playwright를 이용한 Markdown → HTML → PDF 변환."""
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8">
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;700&display=swap');

    * {{ box-sizing: border-box; margin: 0; padding: 0; }}

    body {{
      font-family: 'Noto Sans KR', 'Malgun Gothic', sans-serif;
      font-size: 11pt;
      line-height: 1.7;
      color: #222;
      padding: 20mm 20mm 20mm 20mm;
    }}

    h1 {{ font-size: 18pt; color: #003366; margin-bottom: 12pt; border-bottom: 2px solid #003366; padding-bottom: 6pt; }}
    h2 {{ font-size: 14pt; color: #004488; margin-top: 18pt; margin-bottom: 8pt; }}
    h3 {{ font-size: 12pt; color: #333; margin-top: 12pt; margin-bottom: 6pt; }}

    p {{ margin-bottom: 8pt; }}

    ul, ol {{ margin-left: 20pt; margin-bottom: 8pt; }}
    li {{ margin-bottom: 4pt; }}

    a {{ color: #0066cc; text-decoration: none; word-break: break-all; }}

    table {{ border-collapse: collapse; width: 100%; margin-bottom: 12pt; }}
    th {{ background: #003366; color: white; padding: 6pt 8pt; text-align: left; }}
    td {{ border: 1px solid #ccc; padding: 5pt 8pt; }}
    tr:nth-child(even) td {{ background: #f5f5f5; }}

    .cover {{ text-align: center; padding: 40pt 0; border-bottom: 2px solid #003366; margin-bottom: 24pt; }}
    .cover h1 {{ font-size: 22pt; }}
    .cover .meta {{ color: #666; margin-top: 12pt; font-size: 10pt; }}

    blockquote {{ border-left: 4px solid #003366; padding-left: 12pt; color: #555; margin: 12pt 0; }}

    code {{ font-family: monospace; background: #f0f0f0; padding: 2pt 4pt; border-radius: 2pt; }}

    @page {{ margin: 0; size: A4; }}
  </style>
</head>
<body>
{body}
</body>
</html>"""


def _markdown_to_html(md_text: str) -> str:
    import re

    html = md_text

    # 헤딩
    html = re.sub(r"^# (.+)$", r"<h1>\1</h1>", html, flags=re.MULTILINE)
    html = re.sub(r"^## (.+)$", r"<h2>\1</h2>", html, flags=re.MULTILINE)
    html = re.sub(r"^### (.+)$", r"<h3>\1</h3>", html, flags=re.MULTILINE)

    # 굵게
    html = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html)

    # 링크
    html = re.sub(r"\[(.+?)\]\((.+?)\)", r'<a href="\2">\1</a>', html)

    # 인라인 URL
    html = re.sub(
        r"(?<!\")https?://[^\s<>\"]+",
        lambda m: f'<a href="{m.group()}">{m.group()}</a>',
        html,
    )

    # 수평선
    html = re.sub(r"^---+$", "<hr>", html, flags=re.MULTILINE)

    # 단락
    paragraphs = html.split("\n\n")
    result = []
    for p in paragraphs:
        p = p.strip()
        if not p:
            continue
        if p.startswith("<h") or p.startswith("<hr"):
            result.append(p)
        else:
            lines = p.split("\n")
            if all(l.startswith("- ") or l.startswith("* ") for l in lines if l.strip()):
                items = "".join(
                    f"<li>{l.lstrip('- *').strip()}</li>" for l in lines if l.strip()
                )
                result.append(f"<ul>{items}</ul>")
            else:
                result.append(f"<p>{p.replace(chr(10), '<br>')}</p>")

    return "\n".join(result)


async def export_pdf(md_path: Path, pdf_path: Path) -> None:
    from playwright.async_api import async_playwright

    md_text = md_path.read_text(encoding="utf-8")
    body_html = _markdown_to_html(md_text)
    full_html = HTML_TEMPLATE.format(body=body_html)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.set_content(full_html, wait_until="networkidle")
        await page.pdf(
            path=str(pdf_path),
            format="A4",
            print_background=True,
            margin={"top": "0", "bottom": "0", "left": "0", "right": "0"},
        )
        await browser.close()

    logger.info("PDF 생성 완료 — %s (%d bytes)", pdf_path, pdf_path.stat().st_size)
