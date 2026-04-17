"""crawl_runner 병렬 실행 및 실패 처리 단위 테스트."""
import json
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

from scripts.crawl_runner import run_all_crawlers, MIN_SUCCESS_COUNT


SAMPLE_DOC = {
    "agency": "금융위원회",
    "doc_type": "감독규정",
    "title": "테스트 규정",
    "url": "https://example.com",
    "published_date": "2026-01-01",
    "enforcement_date": None,
    "body_text": "내용",
}


def _make_success_crawl_fn(docs):
    def fn(config):
        return docs
    return fn


def _make_fail_crawl_fn():
    def fn(config):
        raise RuntimeError("네트워크 오류")
    return fn


@pytest.fixture
def site_config(tmp_path, monkeypatch):
    config = {
        "agencies": {
            "fsc": {"name": "금융위원회"},
            "fss": {"name": "금융감독원"},
            "fsec": {"name": "금융보안원"},
            "klia": {"name": "생명보험협회"},
            "pipc": {"name": "개인정보보호위원회"},
        },
        "crawl_settings": {"months_lookback": 6},
    }
    config_path = tmp_path / "site_config.yaml"
    import yaml
    config_path.write_text(yaml.dump(config), encoding="utf-8")

    monkeypatch.setattr("scripts.crawl_runner.CONFIG_PATH", config_path)
    return config


@pytest.mark.asyncio
async def test_successful_crawl_writes_output(site_config, tmp_path):
    docs = [SAMPLE_DOC]
    success_fns = {k: _make_success_crawl_fn(docs) for k in ["fsc", "fss", "fsec", "klia", "pipc"]}

    with patch.dict("scripts.crawl_runner.CRAWL_MAP", success_fns):
        output = tmp_path / "step1_raw_crawl.json"
        error_log = tmp_path / "crawl_error.log"
        result = await run_all_crawlers(None, output, error_log)

    assert output.exists()
    saved = json.loads(output.read_text())
    assert len(saved) == 5
    assert result == saved


@pytest.mark.asyncio
async def test_failed_agency_is_skipped_and_logged(site_config, tmp_path):
    success_docs = [SAMPLE_DOC]
    crawl_map = {
        "fsc": _make_success_crawl_fn(success_docs),
        "fss": _make_fail_crawl_fn(),
        "fsec": _make_success_crawl_fn(success_docs),
        "klia": _make_success_crawl_fn(success_docs),
        "pipc": _make_success_crawl_fn(success_docs),
    }

    with patch.dict("scripts.crawl_runner.CRAWL_MAP", crawl_map):
        output = tmp_path / "step1.json"
        error_log = tmp_path / "err.log"
        result = await run_all_crawlers(None, output, error_log)

    assert error_log.exists()
    assert "금융감독원" in error_log.read_text(encoding="utf-8")
    assert len(result) == 4  # fss 제외


@pytest.mark.asyncio
async def test_escalation_when_less_than_min_success(site_config, tmp_path):
    crawl_map = {k: _make_fail_crawl_fn() for k in ["fsc", "fss", "fsec", "klia", "pipc"]}

    with patch.dict("scripts.crawl_runner.CRAWL_MAP", crawl_map):
        with pytest.raises(RuntimeError, match="최소"):
            await run_all_crawlers(
                None, tmp_path / "out.json", tmp_path / "err.log"
            )


@pytest.mark.asyncio
async def test_agency_filter_runs_only_selected(site_config, tmp_path):
    called = []

    def tracking_fn(name):
        def fn(config):
            called.append(name)
            return [SAMPLE_DOC]
        return fn

    crawl_map = {k: tracking_fn(k) for k in ["fsc", "fss", "fsec", "klia", "pipc"]}

    with patch.dict("scripts.crawl_runner.CRAWL_MAP", crawl_map), \
         patch("scripts.crawl_runner.MIN_SUCCESS_COUNT", 2):
        await run_all_crawlers(
            ["fsc", "fss"],
            tmp_path / "out.json",
            tmp_path / "err.log",
        )

    assert set(called) == {"fsc", "fss"}
