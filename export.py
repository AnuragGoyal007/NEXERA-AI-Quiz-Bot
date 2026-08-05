"""Compact final-leaderboard CSV export."""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable
from typing import Any

from leaderboard import ranked_participants


CSV_HEADERS = ("Name", "Points")


def build_results_csv(
    participants: Iterable[dict[str, Any]],
    *,
    limit: int,
) -> io.BytesIO:
    """Create a UTF-8 CSV containing only the final top participants and points."""
    text_buffer = io.StringIO(newline="")
    writer = csv.writer(text_buffer)
    writer.writerow(CSV_HEADERS)

    for participant in ranked_participants(participants)[:limit]:
        writer.writerow((participant["name"], participant["score"]))

    byte_buffer = io.BytesIO(text_buffer.getvalue().encode("utf-8-sig"))
    byte_buffer.seek(0)
    return byte_buffer
