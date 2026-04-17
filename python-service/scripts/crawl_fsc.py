"""금융위원회 크롤러."""
import logging
from urllib.parse import urljoin

from .base_crawler import BaseCrawler, is_within_lookback

logger = logging.getLogger(__name__)


class FSCCrawler(BaseCrawler):
    """금융위원회 (Financial Services Commission)."""

    def crawl(self) -> list[dict]:
        results = []
        max_pages = 5

        for page in range(1, max_pages + 1):
            url = f"{self.config['list_url']}?pageIndex={page}"
            soup = self.fetch_page(url)
            if not soup:
                break

            items = soup.select(self.config["list_selector"])
            if not items:
                break

            for item in items:
                title_el = item.select_one(self.config["title_selector"])
                if not title_el:
                    continue

                href = title_el.get("href", "")
                detail_url = urljoin(self.base_url, href) if href else ""
                pub_date = ""
                body = ""

                if detail_url:
                    detail_soup = self.fetch_page(detail_url)
                    if detail_soup:
                        date_sel = self.config.get("detail_date_selector", "div.day span")
                        day_el = detail_soup.select_one(date_sel)
                        pub_date = day_el.get_text(strip=True) if day_el else ""
                        body_el = detail_soup.select_one(self.config["detail_selector"])
                        body = body_el.get_text(separator="\n") if body_el else ""

                if pub_date and not is_within_lookback(pub_date, self.config["date_format"]):
                    return results

                results.append(self._make_doc(
                    title=title_el.get_text(strip=True),
                    url=detail_url or url,
                    published_date=pub_date,
                    body_text=body,
                ))
                logger.debug("FSC 수집: %s", title_el.get_text(strip=True)[:50])

        return results


def crawl_fsc(config: dict) -> list[dict]:
    return FSCCrawler(config).crawl()
