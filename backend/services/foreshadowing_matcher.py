"""ForeshadowingMatcher - Three-dimensional matching for foreshadowing deduplication.

This module handles matching new foreshadowing against existing ones.
It does NOT modify any state - only calculates similarity scores.

Matching dimensions:
- Keyword matching (40%): jieba segmentation + keyword overlap
- Character matching (30%): shared character names
- Entity matching (30%): shared locations, items, factions

Future: semantic_score() method stub for embedding-based matching.
"""
import re
from typing import Any

try:
    import jieba
    import jieba.analyse
    HAS_JIEBA = True
except ImportError:
    HAS_JIEBA = False


class ForeshadowingMatcher:
    """Three-dimensional foreshadowing matcher.

    Responsibilities:
    - Calculate similarity between two foreshadowing descriptions
    - Find best match from a list of candidates
    - Extract keywords and entities from text

    Does NOT handle:
    - State transitions
    - Data persistence
    - Context building
    """

    # Weights for scoring dimensions
    KEYWORD_WEIGHT = 0.4
    CHARACTER_WEIGHT = 0.3
    ENTITY_WEIGHT = 0.3

    def __init__(self):
        """Initialize the matcher."""
        if not HAS_JIEBA:
            # Fallback: simple character-based matching
            pass

    def extract_keywords(self, text: str, topk: int = 10) -> list[str]:
        """Extract keywords from text using jieba.

        Args:
            text: Input text
            topk: Maximum number of keywords to return

        Returns:
            List of keywords sorted by importance
        """
        if not text:
            return []

        if HAS_JIEBA:
            # Use jieba's TF-IDF extraction
            keywords = jieba.analyse.extract_tags(text, topK=topk, withWeight=False)
            return [kw for kw in keywords if len(kw) > 1]  # Filter single chars
        else:
            # Fallback: simple 2-gram extraction
            return self._simple_ngrams(text, n=2)

    def _simple_ngrams(self, text: str, n: int = 2) -> list[str]:
        """Simple n-gram extraction fallback when jieba is not available."""
        # Remove punctuation and whitespace
        cleaned = re.sub(r'[^\w]', '', text)
        if len(cleaned) < n:
            return [cleaned] if cleaned else []
        return [cleaned[i:i+n] for i in range(len(cleaned) - n + 1)]

    def extract_entities(self, text: str) -> dict[str, list[str]]:
        """Extract entities (locations, items, factions) from text.

        Simple pattern-based extraction. Can be enhanced with NER later.

        Returns:
            Dict with entity types as keys and lists of entities as values.
        """
        entities = {
            "locations": [],
            "items": [],
            "factions": [],
        }

        # Location patterns (Chinese place names often end with these)
        location_patterns = [
            r'[一-龥]+(?:塔|殿|府|城|山|谷|洞|岛|海|湖|河)',
            r'(?:黑|白|红|蓝|绿|金|银|紫)[一-龥]+(?:塔|殿|府|城|山|谷)',
        ]
        for pattern in location_patterns:
            matches = re.findall(pattern, text)
            entities["locations"].extend(matches)

        # Item patterns
        item_patterns = [
            r'[一-龥]+(?:珠|剑|刀|印|镜|鼎|符|令|诀|典)',
            r'(?:神秘|远古|上古|混沌|太古)[一-龥]+(?:珠|剑|刀|印|镜|鼎)',
        ]
        for pattern in item_patterns:
            matches = re.findall(pattern, text)
            entities["items"].extend(matches)

        # Faction patterns
        faction_patterns = [
            r'[一-龥]+(?:宗|门|派|教|盟|会|殿)',
            r'(?:天|地|玄|黄)[一-龥]+(?:宗|门|派)',
        ]
        for pattern in faction_patterns:
            matches = re.findall(pattern, text)
            entities["factions"].extend(matches)

        # Deduplicate
        for key in entities:
            entities[key] = list(set(entities[key]))

        return entities

    def calculate_keyword_score(self, text1: str, text2: str) -> float:
        """Calculate keyword-based similarity score.

        Uses jieba segmentation to extract keywords, then computes Jaccard similarity.

        Args:
            text1: First text
            text2: Second text

        Returns:
            Score between 0.0 and 1.0
        """
        keywords1 = set(self.extract_keywords(text1))
        keywords2 = set(self.extract_keywords(text2))

        if not keywords1 and not keywords2:
            return 0.0
        if not keywords1 or not keywords2:
            return 0.0

        intersection = len(keywords1 & keywords2)
        union = len(keywords1 | keywords2)

        return intersection / union if union > 0 else 0.0

    def calculate_character_score(
        self,
        characters1: list[str],
        characters2: list[str]
    ) -> float:
        """Calculate character-based similarity score.

        Args:
            characters1: Characters from first foreshadowing
            characters2: Characters from second foreshadowing

        Returns:
            Score between 0.0 and 1.0
        """
        if not characters1 and not characters2:
            return 0.0
        if not characters1 or not characters2:
            return 0.0

        set1 = set(characters1)
        set2 = set(characters2)

        intersection = len(set1 & set2)
        union = len(set1 | set2)

        return intersection / union if union > 0 else 0.0

    def calculate_entity_score(self, text1: str, text2: str) -> float:
        """Calculate entity-based similarity score.

        Extracts entities (locations, items, factions) and computes overlap.

        Args:
            text1: First text
            text2: Second text

        Returns:
            Score between 0.0 and 1.0
        """
        entities1 = self.extract_entities(text1)
        entities2 = self.extract_entities(text2)

        # Flatten all entities into sets
        all_entities1 = set()
        all_entities2 = set()
        for key in entities1:
            all_entities1.update(entities1[key])
        for key in entities2:
            all_entities2.update(entities2[key])

        if not all_entities1 and not all_entities2:
            return 0.0
        if not all_entities1 or not all_entities2:
            return 0.0

        intersection = len(all_entities1 & all_entities2)
        union = len(all_entities1 | all_entities2)

        return intersection / union if union > 0 else 0.0

    def semantic_score(self, text1: str, text2: str) -> float:
        """Placeholder for future embedding-based semantic similarity.

        Currently returns 0.0. Will be replaced with actual embedding
        similarity in Phase 2.

        Args:
            text1: First text
            text2: Second text

        Returns:
            Placeholder score (0.0)
        """
        # TODO: Phase 2 - implement with embedding API
        return 0.0

    def calculate_similarity(
        self,
        text1: str,
        text2: str,
        characters1: list[str] | None = None,
        characters2: list[str] | None = None,
    ) -> dict[str, float]:
        """Calculate three-dimensional similarity between two foreshadowing descriptions.

        Args:
            text1: First foreshadowing description
            text2: Second foreshadowing description
            characters1: Characters from first foreshadowing (optional)
            characters2: Characters from second foreshadowing (optional)

        Returns:
            Dict with scores:
            - keyword_score: Keyword-based similarity (0.0-1.0)
            - character_score: Character-based similarity (0.0-1.0)
            - entity_score: Entity-based similarity (0.0-1.0)
            - total_score: Weighted combination (0.0-1.0)
        """
        keyword_score = self.calculate_keyword_score(text1, text2)
        character_score = self.calculate_character_score(
            characters1 or [], characters2 or []
        )
        entity_score = self.calculate_entity_score(text1, text2)

        # Weighted combination
        total_score = (
            keyword_score * self.KEYWORD_WEIGHT +
            character_score * self.CHARACTER_WEIGHT +
            entity_score * self.ENTITY_WEIGHT
        )

        return {
            "keyword_score": round(keyword_score, 4),
            "character_score": round(character_score, 4),
            "entity_score": round(entity_score, 4),
            "total_score": round(total_score, 4),
        }

    def find_best_match(
        self,
        description: str,
        candidates: list[dict[str, Any]],
        characters: list[str] | None = None,
        threshold: float = 0.6,
    ) -> dict[str, Any] | None:
        """Find the best matching foreshadowing from a list of candidates.

        Args:
            description: New foreshadowing description to match
            candidates: List of existing foreshadowing items
            characters: Characters from new foreshadowing (optional)
            threshold: Minimum score to consider a match

        Returns:
            Best matching item with scores, or None if no match above threshold
        """
        if not candidates:
            return None

        best_match = None
        best_score = 0.0

        for candidate in candidates:
            candidate_content = candidate.get("content", "")
            candidate_characters = candidate.get("related_characters", [])

            scores = self.calculate_similarity(
                description,
                candidate_content,
                characters1=characters,
                characters2=candidate_characters,
            )

            if scores["total_score"] > threshold and scores["total_score"] > best_score:
                best_score = scores["total_score"]
                best_match = {
                    **candidate,
                    "scores": scores,
                    "total_score": scores["total_score"],
                }

        return best_match
