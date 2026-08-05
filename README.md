# NEXERA AI Quiz Bot

A Discord button-driven quiz bot built with **discord.py**. Participants join using interactive buttons, answer multiple-choice questions (A/B/C/D), and compete on a live leaderboard. Quiz management is restricted to server administrators and configured moderator roles.

---

## Features

- 🎮 Button-based quiz participation (no typing required)
- 👥 Registration system with **Join Quiz** button
- ⏳ 15-second timer for each question
- 📊 Live leaderboard after every question
- 🏆 Final leaderboard at the end of the quiz
- ⚡ Speed-based bonus points
- 🔒 Moderator/Admin-only quiz controls
- 📄 Export final results as a CSV file
- 🎯 Configurable questions through `questions.json`

---

## Requirements

- Python 3.10+
- A Discord Bot Application
- A Discord Server where the bot has permission to:
  - Read Messages
  - Send Messages
  - Use Slash Commands
  - Manage Messages (optional)
  - Embed Links
  - Attach Files

---

# Installation

## 1. Clone the repository

```bash
git clone https://github.com/AnuragGoyal007/NEXERA-AI-Quiz-Bot.git
cd NEXERA-AI-Quiz-Bot
```

## 2. Create a virtual environment

```bash
python -m venv .venv
```

## 3. Activate the virtual environment

### Windows (PowerShell)

```powershell
.\.venv\Scripts\Activate.ps1
```

### Windows (Command Prompt)

```cmd
.venv\Scripts\activate
```

### Linux/macOS

```bash
source .venv/bin/activate
```

## 4. Install dependencies

```bash
pip install -r requirements.txt
```

---

# Configuration

## 1. Create a `.env` file

Create a file named `.env` in the project's root directory.

```env
DISCORD_TOKEN=YOUR_DISCORD_BOT_TOKEN
```

Replace `YOUR_DISCORD_BOT_TOKEN` with your bot token from the Discord Developer Portal.

---

## 2. Configure your Server ID

Open `config.py` and replace:

```python
GUILD_ID = YOUR_GUILD_ID
```

with your Discord server's Guild ID.

---

## 3. Enable Server Members Intent

Go to the **Discord Developer Portal**:

1. Select your application.
2. Open the **Bot** tab.
3. Enable:

- ✅ Server Members Intent

Save the changes.

---

# Running the Bot

Start the bot using:

```bash
python bot.py
```

Slash commands are synced directly to the configured guild, so they usually appear within a few seconds after the bot comes online.

---

# Moderator Commands

| Command | Description |
|----------|-------------|
| `/quiz register` | Opens quiz registration with a **Join Quiz** button. |
| `/quiz start` | Closes registration, verifies participants, starts countdown and quiz. |
| `/quiz stop` | Stops the current countdown or quiz and disables all buttons. |
| `/quiz reset` | Clears registrations, answers, scores, and resets quiz state. |
| `/quiz results` | Sends the latest `Results.csv` only to the moderator who started the quiz. |

---

# Moderator Permissions

Server administrators always have permission.

Non-administrators require one of the following roles:

- Moderator
- Quiz Moderator

You can change these names in `config.py`:

```python
MODERATOR_ROLE_NAMES = (
    "Moderator",
    "Quiz Moderator"
)
```

---

# Questions

Questions are stored in:

```
questions.json
```

Each question should follow this format:

```json
{
    "question": "Which protocol is secure?",
    "options": [
        "HTTP",
        "HTTPS",
        "FTP",
        "SMTP"
    ],
    "answer": 1
}
```

Where:

- `question` → Question text
- `options` → Four answer choices
- `answer` → Zero-based index of the correct option

Example:

```
0 = A
1 = B
2 = C
3 = D
```

---

# Quiz Configuration

You can customize the quiz by editing `config.py`.

| Variable | Description |
|----------|-------------|
| `QUIZ_TIME` | Time allowed for each question (seconds) |
| `QUESTIONS_PER_QUIZ` | Number of questions per quiz |
| `QUESTION_COOLDOWN` | Delay between questions |
| `LEADERBOARD_SIZE` | Number of users shown on leaderboard |

Default values:

```python
QUIZ_TIME = 15
QUESTIONS_PER_QUIZ = 5
QUESTION_COOLDOWN = 5
LEADERBOARD_SIZE = 15
```

---

# Scoring System

Each correct answer receives:

```
100 points
+
Speed Bonus
```

Speed bonus formula:

```
floor(50 × remaining_seconds / QUIZ_TIME)
```

Wrong answers receive:

```
0 points
```

---

# Results

At the end of every quiz:

- Final leaderboard is displayed.
- `Results.csv` is generated.
- The CSV is sent **only** to the moderator who started the quiz.
- Other moderators cannot access the file.
- If the moderator has DMs disabled, the CSV is not posted publicly. They can enable DMs and use `/quiz results`.

The CSV contains:

| Name | Points |
|------|--------|

Only the top configured participants (default: 15) are included.

---

# Project Structure

```
NEXERA-AI-Quiz-Bot/
│
├── bot.py
├── config.py
├── questions.json
├── requirements.txt
├── README.md
├── .gitignore
├── .env            (not tracked)
└── Results.csv     (generated after each quiz)
```

---

# Security

- Never hardcode your Discord Bot Token.
- Store the token inside a `.env` file.
- Add `.env` to `.gitignore`.
- If your token is ever exposed, regenerate it immediately from the Discord Developer Portal.
- Never commit API keys, tokens, or passwords to GitHub.

---

# Notes

- Quiz state is stored in memory.
- Restarting the bot clears any active registration or ongoing quiz.
- Start a new quiz using `/quiz register` after restarting the bot.

---

# License

This project is intended for educational and personal use. Feel free to modify and extend it according to your needs.