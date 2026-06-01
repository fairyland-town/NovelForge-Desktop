"""Token 预算管理 — 百万字长篇的上下文窗口控制。

核心策略：
- 中文约 1.5 token/字（保守估计）
- Prompt 构建时估算 token 数，超限自动降级
- 降级顺序：截断世界描述 → 截断角色描述 → 截断剧情大纲 → 缩减 timeline 窗口
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

# ── 默认配置 ──────────────────────────────────────────────

# 单个中文字符的平均 token 数（DeepSeek V4 官方：1 中文字 ≈ 0.6 token）
TOKENS_PER_CHAR = 0.6

# 默认上下文窗口大小（token）— DeepSeek V4 Flash: 1M
DEFAULT_CONTEXT_WINDOW = 1_000_000

# 默认最大输出 token 数 — 保守 32K（≈17 章 × 1800 token），留安全边际
DEFAULT_MAX_OUTPUT_TOKENS = 32_000

# 系统 prompt + 输出 的预留空间
RESERVED_TOKENS = 4_000


def estimate_tokens(text: str) -> int:
    """估算文本的 token 数量。

    中文约 1.5 token/字，英文约 0.25 token/word。
    使用混合策略：中文字符按 1.5 计，其他按 0.4 计。
    """
    if not text:
        return 0
    cn_chars = sum(1 for c in text if '一' <= c <= '鿿')
    other_chars = len(text) - cn_chars
    return int(cn_chars * TOKENS_PER_CHAR + other_chars * 0.3)


class TokenBudget:
    """Token 预算管理器。

    跟踪当前已消耗的 token 数，在接近上限时触发降级策略。
    """

    def __init__(
        self,
        context_window: int = DEFAULT_CONTEXT_WINDOW,
        max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS,
    ) -> None:
        self.context_window = context_window
        self.max_output_tokens = max_output_tokens
        # 可用于 prompt 的 token 预算
        self.prompt_budget = context_window - max_output_tokens - RESERVED_TOKENS
        self._used = 0
        self._truncated = False

    @property
    def remaining(self) -> int:
        """剩余可用 token 数。"""
        return max(0, self.prompt_budget - self._used)

    @property
    def is_exhausted(self) -> bool:
        """预算是否已耗尽。"""
        return self._used >= self.prompt_budget

    @property
    def was_truncated(self) -> bool:
        """是否发生过截断。"""
        return self._truncated

    def consume(self, text: str) -> str:
        """消耗 token 预算，返回（可能截断后的）文本。

        如果预算充足，返回原文本。
        如果预算不足，截断文本并标记 truncated。
        """
        tokens = estimate_tokens(text)
        if self._used + tokens <= self.prompt_budget:
            self._used += tokens
            return text

        # 需要截断
        self._truncated = True
        available = self.prompt_budget - self._used
        if available <= 0:
            return ""

        # 按比例截断（粗略：1 token ≈ 0.67 字符）
        max_chars = int(available / TOKENS_PER_CHAR)
        truncated = text[:max_chars]
        self._used += estimate_tokens(truncated)
        logger.warning(
            "Token 预算截断: 原始 %d tokens, 截断至 %d 字符 (约 %d tokens)",
            tokens, max_chars, self._used,
        )
        return truncated

    def consume_or_omit(self, text: str, label: str = "") -> str:
        """消耗 token 预算，如果预算不足则完全省略该段落。

        用于非关键段落（如世界描述、角色描述的降级）。
        """
        tokens = estimate_tokens(text)
        if self._used + tokens <= self.prompt_budget:
            self._used += tokens
            return text

        self._truncated = True
        if label:
            logger.warning("Token 预算不足，省略: %s (%d tokens)", label, tokens)
        return ""

    def reset(self) -> None:
        """重置已消耗的 token 数。"""
        self._used = 0
        self._truncated = False
