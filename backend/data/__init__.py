"""backend.data — 数据库与物理草稿箱抽象层。

包含：
- StorageDriver: 统一的存储驱动抽象接口
- LocalJsonDriver: 本地 JSON 文件驱动（带 metadata 包裹）
- draft_manager: 草稿箱管理（save/load/delete/exists）
- random_ideas_manager: 脑洞灵感库管理（RandomIdeasManager + 单例工厂）
"""

from data.draft_manager import delete, exists, load, save
from data.local_json_driver import LocalJsonDriver
from data.random_ideas_manager import (
    RandomIdeasManager,
    get_random_ideas_manager,
)
from data.storage_driver import StorageDriver

__all__ = [
    "save",
    "load",
    "delete",
    "exists",
    "StorageDriver",
    "LocalJsonDriver",
    "RandomIdeasManager",
    "get_random_ideas_manager",
]
