"""风格分析路由 — /api/generate/analyze/*"""

import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from services.generation_service import GenerationService, GenerationServiceError
from shared.schemas import StyleProfile

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/generate", tags=["style"])
_service = GenerationService()


class AnalyzeStyleRequest(BaseModel):
    """风格分析请求体。"""

    genre: str = Field(..., min_length=1, description="用户选择的类型（男频网文/女频言情等）")
    raw_text: str = Field(..., min_length=50, description="爆款参考文段（建议 500 字左右）")


@router.post("/analyze/style", response_model=StyleProfile)
async def analyze_style(req: AnalyzeStyleRequest) -> StyleProfile:
    """分析爆款文段，提取文风、节奏、行文特点，组合出风格系统指令。"""
    try:
        return await _service.analyze_style(
            genre=req.genre,
            raw_text=req.raw_text,
        )
    except GenerationServiceError as exc:
        logger.exception("风格分析失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc
