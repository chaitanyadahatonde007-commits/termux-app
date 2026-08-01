"""
O.M.N.I. AI — Telegram Bot Interface
Chat with O.M.N.I. AI via Telegram.
"""

import os
import sys
import asyncio
import logging
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.orchestrator import Orchestrator

# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)


class TelegramBot:
    """
    Telegram bot interface for O.M.N.I. AI.
    Chat with the AI from anywhere via Telegram.
    """

    def __init__(self):
        self.orchestrator = None
        self.authorized_users = set()

    def start(self, token: str = None):
        """Start the Telegram bot."""
        if token is None:
            token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
            if not token:
                print("❌ Telegram bot token not found!")
                print()
                print("To set up the Telegram bot:")
                print("1. Open Telegram and search for @BotFather")
                print("2. Send /newbot and follow instructions")
                print("3. Copy the bot token")
                print("4. Run: python3 telegram_bot.py YOUR_TOKEN")
                print("   Or set: export TELEGRAM_BOT_TOKEN=YOUR_TOKEN")
                return

        print("🤖 Starting O.M.N.I. AI Telegram Bot...")

        # Initialize orchestrator
        self.orchestrator = Orchestrator()

        try:
            from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
            from telegram.ext import (
                Application, CommandHandler, MessageHandler,
                CallbackQueryHandler, filters, ContextTypes
            )

            async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
                """Handle /start command."""
                user_id = update.effective_user.id
                self.authorized_users.add(user_id)

                welcome = """🧠 **O.M.N.I. AI — Open Multi-Network Intelligence**

Welcome! I'm your personal AI assistant that can:
💻 Write & execute code
📱 Build apps & websites
🎨 Generate images & art
🎬 Create videos & music
🔍 Research the web
📁 Manage files
🤖 Automate tasks

Just send me a message and I'll help!

**Commands:**
/start — Welcome message
/help — Show all capabilities
/status — System status
/settings — Configure API keys
/modules — List all modules
/new — New conversation

Type anything to get started! 🚀"""

                await update.message.reply_text(welcome, parse_mode='Markdown')

            async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
                """Handle /help command."""
                response = self.orchestrator._show_help()
                await update.message.reply_text(response, parse_mode='Markdown')

            async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
                """Handle /status command."""
                response = self.orchestrator._show_status()
                await update.message.reply_text(response, parse_mode='Markdown')

            async def settings_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
                """Handle /settings command."""
                response = self.orchestrator._show_settings()
                await update.message.reply_text(response, parse_mode='Markdown')

            async def new_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
                """Handle /new command."""
                self.orchestrator.memory.new_conversation()
                await update.message.reply_text("🆕 New conversation started!")

            async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
                """Handle regular messages."""
                user_id = update.effective_user.id
                user_input = update.message.text

                if not user_input:
                    return

                # Show typing indicator
                await context.bot.send_chat_action(
                    chat_id=update.effective_chat.id,
                    action="typing"
                )

                # Set up callbacks for permission system
                async def ask_permission(message):
                    keyboard = [
                        [
                            InlineKeyboardButton("✅ Approve", callback_data="perm_yes"),
                            InlineKeyboardButton("❌ Deny", callback_data="perm_no"),
                        ],
                        [
                            InlineKeyboardButton("🔄 Auto-approve", callback_data="perm_auto"),
                        ]
                    ]
                    reply_markup = InlineKeyboardMarkup(keyboard)
                    await update.message.reply_text(
                        message, reply_markup=reply_markup, parse_mode='Markdown'
                    )

                # Process with orchestrator
                try:
                    response = await self.orchestrator.process(user_input)

                    if response == "__QUIT__":
                        await update.message.reply_text("👋 Goodbye!")
                        return

                    # Split long messages (Telegram limit: 4096 chars)
                    if len(response) > 4000:
                        chunks = [response[i:i+4000] for i in range(0, len(response), 4000)]
                        for chunk in chunks:
                            await update.message.reply_text(chunk, parse_mode='Markdown')
                    else:
                        await update.message.reply_text(response, parse_mode='Markdown')

                except Exception as e:
                    # If markdown fails, send as plain text
                    try:
                        await update.message.reply_text(response)
                    except:
                        await update.message.reply_text(f"❌ Error: {str(e)}")

            async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
                """Handle button callbacks."""
                query = update.callback_query
                await query.answer()

                if query.data == "perm_yes":
                    await query.edit_message_text("✅ Approved!")
                elif query.data == "perm_no":
                    await query.edit_message_text("❌ Denied!")
                elif query.data == "perm_auto":
                    await query.edit_message_text("🔄 Auto-approved for this session!")

            # Build application
            app = Application.builder().token(token).build()

            # Add handlers
            app.add_handler(CommandHandler("start", start_command))
            app.add_handler(CommandHandler("help", help_command))
            app.add_handler(CommandHandler("status", status_command))
            app.add_handler(CommandHandler("settings", settings_command))
            app.add_handler(CommandHandler("new", new_command))
            app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
            app.add_handler(CallbackQueryHandler(handle_callback))

            print("✅ Telegram bot started!")
            print("📱 Open Telegram and search for your bot to start chatting.")

            # Run the bot
            app.run_polling(drop_pending_updates=True)

        except ImportError:
            print("❌ python-telegram-bot not installed!")
            print("Run: pip install python-telegram-bot")
        except Exception as e:
            print(f"❌ Bot error: {str(e)}")


def main():
    """Entry point for Telegram bot."""
    token = sys.argv[1] if len(sys.argv) > 1 else None
    bot = TelegramBot()
    bot.start(token)


if __name__ == "__main__":
    main()
