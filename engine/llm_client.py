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
        """模拟 LLM 调用：延迟 1s 后返回 JSON 占位数据。"""
        import json as _json
        import re as _re

        await asyncio.sleep(1)
        prompt_preview = prompt[:50].replace("\n", " ")
        logger.info("[Mock] prompt=%s", prompt_preview)

        # 根据 prompt/system_prompt 关键词猜测调用方，返回对应 JSON 结构
        combined = (prompt + " " + system_prompt).lower()

        if "name" in combined and ("emoji" in combined or "世界" in combined or "world" in combined):
            return _json.dumps({
                "name": "【Mock】示例名称",
                "emoji": "🌌",
                "description": "这是一个由 Mock 模式自动生成的示例描述，用于开发调试。接入真实 LLM API 后将替换为 AI 生成内容。",
                "world_description": "【Mock 世界观】\n在一个被数据与代码编织而成的世界里，万物皆可模拟……",
            }, ensure_ascii=False)

        if "角色" in combined or "character" in combined:
            return _json.dumps({
                "name": "Mock 角色",
                "gender": "男",
                "age": "25",
                "personality": "沉稳冷静，善于分析",
                "appearance": "黑色短发，目光锐利",
                "background": "出身于一个普通的工薪家庭，通过自身努力考入名校。",
                "skills": "逻辑推理、快速学习",
                "motivation": "寻找真相",
                "flaws": "过于理性，有时忽略情感",
                "relationships": "暂无",
                "arc": "从迷茫到坚定",
            }, ensure_ascii=False)

        if "风格" in combined or "style" in combined or "writing_style" in combined:
            return _json.dumps({
                "writing_style": "短句密集，节奏明快，善用心理描写",
                "pacing": "快节奏冲突推进，章节末尾常留悬念",
                "characteristics": "对话推动剧情，环境描写简洁有力",
            }, ensure_ascii=False)

        if "卷" in combined and ("弧线" in combined or "arc" in combined):
            return _json.dumps({
                "arcs": [
                    {
                        "volume_number": 1,
                        "arc_title": "Mock 卷弧线",
                        "core_conflict": "主角面临身份危机",
                        "resolution": "通过自我觉醒化解冲突",
                        "key_events": ["觉醒", "对峙", "突破"],
                    }
                ]
            }, ensure_ascii=False)

        if "剧情" in combined or "plot" in combined or "大纲" in combined:
            return _json.dumps({
                "volumes": [
                    {
                        "volume_number": 1,
                        "title": "Mock 卷标题",
                        "summary": "本卷讲述主角踏上旅程的起点，经历初步考验。",
                        "key_events": ["启程", "初遇", "第一场战斗"],
                    }
                ]
            }, ensure_ascii=False)

        if "摘要" in combined or "summary" in combined:
            return _json.dumps({
                "summary": "【Mock 摘要】本章主角发现了隐藏的真相，故事迎来重要转折。",
                "state_changes": "主角获得关键线索；新角色登场",
            }, ensure_ascii=False)

        if "冲突" in combined or "conflict" in combined or "resolved" in combined:
            return _json.dumps({
                "resolved": True,
                "reason": "【Mock】冲突已通过对话方式化解。",
            }, ensure_ascii=False)

        if "脑洞" in combined or "idea" in combined or "灵感" in combined:
            return _json.dumps({
                "name": "✨ Mock 脑洞",
                "emoji": "💡",
                "description": "一个由 Mock 模式生成的创意脑洞，用于开发测试。",
                "world_description": "【Mock 脑洞世界观】\n在数据的海洋中，一段新的冒险即将展开……",
            }, ensure_ascii=False)

        # 通用兜底：返回一个带 content 字段的 JSON
        return _json.dumps({
            "content": f"【Mock 模式生成】这是针对您请求的模拟回复。接入真实 LLM API 后将替换为 AI 内容。\n\n请求摘要: {prompt[:100]}",
        }, ensure_ascii=False)

    # ------------------------------------------------------------------
    # Mock — 流式（模拟打字机）
    # ------------------------------------------------------------------

    async def _call_mock_stream(
        self,
        prompt: str,
        system_prompt: str = "",
        **kwargs: Any,
    ) -> AsyncGenerator[str, None]:
        """模拟流式输出：逐 chunk yield JSON 片段，兼容批量扩写解析。"""
        import json as _json

        # 批量扩写场景：返回含 chapters[].content 的 JSON
        combined = (prompt + " " + system_prompt).lower()
        if "扩写" in combined or "expand" in combined or "chapters" in combined:
            chapter_text = (
                "夜色如墨，星光稀疏地洒落在荒芜的大地上。"
                "远处的山峦轮廓在月光下若隐若现，仿佛沉睡的巨兽。"
                "一阵冷风掠过，带起了地上的枯叶，在空中打了几个旋儿后又轻轻落下。"
                "在这寂静的夜里，一个孤独的身影正沿着古道缓缓前行。"
                "他的步伐坚定而有力，每一步都踏在岁月的尘埃之上。"
                "背包里装着的，不仅是简单的行囊，更是一段未完的旅程和心中不灭的执念。"
            )
            mock_chapters = [
                {"chapter_number": i + 1, "title": f"Mock 第{i+1}章", "content": chapter_text}
                for i in range(3)
            ]
            full_json = _json.dumps({"chapters": mock_chapters}, ensure_ascii=False)
        else:
            full_text = (
                "在遥远的艾泽拉斯大陆上，有一座被魔法笼罩的古老森林。"
                "森林深处，一位年轻的法师正在研读一本泛黄的古籍。"
                "忽然，窗外闪过一道耀眼的蓝光，整个城堡都为之震颤。"
                "他知道，预言中的那一天，终于到来了。"
            )
            full_json = _json.dumps({"content": full_text}, ensure_ascii=False)

        chunk_size = 5
        for i in range(0, len(full_json), chunk_size):
            await asyncio.sleep(0.03)  # 30ms → 模拟打字机节奏
            yield full_json[i : i + chunk_size]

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
