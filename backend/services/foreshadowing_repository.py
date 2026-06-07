"""ForeshadowingRepository - Single source of truth for foreshadowing data.

This module handles only data persistence. No business logic, no state transitions.
All foreshadowing data reads and writes go through this repository.
"""
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any


class ForeshadowingRepository:
    """Repository for foreshadowing data persistence.

    Responsibilities:
    - Load/save foreshadowing.json
    - CRUD operations on foreshadowing items
    - Query methods (get_open, get_resolved, get_stale)

    Does NOT handle:
    - State transitions (use ForeshadowingLifecycleManager)
    - Matching logic (use ForeshadowingMatcher)
    - Context building (use ForeshadowingContextBuilder)
    """

    def __init__(
        self,
        filepath: Path,
        storage: object | None = None,
        workspace: str = "",
        novel_title: str = "",
    ):
        """Initialize repository from a JSON file.

        Args:
            filepath: Path to foreshadowing.json file
            storage: Optional StorageDriver instance. When set, uses StorageDriver for persistence.
            workspace: Workspace identifier (for StorageDriver).
            novel_title: Novel title (for StorageDriver).
        """
        self._path = filepath
        self._storage = storage
        self._workspace = workspace
        self._novel_title = novel_title
        self._items: dict[str, dict] = {}
        self._load()

    def _load(self) -> None:
        """Load items from disk. Handles missing or corrupted files gracefully."""
        if self._storage is not None:
            data = self._storage.load("foreshadowing", self._workspace, self._novel_title)
            if data is None:
                self._items = {}
                return
            items = data.get("items", [])
            self._items = {item["id"]: item for item in items if "id" in item}
            return

        if not self._path.exists():
            self._items = {}
            return

        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            items = data.get("items", [])
            self._items = {item["id"]: item for item in items if "id" in item}
        except (json.JSONDecodeError, KeyError):
            self._items = {}

    def save(self) -> None:
        """Persist current state to disk atomically."""
        data = {
            "version": 3,
            "items": list(self._items.values())
        }

        if self._storage is not None:
            self._storage.save("foreshadowing", data, self._workspace, self._novel_title)
            return

        tmp_path = self._path.with_suffix(".json.tmp")
        tmp_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2, default=str),
            encoding="utf-8"
        )
        tmp_path.replace(self._path)

    def _generate_id(self) -> str:
        """Generate a unique foreshadowing ID."""
        return f"F{uuid.uuid4().hex[:8].upper()}"

    def get_all(self) -> list[dict]:
        """Return all foreshadowing items."""
        return list(self._items.values())

    def get_by_id(self, fs_id: str) -> dict | None:
        """Return a foreshadowing item by ID, or None if not found."""
        return self._items.get(fs_id)

    def get_open(self) -> list[dict]:
        """Return items with status open, hinted, or partial."""
        return [
            item for item in self._items.values()
            if item.get("status") in ("open", "hinted", "partial")
        ]

    def get_resolved(self) -> list[dict]:
        """Return items with status resolved."""
        return [
            item for item in self._items.values()
            if item.get("status") == "resolved"
        ]

    def get_stale(
        self,
        current_chapter: int,
        stale_threshold: int = 30,
    ) -> list[dict]:
        """Return items not mentioned for stale_threshold chapters.

        Args:
            current_chapter: Current chapter number
            stale_threshold: Number of chapters without mention to consider stale

        Returns:
            List of stale foreshadowing items
        """
        stale_items = []
        for item in self._items.values():
            if item.get("status") not in ("open", "hinted", "partial"):
                continue
            last_mentioned = item.get("last_mentioned", item.get("planted_chapter", 0))
            if current_chapter - last_mentioned >= stale_threshold:
                stale_items.append(item)
        return stale_items

    def add(self, data: dict[str, Any]) -> dict:
        """Add a new foreshadowing item.

        Args:
            data: Foreshadowing data (must include content, planted_chapter, status)

        Returns:
            The created item with generated id and timestamps
        """
        now = datetime.now().isoformat()
        item = {
            "id": self._generate_id(),
            "content": data.get("content", ""),
            "planted_chapter": data.get("planted_chapter", 0),
            "planted_text": data.get("planted_text", ""),
            "status": data.get("status", "open"),
            "type": data.get("type", "mystery"),
            "scale": data.get("scale", "medium"),
            "progress": data.get("progress", 0),
            "mention_count": data.get("mention_count", 1),
            "last_mentioned": data.get("last_mentioned", data.get("planted_chapter", 0)),
            "target_volume": data.get("target_volume"),
            "target_arc": data.get("target_arc"),
            "target_milestone": data.get("target_milestone"),
            "target_chapter_hint": data.get("target_chapter_hint"),
            "recommend_reason": data.get("recommend_reason", ""),
            "related_characters": data.get("related_characters", []),
            "resolved_chapter": data.get("resolved_chapter"),
            "resolution_reason": data.get("resolution_reason"),
            "priority": data.get("priority", "medium"),
            "source": data.get("source", "ai_detected"),
            "notes": data.get("notes", ""),
            "version": 1,
            "created_at": now,
            "updated_at": now,
        }
        self._items[item["id"]] = item
        self.save()
        return item

    def update(self, fs_id: str, updates: dict[str, Any]) -> dict | None:
        """Update an existing foreshadowing item.

        Args:
            fs_id: Foreshadowing ID
            updates: Fields to update

        Returns:
            Updated item, or None if not found
        """
        item = self._items.get(fs_id)
        if item is None:
            return None

        # Whitelist of allowed update fields
        allowed_fields = {
            "content", "planted_text", "status", "type", "scale",
            "progress", "mention_count", "last_mentioned",
            "target_volume", "target_arc", "target_milestone", "target_chapter_hint",
            "recommend_reason", "related_characters",
            "resolved_chapter", "resolution_reason",
            "priority", "source", "notes",
        }

        for key, value in updates.items():
            if key in allowed_fields:
                item[key] = value

        item["version"] = item.get("version", 1) + 1
        item["updated_at"] = datetime.now().isoformat()

        self._items[fs_id] = item
        self.save()
        return item

    def delete(self, fs_id: str) -> bool:
        """Delete a foreshadowing item.

        Args:
            fs_id: Foreshadowing ID

        Returns:
            True if deleted, False if not found
        """
        if fs_id not in self._items:
            return False

        del self._items[fs_id]
        self.save()
        return True
