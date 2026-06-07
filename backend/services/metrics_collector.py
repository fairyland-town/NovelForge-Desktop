"""指标收集器 — 记录每次生成的耗时、token 用量和质量评分。

存储：registries/generation_metrics.json

用法：
    collector = MetricsCollector(workspace, novel_title)
    collector.record(chapter_number=1, elapsed=5.2, tokens={"prompt": 4500, "completion": 3000})
    metrics = collector.get_all()
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from data.storage_driver import StorageDriver
from data.local_json_driver import LocalJsonDriver

logger = logging.getLogger(__name__)

_STORAGE_KEY = "generation_metrics"


class MetricsCollector:
    """生成指标收集器。"""

    def __init__(self, storage: StorageDriver, workspace: str, novel_title: str) -> None:
        self._storage = storage
        self._workspace = workspace
        self._novel_title = novel_title
        self._data: list[dict[str, Any]] | None = None

    def _load(self) -> list[dict[str, Any]]:
        if self._data is None:
            loaded = self._storage.load(
                _STORAGE_KEY, self._workspace, self._novel_title, subdir="registries"
            )
            self._data = loaded if loaded is not None else []
        return self._data

    def _save(self) -> None:
        self._storage.save(
            _STORAGE_KEY, self._data, self._workspace, self._novel_title, subdir="registries"
        )

    def record(
        self,
        chapter_number: int,
        elapsed: float,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        quality_score: float | None = None,
    ) -> dict[str, Any]:
        """记录一次生成指标。

        Args:
            chapter_number: 章节号。
            elapsed: 耗时（秒）。
            prompt_tokens: 输入 token 数。
            completion_tokens: 输出 token 数。
            quality_score: 质量评分（可选，后续补充）。

        Returns:
            创建的指标记录。
        """
        data = self._load()

        # 检查是否已有该章节的记录（更新而非重复添加）
        existing = None
        for m in data:
            if m.get("chapter_number") == chapter_number:
                existing = m
                break

        record = {
            "chapter_number": chapter_number,
            "elapsed": round(elapsed, 2),
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
            "quality_score": quality_score,
            "timestamp": datetime.now().isoformat(),
        }

        if existing:
            existing.update(record)
        else:
            data.append(record)

        self._save()
        return record

    def get_all(self) -> list[dict[str, Any]]:
        """获取所有指标记录。"""
        return self._load()

    def get_for_chapter(self, chapter_number: int) -> dict[str, Any] | None:
        """获取指定章节的指标。"""
        for m in self._load():
            if m.get("chapter_number") == chapter_number:
                return m
        return None

    def get_summary(self) -> dict[str, Any]:
        """获取指标摘要。"""
        data = self._load()
        if not data:
            return {
                "count": 0,
                "avg_elapsed": 0,
                "avg_prompt_tokens": 0,
                "avg_completion_tokens": 0,
                "avg_total_tokens": 0,
                "avg_quality_score": 0,
            }

        count = len(data)
        avg_elapsed = sum(m.get("elapsed", 0) for m in data) / count
        avg_prompt = sum(m.get("prompt_tokens", 0) for m in data) / count
        avg_completion = sum(m.get("completion_tokens", 0) for m in data) / count
        avg_total = sum(m.get("total_tokens", 0) for m in data) / count

        quality_scores = [m.get("quality_score", 0) for m in data if m.get("quality_score") is not None]
        avg_quality = sum(quality_scores) / len(quality_scores) if quality_scores else 0

        return {
            "count": count,
            "avg_elapsed": round(avg_elapsed, 2),
            "avg_prompt_tokens": round(avg_prompt),
            "avg_completion_tokens": round(avg_completion),
            "avg_total_tokens": round(avg_total),
            "avg_quality_score": round(avg_quality, 1),
        }
