"""5개 기관 병렬 크롤링 진입점."""
import asyncio
import json
import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

import yaml

from .crawl_fsc import crawl_fsc
from .crawl_fss import crawl_fss
from .crawl_fsec import crawl_fsec
from .crawl_klia import crawl_klia
from .crawl_pipc import crawl_pipc

logger = logging.getLogger(__name__)

CRAWL_MAP = {
    "fsc": crawl_fsc,
    "fss": crawl_fss,
    "fsec": crawl_fsec,
    "klia": crawl_klia,
    "pipc": crawl_pipc,
}

CONFIG_PATH = Path(__file__).parent.parent / "site_config.yaml"
MIN_SUCCESS_COUNT = 1


def _load_config() -> dict:
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _run_one(agency_key: str, config: dict, error_log: Path, start_delay: float = 0.0) -> tuple[str, list[dict]]:
    if start_delay:
        time.sleep(start_delay)
    crawl_fn = CRAWL_MAP[agency_key]
    agency_name = config["name"]
    try:
        results = crawl_fn(config)
        logger.info("%s 수집 완료 — %d건", agency_name, len(results))
        return agency_key, results
    except Exception as e:
        msg = f"[{datetime.now().isoformat()}] {agency_name} 실패: {e}\n"
        logger.error(msg.strip())
        with open(error_log, "a", encoding="utf-8") as f:
            f.write(msg)
        # 1회 재시도
        try:
            results = crawl_fn(config)
            logger.info("%s 재시도 성공 — %d건", agency_name, len(results))
            return agency_key, results
        except Exception as e2:
            msg2 = f"[{datetime.now().isoformat()}] {agency_name} 재시도 실패: {e2}\n"
            logger.error(msg2.strip())
            with open(error_log, "a", encoding="utf-8") as f:
                f.write(msg2)
            return agency_key, []


async def run_all_crawlers(
    agencies: Optional[list[str]],
    output_path: Path,
    error_log_path: Path,
) -> list[dict]:
    site_config = _load_config()
    agency_configs = site_config["agencies"]

    keys_to_run = agencies if agencies else list(CRAWL_MAP.keys())
    valid_keys = [k for k in keys_to_run if k in CRAWL_MAP]

    loop = asyncio.get_event_loop()
    tasks = [
        loop.run_in_executor(None, _run_one, key, agency_configs[key], error_log_path, i * 2.0)
        for i, key in enumerate(valid_keys)
    ]
    results_by_agency = await asyncio.gather(*tasks)

    all_docs: list[dict] = []
    success_count = 0
    for key, docs in results_by_agency:
        if docs:
            success_count += 1
            all_docs.extend(docs)

    if success_count < MIN_SUCCESS_COUNT:
        raise RuntimeError(
            f"크롤링 성공 기관 {success_count}개 — 최소 {MIN_SUCCESS_COUNT}개 필요. "
            "재시도하거나 기관 URL을 확인해 주세요."
        )

    output_path.write_text(
        json.dumps(all_docs, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return all_docs
