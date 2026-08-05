"""Formatting and ordering helpers for quiz leaderboards."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import discord


def ranked_participants(participants: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Sort by score, then correct answers, then earliest cumulative response time."""
    return sorted(
        participants,
        key=lambda participant: (
            -participant["score"],
            -participant["correct_answers"],
            participant["total_answer_time"],
            participant["name"].casefold(),
        ),
    )


def rank_icon(rank: int) -> str:
    return {1: "🥇", 2: "🥈", 3: "🥉"}.get(rank, f"{rank}️⃣")


def leaderboard_embed(
    participants: Iterable[dict[str, Any]],
    *,
    title: str,
    limit: int,
    final: bool = False,
) -> discord.Embed:
    """Build a compact live or final leaderboard embed."""
    ranked = ranked_participants(participants)[:limit]
    if not ranked:
        description = "No participants have joined yet."
    elif final:
        description = "\n\n".join(
            f"{rank_icon(rank)} **{participant['name']}**\n"
            f"{participant['score']} Points"
            for rank, participant in enumerate(ranked, start=1)
        )
    else:
        description = "\n".join(
            f"{rank_icon(rank)} **{participant['name']}** — {participant['score']}"
            for rank, participant in enumerate(ranked, start=1)
        )

    return discord.Embed(title=title, description=description, color=discord.Color.gold())
