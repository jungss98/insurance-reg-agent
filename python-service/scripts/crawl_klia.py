"""생명보험협회 크롤러 (JS 렌더링 필요 — Playwright 전용)."""
import logging
import re
import time

from .base_crawler import BaseCrawler, is_within_lookback, sanitize_text

logger = logging.getLogger(__name__)

_ONCLICK_RE = re.compile(r"fn_goView\('(\d+)','(\d+)'\)")


class KLIACrawler(BaseCrawler):
    """생명보험협회 (Korea Life Insurance Association) — Playwright 전용."""

    def crawl(self) -> list[dict]:
        from playwright.sync_api import sync_playwright
        from bs4 import BeautifulSoup

        results = []
        max_pages = 5
        cfg = self.config
        list_base = cfg["list_url"]

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            for page_no in range(1, max_pages + 1):
                page_url = f"{list_base}?pageNo={page_no}"
                bpage = browser.new_page()
                bpage.goto(page_url, timeout=60000)
                bpage.wait_for_load_state("networkidle", timeout=60000)
                time.sleep(1)

                html = bpage.content()
                soup = BeautifulSoup(html, "lxml")
                rows = soup.select("table tbody tr")
                if not rows:
                    bpage.close()
                    break

                # Collect (title, date, onclick_args) for this page
                page_items = []
                for row in rows:
                    title_el = row.select_one("td.title a")
                    date_td = row.find_all("td")
                    if not title_el:
                        continue
                    onclick = title_el.get("onclick", "")
                    m = _ONCLICK_RE.search(onclick)
                    if not m:
                        continue
                    noti_no, seq = m.group(1), m.group(2)

                    # Date is in the last td with a date-like text
                    pub_date = ""
                    for td in reversed(date_td):
                        t = td.get_text(strip=True)
                        if re.match(r"\d{4}-\d{2}-\d{2}", t):
                            pub_date = t
                            break

                    page_items.append((title_el.get_text(strip=True), pub_date, noti_no, seq))

                bpage.close()

                # Fetch detail for each item
                for title, pub_date, noti_no, seq in page_items:
                    if pub_date and not is_within_lookback(pub_date, cfg["date_format"]):
                        browser.close()
                        return results

                    detail_url = f"{cfg['base_url']}/member/insurRegul/selfRegulNoti/list.do"
                    body = ""

                    try:
                        dpage = browser.new_page()
                        dpage.goto(f"{cfg['base_url']}/member/insurRegul/selfRegulNoti/list.do", timeout=60000)
                        dpage.wait_for_load_state("networkidle", timeout=60000)
                        time.sleep(1)
                        dpage.evaluate(f"fn_goView('{noti_no}','{seq}')")
                        dpage.wait_for_load_state("networkidle", timeout=15000)
                        time.sleep(1)
                        detail_html = dpage.content()
                        dpage.close()
                        detail_soup = BeautifulSoup(detail_html, "lxml")
                        view_el = detail_soup.select_one("div.view, div[class*=view], .cont_area")
                        if view_el:
                            body = sanitize_text(view_el.get_text(separator="\n"))[:5000]
                    except Exception as e:
                        logger.warning("KLIA 상세 수집 실패 notiNo=%s error=%s", noti_no, e)

                    results.append(self._make_doc(
                        title=title,
                        url=f"{detail_url}?selfRegulNotiNo={noti_no}",
                        published_date=pub_date,
                        body_text=body,
                    ))
                    logger.debug("KLIA 수집: %s", title[:50])
                    time.sleep(self.request_delay)

            browser.close()
        return results


def crawl_klia(config: dict) -> list[dict]:
    return KLIACrawler(config).crawl()
