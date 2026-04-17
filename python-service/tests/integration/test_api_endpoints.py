"""FastAPI 엔드포인트 통합 테스트 — 실제 LLM 호출 없이 서비스 레이어 Mock."""
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient

from main import app


@pytest.fixture
async def client():
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_health_endpoint(client):
    res = await client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "healthy"}


@pytest.mark.asyncio
async def test_crawl_endpoint(client, tmp_path, monkeypatch):
    monkeypatch.setenv("OUTPUT_DIR", str(tmp_path))

    mock_docs = [{"agency": "금융위원회", "title": "테스트"}]
    with patch("main.run_all_crawlers", new=AsyncMock(return_value=mock_docs)):
        res = await client.post("/crawl", json={
            "session_id": "20260417-testtest",
            "keywords": ["실손보험"],
        })

    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert data["count"] == 1


@pytest.mark.asyncio
async def test_filter_endpoint(client, tmp_path, monkeypatch, sample_raw_crawl):
    monkeypatch.setenv("OUTPUT_DIR", str(tmp_path))
    session_id = "20260417-filtertest"
    sdir = tmp_path / session_id
    sdir.mkdir(parents=True)
    (sdir / "step1_raw_crawl.json").write_text(
        json.dumps(sample_raw_crawl, ensure_ascii=False)
    )

    with patch("main.filter_by_relevance", new=AsyncMock(return_value=2)):
        res = await client.post("/filter", json={
            "session_id": session_id,
            "keywords": ["실손보험"],
        })

    assert res.status_code == 200
    assert res.json()["count"] == 2


@pytest.mark.asyncio
async def test_filter_missing_step1_returns_400(client, tmp_path, monkeypatch):
    monkeypatch.setenv("OUTPUT_DIR", str(tmp_path))
    res = await client.post("/filter", json={
        "session_id": "nonexistent-session",
        "keywords": ["실손보험"],
    })
    assert res.status_code == 400


@pytest.mark.asyncio
async def test_filter_zero_results_returns_422(client, tmp_path, monkeypatch, sample_raw_crawl):
    monkeypatch.setenv("OUTPUT_DIR", str(tmp_path))
    session_id = "20260417-zerotest"
    sdir = tmp_path / session_id
    sdir.mkdir(parents=True)
    (sdir / "step1_raw_crawl.json").write_text(json.dumps(sample_raw_crawl, ensure_ascii=False))

    with patch("main.filter_by_relevance", new=AsyncMock(return_value=0)):
        res = await client.post("/filter", json={
            "session_id": session_id,
            "keywords": ["관련없는키워드"],
        })

    assert res.status_code == 422


@pytest.mark.asyncio
async def test_generate_endpoint(client, tmp_path, monkeypatch, sample_filtered):
    monkeypatch.setenv("OUTPUT_DIR", str(tmp_path))
    session_id = "20260417-gentest"
    sdir = tmp_path / session_id
    sdir.mkdir(parents=True)
    (sdir / "step2_filtered.json").write_text(json.dumps(sample_filtered, ensure_ascii=False))

    with patch("main.generate_report", new=AsyncMock()):
        res = await client.post("/generate", json={
            "session_id": session_id,
            "keywords": ["실손보험"],
        })

    assert res.status_code == 200


@pytest.mark.asyncio
async def test_export_pdf_endpoint(client, tmp_path, monkeypatch, sample_report_md):
    monkeypatch.setenv("OUTPUT_DIR", str(tmp_path))
    session_id = "20260417-pdftest"
    sdir = tmp_path / session_id
    sdir.mkdir(parents=True)
    (sdir / "step4_report.md").write_text(sample_report_md, encoding="utf-8")

    async def fake_export_pdf(md_path, pdf_path):
        pdf_path.write_bytes(b"%PDF-1.4 fake")

    with patch("main.export_pdf", new=fake_export_pdf):
        res = await client.post("/export-pdf", json={"session_id": session_id})

    assert res.status_code == 200
    assert res.json()["status"] == "ok"
