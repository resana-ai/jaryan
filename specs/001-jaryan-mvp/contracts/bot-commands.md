# Bot commands

Telegram and Bale. The texts are in `services/jaryan-bot/app/handlers/commands.py`, in Persian and English.

| Command | What it does |
|---|---|
| `/start`, `/help` | Explains the bot |
| `/search` and words | Searches open jobs. City, salary, skills and remote work are understood from the text |
| any other text | The same search |
| `/alert`, `/saved`, `/tracker`, `/settings` | Links to that page of the site |

The bot does not know who writes to it: Resana Core cannot yet link a Telegram or Bale account to a person. Nothing of
an account is shown or changed here until it can.

Webhooks: `POST /webhook/telegram`, with the secret in `X-Telegram-Bot-Api-Secret-Token`, and
`POST /webhook/bale/{secret}`. A platform without a secret in its settings is off.
