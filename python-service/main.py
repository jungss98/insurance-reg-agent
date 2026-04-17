import asyncio
import json
import logging
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from scripts.crawl_runner import run_all_crawlers
from scripts.relevance_filter import filter_by_relevance
from scripts.report_generator import generate_report, regenerate_report
from scripts.pdf_exporter import export_pdf

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)

OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", "/output"))
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Insurance Regulation Agent — Python Service", version="1.0.0")


class CrawlRequest(BaseModel):
    session_id: str
    keywords: list[str] = Field(..., min_length=1, max_length=5)
    agencies: Optional[list[str]] = None


class FilterRequest(BaseModel):
    session_id: str
    keywords: list[str]


class GenerateRequest(BaseModel):
    session_id: str
    keywords: list[str]
    revision_request: Optional[str] = None
    revision_count: int = 0


class ExportRequest(BaseModel):
    session_id: str


def session_dir(session_id: str) -> Path:
    path = OUTPUT_DIR / session_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def update_index(session_id: str, keywords: list[str], pdf_path: Optional[str] = None):
    index_file = OUTPUT_DIR / "index.json"
    try:
        records = json.loads(index_file.read_text()) if index_file.exists() else []
    except Exception:
        records = []

    existing = next((r for r in records if r["session_id"] == session_id), None)
    if existing:
        if pdf_path:
            existing["pdf_path"] = pdf_path
    else:
        records.append({
            "session_id": session_id,
            "keywords": keywords,
            "created_at": datetime.utcnow().isoformat(),
            "pdf_path": pdf_path,
        })
    index_file.write_text(json.dumps(records, ensure_ascii=False, indent=2))


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.post("/crawl")
async def crawl(req: CrawlRequest):
    sdir = session_dir(req.session_id)
    output_path = sdir / "step1_raw_crawl.json"
    logger.info("Step 1 시작 — session=%s keywords=%s", req.session_id, req.keywords)

    try:
        results = await run_all_crawlers(
            agencies=req.agencies,
            output_path=output_path,
            error_log_path=sdir / "crawl_error.log",
        )
    except Exception as e:
        logger.error("크롤링 실패 — session=%s error=%s", req.session_id, e)
        raise HTTPException(status_code=500, detail=f"크롤링 실패: {e}")

    update_index(req.session_id, req.keywords)
    logger.info("Step 1 완료 — session=%s 수집=%d건", req.session_id, len(results))
    return {"status": "ok", "output_path": str(output_path), "count": len(results)}


@app.post("/filter")
async def filter_docs(req: FilterRequest):
    sdir = session_dir(req.session_id)
    raw_path = sdir / "step1_raw_crawl.json"
    output_path = sdir / "step2_filtered.json"

    if not raw_path.exists():
        raise HTTPException(status_code=400, detail="step1_raw_crawl.json 없음")

    logger.info("Step 2 시작 — session=%s", req.session_id)
    try:
        count = await filter_by_relevance(
            raw_path=raw_path,
            output_path=output_path,
            keywords=req.keywords,
        )
    except Exception as e:
        logger.error("관련성 선별 실패 — session=%s error=%s", req.session_id, e)
        raise HTTPException(status_code=500, detail=f"관련성 선별 실패: {e}")

    if count == 0:
        raise HTTPException(status_code=422, detail="관련 문서 0건 — 키워드를 변경해 주세요")

    logger.info("Step 2 완료 — session=%s 선별=%d건", req.session_id, count)
    return {"status": "ok", "output_path": str(output_path), "count": count}


@app.post("/generate")
async def generate(req: GenerateRequest):
    sdir = session_dir(req.session_id)
    filtered_path = sdir / "step2_filtered.json"
    output_path = sdir / "step4_report.md"

    if not filtered_path.exists():
        raise HTTPException(status_code=400, detail="step2_filtered.json 없음")

    logger.info("Step 4 시작 — session=%s revision=%d", req.session_id, req.revision_count)
    try:
        if req.revision_request:
            await regenerate_report(
                filtered_path=filtered_path,
                output_path=output_path,
                keywords=req.keywords,
                revision_request=req.revision_request,
            )
        else:
            await generate_report(
                filtered_path=filtered_path,
                output_path=output_path,
                keywords=req.keywords,
            )
    except Exception as e:
        logger.error("요약 생성 실패 — session=%s error=%s", req.session_id, e)
        raise HTTPException(status_code=500, detail=f"요약 생성 실패: {e}")

    logger.info("Step 4 완료 — session=%s", req.session_id)
    return {"status": "ok", "output_path": str(output_path)}


@app.post("/export-pdf")
async def export(req: ExportRequest):
    sdir = session_dir(req.session_id)
    md_path = sdir / "step4_report.md"
    pdf_path = sdir / "report_final.pdf"

    if not md_path.exists():
        raise HTTPException(status_code=400, detail="step4_report.md 없음")

    logger.info("Step 6 시작 — session=%s", req.session_id)
    try:
        await export_pdf(md_path=md_path, pdf_path=pdf_path)
    except Exception as e:
        logger.error("PDF 변환 실패 — session=%s error=%s", req.session_id, e)
        raise HTTPException(status_code=500, detail=f"PDF 변환 실패: {e}")

    if not pdf_path.exists() or pdf_path.stat().st_size == 0:
        raise HTTPException(status_code=500, detail="PDF 파일 생성 실패 (크기 0)")

    update_index(req.session_id, [], str(pdf_path))
    logger.info("Step 6 완료 — session=%s pdf=%s", req.session_id, pdf_path)
    return {"status": "ok", "pdf_path": str(pdf_path)}
