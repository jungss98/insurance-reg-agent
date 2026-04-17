"""공통 크롤러 베이스 클래스 및 유틸리티."""
import logging
import re
import ssl
import time
import urllib3
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional
from urllib.parse import urljoin

import bleach
import requests
from requests.adapters import HTTPAdapter
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

MONTHS_LOOKBACK = 6


class _LenientSSLAdapter(HTTPAdapter):
    """SSL 검증을 완화하는 어댑터 — 일부 정부 사이트의 구형 TLS 호환."""
    def send(self, *args, **kwargs):
        kwargs["verify"] = False
        return super().send(*args, **kwargs)


def is_within_lookback(date_str: Optional[str], date_format: str) -> bool:
    if not date_str:
        return False
    try:
        dt = datetime.strptime(date_str.strip(), date_format)
        cutoff = datetime.now() - timedelta(days=MONTHS_LOOKBACK * 30)
        return dt >= cutoff
    except ValueError:
        return False


def sanitize_text(html: str) -> str:
    return bleach.clean(html, tags=[], strip=True).strip()


class BaseCrawler(ABC):
    def __init__(self, config: dict):
        self.config = config
        self.name = config["name"]
        self.base_url = config["base_url"]
        self.request_delay = config.get("request_delay", 1.5)
        self.date_format = config.get("date_format", "%Y.%m.%d")
        self.session = requests.Session()
        adapter = _LenientSSLAdapter()
        self.session.mount("https://", adapter)
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept-Language": "ko-KR,ko;q=0.9",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        })

    def get_page(self, url: str, timeout: int = 30, _retry: int = 2) -> Optional[BeautifulSoup]:
        time.sleep(self.request_delay)
        for attempt in range(_retry + 1):
            try:
                resp = self.session.get(url, timeout=timeout)
                resp.raise_for_status()
                resp.encoding = resp.apparent_encoding or "utf-8"
                return BeautifulSoup(resp.text, "lxml")
            except Exception as e:
                if attempt < _retry:
                    wait = 3 * (attempt + 1)
                    logger.debug("%s GET 재시도 %d/%d url=%s (대기 %ds)", self.name, attempt + 1, _retry, url, wait)
                    time.sleep(wait)
                else:
                    logger.warning("%s GET 실패 url=%s error=%s", self.name, url, e)
        return None

    def get_page_playwright(self, url: str, timeout: int = 60000) -> Optional[BeautifulSoup]:
        from playwright.sync_api import sync_playwright
        time.sleep(self.request_delay)
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                page = browser.new_page()
                page.goto(url, timeout=timeout)
                page.wait_for_load_state("networkidle", timeout=timeout)
                html = page.content()
                browser.close()
            return BeautifulSoup(html, "lxml")
        except Exception as e:
            logger.warning("%s Playwright 실패 url=%s error=%s", self.name, url, e)
            return None

    def fetch_page(self, url: str) -> Optional[BeautifulSoup]:
        if self.config.get("js_required"):
            return self.get_page_playwright(url)
        return self.get_page(url)

    @abstractmethod
    def crawl(self) -> list[dict]:
        ...

    def _make_doc(
        self,
        title: str,
        url: str,
        published_date: str,
        body_text: str,
        doc_type: str = "",
        enforcement_date: Optional[str] = None,
    ) -> dict:
        return {
            "agency": self.name,
            "doc_type": doc_type,
            "title": title.strip(),
            "url": url,
            "published_date": published_date,
            "enforcement_date": enforcement_date,
            "body_text": sanitize_text(body_text)[:5000],
        }
