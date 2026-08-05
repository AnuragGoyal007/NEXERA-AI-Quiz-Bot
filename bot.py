"""Entry point for the NEXERA AI Quiz bot."""

import discord
from discord import app_commands
from discord.ext import commands

import config
from quiz_manager import QuizManager


intents = discord.Intents.default()
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)
quiz_manager = QuizManager(bot)
guild = discord.Object(id=config.GUILD_ID)
quiz_group = app_commands.Group(name="quiz", description="Manage the NEXERA AI Quiz")
_commands_synced = False


async def moderator_only(interaction: discord.Interaction) -> bool:
    """Reply consistently when a regular member tries a moderator command."""
    if quiz_manager.is_moderator(interaction.user):
        return True

    await interaction.response.send_message(
        "❌ Only an Administrator or Quiz Moderator can use this command.",
        ephemeral=True,
    )
    return False


@bot.event
async def on_ready() -> None:
    global _commands_synced

    print(f"✅ Logged in as {bot.user}")
    if _commands_synced:
        return

    try:
        synced = await bot.tree.sync(guild=guild)
        _commands_synced = True
        print(f"✅ Synced {len(synced)} command(s) to guild {config.GUILD_ID}.")
    except discord.HTTPException as error:
        print(f"❌ Could not sync commands: {error}")


@bot.tree.command(name="ping", description="Check whether the bot is online.", guild=guild)
async def ping(interaction: discord.Interaction) -> None:
    await interaction.response.send_message("🏓 Pong! Bot is online.", ephemeral=True)


@quiz_group.command(name="register", description="Open quiz registration.")
async def register(interaction: discord.Interaction) -> None:
    if await moderator_only(interaction):
        await quiz_manager.open_registration(interaction)


@quiz_group.command(name="start", description="Close registration and start the quiz.")
async def start(interaction: discord.Interaction) -> None:
    if await moderator_only(interaction):
        await quiz_manager.start_quiz(interaction)


@quiz_group.command(name="stop", description="Stop the current quiz.")
async def stop(interaction: discord.Interaction) -> None:
    if await moderator_only(interaction):
        await quiz_manager.stop_quiz(interaction)


@quiz_group.command(name="reset", description="Clear all quiz registrations and results.")
async def reset(interaction: discord.Interaction) -> None:
    if await moderator_only(interaction):
        await quiz_manager.reset_quiz(interaction)


@quiz_group.command(name="results", description="Download the current quiz results as CSV.")
async def results(interaction: discord.Interaction) -> None:
    if await moderator_only(interaction):
        await quiz_manager.export_results(interaction)


bot.tree.add_command(quiz_group, guild=guild)


if __name__ == "__main__":
    bot.run(config.TOKEN)
