import json
import uuid
from datetime import datetime
from typing import Optional

from models.database import execute_query, execute_insert, get_connection
from core.logging import get_logger

logger = get_logger(__name__)


class ImprovementEngine:
    """Manages learned patterns from operator edits."""

    async def store_patterns(
        self, patterns: list[dict], source_edit_id: str
    ) -> list[dict]:
        """Store extracted patterns in the database.

        Args:
            patterns: List of pattern dicts with pattern_type, description, instruction.
            source_edit_id: ID of the operator edit that produced these patterns.

        Returns:
            List of stored pattern dicts with assigned IDs.
        """
        stored = []
        for pattern in patterns:
            pattern_id = str(uuid.uuid4())
            now = datetime.utcnow().isoformat()

            existing = await execute_query(
                "SELECT id FROM learned_patterns WHERE instruction = ? AND status != 'deprecated'",
                (pattern.get("instruction", ""),),
            )
            if existing:
                logger.info("duplicate_pattern_skipped", instruction=pattern.get("instruction", "")[:50])
                await execute_insert(
                    """UPDATE learned_patterns
                       SET confidence = MIN(confidence + 0.1, 1.0),
                           updated_at = ?
                       WHERE id = ?""",
                    (now, existing[0]["id"]),
                )
                continue

            await execute_insert(
                """INSERT INTO learned_patterns
                   (id, pattern_type, description, instruction, source_edit_id,
                    confidence, times_applied, times_helpful, status, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    pattern_id,
                    pattern.get("pattern_type", "general"),
                    pattern.get("description", ""),
                    pattern.get("instruction", ""),
                    source_edit_id,
                    0.5,
                    0,
                    0,
                    "active",
                    now,
                    now,
                ),
            )

            stored.append(
                {
                    "id": pattern_id,
                    **pattern,
                    "confidence": 0.5,
                    "status": "active",
                    "created_at": now,
                }
            )
            logger.info("pattern_stored", pattern_id=pattern_id, type=pattern.get("pattern_type"))

        return stored

    async def get_active_patterns(self, limit: int = 15) -> list[dict]:
        """Fetch active patterns ordered by confidence."""
        rows = await execute_query(
            """SELECT * FROM learned_patterns
               WHERE status = 'active'
               ORDER BY confidence DESC, times_helpful DESC
               LIMIT ?""",
            (limit,),
        )
        return [dict(r) for r in rows]

    async def get_all_patterns(self) -> list[dict]:
        """Fetch all patterns."""
        rows = await execute_query(
            "SELECT * FROM learned_patterns ORDER BY created_at DESC"
        )
        return [dict(r) for r in rows]

    async def record_pattern_used(self, pattern_ids: list[str]) -> None:
        """Record that patterns were applied in a draft generation."""
        now = datetime.utcnow().isoformat()
        for pid in pattern_ids:
            await execute_insert(
                """UPDATE learned_patterns
                   SET times_applied = times_applied + 1,
                       updated_at = ?
                   WHERE id = ?""",
                (now, pid),
            )

    async def record_pattern_helpful(self, pattern_ids: list[str]) -> None:
        """Record that patterns were helpful (edit distance reduced)."""
        now = datetime.utcnow().isoformat()
        for pid in pattern_ids:
            await execute_insert(
                """UPDATE learned_patterns
                   SET times_helpful = times_helpful + 1,
                       confidence = MIN(confidence + 0.05, 1.0),
                       updated_at = ?
                   WHERE id = ?""",
                (now, pid),
            )

    async def deprecate_pattern(self, pattern_id: str) -> bool:
        """Deprecate a pattern that is no longer useful."""
        now = datetime.utcnow().isoformat()
        await execute_insert(
            "UPDATE learned_patterns SET status = 'deprecated', updated_at = ? WHERE id = ?",
            (now, pattern_id),
        )
        logger.info("pattern_deprecated", pattern_id=pattern_id)
        return True

    async def get_improvement_metrics(self) -> dict:
        """Compute improvement metrics for the dashboard."""

        edit_rows = await execute_query("SELECT COUNT(*) as cnt FROM operator_edits")
        total_edits = edit_rows[0]["cnt"] if edit_rows else 0

        pattern_rows = await execute_query(
            "SELECT status, COUNT(*) as cnt FROM learned_patterns GROUP BY status"
        )
        pattern_counts = {r["status"]: r["cnt"] for r in pattern_rows}
        total_patterns = sum(pattern_counts.values())
        active_patterns = pattern_counts.get("active", 0)

        cat_rows = await execute_query(
            "SELECT pattern_type, COUNT(*) as cnt FROM learned_patterns GROUP BY pattern_type"
        )
        pattern_categories = {r["pattern_type"]: r["cnt"] for r in cat_rows}

        early_rows = await execute_query(
            "SELECT edit_distance FROM operator_edits ORDER BY created_at ASC LIMIT 5"
        )
        recent_rows = await execute_query(
            "SELECT edit_distance FROM operator_edits ORDER BY created_at DESC LIMIT 5"
        )

        avg_early = (
            sum(r["edit_distance"] for r in early_rows) / len(early_rows)
            if early_rows else 0.0
        )
        avg_recent = (
            sum(r["edit_distance"] for r in recent_rows) / len(recent_rows)
            if recent_rows else 0.0
        )

        improvement = 0.0
        if avg_early > 0:
            improvement = round((1 - avg_recent / avg_early) * 100, 1)

        recent_patterns = await execute_query(
            "SELECT * FROM learned_patterns ORDER BY created_at DESC LIMIT 5"
        )

        return {
            "total_edits": total_edits,
            "total_patterns": total_patterns,
            "active_patterns": active_patterns,
            "avg_edit_distance_initial": round(avg_early, 1),
            "avg_edit_distance_recent": round(avg_recent, 1),
            "improvement_percentage": max(0.0, improvement),
            "pattern_categories": pattern_categories,
            "recent_patterns": [dict(r) for r in recent_patterns],
        }


_engine = ImprovementEngine()


async def store_patterns(patterns: list[dict], source_edit_id: str) -> list[dict]:
    return await _engine.store_patterns(patterns, source_edit_id)


async def get_active_patterns(limit: int = 15) -> list[dict]:
    return await _engine.get_active_patterns(limit)


async def get_all_patterns() -> list[dict]:
    return await _engine.get_all_patterns()


async def record_pattern_used(pattern_ids: list[str]) -> None:
    await _engine.record_pattern_used(pattern_ids)


async def deprecate_pattern(pattern_id: str) -> bool:
    return await _engine.deprecate_pattern(pattern_id)


async def get_improvement_metrics() -> dict:
    return await _engine.get_improvement_metrics()
