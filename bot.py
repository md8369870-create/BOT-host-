import os
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path

from telegram import (
    Update, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup,
    InlineKeyboardButton
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ContextTypes, filters
)
from database import Database

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
OWNER_ID = int(os.getenv("OWNER_ID", "8799487698"))
SUPPORT_USERNAME = os.getenv("SUPPORT_USERNAME", "SABIR_BD_07").lstrip("@")
DATA_DIR = Path(os.getenv("DATA_DIR", "data")).resolve()
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "20"))
DB_PATH = os.getenv("DB_PATH", str(DATA_DIR / "ob56.sqlite3"))

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO
)
log = logging.getLogger("OB56")
db = Database(DB_PATH)

# Exact agreed layout: Upload/My Files, VIP/Referral, My Account/Support.
USER_KEYBOARD = [
    [KeyboardButton("📤 𝗨𝗣𝗟𝗢𝗔𝗗 𝗙𝗜𝗟𝗘"), KeyboardButton("📁 𝗠𝗬 𝗙𝗜𝗟𝗘𝗦")],
    [KeyboardButton("💎 𝗩𝗜𝗣"), KeyboardButton("🎁 𝗥𝗘𝗙𝗘𝗥𝗥𝗔𝗟")],
    [KeyboardButton("👤 𝗠𝗬 𝗔𝗖𝗖𝗢𝗨𝗡𝗧"), KeyboardButton("🎧 𝗦𝗨𝗣𝗣𝗢𝗥𝗧")],
]
ADMIN_KEYBOARD = USER_KEYBOARD + [[KeyboardButton("👑 𝗔𝗗𝗠𝗜𝗡 𝗣𝗔𝗡𝗘𝗟")]]

def is_owner(user_id: int) -> bool:
    return user_id == OWNER_ID

def main_keyboard(user_id: int):
    return ReplyKeyboardMarkup(
        ADMIN_KEYBOARD if is_owner(user_id) else USER_KEYBOARD,
        resize_keyboard=True,
        is_persistent=True
    )

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not user:
        return
    referrer = None
    if context.args and context.args[0].startswith("ref_"):
        try:
            referrer = int(context.args[0][4:])
        except ValueError:
            referrer = None
    await db.register_user(user.id, user.username or "", user.first_name or "", referrer)
    await update.message.reply_text(
        "👑 Welcome to OB56 GUILD BOT!\n\n"
        "📤 Upload your Python or ZIP project.\n"
        "📁 Manage your uploaded files.\n"
        "🎁 Invite real new users and earn referral rewards.\n\n"
        "Choose an option below.",
        reply_markup=main_keyboard(user.id)
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "OB56 Help\n\n"
        "• Upload .py or .zip files using Upload File.\n"
        "• My Files shows your uploaded projects.\n"
        "• VIP shows available package information.\n"
        "• Referral gives your personal invitation link.\n"
        "• Support opens the owner contact.\n\n"
        "Uploaded code is stored but is NOT executed by this bot server. "
        "A separate isolated worker is required for safe execution."
    )

async def show_upload_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["awaiting_upload"] = True
    await update.message.reply_text(
        "📤 Send one .py or .zip project file now.\n"
        f"Maximum upload size: {MAX_UPLOAD_MB} MB.\n"
        "For Python projects, include requirements.txt in a ZIP when possible.\n"
        "⚠️ Files are stored for management; uploaded code is not executed on Railway."
    )

async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    doc = update.message.document
    if not user or not doc:
        return
    if doc.file_size and doc.file_size > MAX_UPLOAD_MB * 1024 * 1024:
        await update.message.reply_text(f"File is too large. Limit: {MAX_UPLOAD_MB} MB.")
        return
    name = Path(doc.file_name or "upload.bin").name
    suffix = Path(name).suffix.lower()
    if suffix not in {".py", ".zip", ".txt"}:
        await update.message.reply_text("Unsupported file type. Please send .py, .zip, or .txt.")
        return
    if suffix == ".txt" and not context.user_data.get("awaiting_upload"):
        await update.message.reply_text("First tap Upload File, then send your requirements.txt.")
        return
    user_dir = DATA_DIR / "users" / str(user.id) / "uploads"
    user_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}_{name}"
    destination = user_dir / safe_name
    tg_file = await context.bot.get_file(doc.file_id)
    await tg_file.download_to_drive(custom_path=destination)
    project_id = await db.add_project(user.id, name, str(destination), doc.file_size or 0)
    context.user_data["awaiting_upload"] = False
    await update.message.reply_text(
        f"✅ Upload received successfully!\n"
        f"Project ID: #{project_id}\n"
        f"File: {name}\n"
        "Status: Stored / Not Running\n\n"
        "Open My Files to view your upload."
    )

async def my_files(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rows = await db.list_projects(update.effective_user.id)
    if not rows:
        await update.message.reply_text("📁 You have no uploaded projects yet.")
        return
    lines = ["📁 YOUR UPLOADED FILES", ""]
    for row in rows[:30]:
        lines.append(f"#{row['id']} • {row['filename']} • {row['status']}")
    buttons = [[InlineKeyboardButton(f"Open #{r['id']}", callback_data=f"project:{r['id']}")]
               for r in rows[:20]]
    await update.message.reply_text("\n".join(lines), reply_markup=InlineKeyboardMarkup(buttons))

async def project_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    try:
        project_id = int(q.data.split(":")[1])
    except (ValueError, IndexError):
        return
    row = await db.get_project(project_id, q.from_user.id)
    if not row:
        await q.edit_message_text("Project not found or access denied.")
        return
    text = (
        f"📦 PROJECT #{row['id']}\n"
        f"File: {row['filename']}\n"
        f"Size: {row['size_bytes']} bytes\n"
        f"Status: {row['status']}\n"
        f"Uploaded: {row['created_at']}\n\n"
        "This starter version stores and manages uploads. "
        "Run/Stop/Restart are disabled until a separate isolated worker is configured."
    )
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("🗑 Delete Project", callback_data=f"delete:{project_id}")]
    ])
    await q.edit_message_text(text, reply_markup=keyboard)

async def delete_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    try:
        project_id = int(q.data.split(":")[1])
    except (ValueError, IndexError):
        return
    row = await db.get_project(project_id, q.from_user.id)
    if not row:
        await q.edit_message_text("Project not found or access denied.")
        return
    try:
        Path(row["path"]).unlink(missing_ok=True)
    except OSError:
        log.exception("Could not delete upload")
    await db.delete_project(project_id, q.from_user.id)
    await q.edit_message_text("🗑 Project deleted successfully.")

async def referral(update: Update, context: ContextTypes.DEFAULT_TYPE):
    me = await context.bot.get_me()
    link = f"https://t.me/{me.username}?start=ref_{update.effective_user.id}"
    stats = await db.referral_stats(update.effective_user.id)
    await update.message.reply_text(
        "🎁 YOUR REFERRAL CENTER\n\n"
        f"Your link:\n{link}\n\n"
        f"Successful referrals: {stats['count']}\n"
        f"Hosting reward days earned: {stats['days']}\n\n"
        "Reward: 1 valid new user = 30 days of hosting credit. "
        "Self-referrals and duplicate accounts do not count."
    )

async def vip(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "💎 VIP PACKAGES\n\n"
        "VIP packages are managed by the owner.\n"
        "Contact Support for current availability and payment instructions.\n"
        "Referral rewards are separate from paid VIP."
    )

async def account(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    info = await db.user_summary(user.id)
    await update.message.reply_text(
        "👤 MY ACCOUNT\n\n"
        f"Telegram ID: {user.id}\n"
        f"Username: @{user.username or 'not set'}\n"
        f"Uploaded projects: {info['projects']}\n"
        f"Referral count: {info['referrals']}\n"
        f"Hosting reward days: {info['reward_days']}"
    )

async def support(update: Update, context: ContextTypes.DEFAULT_TYPE):
    url = f"https://t.me/{SUPPORT_USERNAME}"
    keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("🎧 Contact Support", url=url)]])
    await update.message.reply_text(
        f"🎧 OB56 SUPPORT CENTER\n\nContact: @{SUPPORT_USERNAME}",
        reply_markup=keyboard
    )

async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id):
        await update.message.reply_text("Access denied.")
        return
    keyboard = [
        [KeyboardButton("📊 𝗕𝗢𝗧 𝗦𝗧𝗔𝗧𝗜𝗦𝗧𝗜𝗖𝗦"), KeyboardButton("👥 𝗨𝗦𝗘𝗥 𝗠𝗔𝗡𝗔𝗚𝗘𝗥")],
        [KeyboardButton("📁 𝗔𝗟𝗟 𝗙𝗜𝗟𝗘𝗦"), KeyboardButton("🎁 𝗥𝗘𝗙𝗘𝗥𝗥𝗔𝗟 𝗖𝗢𝗡𝗧𝗥𝗢𝗟")],
        [KeyboardButton("📢 𝗕𝗥𝗢𝗔𝗗𝗖𝗔𝗦𝗧"), KeyboardButton("⚙️ 𝗕𝗢𝗧 𝗦𝗘𝗧𝗧𝗜𝗡𝗚𝗦")],
        [KeyboardButton("⬅️ 𝗕𝗔𝗖𝗞 𝗧𝗢 𝗠𝗘𝗡𝗨")]
    ]
    await update.message.reply_text(
        "👑 OWNER ADMIN PANEL\n\nSelect an administration tool.",
        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    )

async def admin_action(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id):
        await update.message.reply_text("Access denied.")
        return
    text = update.message.text
    if text == "📊 𝗕𝗢𝗧 𝗦𝗧𝗔𝗧𝗜𝗦𝗧𝗜𝗖𝗦":
        s = await db.stats()
        await update.message.reply_text(
            f"📊 BOT STATISTICS\nUsers: {s['users']}\nProjects: {s['projects']}\nReferrals: {s['referrals']}"
        )
    elif text == "👥 𝗨𝗦𝗘𝗥 𝗠𝗔𝗡𝗔𝗚𝗘𝗥":
        await update.message.reply_text("👥 User records are stored in the database. Full moderation tools can be added in the next release.")
    elif text == "📁 𝗔𝗟𝗟 𝗙𝗜𝗟𝗘𝗦":
        s = await db.stats()
        await update.message.reply_text(f"📁 Total uploaded projects: {s['projects']}")
    elif text == "🎁 𝗥𝗘𝗙𝗘𝗥𝗥𝗔𝗟 𝗖𝗢𝗡𝗧𝗥𝗢𝗟":
        s = await db.stats()
        await update.message.reply_text(f"🎁 Valid referrals recorded: {s['referrals']}")
    elif text == "📢 𝗕𝗥𝗢𝗔𝗗𝗖𝗔𝗦𝗧":
        context.user_data["broadcast_mode"] = True
        await update.message.reply_text("Send the broadcast message. It will be sent to registered users.")
    elif text == "⚙️ 𝗕𝗢𝗧 𝗦𝗘𝗧𝗧𝗜𝗡𝗚𝗦":
        await update.message.reply_text("⚙️ Settings are controlled through Railway Variables.")
    elif text == "⬅️ 𝗕𝗔𝗖𝗞 𝗧𝗢 𝗠𝗘𝗡𝗨":
        await update.message.reply_text("Main menu", reply_markup=main_keyboard(update.effective_user.id))

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text or ""
    if context.user_data.get("broadcast_mode") and is_owner(update.effective_user.id):
        context.user_data["broadcast_mode"] = False
        ids = await db.all_user_ids()
        sent = failed = 0
        for uid in ids:
            try:
                await context.bot.send_message(uid, text)
                sent += 1
            except Exception:
                failed += 1
        await update.message.reply_text(f"Broadcast finished.\nSent: {sent}\nFailed: {failed}")
        return
    actions = {
        "📤 𝗨𝗣𝗟𝗢𝗔𝗗 𝗙𝗜𝗟𝗘": show_upload_help,
        "📁 𝗠𝗬 𝗙𝗜𝗟𝗘𝗦": my_files,
        "💎 𝗩𝗜𝗣": vip,
        "🎁 𝗥𝗘𝗙𝗘𝗥𝗥𝗔𝗟": referral,
        "👤 𝗠𝗬 𝗔𝗖𝗖𝗢𝗨𝗡𝗧": account,
        "🎧 𝗦𝗨𝗣𝗣𝗢𝗥𝗧": support,
        "👑 𝗔𝗗𝗠𝗜𝗡 𝗣𝗔𝗡𝗘𝗟": admin_panel,
    }
    if text in actions:
        await actions[text](update, context)
    elif text in {
        "📊 𝗕𝗢𝗧 𝗦𝗧𝗔𝗧𝗜𝗦𝗧𝗜𝗖𝗦", "👥 𝗨𝗦𝗘𝗥 𝗠𝗔𝗡𝗔𝗚𝗘𝗥",
        "📁 𝗔𝗟𝗟 𝗙𝗜𝗟𝗘𝗦", "🎁 𝗥𝗘𝗙𝗘𝗥𝗥𝗔𝗟 𝗖𝗢𝗡𝗧𝗥𝗢𝗟",
        "📢 𝗕𝗥𝗢𝗔𝗗𝗖𝗔𝗦𝗧", "⚙️ 𝗕𝗢𝗧 𝗦𝗘𝗧𝗧𝗜𝗡𝗚𝗦",
        "⬅️ 𝗕𝗔𝗖𝗞 𝗧𝗢 𝗠𝗘𝗡𝗨"
    }:
        await admin_action(update, context)
    else:
        await update.message.reply_text("Please choose an option from the menu or use /help.")

async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    log.exception("Unhandled error", exc_info=context.error)

def main():
    if not BOT_TOKEN:
        raise SystemExit("BOT_TOKEN is missing. Set it in Railway Variables.")
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CallbackQueryHandler(project_callback, pattern=r"^project:"))
    app.add_handler(CallbackQueryHandler(delete_callback, pattern=r"^delete:"))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_document))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_error_handler(error_handler)
    log.info("Starting OB56 GUILD BOT")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
