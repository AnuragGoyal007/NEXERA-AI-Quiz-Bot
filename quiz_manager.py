"""Stateful orchestration for one in-memory NEXERA quiz session."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import discord

import config
from export import build_results_csv
from leaderboard import leaderboard_embed
from registration import new_participant, registration_embed
from scoring import points_for_answer
from views import QuestionView, RegistrationView


logger = logging.getLogger(__name__)
LETTERS = ("A", "B", "C", "D")
ACTIVE_STATES = {"starting", "running"}


class QuizManager:
    """Owns registration, answers, scores, and the timed quiz sequence."""

    def __init__(self, bot: discord.Client) -> None:
        self.bot = bot
        self.questions = self._load_questions(config.QUESTIONS_FILE)

        self.participants: dict[int, dict[str, Any]] = {}
        self.registration_open = False
        self.state = "idle"

        self._lock = asyncio.Lock()
        self._session = 0
        self._stop_event = asyncio.Event()
        self._flow_task: asyncio.Task[None] | None = None
        self._registration_message: discord.Message | None = None
        self._registration_view: RegistrationView | None = None
        self._active_question: dict[str, Any] | None = None
        self._quiz_starter_id: int | None = None

    @staticmethod
    def _load_questions(path: Path) -> list[dict[str, Any]]:
        """Load and validate the MCQs before the bot accepts any registrations."""
        try:
            raw_questions = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise RuntimeError(f"Could not read questions from {path}: {error}") from error

        if not isinstance(raw_questions, list) or not raw_questions:
            raise RuntimeError("questions.json must contain a non-empty JSON list.")

        questions: list[dict[str, Any]] = []
        for number, raw in enumerate(raw_questions, start=1):
            if not isinstance(raw, dict):
                raise RuntimeError(f"Question {number} must be a JSON object.")

            question = raw.get("question")
            options = raw.get("options")
            answer = raw.get("answer")
            if not isinstance(question, str) or not question.strip():
                raise RuntimeError(f"Question {number} needs non-empty question text.")
            if (
                not isinstance(options, list)
                or len(options) != 4
                or not all(isinstance(option, str) and option.strip() for option in options)
            ):
                raise RuntimeError(f"Question {number} must have exactly four non-empty options.")
            if not isinstance(answer, int) or not 0 <= answer < len(options):
                raise RuntimeError(
                    f"Question {number} answer must be a zero-based option index from 0 to 3."
                )

            questions.append(
                {
                    "question": question.strip(),
                    "options": [option.strip() for option in options],
                    "answer": answer,
                }
            )

        return questions

    def is_moderator(self, user: discord.abc.User) -> bool:
        """Administrators and configured moderator roles may manage quizzes."""
        if not isinstance(user, discord.Member):
            return False
        if user.guild_permissions.administrator:
            return True

        permitted_roles = {role.casefold() for role in config.MODERATOR_ROLE_NAMES}
        return any(role.name.casefold() in permitted_roles for role in user.roles)

    def _registration_embed(self, *, closed: bool = False) -> discord.Embed:
        return registration_embed(len(self.participants), closed=closed)

    @staticmethod
    def _question_embed(question: dict[str, Any], number: int, total: int) -> discord.Embed:
        options: Sequence[str] = question["options"]
        description = (
            "━━━━━━━━━━━━━━━━━━━\n\n"
            f"🎯 **Question {number} / {total}**\n\n"
            f"{question['question']}\n\n"
            f"🟦 **A** {options[0]}\n"
            f"🟩 **B** {options[1]}\n"
            f"🟨 **C** {options[2]}\n"
            f"🟥 **D** {options[3]}\n\n"
            f"⏳ **{config.QUIZ_TIME} seconds**\n\n"
            "━━━━━━━━━━━━━━━━━━━"
        )
        return discord.Embed(description=description, color=discord.Color.blurple())

    @staticmethod
    async def _safe_edit(message: discord.Message | None, **kwargs: Any) -> None:
        if message is None:
            return
        try:
            await message.edit(**kwargs)
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            logger.warning("Could not edit quiz message.", exc_info=True)

    async def open_registration(self, interaction: discord.Interaction) -> None:
        """Create a new registration post, unless one is already active."""
        async with self._lock:
            if self.state in ACTIVE_STATES:
                await interaction.response.send_message(
                    "❌ A quiz is already running. Use /quiz stop or wait for it to finish.",
                    ephemeral=True,
                )
                return
            if self.registration_open:
                await interaction.response.send_message(
                    f"🟢 Registration is already open with {len(self.participants)} participant(s).",
                    ephemeral=True,
                )
                return

            self._session += 1
            self._stop_event.set()
            self._stop_event = asyncio.Event()
            self.participants.clear()
            self.registration_open = True
            self.state = "registration"
            self._active_question = None
            self._quiz_starter_id = None
            self._registration_view = RegistrationView(self)
            view = self._registration_view
            embed = self._registration_embed()

        await interaction.response.send_message(embed=embed, view=view)
        self._registration_message = await interaction.original_response()

    async def join_quiz(self, interaction: discord.Interaction) -> None:
        """Register a participant once and refresh the public counter."""
        async with self._lock:
            if not self.registration_open:
                await interaction.response.send_message(
                    "❌ Registration is not open right now.",
                    ephemeral=True,
                )
                return

            user = interaction.user
            if user.id in self.participants:
                await interaction.response.send_message(
                    "❌ You have already joined.",
                    ephemeral=True,
                )
                return

            self.participants[user.id] = new_participant(user.id, user.display_name)
            await self._safe_edit(self._registration_message, embed=self._registration_embed())

        await interaction.response.send_message(
            "✅ You have joined the NEXERA AI Quiz!",
            ephemeral=True,
        )

    async def start_quiz(self, interaction: discord.Interaction) -> None:
        """Close registration and hand the countdown and questions to a background task."""
        async with self._lock:
            if not self.registration_open:
                await interaction.response.send_message(
                    "❌ Open registration first with /quiz register.",
                    ephemeral=True,
                )
                return
            if len(self.participants) < 2:
                await interaction.response.send_message(
                    "❌ At least 2 participants must join before the quiz can start.",
                    ephemeral=True,
                )
                return
            if len(self.questions) < config.QUESTIONS_PER_QUIZ:
                await interaction.response.send_message(
                    f"❌ questions.json needs at least {config.QUESTIONS_PER_QUIZ} valid questions.",
                    ephemeral=True,
                )
                return

            self.registration_open = False
            self.state = "starting"
            self._session += 1
            session = self._session
            self._stop_event = asyncio.Event()
            self._quiz_starter_id = interaction.user.id
            registration_message = self._registration_message
            registration_view = self._registration_view

        if registration_view is not None:
            registration_view.disable_join()
        await self._safe_edit(
            registration_message,
            embed=self._registration_embed(closed=True),
            view=registration_view,
        )

        await interaction.response.send_message("🚀 **Registration Closed**\n\nQuiz starts in...")
        countdown_message = await interaction.original_response()
        self._flow_task = asyncio.create_task(
            self._run_quiz(session, interaction.channel, countdown_message),
            name=f"nexera-quiz-{session}",
        )

    async def stop_quiz(self, interaction: discord.Interaction) -> None:
        """Stop a countdown or active question and disable any clickable controls."""
        async with self._lock:
            if self.state not in ACTIVE_STATES:
                await interaction.response.send_message(
                    "❌ There is no quiz currently running.",
                    ephemeral=True,
                )
                return

            self.state = "stopped"
            self.registration_open = False
            self._stop_event.set()
            registration_message = self._registration_message
            registration_view = self._registration_view
            active_question = self._active_question
            self._active_question = None

        if registration_view is not None:
            registration_view.disable_join()
        await self._safe_edit(registration_message, view=registration_view)
        if active_question is not None:
            active_question["view"].disable_answers()
            await self._safe_edit(active_question["message"], view=active_question["view"])

        await interaction.response.send_message("⛔ **Quiz stopped by a moderator.**")

    async def reset_quiz(self, interaction: discord.Interaction) -> None:
        """Clear all state and invalidate any older background quiz task."""
        async with self._lock:
            self._session += 1
            self._stop_event.set()
            self.registration_open = False
            self.state = "idle"
            self.participants.clear()
            registration_message = self._registration_message
            registration_view = self._registration_view
            active_question = self._active_question
            self._registration_message = None
            self._registration_view = None
            self._active_question = None
            self._quiz_starter_id = None

        if registration_view is not None:
            registration_view.disable_join()
        await self._safe_edit(registration_message, view=registration_view)
        if active_question is not None:
            active_question["view"].disable_answers()
            await self._safe_edit(active_question["message"], view=active_question["view"])

        await interaction.response.send_message("♻️ Quiz registration, answers, and scores have been reset.")

    async def submit_answer(
        self,
        interaction: discord.Interaction,
        question_number: int,
        selected_option: int,
    ) -> None:
        """Store the first response only and award the time-weighted score."""
        async with self._lock:
            active = self._active_question
            if (
                self.state != "running"
                or active is None
                or active["session"] != self._session
                or active["number"] != question_number
                or self._stop_event.is_set()
            ):
                await interaction.response.send_message(
                    "❌ This question is no longer accepting answers.",
                    ephemeral=True,
                )
                return

            participant = self.participants.get(interaction.user.id)
            if participant is None:
                await interaction.response.send_message(
                    "❌ Only registered participants can answer questions.",
                    ephemeral=True,
                )
                return
            if question_number in participant["answers"]:
                await interaction.response.send_message(
                    "❌ You have already answered.",
                    ephemeral=True,
                )
                return

            elapsed = time.monotonic() - active["started_at"]
            if elapsed >= config.QUIZ_TIME:
                await interaction.response.send_message(
                    "❌ Time is up for this question.",
                    ephemeral=True,
                )
                return

            question = active["question"]
            is_correct = selected_option == question["answer"]
            remaining = config.QUIZ_TIME - elapsed
            points_awarded, bonus = points_for_answer(
                is_correct=is_correct,
                remaining_seconds=remaining,
                question_time=config.QUIZ_TIME,
            )
            participant["score"] += points_awarded
            participant["correct_answers"] += int(is_correct)
            participant["total_answer_time"] += elapsed
            participant["answers"][question_number] = {
                "question_number": question_number,
                "selected_letter": LETTERS[selected_option],
                "selected_answer": question["options"][selected_option],
                "correct_letter": LETTERS[question["answer"]],
                "correct_answer": question["options"][question["answer"]],
                "is_correct": is_correct,
                "answer_time_seconds": elapsed,
                "speed_bonus": bonus,
                "points_awarded": points_awarded,
                "answered_at_utc": datetime.now(timezone.utc).isoformat(),
            }

        await interaction.response.send_message("✅ Answer recorded.", ephemeral=True)

    async def export_results(self, interaction: discord.Interaction) -> None:
        """Send the current CSV to the requesting moderator."""
        async with self._lock:
            if not self.participants:
                await interaction.response.send_message(
                    "❌ There are no quiz results to export yet.",
                    ephemeral=True,
                )
                return
            if self._quiz_starter_id is None:
                await interaction.response.send_message(
                    "❌ Results can be exported after a moderator starts the quiz.",
                    ephemeral=True,
                )
                return
            if interaction.user.id != self._quiz_starter_id:
                await interaction.response.send_message(
                    "❌ Only the moderator who started this quiz can download its results.",
                    ephemeral=True,
                )
                return
            participant_snapshot = self._participant_snapshot()

        results_file = discord.File(
            build_results_csv(
                participant_snapshot,
                limit=config.LEADERBOARD_SIZE,
            ),
            filename="Results.csv",
        )
        await interaction.response.send_message(
            "📄 **Results.csv**",
            file=results_file,
            ephemeral=True,
        )

    def _participant_snapshot(self) -> list[dict[str, Any]]:
        """Copy mutable answer mappings before creating an export or leaderboard."""
        return [
            {**participant, "answers": dict(participant["answers"])}
            for participant in self.participants.values()
        ]

    async def _wait_or_stopped(self, session: int, seconds: float) -> bool:
        """Return true when this session should stop before the timeout expires."""
        if session != self._session or self._stop_event.is_set():
            return True
        try:
            await asyncio.wait_for(self._stop_event.wait(), timeout=seconds)
        except asyncio.TimeoutError:
            return session != self._session
        return True

    async def _run_quiz(
        self,
        session: int,
        channel: discord.abc.Messageable | None,
        countdown_message: discord.Message,
    ) -> None:
        """Publish the countdown, questions, answers, leaderboards, and final CSV."""
        if channel is None:
            return

        try:
            for number in range(5, 0, -1):
                if await self._wait_or_stopped(session, 0):
                    return
                await self._safe_edit(
                    countdown_message,
                    content=f"🚀 **Registration Closed**\n\nQuiz starts in...\n\n{number}️⃣",
                )
                if await self._wait_or_stopped(session, 1):
                    return

            total = config.QUESTIONS_PER_QUIZ
            for index, question in enumerate(self.questions[:total], start=1):
                if await self._present_question(session, channel, index, total, question):
                    return
                if await self._wait_or_stopped(session, config.QUIZ_TIME):
                    return

                await self._close_question(session)
                correct_answer = question["options"][question["answer"]]
                await channel.send(
                    embed=discord.Embed(
                        title="✅ Correct Answer",
                        description=f"**{correct_answer}**",
                        color=discord.Color.green(),
                    )
                )

                async with self._lock:
                    participant_snapshot = self._participant_snapshot()
                await channel.send(
                    embed=leaderboard_embed(
                        participant_snapshot,
                        title="🏆 LIVE LEADERBOARD",
                        limit=config.LEADERBOARD_SIZE,
                    )
                )

                if index < total and await self._wait_or_stopped(session, config.QUESTION_COOLDOWN):
                    return

            await self._finish_quiz(session, channel)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Quiz flow failed.")
            await channel.send("❌ The quiz encountered an error and was stopped.")
            async with self._lock:
                if session == self._session:
                    self.state = "stopped"
        finally:
            async with self._lock:
                if session == self._session:
                    self._active_question = None
                    self._flow_task = None

    async def _present_question(
        self,
        session: int,
        channel: discord.abc.Messageable,
        number: int,
        total: int,
        question: dict[str, Any],
    ) -> bool:
        """Post one question and make its answer buttons the active controls."""
        if session != self._session or self._stop_event.is_set():
            return True

        view = QuestionView(self, number)
        message = await channel.send(
            embed=self._question_embed(question, number, total),
            view=view,
        )
        async with self._lock:
            if session != self._session or self._stop_event.is_set():
                view.disable_answers()
                await self._safe_edit(message, view=view)
                return True

            self.state = "running"
            self._active_question = {
                "session": session,
                "number": number,
                "question": question,
                "message": message,
                "view": view,
                "started_at": time.monotonic(),
            }
        return False

    async def _close_question(self, session: int) -> None:
        """Atomically end answer acceptance, then visibly disable answer buttons."""
        async with self._lock:
            if session != self._session:
                return
            active_question = self._active_question
            self._active_question = None

        if active_question is not None:
            active_question["view"].disable_answers()
            await self._safe_edit(
                active_question["message"],
                view=active_question["view"],
            )

    async def _finish_quiz(self, session: int, channel: discord.abc.Messageable) -> None:
        """Publish final standings and privately deliver the automatic CSV export."""
        async with self._lock:
            if session != self._session or self._stop_event.is_set():
                return
            self.state = "completed"
            participant_snapshot = self._participant_snapshot()
            starter_id = self._quiz_starter_id

        await channel.send(
            embed=leaderboard_embed(
                participant_snapshot,
                title="🏆 FINAL LEADERBOARD",
                limit=config.LEADERBOARD_SIZE,
                final=True,
            )
        )
        await self._deliver_results_to_starter(channel, participant_snapshot, starter_id)

    async def _deliver_results_to_starter(
        self,
        channel: discord.abc.Messageable,
        participant_snapshot: list[dict[str, Any]],
        starter_id: int | None,
    ) -> None:
        """DM the CSV only to the moderator who started this quiz."""
        if starter_id is None:
            return

        try:
            starter = self.bot.get_user(starter_id)
            if starter is None:
                starter = await self.bot.fetch_user(starter_id)
            results_file = discord.File(
                build_results_csv(
                    participant_snapshot,
                    limit=config.LEADERBOARD_SIZE,
                ),
                filename="Results.csv",
            )
            await starter.send("📄 **Results.csv**", file=results_file)
        except (discord.Forbidden, discord.HTTPException):
            await channel.send(
                "📄 Results.csv was not posted publicly. "
                "The moderator who started the quiz can download it with /quiz results."
            )
