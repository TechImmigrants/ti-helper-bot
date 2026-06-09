"""Supabase data-access layer for member tracking and moderation logs.

The bot must stay runnable without a database (local development, CI, and the
existing test suite all run without Supabase credentials). When Supabase is not
configured — or a query fails — these helpers fall back to an in-memory warning
counter so moderation still escalates within a single process. Persistence
across restarts only applies when Supabase is configured.

Supabase's client is synchronous, so the blocking calls are dispatched to a
worker thread via ``asyncio.to_thread`` to avoid stalling the bot's event loop.
"""

from __future__ import annotations

import asyncio
import logging
from functools import lru_cache
from typing import Any

from config import SUPABASE_KEY, SUPABASE_URL

logger = logging.getLogger(__name__)

# Per-process fallback warning counts, used only when Supabase is unavailable.
_warning_fallback: dict[int, int] = {}


@lru_cache(maxsize=1)
def get_client():
    """Return a cached Supabase client, or ``None`` when not configured."""
    if not SUPABASE_URL or not SUPABASE_KEY:
        return None
    try:
        from supabase import create_client

        return create_client(SUPABASE_URL, SUPABASE_KEY)
    except Exception as exc:  # pragma: no cover - network/credential failures
        logger.warning(f"Failed to initialize Supabase client: {exc}")
        return None


def is_enabled() -> bool:
    """Whether a Supabase connection is available."""
    return get_client() is not None


async def get_warning_count(user_id: int) -> int:
    """Return how many violations have been recorded for ``user_id``."""
    client = get_client()
    if client is None:
        return _warning_fallback.get(user_id, 0)

    def _query():
        # count="exact" reports the full match count; limit(1) avoids pulling
        # every matching row back just to read that count.
        return (
            client.table("violations")
            .select("id", count="exact")
            .eq("user_id", user_id)
            .limit(1)
            .execute()
        )

    try:
        resp = await asyncio.to_thread(_query)
        return resp.count or 0
    except Exception as exc:
        logger.warning(f"DB get_warning_count failed for {user_id}: {exc}")
        return _warning_fallback.get(user_id, 0)


async def record_violation(
    user_id: int,
    message_text: str,
    violation_type: str,
    action_taken: str,
) -> None:
    """Log a moderation violation (warn / mute / ban)."""
    client = get_client()
    if client is None:
        _warning_fallback[user_id] = _warning_fallback.get(user_id, 0) + 1
        return

    def _insert():
        client.table("violations").insert(
            {
                "user_id": user_id,
                "message_text": message_text,
                "violation_type": violation_type,
                "action_taken": action_taken,
            }
        ).execute()

    try:
        await asyncio.to_thread(_insert)
    except Exception as exc:
        logger.warning(f"DB record_violation failed for {user_id}: {exc}")
        _warning_fallback[user_id] = _warning_fallback.get(user_id, 0) + 1


async def get_violations(user_id: int, limit: int = 50) -> list[dict[str, Any]]:
    """Return recorded violations for ``user_id``, most recent first."""
    client = get_client()
    if client is None:
        return []

    def _query():
        return (
            client.table("violations")
            .select("*")
            .eq("user_id", user_id)
            .order("timestamp", desc=True)
            .limit(limit)
            .execute()
        )

    try:
        resp = await asyncio.to_thread(_query)
        return resp.data or []
    except Exception as exc:
        logger.warning(f"DB get_violations failed for {user_id}: {exc}")
        return []


async def record_member(
    user_id: int,
    username: str | None,
    approved_by: str,
    spam_score: float,
) -> None:
    """Upsert a member record after a join request is approved."""
    client = get_client()
    if client is None:
        return

    def _upsert():
        client.table("members").upsert(
            {
                "user_id": user_id,
                "username": username,
                "approved_by": approved_by,
                "spam_score": spam_score,
            }
        ).execute()

    try:
        await asyncio.to_thread(_upsert)
    except Exception as exc:
        logger.warning(f"DB record_member failed for {user_id}: {exc}")


async def record_join_request(
    user_id: int,
    assessment_score: float,
    approved: bool,
    reason: str,
) -> None:
    """Log a join request decision for the audit trail."""
    client = get_client()
    if client is None:
        return

    def _insert():
        client.table("join_requests").insert(
            {
                "user_id": user_id,
                "assessment_score": assessment_score,
                "approved": approved,
                "reason": reason,
            }
        ).execute()

    try:
        await asyncio.to_thread(_insert)
    except Exception as exc:
        logger.warning(f"DB record_join_request failed for {user_id}: {exc}")
