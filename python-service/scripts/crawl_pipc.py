"""개인정보보호위원회 크롤러."""
import logging
from urllib.parse import urljoin

from .base_crawler import BaseCrawler, is_within_lookback

logger = logging.getLogger(__name__)


class PIPCCrawler(BaseCrawler):
    """개인정보보호위원회 (Personal Information Protection Commission)."""

    def crawl(self) -> list[dict]:
        results = []
        max_pages = 5

        for page in range(1, max_pages + 1):
            url = f"{self.config['list_url']}&pageIndex={page}"
            soup = self.fetch_page(url)
            if not soup:
                break

            rows = soup.select(self.config["list_selector"])
            if not rows:
                break

            for row in rows:
                title_el = row.select_one(self.config["title_selector"])
                date_el = row.select_one(self.config["date_selector"])
                if not title_el or not date_el:
                    continue

                pub_date = date_el.get_text(strip=True)
                if not is_within_lookback(pub_date, self.config["date_format"]):
                    return results

                href = title_el.get("href", "")
                detail_url = urljoin(self.base_url, href) if href else ""
                body = ""
                if detail_url:
                    detail_soup = self.fetch_page(detail_url)
                    if detail_soup:
                        body_el = detail_soup.select_one(self.config["detail_selector"])
                        body = body_el.get_text(separator="\n") if body_el else ""

                results.append(self._make_doc(
                    title=title_el.get_text(strip=True),
                    url=detail_url or url,
                    published_date=pub_date,
                    body_text=body,
                ))

        return results


def crawl_pipc(config: dict) -> list[dict]:
    return PIPCCrawler(config).crawl()
