"""Registration records and registration-post formatting."""

from __future__ import annotations

from typing import Any

import discord


def new_participant(user_id: int, display_name: str) -> dict[str, Any]:
    """Create the score record stored for a freshly registered user."""
    return {
        "user_id": user_id,
        "name": display_name,
        "score": 0,
        "correct_answers": 0,
        "total_answer_time": 0.0,
        "answers": {},
    }


def registration_embed(participant_count: int, *, closed: bool = False) -> discord.Embed:
    """Build the public registration embed with its current participant count."""
    status = "🚀 **Registration Closed**" if closed else "**Registration Open**"
    description = (
        f"{status}\n\n"
        "Click the button below to participate.\n\n"
        "🟢 **Join Quiz**\n\n"
        "Registration closes only when a moderator starts the quiz.\n\n"
        f"👥 **Participants Joined: {participant_count}**"
    )
    return discord.Embed(
        title="🎯 NEXERA AI QUIZ",
        description=description,
        color=discord.Color.green() if not closed else discord.Color.red(),
    )
