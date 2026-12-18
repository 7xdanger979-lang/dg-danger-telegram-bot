
import os
import sqlite3
import logging

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReactionTypeEmoji
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)

logging.basicConfig(level=logging.INFO)

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
OWNER_ID = int(os.getenv("OWNER_ID", "0"))

CHANNEL = "@dgtopchanel"
CHANNEL_LINK = "https://t.me/dgtopchanel"

REACTIONS = [
    "😎", "😈", "😡", "✅", "🏆", "👑",
    "☠️", "🤧", "🤛", "🤐", "🤕", "🤒",
    "🥶", "👿", "🖕", "🤙", "❤️‍🩹", "🇧🇷"
]

DB = "danger_bot.db"


def database():
    return sqlite3.connect(DB)


def setup():
    with database() as con:
        con.execute("""
        CREATE TABLE IF NOT EXISTS users(
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            name TEXT,
            messages INTEGER DEFAULT 0
        )
        """)

        con.execute("""
        CREATE TABLE IF NOT EXISTS admins(
            user_id INTEGER PRIMARY KEY
        )
        """)

        con.execute("""
        CREATE TABLE IF NOT EXISTS message_map(
            owner_message_id INTEGER PRIMARY KEY,
            user_id INTEGER
        )
        """)


def is_admin(uid):
    if uid == OWNER_ID:
        return True

    with database() as con:
        return con.execute(
            "SELECT 1 FROM admins WHERE user_id=?",
            (uid,)
        ).fetchone() is not None


async def joined(uid, context):
    try:
        member = await context.bot.get_chat_member(
            CHANNEL, uid
        )
        return member.status in (
            "member", "administrator", "creator"
        )
    except Exception:
        return False


def join_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(
            "📢 JOIN CHANNEL",
            url=CHANNEL_LINK
        )],
        [InlineKeyboardButton(
            "✅ I'VE JOINED",
            callback_data="verify"
        )]
    ])


async def start(update, context):
    user = update.effective_user

    if not await joined(user.id, context):
        await update.message.reply_text(
            "🍼 DG DANGER SERVICE BOT\n\n"
            "⚠️ বট ব্যবহার করার আগে আমাদের চ্যানেলে Join করুন।\n\n"
            "Join করার পরে নিচের Verify বাটনে চাপ দিন।",
            reply_markup=join_keyboard()
        )
        return

    await update.message.reply_text(
        f"👋 Welcome {user.first_name}!\n\n"
        "✅ Channel verification successful.\n"
        "আপনার মেসেজ এখন পাঠাতে পারবেন।"
    )


async def verify(update, context):
    query = update.callback_query
    await query.answer()

    if await joined(query.from_user.id, context):
        await query.edit_message_text(
            "✅ Verification successful!\n\n"
            "এখন /start পাঠিয়ে বট ব্যবহার করুন।"
        )
    else:
        await query.answer(
            "❌ আগে চ্যানেলে Join করুন!",
            show_alert=True
        )


async def receive(update, context):
    user = update.effective_user
    message = update.message

    if not user or user.is_bot:
        return

    if not await joined(user.id, context):
        await message.reply_text(
            "⚠️ আগে চ্যানেলে Join করুন।",
            reply_markup=join_keyboard()
        )
        return

    with database() as con:
        con.execute("""
        INSERT INTO users(user_id, username, name, messages)
        VALUES(?,?,?,1)
        ON CONFLICT(user_id) DO UPDATE SET
        username=excluded.username,
        name=excluded.name,
        messages=messages+1
        """, (
            user.id,
            user.username or "",
            user.full_name
        ))

    if not OWNER_ID:
        return

    info = await context.bot.send_message(
        OWNER_ID,
        "📩 NEW USER MESSAGE\n"
        "━━━━━━━━━━━━━━\n"
        f"👤 Name: {user.full_name}\n"
        f"🔗 Username: @{user.username or 'None'}\n"
        f"🆔 ID: {user.id}\n"
    )

    copied = await context.bot.copy_message(
        OWNER_ID,
        message.chat_id,
        message.message_id
    )

    with database() as con:
        con.execute(
            "INSERT OR REPLACE INTO message_map VALUES(?,?)",
            (copied.message_id, user.id)
        )


async def reply_user(update, context):
    msg = update.message

    if not is_admin(update.effective_user.id):
        return

    if not msg.reply_to_message:
        return

    with database() as con:
        row = con.execute(
            "SELECT user_id FROM message_map WHERE owner_message_id=?",
            (msg.reply_to_message.message_id,)
        ).fetchone()

    if not row:
        await msg.reply_text(
            "❌ User message not found."
        )
        return

    try:
        await context.bot.copy_message(
            row[0],
            msg.chat_id,
            msg.message_id
        )
        await msg.reply_text("✅ Reply sent.")
    except Exception:
        await msg.reply_text("❌ Could not send reply.")


async def panel(update, context):
    if not is_admin(update.effective_user.id):
        return

    await update.message.reply_text(
        "👑 DG DANGER ADMIN PANEL\n\n"
        "/stats - Statistics\n"
        "/users - User list\n"
        "/addadmin ID - Add admin\n"
        "/removeadmin ID - Remove admin\n"
        "/adminlist - Admin list\n"
        "/reactions - Reaction list\n"
        "/react EMOJI - Apply reaction"
    )


async def stats(update, context):
    if not is_admin(update.effective_user.id):
        return

    with database() as con:
        total = con.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]

        messages = con.execute(
            "SELECT SUM(messages) FROM users"
        ).fetchone()[0] or 0

    await update.message.reply_text(
        f"📊 BOT STATISTICS\n\n"
        f"👥 Users: {total}\n"
        f"📩 Messages: {messages}"
    )


async def users(update, context):
    if not is_admin(update.effective_user.id):
        return

    with database() as con:
        rows = con.execute(
            "SELECT user_id, username, name, messages "
            "FROM users ORDER BY messages DESC LIMIT 30"
        ).fetchall()

    result = ["👥 USER LIST"]

    for uid, username, name, count in rows:
        result.append(
            f"\n👤 {name}\n"
            f"Username: @{username or 'None'}\n"
            f"ID: {uid}\n"
            f"Messages: {count}"
        )

    await update.message.reply_text(
        "\n".join(result)
    )


async def addadmin(update, context):
    if update.effective_user.id != OWNER_ID:
        return

    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text(
            "Usage: /addadmin USER_ID"
        )
        return

    uid = int(context.args[0])

    with database() as con:
        con.execute(
            "INSERT OR IGNORE INTO admins VALUES(?)",
            (uid,)
        )

    await update.message.reply_text(
        f"✅ Admin added: {uid}"
    )


async def removeadmin(update, context):
    if update.effective_user.id != OWNER_ID:
        return

    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text(
            "Usage: /removeadmin USER_ID"
        )
        return

    uid = int(context.args[0])

    with database() as con:
        con.execute(
            "DELETE FROM admins WHERE user_id=?",
            (uid,)
        )

    await update.message.reply_text(
        f"✅ Admin removed: {uid}"
    )


async def adminlist(update, context):
    if update.effective_user.id != OWNER_ID:
        return

    with database() as con:
        rows = con.execute(
            "SELECT user_id FROM admins"
        ).fetchall()

    result = "👑 ADMIN LIST\n"
    result += "\n".join(str(r[0]) for r in rows)
    await update.message.reply_text(
        result if rows else "No admins."
    )


async def reactions(update, context):
    if not is_admin(update.effective_user.id):
        return

    await update.message.reply_text(
        "🎭 AVAILABLE REACTIONS\n\n"
        + " ".join(REACTIONS)
        + "\n\nReply to a copied message:\n"
        "/react 😎"
    )


async def react(update, context):
    if not is_admin(update.effective_user.id):
        return

    if not update.message.reply_to_message or not context.args:
        await update.message.reply_text(
            "Reply to a copied message using /react 😎"
        )
        return

    emoji = context.args[0]

    if emoji not in REACTIONS:
        await update.message.reply_text(
            "Reaction not allowed."
        )
        return

    try:
        await context.bot.set_message_reaction(
            update.effective_chat.id,
            update.message.reply_to_message.message_id,
            reaction=[ReactionTypeEmoji(emoji)]
        )
        await update.message.reply_text(
            "✅ Reaction applied."
        )
    except Exception:
        await update.message.reply_text(
            "❌ Reaction failed."
        )


def main():
    if not BOT_TOKEN or not OWNER_ID:
        raise RuntimeError(
            "BOT_TOKEN and OWNER_ID are required."
        )

    setup()

    app = Application.builder().token(
        BOT_TOKEN
    ).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(verify, pattern="^verify$"))
    app.add_handler(CommandHandler("panel", panel))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CommandHandler("users", users))
    app.add_handler(CommandHandler("addadmin", addadmin))
    app.add_handler(CommandHandler("removeadmin", removeadmin))
    app.add_handler(CommandHandler("adminlist", adminlist))
    app.add_handler(CommandHandler("reactions", reactions))
    app.add_handler(CommandHandler("react", react))

    app.add_handler(
        MessageHandler(
            filters.ChatType.PRIVATE & filters.REPLY & ~filters.COMMAND,
            reply_user
        )
    )

    app.add_handler(
        MessageHandler(
            filters.ChatType.PRIVATE & ~filters.COMMAND,
            receive
        )
    )

    print("DG DANGER BOT STARTED")
    app.run_polling()


if __name__ == "__main__":
    main()
