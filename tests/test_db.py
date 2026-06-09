"""Tests for the db service fallback behavior (no Supabase configured).

conftest.py runs without SUPABASE_URL / SUPABASE_KEY, so get_client() returns
None and the in-memory fallback path is exercised here.
"""

import pytest

from services import db


@pytest.fixture(autouse=True)
def reset_fallback():
    db._warning_fallback.clear()
    db.get_client.cache_clear()
    yield
    db._warning_fallback.clear()
    db.get_client.cache_clear()


def test_disabled_without_credentials():
    assert db.is_enabled() is False
    assert db.get_client() is None


async def test_warning_count_starts_at_zero():
    assert await db.get_warning_count(123) == 0


async def test_record_violation_increments_fallback_count():
    await db.record_violation(123, "buy crypto now", "matched: crypto", "warn")
    assert await db.get_warning_count(123) == 1

    await db.record_violation(123, "still spamming", "matched: crypto", "mute")
    assert await db.get_warning_count(123) == 2


async def test_warning_counts_are_per_user():
    await db.record_violation(1, "spam", "promo", "warn")
    await db.record_violation(2, "spam", "promo", "warn")
    await db.record_violation(2, "spam", "promo", "mute")

    assert await db.get_warning_count(1) == 1
    assert await db.get_warning_count(2) == 2
    assert await db.get_warning_count(999) == 0


async def test_get_violations_empty_without_db():
    await db.record_violation(5, "spam", "promo", "warn")
    # Violation history requires Supabase; fallback keeps counts only.
    assert await db.get_violations(5) == []


async def test_record_member_and_join_request_are_noops_without_db():
    # Should not raise when Supabase is unavailable.
    await db.record_member(7, "user7", "bot", 0.1)
    await db.record_join_request(7, 0.1, True, "passed checks")
