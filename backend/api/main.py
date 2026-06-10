"""FastAPI 应用入口。"""

import logging
import sys
from pathlib import Path

# 将项目根目录（backend 的父目录）加入 sys.path，
# 使 engine/、shared/、style_system/ 等模块可被正确导入
_project_root = Path(__file__).resolve().parent.parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.routes.analysis import router as analysis_library_router
from api.routes.archive import router as archive_router
from api.routes.analyze import router as analyze_router
from api.routes.config import router as config_router
from api.routes.data_transfer import router as data_transfer_router
from api.routes.generation import router as generation_router
from api.routes.inspirations import router as inspirations_router
from api.routes.registry import router as registry_router
from api.routes.style import router as style_router


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Universal Novel AI",
    description="通用分层模块化 AI 长文本/小说生成平台 API",
    version="0.1.0",
)

# 跨域配置（允许前端从不同端口/域名访问）
# 注意：allow_credentials 不能与 allow_origins=["*"] 同时使用（CORS 规范限制）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """全局异常捕获 — 确保所有错误响应都返回标准 JSON 格式。"""
    logger.error("未捕获异常: %s %s — %s", request.method, request.url.path, exc, exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": f"服务器内部错误: {type(exc).__name__}: {exc}"},
    )


app.include_router(analysis_library_router)
app.include_router(archive_router)
app.include_router(analyze_router)
app.include_router(config_router)
app.include_router(data_transfer_router)
app.include_router(generation_router)
app.include_router(inspirations_router)
app.include_router(registry_router)
app.include_router(style_router)
