"""拆文分析库 API — 保存/列表/选择/删除分析报告。"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from api.deps import get_novel_context

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/analysis", tags=["analysis"])


# ── 请求模型 ──────────────────────────────────────────

class SaveReportRequest(BaseModel):
    """保存分析报告。"""
    source_title: str = Field(default="", description="来源标题")
    report: dict[str, Any] = Field(..., description="AnalysisReport 数据")


class SetSelectedRequest(BaseModel):
    """设置选中状态。"""
    selected: bool = Field(..., description="是否选中")


# ── 路由 ──────────────────────────────────────────

@router.post("/save")
async def save_report(
    req: SaveReportRequest,
    ctx: tuple = Depends(get_novel_context),
):
    """保存一条拆文分析报告到分析库。"""
    workspace, novel_title = ctx
    if not workspace or not novel_title:
        raise HTTPException(status_code=400, detail="缺少工作区或小说标题")

    from data.analysis_library import get_analysis_library
    library = get_analysis_library(workspace, novel_title)

    report_data = req.report.copy()
    report_data["source_title"] = req.source_title
    report_id = library.add(report_data)

    return {"id": report_id, "message": "保存成功"}


@router.get("/list")
async def list_reports(
    ctx: tuple = Depends(get_novel_context),
):
    """获取分析库中所有报告。"""
    workspace, novel_title = ctx
    if not workspace or not novel_title:
        return {"reports": []}

    from data.analysis_library import get_analysis_library
    library = get_analysis_library(workspace, novel_title)

    reports = library.get_all()
    # 返回精简列表（不含完整分析数据，只含摘要信息）
    summaries = []
    for r in reports:
        summaries.append({
            "id": r.get("id"),
            "source_title": r.get("source_title", ""),
            "selected": r.get("selected", False),
            "created_at": r.get("created_at", ""),
            "summary": r.get("summary", "")[:100],
            "genre_tags": r.get("genre_tags", []),
        })

    return {"reports": summaries}


@router.get("/selected")
async def get_selected_reports(
    ctx: tuple = Depends(get_novel_context),
):
    """获取所有已选中的报告（用于注入 Prompt）。"""
    workspace, novel_title = ctx
    if not workspace or not novel_title:
        return {"reports": []}

    from data.analysis_library import get_analysis_library
    library = get_analysis_library(workspace, novel_title)

    return {"reports": library.get_selected()}


@router.patch("/{report_id}/select")
async def set_selected(
    report_id: str,
    req: SetSelectedRequest,
    ctx: tuple = Depends(get_novel_context),
):
    """设置报告的选中/取消选中状态。"""
    workspace, novel_title = ctx
    if not workspace or not novel_title:
        raise HTTPException(status_code=400, detail="缺少工作区或小说标题")

    from data.analysis_library import get_analysis_library
    library = get_analysis_library(workspace, novel_title)

    if not library.set_selected(report_id, req.selected):
        raise HTTPException(status_code=404, detail="报告不存在")

    return {"message": "已更新", "selected": req.selected}


@router.delete("/{report_id}")
async def delete_report(
    report_id: str,
    ctx: tuple = Depends(get_novel_context),
):
    """删除一条分析报告。"""
    workspace, novel_title = ctx
    if not workspace or not novel_title:
        raise HTTPException(status_code=400, detail="缺少工作区或小说标题")

    from data.analysis_library import get_analysis_library
    library = get_analysis_library(workspace, novel_title)

    if not library.delete(report_id):
        raise HTTPException(status_code=404, detail="报告不存在")

    return {"message": "已删除"}


@router.get("/{report_id}")
async def get_report(
    report_id: str,
    ctx: tuple = Depends(get_novel_context),
):
    """获取单条报告完整数据。"""
    workspace, novel_title = ctx
    if not workspace or not novel_title:
        raise HTTPException(status_code=400, detail="缺少工作区或小说标题")

    from data.analysis_library import get_analysis_library
    library = get_analysis_library(workspace, novel_title)

    report = library.get_by_id(report_id)
    if not report:
        raise HTTPException(status_code=404, detail="报告不存在")

    return report
