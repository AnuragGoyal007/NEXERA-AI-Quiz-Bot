"""Score calculation for a single quiz response."""

from __future__ import annotations


def speed_bonus(remaining_seconds: float, question_time: float) -> int:
    """Return the 0-50 time bonus, rounded down as in the quiz specification."""
    if question_time <= 0:
        return 0

    remaining = max(0.0, min(remaining_seconds, question_time))
    return int(50 * (remaining / question_time))


def points_for_answer(
    *,
    is_correct: bool,
    remaining_seconds: float,
    question_time: float,
) -> tuple[int, int]:
    """Return a pair of points awarded and speed bonus for an answer."""
    if not is_correct:
        return 0, 0

    bonus = speed_bonus(remaining_seconds, question_time)
    return 100 + bonus, bonus
