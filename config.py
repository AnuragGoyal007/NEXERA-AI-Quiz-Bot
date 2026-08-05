from pathlib import Path
from dotenv import load_dotenv
import os

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")

QUIZ_TIME = 15          # seconds per question
QUESTIONS_PER_QUIZ = 5

GUILD_ID = 1533905473634566414

# The administrator permission always grants access. Add or rename roles here
# when your server uses a different moderator role name.
MODERATOR_ROLE_NAMES = ("Moderator", "Quiz Moderator")

LEADERBOARD_SIZE = 15
QUESTION_COOLDOWN = 5   # seconds between questions
QUESTIONS_FILE = Path(__file__).with_name("questions.json")
