"""统一存储驱动接口抽象层。

定义 StorageDriver 抽象基类，所有持久化存储驱动必须实现此接口。
当前默认实现为 LocalJsonDriver（本地文件 JSON 读写）。

所有接口方法均需传入 workspace 和 novel_title 参数，用于数据隔离。
目录结构：{storage_root}/{workspace}/{novel_title}/
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class StorageDriver(ABC):
    """存储驱动抽象接口。

    职责：
    - save_draft(data, workspace, novel_title): 持久化整本书的快照
    - load_draft(workspace, novel_title): 从持久化介质中恢复草稿
    - save_ideas(data, workspace, novel_title): 持久化脑洞灵感库
    - load_ideas(workspace, novel_title): 从持久化介质中恢复脑洞列表
    """

    @abstractmethod
    def save_draft(self, data: dict[str, Any], workspace: str = "", novel_title: str = "") -> None:
        """持久化整本书的快照。

        Args:
            data: 完整的草稿数据 dict。
            workspace: 工作区标识（项目名），用于数据隔离。
            novel_title: 小说标题，用于创建子文件夹。
        """
        ...

    @abstractmethod
    def load_draft(self, workspace: str = "", novel_title: str = "") -> dict[str, Any] | None:
        """从持久化介质中恢复草稿。

        Args:
            workspace: 工作区标识（项目名），用于数据隔离。
            novel_title: 小说标题，用于定位子文件夹。

        Returns:
            草稿数据 dict，若不存在则返回 None。
        """
        ...

    @abstractmethod
    def save_ideas(self, data: list[dict[str, Any]], workspace: str = "", novel_title: str = "") -> None:
        """持久化脑洞灵感库。

        Args:
            data: 脑洞列表。
            workspace: 工作区标识（项目名），用于数据隔离。
            novel_title: 小说标题，用于创建子文件夹。
        """
        ...

    @abstractmethod
    def load_ideas(self, workspace: str = "", novel_title: str = "") -> list[dict[str, Any]] | None:
        """从持久化介质中恢复脑洞列表。

        Args:
            workspace: 工作区标识（项目名），用于数据隔离。
            novel_title: 小说标题，用于定位子文件夹。

        Returns:
            脑洞列表，若文件不存在则返回 None。
        """
        ...

    # ── 按章存取（百万字长篇核心） ─────────────────────────

    @abstractmethod
    def save_chapter(self, chapter_number: int, data: dict[str, Any], workspace: str = "", novel_title: str = "") -> None:
        """保存单章正文到独立文件。

        Args:
            chapter_number: 章节序号（从 1 开始）。
            data: 完整章节数据 dict（含 content）。
            workspace: 工作区标识（项目名），用于数据隔离。
            novel_title: 小说标题，用于创建子文件夹。
        """
        ...

    @abstractmethod
    def load_chapter(self, chapter_number: int, workspace: str = "", novel_title: str = "") -> dict[str, Any] | None:
        """加载单章正文。

        Args:
            chapter_number: 章节序号。
            workspace: 工作区标识（项目名），用于数据隔离。
            novel_title: 小说标题，用于定位子文件夹。

        Returns:
            章节数据 dict，若不存在返回 None。
        """
        ...

    @abstractmethod
    def delete_chapter(self, chapter_number: int, workspace: str = "", novel_title: str = "") -> None:
        """删除单章正文文件。

        Args:
            chapter_number: 章节序号。
            workspace: 工作区标识（项目名），用于数据隔离。
            novel_title: 小说标题，用于定位子文件夹。
        """
        ...

    @abstractmethod
    def export_chapter_to_txt(self, chapter_number: int, data: dict[str, Any], workspace: str = "", novel_title: str = "") -> None:
        """手动导出章节为 txt 文件（用户明确请求时调用）。

        Args:
            chapter_number: 章节序号。
            data: 完整章节数据 dict（含 content）。
            workspace: 工作区标识（项目名），用于数据隔离。
            novel_title: 小说标题，用于创建子文件夹。
        """
        ...

    @abstractmethod
    def list_chapters(self, workspace: str = "", novel_title: str = "") -> list[dict[str, Any]]:
        """获取所有章节的元数据列表（不含 content）。

        Args:
            workspace: 工作区标识（项目名），用于数据隔离。
            novel_title: 小说标题，用于定位子文件夹。

        Returns:
            章节元数据 dict 列表，按 chapter_number 排序。
        """
        ...

    # ── 通用键值接口（Registry 系统使用） ──────────────────

    @abstractmethod
    def save(self, key: str, data: Any, workspace: str = "", novel_title: str = "", subdir: str = "registries") -> None:
        """通用键值写入。

        将数据持久化到 {novel_dir}/{subdir}/{key}.json。
        供所有新 Registry 使用，避免每个 Registry 自己管理文件路径。

        Args:
            key: 数据键名（不含扩展名）。
            data: 要存储的数据（dict / list 等可 JSON 序列化的对象）。
            workspace: 工作区标识。
            novel_title: 小说标题。
            subdir: 子目录名，默认 "registries"。
        """
        ...

    @abstractmethod
    def load(self, key: str, workspace: str = "", novel_title: str = "", subdir: str = "registries") -> Any | None:
        """通用键值读取。

        Args:
            key: 数据键名（不含扩展名）。
            workspace: 工作区标识。
            novel_title: 小说标题。
            subdir: 子目录名，默认 "registries"。

        Returns:
            存储的数据，若不存在则返回 None。
        """
        ...

    @abstractmethod
    def delete(self, key: str, workspace: str = "", novel_title: str = "", subdir: str = "registries") -> bool:
        """通用键值删除。

        Args:
            key: 数据键名（不含扩展名）。
            workspace: 工作区标识。
            novel_title: 小说标题。
            subdir: 子目录名，默认 "registries"。

        Returns:
            True 表示成功删除，False 表示文件不存在。
        """
        ...

    @abstractmethod
    def exists(self, key: str, workspace: str = "", novel_title: str = "", subdir: str = "registries") -> bool:
        """检查键值是否存在。

        Args:
            key: 数据键名（不含扩展名）。
            workspace: 工作区标识。
            novel_title: 小说标题。
            subdir: 子目录名，默认 "registries"。

        Returns:
            True 表示存在，False 表示不存在。
        """
        ...

    def resolve_path(self, key: str, workspace: str = "", novel_title: str = "", subdir: str = "registries") -> Path:
        """解析键值对应的文件路径（供调试和迁移使用）。

        Args:
            key: 数据键名。
            workspace: 工作区标识。
            novel_title: 小说标题。
            subdir: 子目录名。

        Returns:
            完整的文件路径。
        """
        raise NotImplementedError("子类必须实现 resolve_path")
