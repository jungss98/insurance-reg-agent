"""크롤링 출력 JSON 스키마 검증 통합 테스트."""
import json
from pathlib import Path

import pytest

REQUIRED_FIELDS = {"agency", "doc_type", "title", "url", "published_date", "body_text"}
FILTERED_EXTRA_FIELDS = {"relevance_score", "relevance_reason"}


def validate_doc_schema(doc: dict, extra_fields: set = None):
    for field in REQUIRED_FIELDS:
        assert field in doc, f"필수 필드 누락: {field}"
    if extra_fields:
        for field in extra_fields:
            assert field in doc, f"추가 필드 누락: {field}"
    assert isinstance(doc["agency"], str) and doc["agency"]
    assert isinstance(doc["title"], str) and doc["title"]
    assert isinstance(doc["url"], str) and doc["url"].startswith("http")
    assert isinstance(doc["body_text"], str)


def test_raw_crawl_schema(sample_raw_crawl):
    assert isinstance(sample_raw_crawl, list)
    assert len(sample_raw_crawl) > 0
    for doc in sample_raw_crawl:
        validate_doc_schema(doc)


def test_filtered_schema(sample_filtered):
    assert isinstance(sample_filtered, list)
    assert len(sample_filtered) > 0
    for doc in sample_filtered:
        validate_doc_schema(doc, FILTERED_EXTRA_FIELDS)
        assert 0.0 <= doc["relevance_score"] <= 1.0
        assert isinstance(doc["relevance_reason"], str)


def test_body_text_length_capped(sample_raw_crawl):
    for doc in sample_raw_crawl:
        assert len(doc["body_text"]) <= 5000, "body_text 5000자 초과"


def test_url_is_valid_http(sample_raw_crawl):
    for doc in sample_raw_crawl:
        assert doc["url"].startswith("http"), f"URL 형식 오류: {doc['url']}"


def test_published_date_is_string(sample_raw_crawl):
    for doc in sample_raw_crawl:
        assert isinstance(doc["published_date"], str) and doc["published_date"]
