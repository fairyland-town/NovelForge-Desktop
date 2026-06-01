from __future__ import annotations
"""LLM 调用客户端 — 系统与外部大模型交互的唯一通道。"""

import asyncio
import logging
from typing import Any, AsyncGenerator

from config.settings import settings

logger = logging.getLogger(__name__)


class LLMClientError(Exception):
    """LLM 调用异常基类。"""


class LLMClient:
    """异步 LLM 客户端，支持 mock / OpenAI 兼容格式 两种模式。"""

    def __init__(
        self,
        model: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
        mock: bool | None = None,
        timeout: int | None = None,
        response_format: dict | None = None,
    ) -> None:
        """优先使用传入参数，未传入时实时从全局配置读取（支持运行时修改）。"""
        self._override_model = model
        self._override_api_key = api_key
        self._override_base_url = base_url
        self._override_mock = mock
        self._override_timeout = timeout
        self._override_response_format = response_format

    @property
    def model(self) -> str:
        return self._override_model or settings.LLM_MODEL_NAME

    @property
    def api_key(self) -> str:
        return self._override_api_key or settings.LLM_API_KEY

    @property
    def base_url(self) -> str:
        return self._override_base_url or settings.LLM_BASE_URL

    @property
    def mock(self) -> bool:
        return settings.LLM_MOCK if self._override_mock is None else self._override_mock

    @property
    def _timeout(self) -> int:
        return self._override_timeout or settings.LLM_TIMEOUT

    @property
    def response_format(self) -> dict | None:
        return self._override_response_format

    # ------------------------------------------------------------------
    # 非流式生成（一次性返回完整字符串）
    # ------------------------------------------------------------------

    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        **kwargs: Any,
    ) -> str:
        """统一生成入口（非流式）。

        支持通过 kwargs 传入 response_format 等参数透传到 API。
        """
        if self.mock:
            return await self._call_mock(prompt, system_prompt, **kwargs)

        try:
            return await self._call_openai(prompt, system_prompt, **kwargs)
        except Exception as exc:
            raise LLMClientError(f"LLM 调用失败: {exc}") from exc

    # ------------------------------------------------------------------
    # 流式生成（逐段 yield 文本增量）
    # ------------------------------------------------------------------

    async def generate_stream(
        self,
        prompt: str,
        system_prompt: str = "",
        **kwargs: Any,
    ) -> AsyncGenerator[str, None]:
        """流式生成入口，每次 yield 一个文本片段（delta）。

        Mock 模式：每 30ms yield 5 个字符，模拟打字机效果。
        真实模式：调用 OpenAI 兼容 API 的 stream=True，逐 chunk yield。
        """
        if self.mock:
            async for delta in self._call_mock_stream(prompt, system_prompt, **kwargs):
                yield delta
            return

        try:
            async for delta in self._call_openai_stream(prompt, system_prompt, **kwargs):
                yield delta
        except Exception as exc:
            raise LLMClientError(f"LLM 流式调用失败: {exc}") from exc

    # ------------------------------------------------------------------
    # Mock — 一次性
    # ------------------------------------------------------------------

    async def _call_mock(
        self,
        prompt: str,
        system_prompt: str = "",
        **kwargs: Any,
    ) -> str:
        """模拟 LLM 调用：延迟 1s 后返回占位文本。"""
        await asyncio.sleep(1)
        prompt_preview = prompt[:50].replace("\n", " ")
        logger.info("[Mock] prompt=%s", prompt_preview)
        return (
            f"这是由 Mock 模型生成的测试文本。\n"
            f"system_prompt: {system_prompt}\n"
            f"模型回复模拟内容，字数约占 {len(prompt) * 3} 字左右。\n"
            f"(实际项目接入真实 API 后将替换此内容)"
        )

    # ------------------------------------------------------------------
    # Mock — 流式（模拟打字机）
    # ------------------------------------------------------------------

    async def _call_mock_stream(
        self,
        prompt: str,
        system_prompt: str = "",
        **kwargs: Any,
    ) -> AsyncGenerator[str, None]:
        """模拟流式输出：逐字逐句产生文本增量。"""
        full_text = (
            f"这是由 Mock 模型流式生成的文本。\n"
            f"system_prompt: {system_prompt[:80]}\n\n"
            f"在遥远的艾泽拉斯大陆上，有一座被魔法笼罩的古老森林。\n"
            f"森林深处，一位年轻的法师正在研读一本泛黄的古籍。\n"
            f"忽然，窗外闪过一道耀眼的蓝光，整个城堡都为之震颤。\n"
            f"他知道，预言中的那一天，终于到来了。\n\n"
            f"（实际项目中，这里将是 DeepSeek API 流式返回的正文内容。）"
        )
        chunk_size = 5
        for i in range(0, len(full_text), chunk_size):
            await asyncio.sleep(0.03)  # 30ms → 模拟打字机节奏
            yield full_text[i : i + chunk_size]

    # ------------------------------------------------------------------
    # OpenAI 兼容格式 — 一次性
    # ------------------------------------------------------------------

    async def _call_openai(
        self,
        prompt: str,
        system_prompt: str = "",
        **kwargs: Any,
    ) -> str:
        """调用 OpenAI 兼容格式的 API（非流式）。"""
        from openai import AsyncOpenAI

        client = AsyncOpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
        )
        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        # timeout / max_tokens: 调用方可通过 kwargs 覆盖默认值
        timeout = kwargs.pop("timeout", None) or self._timeout
        max_tokens = kwargs.pop("max_tokens", None)

        create_kwargs: dict[str, Any] = dict(
            model=self.model,
            messages=messages,
            timeout=timeout,
        )

        if max_tokens:
            create_kwargs["max_tokens"] = max_tokens

        # response_format: 优先用调用方传入的，其次用实例默认值
        rf = kwargs.pop("response_format", None) or self.response_format
        if rf:
            create_kwargs["response_format"] = rf

        resp = await client.chat.completions.create(**create_kwargs)
        return resp.choices[0].message.content or ""

    # ------------------------------------------------------------------
    # OpenAI 兼容格式 — 流式
    # ------------------------------------------------------------------

    async def _call_openai_stream(
        self,
        prompt: str,
        system_prompt: str = "",
        **kwargs: Any,
    ) -> AsyncGenerator[str, None]:
        """调用 OpenAI 兼容格式的 API（流式，stream=True）。"""
        from openai import AsyncOpenAI

        client = AsyncOpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
        )
        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        # timeout / max_tokens: 调用方可通过 kwargs 覆盖默认值
        timeout = kwargs.pop("timeout", None) or self._timeout
        max_tokens = kwargs.pop("max_tokens", None)

        create_kwargs: dict[str, Any] = dict(
            model=self.model,
            messages=messages,
            stream=True,
            timeout=timeout,
        )

        if max_tokens:
            create_kwargs["max_tokens"] = max_tokens

        rf = kwargs.pop("response_format", None) or self.response_format
        if rf:
            create_kwargs["response_format"] = rf

        stream = await client.chat.completions.create(**create_kwargs)
        async for chunk in stream:
            delta = chunk.choices[0].delta.content if chunk.choices else None
            if delta:
                yield delta
