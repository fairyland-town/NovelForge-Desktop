"""拆文分析路由 — /api/analyze"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from services.analyze_service import AnalyzeService, AnalyzeServiceError
from services.book_analyze_service import BookAnalyzeService, BookAnalyzeError
from data.storage_config import get_storage_root

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/analyze", tags=["analyze"])
_service = AnalyzeService()
_book_service = BookAnalyzeService()


class AnalyzeRequest(BaseModel):
    """拆文分析请求体。"""
    text: str = Field(..., min_length=200, description="参考文本（200~50000 字）")
    source_title: str = Field(default="", max_length=200, description="来源标题")
    workspace: str = Field(default="", description="工作区 ID")
    novel_title: str = Field(default="", description="小说标题")


@router.post("")
async def analyze_text(req: AnalyzeRequest):
    """对参考文本进行深度拆文分析。"""
    try:
        report = await _service.analyze_text(
            text=req.text,
            source_title=req.source_title,
        )
    except AnalyzeServiceError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        logger.error("拆文分析失败: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"分析失败: {exc}")

    # 保存报告到工作区
    if req.workspace and req.novel_title:
        try:
            root = get_storage_root()
            report_dir = Path(root) / req.workspace / req.novel_title / "analysis_reports"
            report_dir.mkdir(parents=True, exist_ok=True)
            safe_name = req.source_title.replace("/", "_").replace("\\", "_")[:50] or "unnamed"
            report_path = report_dir / f"{safe_name}.json"
            report_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
            logger.info("拆文报告已保存: %s", report_path)
        except Exception as exc:
            logger.warning("保存拆文报告失败: %s", exc)

    return report


@router.get("/reports")
async def list_reports(workspace: str, novel_title: str):
    """列出已有拆文报告。"""
    root = get_storage_root()
    report_dir = Path(root) / workspace / novel_title / "analysis_reports"
    if not report_dir.exists():
        return []
    reports = []
    for f in sorted(report_dir.glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            reports.append({
                "id": data.get("id", ""),
                "source_title": data.get("source_title", f.stem),
                "summary": data.get("summary", "")[:200],
                "genre_tags": data.get("genre_tags", []),
                "created_at": data.get("created_at", ""),
            })
        except Exception:
            continue
    return reports


class AnalyzeBookRequest(BaseModel):
    """整本书分析请求体。"""
    text: str = Field(..., min_length=500, description="全书文本（至少 500 字）")
    source_title: str = Field(default="", max_length=200, description="书名")
    workspace: str = Field(default="", description="工作区 ID")
    novel_title: str = Field(default="", description="小说标题")
    max_chapters: int = Field(default=50, ge=5, le=200, description="最多分析章节数")


@router.post("/book")
async def analyze_book(req: AnalyzeBookRequest):
    """整本书分析：切分章节 → 逐章摘要 → 深度拆解 → 汇总报告。"""
    try:
        result = await _book_service.analyze_book(
            text=req.text,
            source_title=req.source_title,
            max_chapters_for_summary=req.max_chapters,
        )
    except BookAnalyzeError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        logger.error("整本书分析失败: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"分析失败: {exc}")

    # 保存报告到分析库
    if req.workspace and req.novel_title:
        try:
            from data.analysis_library import get_analysis_library
            library = get_analysis_library(req.workspace, req.novel_title)
            result["source_title"] = req.source_title
            library.add(result)
            logger.info("整本书分析报告已保存到分析库")
        except Exception as exc:
            logger.warning("保存整本书分析报告失败: %s", exc)

    return result
