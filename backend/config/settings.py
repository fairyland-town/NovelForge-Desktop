"""全局配置管理 — 所有环境变量在此集中读取，其余模块通过此模块获取配置。

.env 加载优先级（由 run_server.py 的 _load_env_file 处理）：
  1. sidecar 同目录
  2. PyInstaller _MEIPASS 临时目录（spec 中 datas 打包的 .env）
  3. 源码 backend 目录
  4. 项目根目录
环境变量会被写入 os.environ，pydantic-settings 会直接读取。
"""

import sys
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


def get_writable_dir() -> Path:
    """获取可写目录 — PyInstaller 打包后使用 exe 所在目录，开发环境使用源码目录。"""
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """应用全局配置，从环境变量 / .env 文件加载。"""

    # ── LLM ──────────────────────────────────────────────────────────
    LLM_API_KEY: str = ""
    """LLM 服务 API 密钥。"""

    LLM_BASE_URL: str = "https://api.deepseek.com"
    """兼容 OpenAI 格式的 API 端点地址（可切换至 DeepSeek / 国内镜像等）。"""

    LLM_MODEL_NAME: str = "deepseek-v4-flash"
    """使用的模型名称。"""

    LLM_MOCK: bool = True
    """是否启用 Mock 模式（True=不真实调用API，返回占位文本）。"""

    LLM_TIMEOUT: int = 120
    """请求超时时间（秒）。"""

    LLM_CONTEXT_WINDOW: int = 1_000_000
    """模型上下文窗口大小（token），供 TokenBudget 读取。"""

    LLM_MAX_OUTPUT_TOKENS: int = 32_000
    """模型最大输出 token 数，供 TokenBudget 读取。"""

    BATCH_CHAPTER_SIZE: int = 5
    """单次批量生成章节数。"""

    REVIEW_ENABLED: bool = True
    """章节审核开关 — True 时每章生成后自动运行审核员检查质量。"""

    # ── 存储 ──────────────────────────────────────────────────────────
    DEVICE_ID: str = "local_dev"
    """设备标识 ID，可通过环境变量 / .env 配置。用于 metadata 标记。"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
