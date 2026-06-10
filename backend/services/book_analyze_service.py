"""整本书分析服务 — 切分章节 → 逐章摘要 → 深度拆解 → 汇总报告。

与 AnalyzeService（片段分析）不同，本服务处理完整书籍文本：
1. 自动切分章节
2. 逐章生成摘要
3. 黄金三章 + 高潮章深度拆解
4. 提取角色档案
5. 分析整体文风
6. 汇总为结构化报告

存储格式见 AnalysisLibrary。
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from engine.llm_client import LLMClient
from utils.chapter_splitter import split_chapters, ChapterSegment, SplitResult

logger = logging.getLogger(__name__)


class BookAnalyzeError(Exception):
    """整本书分析异常。"""


class BookAnalyzeService:
    """整本书分析服务。"""

    def __init__(self) -> None:
        self._llm = LLMClient()

    async def analyze_book(
        self,
        text: str,
        source_title: str = "",
        max_chapters_for_summary: int = 50,
    ) -> dict[str, Any]:
        """分析整本书。

        Args:
            text: 全书文本。
            source_title: 书名。
            max_chapters_for_summary: 最多生成摘要的章节数（防止超长书消耗过多 token）。

        Returns:
            结构化分析结果，可直接存入 AnalysisLibrary。
        """
        # Step 1: 切分章节
        split_result = split_chapters(text, min_chapter_chars=50)
        if not split_result.success:
            raise BookAnalyzeError("无法识别章节标记，请检查文本格式")

        chapters = split_result.chapters
        total_chapters = len(chapters)
        logger.info("切分完成: %d 章, %d 字", total_chapters, split_result.total_chars)

        # Step 2: 逐章摘要（并行，最多 max_chapters_for_summary 章）
        chapters_to_summarize = chapters[:max_chapters_for_summary]
        chapter_summaries = await self._batch_summarize_chapters(chapters_to_summarize)
        logger.info("逐章摘要完成: %d 章", len(chapter_summaries))

        # Step 3: 识别关键章节（黄金三章 + 最后一章 + 中间高潮章）
        key_chapter_indices = self._identify_key_chapters(chapters)
        key_chapters = await self._batch_deep_analyze(
            [chapters[i] for i in key_chapter_indices if i < len(chapters)]
        )
        logger.info("关键章节深度分析完成: %d 章", len(key_chapters))

        # Step 4: 提取角色档案
        characters = await self._extract_characters(chapters[:20], source_title)
        logger.info("角色提取完成: %d 个", len(characters))

        # Step 5: 分析整体文风
        writing_style = await self._analyze_writing_style(chapters[:10], source_title)
        logger.info("文风分析完成")

        # Step 6: 分析钩子技法
        hook_techniques = await self._analyze_hooks(chapters[:10], source_title)
        logger.info("钩子分析完成: %d 个", len(hook_techniques))

        # Step 7: 分析情绪曲线
        emotional_curve = await self._analyze_emotional_curve(chapters[:20], source_title)
        logger.info("情绪曲线分析完成: %d 点", len(emotional_curve))

        # Step 8: 汇总报告
        summary = await self._generate_book_summary(
            source_title, total_chapters, split_result.total_chars,
            chapter_summaries[:5], characters[:5], writing_style,
        )

        return {
            "source_title": source_title,
            "total_chapters": total_chapters,
            "total_chars": split_result.total_chars,
            "split_method": split_result.split_method,
            "summary": summary,
            "chapter_summaries": chapter_summaries,
            "key_chapters": key_chapters,
            "characters": characters,
            "writing_style": writing_style,
            "hook_techniques": hook_techniques,
            "emotional_curve": emotional_curve,
            "genre_tags": self._guess_genre_tags(writing_style, characters),
        }

    # ── 逐章摘要 ──────────────────────────────────────────

    async def _batch_summarize_chapters(
        self, chapters: list[ChapterSegment], batch_size: int = 5,
    ) -> list[dict[str, Any]]:
        """批量生成章节摘要（并行处理）。"""
        results: list[dict[str, Any]] = []

        for i in range(0, len(chapters), batch_size):
            batch = chapters[i : i + batch_size]
            tasks = [self._summarize_one_chapter(ch) for ch in batch]
            batch_results = await asyncio.gather(*tasks, return_exceptions=True)

            for ch, result in zip(batch, batch_results):
                if isinstance(result, Exception):
                    logger.warning("第%d章摘要失败: %s", ch.number, result)
                    results.append({
                        "chapter": ch.number,
                        "title": ch.title,
                        "summary": "",
                        "char_count": ch.char_count,
                    })
                else:
                    results.append(result)

        return results

    async def _summarize_one_chapter(self, ch: ChapterSegment) -> dict[str, Any]:
        """生成单章摘要。"""
        content = ch.content[:3000]  # 截取前3000字
        prompt = (
            f"请为以下章节生成一段 100-200 字的剧情摘要，涵盖关键事件、角色行为、状态变化。\n\n"
            f"【第{ch.number}章：{ch.title}】\n{content}\n\n"
            f"直接输出摘要文本，不要输出 JSON 或标题。"
        )
        try:
            summary, _ = await self._llm.generate(prompt=prompt, system_prompt="你是一个小说编辑。")
            return {
                "chapter": ch.number,
                "title": ch.title,
                "summary": summary.strip(),
                "char_count": ch.char_count,
            }
        except Exception as exc:
            logger.warning("第%d章摘要生成失败: %s", ch.number, exc)
            return {
                "chapter": ch.number,
                "title": ch.title,
                "summary": "",
                "char_count": ch.char_count,
            }

    # ── 关键章节识别 ──────────────────────────────────────────

    def _identify_key_chapters(self, chapters: list[ChapterSegment]) -> list[int]:
        """识别关键章节索引：黄金三章 + 最后一章 + 中间高潮。"""
        indices: list[int] = []
        total = len(chapters)

        # 黄金三章（前3章）
        for i in range(min(3, total)):
            indices.append(i)

        # 最后一章
        if total > 3:
            indices.append(total - 1)

        # 中间高潮（大约在 60-70% 位置）
        if total > 10:
            climax_idx = int(total * 0.65)
            indices.append(climax_idx)

        return sorted(set(indices))

    # ── 关键章节深度分析 ──────────────────────────────────────────

    async def _batch_deep_analyze(
        self, chapters: list[ChapterSegment],
    ) -> list[dict[str, Any]]:
        """深度分析关键章节。"""
        results = []
        for ch in chapters:
            result = await self._deep_analyze_chapter(ch)
            results.append(result)
        return results

    async def _deep_analyze_chapter(self, ch: ChapterSegment) -> dict[str, Any]:
        """深度分析单章。"""
        content = ch.content[:4000]
        prompt = (
            f"请对以下章节进行深度分析，输出 JSON。\n\n"
            f"【第{ch.number}章：{ch.title}】\n{content}\n\n"
            f'{{"chapter": {ch.number}, "title": "{ch.title}", '
            f'"hook_type": "本章使用的钩子类型（如：悬念钩/危机钩/反转钩/情感钩）", '
            f'"hook_example": "钩子原文片段（前30字）", '
            f'"tension_level": "张力等级1-5", '
            f'"key_events": ["事件1", "事件2"], '
            f'"emotional_arc": "情绪走向（如：紧张→释放→悬念）", '
            f'"writing_highlights": "本章写作亮点"}}'
        )
        try:
            raw, _ = await self._llm.generate(
                prompt=prompt,
                system_prompt="你是一个资深网文编辑。输出合法 JSON。",
            )
            from utils.json_extractor import parse_llm_json
            return parse_llm_json(raw, f"deep_analyze_ch{ch.number}")
        except Exception as exc:
            logger.warning("第%d章深度分析失败: %s", ch.number, exc)
            return {
                "chapter": ch.number,
                "title": ch.title,
                "hook_type": "未知",
                "tension_level": 3,
                "key_events": [],
            }

    # ── 角色提取 ──────────────────────────────────────────

    async def _extract_characters(
        self, chapters: list[ChapterSegment], source_title: str,
    ) -> list[dict[str, Any]]:
        """从前 N 章提取角色档案。"""
        sample = "\n\n".join(
            f"【第{ch.number}章】\n{ch.content[:1000]}" for ch in chapters[:10]
        )
        prompt = (
            f"请从以下《{source_title}》的章节中提取所有主要角色，输出 JSON 数组。\n\n"
            f"{sample[:8000]}\n\n"
            f'每个角色包含：{{"name": "姓名", "role": "主角/配角/反派", '
            f'"personality": "性格特点", "abilities": "核心能力", '
            f'"first_appearance": "首次出场章节号"}}\n'
            f"输出 JSON 数组，不要输出其他文字。"
        )
        try:
            raw, _ = await self._llm.generate(
                prompt=prompt,
                system_prompt="你是一个小说角色分析师。输出合法 JSON 数组。",
            )
            from utils.json_extractor import parse_llm_json
            result = parse_llm_json(raw, "extract_characters")
            return result if isinstance(result, list) else []
        except Exception as exc:
            logger.warning("角色提取失败: %s", exc)
            return []

    # ── 文风分析 ──────────────────────────────────────────

    async def _analyze_writing_style(
        self, chapters: list[ChapterSegment], source_title: str,
    ) -> dict[str, Any]:
        """分析整体文风。"""
        sample = "\n\n".join(
            f"【第{ch.number}章】\n{ch.content[:800]}" for ch in chapters[:5]
        )
        prompt = (
            f"请分析《{source_title}》的写作风格，输出 JSON。\n\n"
            f"样本章节：\n{sample[:5000]}\n\n"
            f'{{"sentence_len": "短句/中等/长句", '
            f'"dialog_ratio": "对话占比（如40%）", '
            f'"description_density": "描写密度（高/中/低）", '
            f'"pacing": "节奏特点", '
            f'"writing_style": "文风特点（如：短句密集、心理描写细腻、口语化）", '
            f'"characteristics": "行文特点（如：对话推动剧情、环境描写简洁）"}}'
        )
        try:
            raw, _ = await self._llm.generate(
                prompt=prompt,
                system_prompt="你是一个文学风格分析师。输出合法 JSON。",
            )
            from utils.json_extractor import parse_llm_json
            return parse_llm_json(raw, "writing_style")
        except Exception as exc:
            logger.warning("文风分析失败: %s", exc)
            return {}

    # ── 钩子分析 ──────────────────────────────────────────

    async def _analyze_hooks(
        self, chapters: list[ChapterSegment], source_title: str,
    ) -> list[dict[str, Any]]:
        """分析钩子技法。"""
        endings = "\n\n".join(
            f"【第{ch.number}章结尾】\n{ch.content[-300:]}" for ch in chapters[:8]
        )
        prompt = (
            f"请分析《{source_title}》前几章的章尾钩子技法，输出 JSON 数组。\n\n"
            f"章尾文本：\n{endings}\n\n"
            f'每个钩子：{{"name": "技法名", "description": "说明", '
            f'"example": "原文前30字", "hook_type": "chapter_end", '
            f'"chapter": "所在章节号"}}\n'
            f"输出 JSON 数组。"
        )
        try:
            raw, _ = await self._llm.generate(
                prompt=prompt,
                system_prompt="你是一个网文钩子技法分析师。输出合法 JSON 数组。",
            )
            from utils.json_extractor import parse_llm_json
            result = parse_llm_json(raw, "analyze_hooks")
            return result if isinstance(result, list) else []
        except Exception as exc:
            logger.warning("钩子分析失败: %s", exc)
            return []

    # ── 情绪曲线 ──────────────────────────────────────────

    async def _analyze_emotional_curve(
        self, chapters: list[ChapterSegment], source_title: str,
    ) -> list[dict[str, Any]]:
        """分析情绪曲线。"""
        summaries_text = "\n".join(
            f"第{ch.number}章《{ch.title}》：{ch.content[:200]}" for ch in chapters[:15]
        )
        prompt = (
            f"请根据以下《{source_title}》的章节概要，为每章标注情绪，输出 JSON 数组。\n\n"
            f"{summaries_text}\n\n"
            f'每个点：{{"chapter": 章节号, "emotion": "情绪标签", '
            f'"score": -10到+10的浮点数, "description": "简短描述"}}\n'
            f"输出 JSON 数组。"
        )
        try:
            raw, _ = await self._llm.generate(
                prompt=prompt,
                system_prompt="你是一个情绪分析师。输出合法 JSON 数组。",
            )
            from utils.json_extractor import parse_llm_json
            result = parse_llm_json(raw, "emotional_curve")
            return result if isinstance(result, list) else []
        except Exception as exc:
            logger.warning("情绪曲线分析失败: %s", exc)
            return []

    # ── 全书摘要 ──────────────────────────────────────────

    async def _generate_book_summary(
        self,
        title: str,
        total_chapters: int,
        total_chars: int,
        chapter_summaries: list[dict],
        characters: list[dict],
        writing_style: dict,
    ) -> str:
        """生成全书级摘要。"""
        summaries_text = "\n".join(
            f"- 第{s['chapter']}章《{s.get('title', '')}》：{s.get('summary', '')[:100]}"
            for s in chapter_summaries[:5]
            if s.get("summary")
        )
        chars_text = "、".join(c.get("name", "") for c in characters[:5] if c.get("name"))
        style_text = writing_style.get("writing_style", "")

        prompt = (
            f"请为《{title}》生成一段 200-400 字的全书摘要。\n\n"
            f"基本信息：共 {total_chapters} 章，{total_chars} 字\n"
            f"主要角色：{chars_text}\n"
            f"文风特点：{style_text}\n"
            f"前几章概要：\n{summaries_text}\n\n"
            f"直接输出摘要文本，不要输出 JSON。"
        )
        try:
            summary, _ = await self._llm.generate(
                prompt=prompt,
                system_prompt="你是一个小说编辑。输出简洁的全书摘要。",
            )
            return summary.strip()
        except Exception as exc:
            logger.warning("全书摘要生成失败: %s", exc)
            return ""

    # ── 题材标签猜测 ──────────────────────────────────────────

    def _guess_genre_tags(
        self, writing_style: dict, characters: list[dict],
    ) -> list[str]:
        """基于分析结果猜测题材标签。"""
        tags: list[str] = []
        style_text = writing_style.get("writing_style", "") + writing_style.get("pacing", "")

        # 简单关键词匹配
        genre_keywords = {
            "玄幻": ["修炼", "灵力", "境界", "仙", "道", "丹"],
            "都市": ["都市", "公司", "总裁", "职场", "都市"],
            "言情": ["爱情", "虐", "甜", "宠", "婚姻"],
            "悬疑": ["推理", "真相", "线索", "凶手", "谜"],
            "系统": ["系统", "面板", "任务", "属性", "升级"],
            "重生": ["重生", "前世", "记忆", "回来"],
            "穿越": ["穿越", "异世界", "转生", "来到"],
        }

        all_text = style_text + " ".join(
            c.get("personality", "") + c.get("abilities", "") for c in characters
        )

        for genre, keywords in genre_keywords.items():
            if any(kw in all_text for kw in keywords):
                tags.append(genre)

        return tags[:3] if tags else ["通用"]
