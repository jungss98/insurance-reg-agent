"""공통 pytest 픽스처."""
import json
import os
from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def set_dummy_api_key(monkeypatch):
    """모든 테스트에 더미 API 키 설정 — LLM Mock 테스트에서 KeyError 방지."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-dummy-key-for-unit-tests")


@pytest.fixture
def fixtures_dir():
    return FIXTURES_DIR


@pytest.fixture
def sample_raw_crawl(fixtures_dir):
    return json.loads((fixtures_dir / "sample_raw_crawl.json").read_text(encoding="utf-8"))


@pytest.fixture
def sample_filtered(fixtures_dir):
    return json.loads((fixtures_dir / "sample_filtered.json").read_text(encoding="utf-8"))


@pytest.fixture
def sample_report_md(fixtures_dir):
    return (fixtures_dir / "sample_report.md").read_text(encoding="utf-8")


@pytest.fixture
def sample_fsc_html(fixtures_dir):
    return (fixtures_dir / "sample_fsc_html.html").read_text(encoding="utf-8")


@pytest.fixture
def sample_site_config_path(fixtures_dir):
    return fixtures_dir / "sample_site_config.yaml"


@pytest.fixture
def fsc_config(sample_site_config_path):
    import yaml
    cfg = yaml.safe_load(sample_site_config_path.read_text(encoding="utf-8"))
    return cfg["agencies"]["fsc"]
