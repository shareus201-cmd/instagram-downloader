import logging
import os
import tempfile
import json
from pathlib import Path
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    MessageHandler,
    CallbackQueryHandler,
    filters,
    ContextTypes,
)
import asyncio

# Load config safely
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_USER_ID = int(os.getenv("ADMIN_USER_ID", "0").strip())

APPROVED_FILE = "/tmp/approved_users.json"
ALLOWED_DOMAINS = ["instagram.com"] 

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

def load_approved():
    if Path(APPROVED_FILE).exists():
        with open(APPROVED_FILE, "r") as f:
            return set(json.load(f))
    return set()

def save_approved(users):
    with open(APPROVED_FILE, "w") as f:
        json.dump(list(users), f)

approved_users = load_approved()

async def handle_msg(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id in approved_users:
        url = update.message.text.strip()
        if not any(d in url for d in ALLOWED_DOMAINS):
            await update.message.reply_text(f"Send a link from: {', '.join(ALLOWED_DOMAINS)}")
            return
        try:
            await update.message.reply_text("⏳ Downloading...")
            with tempfile.TemporaryDirectory() as tmp:
                ydl_opts = {
                    'outtmpl': os.path.join(tmp, '%(title).50s.%(ext)s'),
                    'format': 'best[height<=480][filesize<50M]',
                    'noplaylist': True,
                    'quiet': False,
                }
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(url, download=True)
                    path = ydl.prepare_filename(info)
                with open(path, 'rb') as f:
                    await update.message.reply_video(video=f)
        except Exception as e:
            logging.error(f"Error: {e}")
            await update.message.reply_text("❌ Failed.")
        return

    await update.message.reply_text("📩 Request sent to admin.")
    btn = InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ Approve", callback_data=f"approve_{user_id}"),
        InlineKeyboardButton("❌ Ignore", callback_data="ignore")
    ]])
    await context.bot.send_message(
        chat_id=ADMIN_USER_ID,
        text=f"🔔 New user:\nID: `{user_id}`",
        reply_markup=btn,
        parse_mode="Markdown"
    )

async def handle_btn(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.from_user.id != ADMIN_USER_ID:
        await query.edit_message_text("🚫 Only admin.")
        return
    data = query.data
    if data.startswith("approve_"):
        uid = int(data.split("_")[1])
        approved_users.add(uid)
        save_approved(approved_users)
        await query.edit_message_text("✅ Approved!")
        await context.bot.send_message(uid, "🎉 Approved! Send a link.")
    else:
        await query.edit_message_text("🔕 Ignored.")

async def main():
    if not BOT_TOKEN or ADMIN_USER_ID == 0:
        logging.error("❌ Missing BOT_TOKEN or ADMIN_USER_ID")
        return
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_msg))
    app.add_handler(CallbackQueryHandler(handle_btn))
    await app.initialize()
    await app.start()
    await app.updater.start_polling()
    logging.info("🚀 Bot is running on Railway!")
    await asyncio.Event().wait()

if __name__ == "__main__":
    asyncio.run(main())