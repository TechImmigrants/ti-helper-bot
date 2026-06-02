"""Tests for spam_checker.py heuristic scoring (no external API calls)."""

import pytest
from unittest.mock import MagicMock
from services.spam_checker import assess_user, assess_message


def make_user(username="techpro", first_name="Alice", last_name=None, is_bot=False):
    """Build a fake telegram.User with only the attributes spam_checker reads."""
    user = MagicMock()
    user.username = username
    user.first_name = first_name
    user.last_name = last_name
    user.is_bot = is_bot
    return user


# ---------------------------------------------------------------------------
# assess_user – heuristic scoring
# ---------------------------------------------------------------------------


async def test_no_username_raises_score():
    user = make_user(username=None)
    result = await assess_user(user)
    assert result["score"] >= 0.2
    assert "no username" in result["reason"]


async def test_short_first_name_raises_score():
    user = make_user(first_name="A")
    result = await assess_user(user)
    assert result["score"] >= 0.2
    assert "missing/short name" in result["reason"]


async def test_empty_first_name_raises_score():
    user = make_user(first_name="")
    result = await assess_user(user)
    assert result["score"] >= 0.2
    assert "missing/short name" in result["reason"]


async def test_bot_user_gets_very_high_score_and_rejected():
    user = make_user(is_bot=True)
    result = await assess_user(user)
    assert result["score"] >= 0.9
    assert result["approved"] is False
    assert "is a bot" in result["reason"]


async def test_normal_user_is_approved():
    user = make_user(username="alice_dev", first_name="Alice")
    result = await assess_user(user)
    assert result["approved"] is True
    assert result["score"] == 0.0
    assert "welcome_message" in result


async def test_no_username_and_short_name_cumulative_score():
    """Both signals together → 0.4, still approved (below 0.5 threshold)."""
    user = make_user(username=None, first_name="A")
    result = await assess_user(user)
    assert result["score"] == pytest.approx(0.4)
    assert result["approved"] is True


async def test_welcome_message_contains_user_name():
    user = make_user(username="devguy", first_name="David")
    result = await assess_user(user)
    assert result["approved"] is True
    assert "David" in result["welcome_message"]


async def test_no_welcome_message_when_rejected():
    user = make_user(is_bot=True)
    result = await assess_user(user)
    assert result["approved"] is False
    assert "welcome_message" not in result


# ---------------------------------------------------------------------------
# assess_message – heuristic pattern matching
# ---------------------------------------------------------------------------


async def test_dm_me_spam_pattern_detected():
    # "join my" + "crypto" each add 0.3 → total 0.6 → is_spam
    result = await assess_message(
        "Join my crypto trading channel for passive income opportunities!", MagicMock()
    )
    assert result["is_spam"] is True
    assert result["score"] >= 0.5


async def test_crypto_trading_signals_detected():
    result = await assess_message(
        "Join my trading signals group and earn $500 a day!", MagicMock()
    )
    assert result["is_spam"] is True


async def test_clean_tech_message_passes():
    result = await assess_message(
        "Has anyone applied for a Blue Card in Germany recently? Looking for advice.",
        MagicMock(),
    )
    assert result["is_spam"] is False
    assert result["reason"] == "clean"


async def test_three_urls_raises_score():
    text = (
        "Check https://site1.com and https://site2.com and also https://site3.com"
    )
    result = await assess_message(text, MagicMock())
    assert result["score"] >= 0.3


async def test_long_message_with_multiple_links_raises_score():
    padding = "word " * 105  # > 500 chars
    text = f"{padding} https://link1.com https://link2.com"
    result = await assess_message(text, MagicMock())
    assert result["score"] >= 0.2


async def test_shortlink_in_message_detected():
    result = await assess_message("Join now! bit.ly/free-crypto-signals", MagicMock())
    assert result["is_spam"] is True