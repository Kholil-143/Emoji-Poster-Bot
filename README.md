# Premium Emoji Poster Bot

A Telegram bot (python-telegram-bot v20+) that builds posts containing
premium/custom emoji and sends them back to you in the bot DM, ready to
forward to any channel. There is no fixed channel — you forward the post
yourself, wherever you want it.

## What it does

- **Force-join gate:** before any use, the bot checks that the user has
  joined BOTH @HKR_Giveaway and @HKR_Giveaway_786. Anyone who has not joined
  both gets a Bengali message with join buttons and a
  "✅ জয়েন করেছি — যাচাই করুন" verify button that re-checks membership.
  The owner (ADMIN_ID) is never gated. The bot must be an **administrator
  in both channels**, otherwise Telegram will not let it check membership.
- Send the bot any message with premium emojis in DM and it copies the
  message back to the same DM with the custom-emoji entities intact.
  Forward that copy to any channel.
- `/post Hello {fire}` — builds a post where `{name}` placeholders are
  replaced by the built-in premium emoji IDs listed in `EMOJI_CODES` in
  `bot.py`, and sends it back to the DM, ready to forward.
- `/emojiid` — then send premium emojis to learn their custom-emoji IDs.
- `/emojis` — list the saved named emojis.

Note: a bot can only send premium/custom emoji if the bot owner's Telegram
account has Telegram Premium. Without Premium, Telegram rejects those sends.

## Configuration

The only secret is the bot token, kept in a local `.env` file (never
committed — see `.gitignore`):

- `BOT_TOKEN` — the bot token from @BotFather.
- `ADMIN_ID` — optional Telegram user id of the owner, who bypasses the
  channel join gate.

`bot.py` reads them from the environment (via `os.environ`, with a local
`.env` loaded through python-dotenv when available). No channel
configuration is needed or used.

## How it runs

On Khalilur's VM the bot runs under the systemd system service
`kholil-emoji-bot` (unit backup: `kholil-emoji-bot.service` in this folder,
plus a proxy/CA drop-in under `kholil-emoji-bot.service.d/` — Telegram is only
reachable through the egress proxy, and the service needs the CA bundle env).

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python bot.py   # manual run for testing only
```
