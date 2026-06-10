"""章节切分器 — 将长文本按章节标记自动切分。

支持的章节标记格式：
- 第X章 / 第X节 / 第X回（中文数字或阿拉伯数字）
- Chapter X / CHAPTER X
- 数字编号开头（1. / 1、 / 1 ）

用法：
    from utils.chapter_splitter import split_chapters, SplitResult
    result = split_chapters(raw_text)
    for ch in result.chapters:
        print(f"第{ch.number}章: {ch.title} ({len(ch.content)}字)")
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


# ── 中文数字转阿拉伯数字 ──────────────────────────────────

_CN_NUM_MAP = {
    "零": 0, "〇": 0,
    "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5,
    "六": 6, "七": 7, "八": 8, "九": 9,
    "十": 10, "百": 100, "千": 1000, "万": 10000,
}


def _cn_to_int(cn: str) -> int | None:
    """将中文数字字符串转为阿拉伯数字。支持 '三'、'十二'、'二百一十五' 等。"""
    if not cn:
        return None
    # 纯阿拉伯数字直接转
    if cn.isdigit():
        return int(cn)

    result = 0
    current = 0
    for ch in cn:
        val = _CN_NUM_MAP.get(ch)
        if val is None:
            return None
        if val >= 10:
            if current == 0:
                current = 1
            result += current * val
            current = 0
        else:
            current = val
    result += current
    return result if result > 0 else None


# ── 章节切分 ──────────────────────────────────────────

# 章节标题正则（按优先级排列）
_CHAPTER_PATTERNS = [
    # 第X章 / 第X节 / 第X回（中文数字）
    re.compile(
        r"^[ \t]*(第[一二三四五六七八九十百千万零〇两\d]+[章回节卷篇]"
        r"(?:\s*[：:．.]\s*|\s+).*)$",
        re.MULTILINE,
    ),
    # Chapter X / CHAPTER X
    re.compile(
        r"^[ \t]*(chapter\s+\d+.*)$",
        re.MULTILINE | re.IGNORECASE,
    ),
    # 数字编号开头（1. / 1、 / 第1章）
    re.compile(
        r"^[ \t]*(\d{1,4}[.、．)\s]\s*.+)$",
        re.MULTILINE,
    ),
]


@dataclass
class ChapterSegment:
    """一个切分出来的章节片段。"""
    number: int              # 章节序号（从1开始）
    title: str               # 章节标题（原始标题行）
    content: str             # 章节正文（不含标题行）
    raw: str                 # 原始文本（含标题行）
    char_count: int = 0      # 正文字数

    def __post_init__(self) -> None:
        self.char_count = len(self.content.strip())


@dataclass
class SplitResult:
    """切分结果。"""
    chapters: list[ChapterSegment] = field(default_factory=list)
    total_chars: int = 0           # 原文总字数
    split_method: str = ""         # 使用的切分方法
    success: bool = False          # 是否成功切分出章节

    @property
    def chapter_count(self) -> int:
        return len(self.chapters)

    def to_summary(self) -> str:
        """返回切分结果摘要。"""
        if not self.success:
            return f"切分失败：未能识别章节标记（共{self.total_chars}字）"
        return (
            f"共切分出 {self.chapter_count} 章，"
            f"总计 {self.total_chars} 字，"
            f"平均 {self.total_chars // self.chapter_count} 字/章"
        )


def _extract_chapter_number(title: str) -> int | None:
    """从章节标题中提取章节序号。"""
    # 匹配 "第X章" 中的 X
    m = re.search(r"第([一二三四五六七八九十百千万零〇两\d]+)[章回节卷篇]", title)
    if m:
        num_str = m.group(1)
        if num_str.isdigit():
            return int(num_str)
        return _cn_to_int(num_str)
    # 匹配 "Chapter X"
    m = re.search(r"[Cc]hapter\s+(\d+)", title)
    if m:
        return int(m.group(1))
    # 匹配纯数字开头
    m = re.match(r"^\s*(\d{1,4})[.、．)\s]", title)
    if m:
        return int(m.group(1))
    return None


def split_chapters(text: str, min_chapter_chars: int = 100) -> SplitResult:
    """将长文本按章节标记切分。

    Args:
        text: 原始文本。
        min_chapter_chars: 每章最少字数，低于此值的章节会被合并到前一章。

    Returns:
        SplitResult 包含切分后的章节列表。
    """
    result = SplitResult(total_chars=len(text))

    if not text or len(text) < min_chapter_chars:
        result.chapters = [ChapterSegment(
            number=1, title="全文", content=text, raw=text,
        )]
        result.split_method = "single"
        result.success = True
        return result

    # 尝试每种切分模式
    for pattern in _CHAPTER_PATTERNS:
        matches = list(pattern.finditer(text))
        if len(matches) < 2:
            continue  # 至少需要匹配到 2 个章节标记

        chapters = []
        for i, match in enumerate(matches):
            title = match.group(1).strip()
            start = match.end()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            content = text[start:end].strip()

            # 提取章节序号
            number = _extract_chapter_number(title)
            if number is None:
                number = i + 1

            chapters.append(ChapterSegment(
                number=number,
                title=title,
                content=content,
                raw=text[match.start():end],
            ))

        # 过滤太短的章节（可能是误匹配）
        filtered = [ch for ch in chapters if ch.char_count >= min_chapter_chars]

        if len(filtered) >= 2:
            # 重新编号（确保连续）
            for idx, ch in enumerate(filtered, 1):
                ch.number = idx
            result.chapters = filtered
            result.split_method = pattern.pattern[:30]
            result.success = True
            return result

    # 所有模式都匹配不到 → 尝试按固定字数切分
    result = _split_by_length(text, target_chars=3000)
    return result


def _split_by_length(text: str, target_chars: int = 3000) -> SplitResult:
    """按固定字数切分（兜底方案）。"""
    result = SplitResult(total_chars=len(text))

    # 尝试在段落边界切分
    paragraphs = re.split(r"\n\s*\n", text)
    chapters = []
    current = ""
    current_title = ""

    for para in paragraphs:
        if len(current) + len(para) > target_chars and current:
            chapters.append(ChapterSegment(
                number=len(chapters) + 1,
                title=current_title or f"第{len(chapters) + 1}段",
                content=current.strip(),
                raw=current,
            ))
            current = para
            current_title = para[:30].replace("\n", " ")
        else:
            if not current:
                current_title = para[:30].replace("\n", " ")
            current += "\n\n" + para if current else para

    if current.strip():
        chapters.append(ChapterSegment(
            number=len(chapters) + 1,
            title=current_title or f"第{len(chapters) + 1}段",
            content=current.strip(),
            raw=current,
        ))

    result.chapters = chapters
    result.split_method = "length"
    result.success = len(chapters) >= 2
    return result


def split_chapters_preview(text: str, max_chapters: int = 5) -> SplitResult:
    """快速预览切分（只返回前 N 章），用于大文本的快速确认。"""
    full = split_chapters(text)
    if len(full.chapters) > max_chapters:
        full.chapters = full.chapters[:max_chapters]
    return full
