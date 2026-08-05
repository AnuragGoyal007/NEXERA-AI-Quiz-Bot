"""Discord button views used during registration and questions."""

from __future__ import annotations

from typing import TYPE_CHECKING

import discord

if TYPE_CHECKING:
    from quiz_manager import QuizManager


class RegistrationView(discord.ui.View):
    """The public Join Quiz button shown while registration is open."""

    def __init__(self, manager: QuizManager) -> None:
        super().__init__(timeout=None)
        self.manager = manager

    @discord.ui.button(
        label="Join Quiz",
        style=discord.ButtonStyle.success,
        emoji="🟢",
        custom_id="nexera_quiz:join",
    )
    async def join_quiz(
        self,
        interaction: discord.Interaction,
        _: discord.ui.Button,
    ) -> None:
        await self.manager.join_quiz(interaction)

    def disable_join(self) -> None:
        for child in self.children:
            child.disabled = True


class QuestionView(discord.ui.View):
    """Four answer buttons tied to exactly one question in one quiz run."""

    BUTTONS = (
        ("🟦", "A", discord.ButtonStyle.primary),
        ("🟩", "B", discord.ButtonStyle.success),
        ("🟨", "C", discord.ButtonStyle.secondary),
        ("🟥", "D", discord.ButtonStyle.danger),
    )

    def __init__(self, manager: QuizManager, question_number: int) -> None:
        super().__init__(timeout=None)
        self.manager = manager
        self.question_number = question_number

        for option_index, (emoji, letter, style) in enumerate(self.BUTTONS):
            button = discord.ui.Button(
                label=letter,
                emoji=emoji,
                style=style,
                custom_id=f"nexera_quiz:answer:{question_number}:{option_index}",
            )

            async def answer_callback(
                interaction: discord.Interaction,
                choice: int = option_index,
            ) -> None:
                await self.manager.submit_answer(
                    interaction,
                    self.question_number,
                    choice,
                )

            button.callback = answer_callback
            self.add_item(button)

    def disable_answers(self) -> None:
        for child in self.children:
            child.disabled = True
