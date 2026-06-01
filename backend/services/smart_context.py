"""智能上下文检索 — 从全局 timeline 中检索与当前章节相关的历史条目。

解决固定 timeline[-10:] 窗口的盲区：
- 从当前章节大纲/关键词中提取实体名
- 在全局 timeline 中搜索包含这些关键词的历史条目
- 最多额外注入 5 条匹配条目，标记为"相关历史上下文"
"""

from __future__ import annotations

import re
from typing import Any


def extract_keywords(text: str) -> set[str]:
    """从文本中提取关键词（角色名、地名、物品名等）。

    使用简单的中文词汇提取：
    - 2-4 字的中文词组（可能是人名、地名、功法名等）
    - 引号内的内容（对话中的关键名词）
    """
    keywords = set()

    # 提取引号内容
    quoted = re.findall(r'[「『“”](.*?)[」』”“]', text)
    for q in quoted:
        if 1 < len(q) <= 10:
            keywords.add(q)

    # 提取 2-4 字中文词组（排除常见停用词）
    stop_words = {
        "一个", "这个", "那个", "什么", "怎么", "没有", "可以", "不是", "就是",
        "他们", "她们", "我们", "你们", "这里", "那里", "哪里", "已经", "还是",
        "所以", "因为", "但是", "然后", "如果", "虽然", "只是", "不过", "或者",
        "开始", "突然", "终于", "居然", "竟然", "似乎", "好像", "也许", "大概",
        "非常", "特别", "十分", "一些", "一点", "所有", "每个", "任何", "其他",
        "之间", "之后", "之前", "以上", "以下", "出来", "起来", "下去", "上来",
    }

    # 提取连续中文字符序列
    chinese_words = re.findall(r"[一-鿿]{2,4}", text)
    for word in chinese_words:
        if word not in stop_words:
            keywords.add(word)

    return keywords


def search_relevant_timeline(
    keywords: set[str],
    timeline: list[Any],
    current_chapter: int,
    max_results: int = 5,
    window_start: int = 0,
) -> list[Any]:
    """在全局 timeline 中搜索与关键词相关的历史条目。

    排除最近 10 章（已在标准 prompt 中注入），只搜索更早的条目。

    Args:
        keywords: 关键词集合
        timeline: 全量 timeline 条目列表
        current_chapter: 当前章节号（用于排除最近 10 章）
        max_results: 最多返回条目数
        window_start: 搜索起始位置（默认 0，即从最早开始）

    Returns:
        匹配的 timeline 条目列表（按章节号排序）
    """
    if not keywords or not timeline:
        return []

    # 排除最近 10 章
    exclude_start = max(0, current_chapter - 10)
    exclude_end = current_chapter

    matches: list[tuple[float, Any]] = []

    for entry in timeline:
        ch_num = getattr(entry, "chapter_number", 0) if hasattr(entry, "chapter_number") else entry.get("chapter_number", 0)

        # 跳过最近 10 章
        if exclude_start <= ch_num <= exclude_end:
            continue

        # 获取文本内容
        summary = getattr(entry, "summary", "") if hasattr(entry, "summary") else entry.get("summary", "")
        state_changes = getattr(entry, "state_changes", "") if hasattr(entry, "state_changes") else entry.get("state_changes", "")
        text = f"{summary} {state_changes}"

        # 计算匹配分数
        score = 0.0
        for kw in keywords:
            if kw in text:
                score += 1.0

        if score > 0:
            matches.append((score, entry))

    # 按分数降序排序，取 top N
    matches.sort(key=lambda x: x[0], reverse=True)
    results = [entry for _, entry in matches[:max_results]]

    # 按章节号排序
    def _get_ch_num(e):
        return getattr(e, "chapter_number", 0) if hasattr(e, "chapter_number") else e.get("chapter_number", 0)

    results.sort(key=_get_ch_num)
    return results


def build_relevant_context_block(relevant_entries: list[Any]) -> str:
    """将检索到的相关历史条目构建为 prompt 注入块。"""
    if not relevant_entries:
        return ""

    lines = ["【相关历史上下文】"]
    lines.append("以下早期章节与当前剧情相关，请参考但不要重复：")
    lines.append("")

    for entry in relevant_entries:
        ch_num = getattr(entry, "chapter_number", 0) if hasattr(entry, "chapter_number") else entry.get("chapter_number", 0)
        summary = getattr(entry, "summary", "") if hasattr(entry, "summary") else entry.get("summary", "")
        state = getattr(entry, "state_changes", "") if hasattr(entry, "state_changes") else entry.get("state_changes", "")
        lines.append(f"─── 第 {ch_num} 章 ───")
        if summary:
            lines.append(f"剧情摘要：{summary}")
        if state:
            lines.append(f"状态变更：{state}")
        lines.append("")

    return "\n".join(lines)


def retrieve_smart_context(
    chapter_outline: str,
    timeline: list[Any],
    current_chapter: int,
    max_results: int = 5,
) -> str:
    """智能上下文检索的入口函数。

    从章节大纲中提取关键词，在全局 timeline 中检索相关历史条目，
    返回可直接注入 prompt 的文本块。

    Args:
        chapter_outline: 当前章节的大纲/描述文本
        timeline: 全量 timeline
        current_chapter: 当前章节号
        max_results: 最多检索条目数

    Returns:
        相关上下文文本块，无匹配时返回空字符串。
    """
    if not chapter_outline or not timeline:
        return ""

    keywords = extract_keywords(chapter_outline)
    if not keywords:
        return ""

    relevant = search_relevant_timeline(keywords, timeline, current_chapter, max_results)
    return build_relevant_context_block(relevant)
