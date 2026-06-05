from __future__ import annotations

"""语义检索引擎 — 基于向量数据库的章节语义搜索。

用于超长篇小说（500+ 章）的上下文增强，检索与当前章节语义最相关的历史片段。
"""

import logging
from typing import Any

logger = logging.getLogger(__name__)


class SemanticSearchEngine:
    """语义检索引擎 — 基于 ChromaDB 的章节向量检索。

    功能：
    - 将章节正文做 embedding 存入向量数据库
    - 根据查询文本检索语义最相关的历史章节片段
    - 支持增量索引（新章节完成后自动添加）

    依赖：
    - chromadb: 轻量级向量数据库，本地运行
    - sentence-transformers: 用于生成 embedding（可选，ChromaDB 内置默认 embedding）
    """

    def __init__(
        self,
        collection_name: str = "novel_chapters",
        persist_directory: str | None = None,
    ):
        """初始化语义检索引擎。

        Args:
            collection_name: ChromaDB 集合名称
            persist_directory: 持久化目录，None 则使用内存模式
        """
        self._collection_name = collection_name
        self._persist_directory = persist_directory
        self._client = None
        self._collection = None
        self._initialized = False

    def _ensure_initialized(self) -> bool:
        """确保 ChromaDB 客户端和集合已初始化。

        Returns:
            初始化是否成功
        """
        if self._initialized:
            return True

        try:
            import chromadb

            if self._persist_directory:
                self._client = chromadb.PersistentClient(path=self._persist_directory)
            else:
                self._client = chromadb.Client()

            self._collection = self._client.get_or_create_collection(
                name=self._collection_name,
                metadata={"hnsw:space": "cosine"},
            )
            self._initialized = True
            logger.info(
                "ChromaDB 初始化成功: collection=%s, persist=%s",
                self._collection_name,
                self._persist_directory,
            )
            return True

        except ImportError:
            logger.warning("chromadb 未安装，语义检索功能不可用。请运行: pip install chromadb")
            return False
        except Exception as e:
            logger.error("ChromaDB 初始化失败: %s", e)
            return False

    def index_chapter(
        self,
        chapter_number: int,
        content: str,
        metadata: dict[str, Any] | None = None,
    ) -> bool:
        """将章节正文索引到向量数据库。

        Args:
            chapter_number: 章节号
            content: 章节正文
            metadata: 额外元数据（如 title, volume, arc）

        Returns:
            是否成功索引
        """
        if not self._ensure_initialized():
            return False

        if not content or not content.strip():
            return False

        try:
            # 截取前 2000 字作为索引内容（避免过长影响检索质量）
            index_content = content[:2000]

            doc_id = f"chapter_{chapter_number}"
            meta = {
                "chapter_number": chapter_number,
                "content_length": len(content),
                **(metadata or {}),
            }

            self._collection.upsert(
                ids=[doc_id],
                documents=[index_content],
                metadatas=[meta],
            )

            logger.debug("已索引第 %d 章（%d 字）", chapter_number, len(content))
            return True

        except Exception as e:
            logger.error("索引第 %d 章失败: %s", chapter_number, e)
            return False

    def search_relevant(
        self,
        query: str,
        top_k: int = 3,
        exclude_chapters: list[int] | None = None,
    ) -> list[dict[str, Any]]:
        """检索与查询语义最相关的历史章节片段。

        Args:
            query: 查询文本（通常是当前章节大纲或关键情节）
            top_k: 返回结果数量
            exclude_chapters: 排除的章节号列表（如最近几章，避免重复注入）

        Returns:
            相关章节片段列表，每项包含:
            - chapter_number: 章节号
            - content: 章节片段
            - similarity: 相似度分数
            - metadata: 额外元数据
        """
        if not self._ensure_initialized():
            return []

        if not query or not query.strip():
            return []

        try:
            # 构建过滤条件
            where = None
            if exclude_chapters:
                # ChromaDB 的 $nin 操作符
                where = {"chapter_number": {"$nin": exclude_chapters}}

            results = self._collection.query(
                query_texts=[query],
                n_results=min(top_k, self._collection.count() or 1),
                where=where,
            )

            if not results or not results["ids"] or not results["ids"][0]:
                return []

            fragments: list[dict[str, Any]] = []
            for i, doc_id in enumerate(results["ids"][0]):
                fragment = {
                    "chapter_number": results["metadatas"][0][i].get("chapter_number", 0),
                    "content": results["documents"][0][i],
                    "similarity": 1 - results["distances"][0][i] if results["distances"] else 0,
                    "metadata": results["metadatas"][0][i],
                }
                fragments.append(fragment)

            logger.debug("语义检索返回 %d 个结果", len(fragments))
            return fragments

        except Exception as e:
            logger.error("语义检索失败: %s", e)
            return []

    def get_indexed_chapters(self) -> list[int]:
        """获取已索引的章节号列表。

        Returns:
            已索引的章节号列表
        """
        if not self._ensure_initialized():
            return []

        try:
            results = self._collection.get()
            if not results or not results["metadatas"]:
                return []

            chapters = [
                meta.get("chapter_number", 0)
                for meta in results["metadatas"]
                if meta.get("chapter_number")
            ]
            return sorted(chapters)

        except Exception as e:
            logger.error("获取已索引章节失败: %s", e)
            return []

    def delete_chapter(self, chapter_number: int) -> bool:
        """删除指定章节的索引。

        Args:
            chapter_number: 章节号

        Returns:
            是否成功删除
        """
        if not self._ensure_initialized():
            return False

        try:
            doc_id = f"chapter_{chapter_number}"
            self._collection.delete(ids=[doc_id])
            logger.debug("已删除第 %d 章索引", chapter_number)
            return True

        except Exception as e:
            logger.error("删除第 %d 章索引失败: %s", chapter_number, e)
            return False

    def clear(self) -> bool:
        """清空所有索引。

        Returns:
            是否成功清空
        """
        if not self._ensure_initialized():
            return False

        try:
            self._client.delete_collection(self._collection_name)
            self._collection = self._client.get_or_create_collection(
                name=self._collection_name,
                metadata={"hnsw:space": "cosine"},
            )
            logger.info("已清空所有索引")
            return True

        except Exception as e:
            logger.error("清空索引失败: %s", e)
            return False

    @property
    def is_available(self) -> bool:
        """检查语义检索引擎是否可用。"""
        return self._ensure_initialized()

    @property
    def count(self) -> int:
        """获取已索引的文档数量。"""
        if not self._ensure_initialized():
            return 0
        return self._collection.count()


def build_smart_context_from_fragments(
    fragments: list[dict[str, Any]],
    max_chars: int = 1500,
) -> str:
    """将语义检索结果构建为 smart_context 提示块。

    Args:
        fragments: 语义检索结果列表
        max_chars: 最大字符数

    Returns:
        格式化的 smart_context 文本
    """
    if not fragments:
        return ""

    lines: list[str] = []
    lines.append("【语义相关历史片段】")
    lines.append("以下是从全书中检索到的与本章内容最相关的历史片段，请参考以保持一致性：")
    lines.append("")

    total_chars = 0
    for fragment in fragments:
        ch_num = fragment.get("chapter_number", 0)
        content = fragment.get("content", "")
        similarity = fragment.get("similarity", 0)

        # 截取片段
        snippet = content[:500]
        if len(content) > 500:
            snippet += "..."

        line = f"[第 {ch_num} 章片段] {snippet}"
        if total_chars + len(line) > max_chars:
            break

        lines.append(line)
        lines.append("")
        total_chars += len(line)

    return "\n".join(lines)
