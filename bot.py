import os
import re
import logging
from telegram import Update, MessageEntity, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import MessageEntityType, ChatMemberStatus
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters,
)

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

# httpx (python-telegram-bot) mishandles some host no_proxy lists and dies
# with "Invalid port" while building its client; keep the localhost bypass
# minimal. Same fix as the giveaway bot's run_bot.py.
os.environ["NO_PROXY"] = "localhost,127.0.0.1"
os.environ["no_proxy"] = "localhost,127.0.0.1"

# Token: set BOT_TOKEN as an environment variable on your host,
# or replace PUT_YOUR_TOKEN_HERE (do not share this file after that).
TOKEN = os.environ.get("BOT_TOKEN", "PUT_YOUR_TOKEN_HERE")

# Optional: the bot owner's Telegram user id (ADMIN_ID in the environment).
# The owner is never blocked by the channel join gate below.
try:
    ADMIN_ID = int(os.environ.get("ADMIN_ID", "") or 0)
except ValueError:
    ADMIN_ID = 0

# Force-join gate: users must join BOTH channels before using the bot.
# The bot must be an administrator in both channels, otherwise Telegram
# will not let it check membership.
REQUIRED_CHANNELS = ["@HKR_Giveaway", "@HKR_Giveaway_786"]
CHANNEL_LINKS = {
    "@HKR_Giveaway": "https://t.me/HKR_Giveaway",
    "@HKR_Giveaway_786": "https://t.me/HKR_Giveaway_786",
}

WELCOME_TEXT = (
    "Premium Emoji Poster\n\n"
    "1. Send me any message with premium emojis, or use /post.\n"
    "2. I will send the ready post back here in this chat.\n"
    "3. Forward that post to any channel you like.\n\n"
    "Other commands:\n"
    "/post text - post text using names like {fire}; I send it back here, you forward it\n"
    "/emojiid - then send an emoji to get its ID\n"
    "/emojis - show the saved emoji list"
)

GATE_TEXT = (
    "🔒 এই বটটি ব্যবহার করতে হলে আমাদের দুটি চ্যানেলে জয়েন করতে হবে।\n\n"
    "নিচের দুটি চ্যানেলে জয়েন করুন, তারপর "
    "“✅ জয়েন করেছি — যাচাই করুন” বোতামে চাপ দিন।"
)

# Your emoji list. Get more IDs with the /emojiid command, then add a line here:
# "name": {"id": "<emoji id>", "char": "<normal emoji>"},
EMOJI_CODES = {
    "fire": {"id": "5404674261681232568", "char": "🔥"},
    "star": {"id": "5807678760748584365", "char": "⭐"},
}

logging.basicConfig(level=logging.INFO)


def utf16_len(text):
    return len(text.encode("utf-16-le")) // 2


async def is_channel_member(bot, channel, user_id):
    try:
        member = await bot.get_chat_member(channel, user_id)
    except Exception:
        logging.warning("getChatMember failed for %s", channel, exc_info=True)
        return False
    if member.status in (
        ChatMemberStatus.MEMBER,
        ChatMemberStatus.ADMINISTRATOR,
        ChatMemberStatus.OWNER,
    ):
        return True
    if member.status == ChatMemberStatus.RESTRICTED:
        return bool(getattr(member, "is_member", False))
    return False


async def user_joined_all(bot, user_id):
    for channel in REQUIRED_CHANNELS:
        if not await is_channel_member(bot, channel, user_id):
            return False
    return True


def join_gate_keyboard():
    rows = [
        [InlineKeyboardButton(f"📢 {channel}", url=CHANNEL_LINKS[channel])]
        for channel in REQUIRED_CHANNELS
    ]
    rows.append(
        [InlineKeyboardButton("✅ জয়েন করেছি — যাচাই করুন", callback_data="check_join")]
    )
    return InlineKeyboardMarkup(rows)


async def require_join(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """True if the user may use the bot; otherwise sends the join gate."""
    user = update.effective_user
    if user is None:
        return False
    if ADMIN_ID and user.id == ADMIN_ID:
        return True
    if await user_joined_all(context.bot, user.id):
        return True
    if update.message:
        await update.message.reply_text(GATE_TEXT, reply_markup=join_gate_keyboard())
    return False


async def check_join_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user = query.from_user
    allowed = (ADMIN_ID and user.id == ADMIN_ID) or await user_joined_all(
        context.bot, user.id
    )
    if allowed:
        await query.answer("✅ যাচাই সম্পন্ন!")
        await query.edit_message_text(WELCOME_TEXT)
    else:
        await query.answer(
            "❌ এখনো দুটি চ্যানেলেই জয়েন করা হয়নি। দুটিতেই জয়েন করে আবার চেষ্টা করুন।",
            show_alert=True,
        )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await require_join(update, context):
        return
    await update.message.reply_text(WELCOME_TEXT)


async def emojiid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await require_join(update, context):
        return
    context.user_data["waiting_id"] = True
    await update.message.reply_text(
        "Now send me one or more premium emojis and I will tell you their IDs."
    )


async def emojis(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await require_join(update, context):
        return
    lines = []
    for number, (name, info) in enumerate(EMOJI_CODES.items(), start=1):
        lines.append(f"{number}. {{{name}}} {info['char']}  ID: {info['id']}")
    await update.message.reply_text("\n".join(lines))


async def post_named(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/post some text {fire} more text - replaces {name} with premium emojis."""
    if not await require_join(update, context):
        return
    raw = update.message.text.partition(" ")[2]
    if not raw.strip():
        await update.message.reply_text("Write some text after /post. Example: /post Hello {fire}")
        return
    result = ""
    entities = []
    position = 0
    for part in re.split(r"(\{[a-zA-Z0-9_]+\})", raw):
        match = re.fullmatch(r"\{([a-zA-Z0-9_]+)\}", part)
        if match and match.group(1) in EMOJI_CODES:
            info = EMOJI_CODES[match.group(1)]
            entities.append(MessageEntity(
                type=MessageEntityType.CUSTOM_EMOJI,
                offset=position,
                length=utf16_len(info["char"]),
                custom_emoji_id=info["id"],
            ))
            result += info["char"]
            position += utf16_len(info["char"])
        else:
            result += part
            position += utf16_len(part)

    # Send the built post back into this DM; the user forwards it anywhere.
    try:
        await context.bot.send_message(
            chat_id=update.effective_chat.id, text=result, entities=entities
        )
        await update.message.reply_text("Ready. Forward the message above to any channel.")
    except Exception as error:
        await update.message.reply_text(f"Could not send: {error}")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await require_join(update, context):
        return
    message = update.message
    entities = message.entities or []
    custom = [e for e in entities if e.type == MessageEntityType.CUSTOM_EMOJI]

    # Emoji ID collecting mode
    if context.user_data.get("waiting_id"):
        if not custom:
            await update.message.reply_text(
                "I did not see any premium emoji in that message. Try again, or send /start to leave this mode."
            )
            return
        lines = []
        for number, entity in enumerate(custom, start=1):
            char = message.text[entity.offset:entity.offset + entity.length] if message.text else ""
            lines.append(f"{number}. {char}  ID: {entity.custom_emoji_id}")
        context.user_data["waiting_id"] = False
        await update.message.reply_text("\n".join(lines))
        return

    # Copy the message back into this DM, premium emoji intact,
    # ready for the user to forward to any channel.
    try:
        await context.bot.copy_message(
            chat_id=update.effective_chat.id,
            from_chat_id=update.effective_chat.id,
            message_id=message.message_id,
        )
        await update.message.reply_text("Ready. Forward the message above to any channel.")
    except Exception as error:
        await update.message.reply_text(f"Could not copy: {error}")


def main():
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("emojiid", emojiid))
    app.add_handler(CommandHandler("emojis", emojis))
    app.add_handler(CommandHandler("post", post_named))
    app.add_handler(CallbackQueryHandler(check_join_callback, pattern="^check_join$"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.run_polling()


if __name__ == "__main__":
    main()
