import os
import sqlite3
from telegram import Update
from telegram.ext import Application, CommandHandler, ChatJoinRequestHandler, ContextTypes
from flask import Flask
from threading import Thread

# --- 1. KEEP ALIVE (For Free Hosting) ---
app = Flask('')

@app.route('/')
def home():
    return "BRAutoJoint is Alive!"

def run_http():
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port)

def keep_alive():
    t = Thread(target=run_http)
    t.start()

# --- 2. DATABASE (SaaS Logic) ---
def init_db():
    conn = sqlite3.connect('brautojoint.db')
    c = conn.cursor()
    # Stores Channel ID, Welcome Message, and Premium Status
    c.execute('''CREATE TABLE IF NOT EXISTS channels
                 (chat_id TEXT PRIMARY KEY, welcome_text TEXT, is_premium INTEGER)''')
    conn.commit()
    conn.close()

# --- 3. COMMAND: /set_welcome ---
async def set_welcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Only works in private chat with the bot
    if update.effective_chat.type != "private":
        await update.message.reply_text("⚠️ Please use this command in private chat with me.")
        return

    args = context.args
    if len(args) < 2:
        await update.message.reply_text(
            "❌ **Usage:**\n"
            "`/set_welcome -100123456789 Hello and Welcome!`\n\n"
            "*(Replace -100... with your Channel ID)*",
            parse_mode="Markdown"
        )
        return

    chat_id = args[0]
    welcome_text = ' '.join(args[1:])
    
    conn = sqlite3.connect('brautojoint.db')
    c = conn.cursor()
    # Default is_premium = 0 (Free User)
    c.execute("INSERT OR REPLACE INTO channels (chat_id, welcome_text, is_premium) VALUES (?, ?, 0)", 
              (chat_id, welcome_text))
    conn.commit()
    conn.close()
    
    await update.message.reply_text(f"✅ **Saved!**\nChannel: `{chat_id}`\nMessage: {welcome_text}", parse_mode="Markdown")

# --- 4. AUTO APPROVE LOGIC ---
async def auto_approve(update: Update, context: ContextTypes.DEFAULT_TYPE):
    request = update.chat_join_request
    chat = request.chat
    user = request.from_user
    
    print(f"Request from {user.first_name} for {chat.title}")

    # Approve the user instantly
    try:
        await context.bot.approve_chat_join_request(chat_id=chat.id, user_id=user.id)
        
        # Check Database for Custom Message
        conn = sqlite3.connect('brautojoint.db')
        c = conn.cursor()
        c.execute("SELECT welcome_text, is_premium FROM channels WHERE chat_id=?", (str(chat.id),))
        result = c.fetchone()
        conn.close()

        # Prepare Message
        if result:
            welcome_text, is_premium = result
            final_msg = f"👋 {welcome_text}"
            
            # MONETIZATION: Add Ad for Free Users
            if is_premium == 0:
                final_msg += "\n\n🤖 *Powered by BRAutoJoint*"
        else:
            # Default message if they haven't set one
            final_msg = f"👋 Welcome to {chat.title}!\n\n🤖 *Approved by BRAutoJoint*"

        # Send Private Message to User
        await context.bot.send_message(chat_id=user.id, text=final_msg, parse_mode="Markdown")

    except Exception as e:
        print(f"Error: {e}")

# --- 5. RUN BOT ---
def main():
    init_db() # Start DB
    keep_alive() # Start Web Server
    
    # Get Token from Environment Variable
    TOKEN = os.environ.get("TELEGRAM_TOKEN")
    
    if not TOKEN:
        print("❌ Error: No TELEGRAM_TOKEN found.")
        return

    application = Application.builder().token(TOKEN).build()

    # Handlers
    application.add_handler(CommandHandler("set_welcome", set_welcome))
    application.add_handler(ChatJoinRequestHandler(auto_approve))

    print("BRAutoJoint is Running...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()