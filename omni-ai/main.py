#!/usr/bin/env python3
"""
O.M.N.I. AI — Open Multi-Network Intelligence
Main entry point.

Usage:
    python3 main.py              # Start CLI interface
    python3 main.py --cli        # Start CLI interface
    python3 main.py --telegram   # Start Telegram bot
    python3 main.py --web        # Start Web UI
    python3 main.py --all        # Start all interfaces
    python3 main.py --setup      # Run first-time setup
"""

import os
import sys
import argparse

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def print_banner():
    """Print the O.M.N.I. AI banner."""
    banner = """
\033[1;36m
   ╔══════════════════════════════════════════════════════════╗
   ║                                                          ║
   ║   ██████╗ ███╗   ███╗███╗   ██╗██╗    █████╗ ██╗        ║
   ║  ██╔═══██╗████╗ ████║████╗  ██║██║   ██╔══██╗██║        ║
   ║  ██║   ██║██╔████╔██║██╔██╗ ██║██║   ███████║██║        ║
   ║  ██║   ██║██║╚██╔╝██║██║╚██╗██║██║   ██╔══██║██║        ║
   ║  ╚██████╔╝██║ ╚═╝ ██║██║ ╚████║██║██╗██║  ██║███████╗   ║
   ║   ╚═════╝ ╚═╝     ╚═╝╚═╝  ╚═══╝╚═╝╚═╝╚═╝  ╚═╝╚══════╝   ║
   ║                                                          ║
   ║   Open Multi-Network Intelligence v1.0                   ║
   ║   The AI that uses every AI on the planet 🌍             ║
   ║                                                          ║
   ╚══════════════════════════════════════════════════════════╝
\033[0m"""
    print(banner)


def run_setup():
    """Run first-time setup wizard."""
    print_banner()
    print("\033[1;33m🔧 O.M.N.I. AI — First-Time Setup Wizard\033[0m\n")

    config_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config")
    os.makedirs(config_dir, exist_ok=True)
    env_file = os.path.join(config_dir, ".env")

    print("Let's set up your free AI providers!\n")
    print("You need at least ONE provider for full functionality.")
    print("All providers below have FREE tiers.\n")

    providers = [
        {
            "name": "Groq",
            "env": "GROQ_API_KEY",
            "url": "https://console.groq.com",
            "desc": "⚡ Ultra-fast LLM (Llama3, Mixtral) — 14,400 req/day FREE",
            "priority": 1
        },
        {
            "name": "Google Gemini",
            "env": "GEMINI_API_KEY",
            "url": "https://aistudio.google.com",
            "desc": "🧠 Multimodal AI (text + images) — FREE",
            "priority": 2
        },
        {
            "name": "Together AI",
            "env": "TOGETHER_API_KEY",
            "url": "https://api.together.xyz",
            "desc": "💻 Code-optimized LLMs — $25 FREE credit",
            "priority": 3
        },
        {
            "name": "HuggingFace",
            "env": "HF_API_KEY",
            "url": "https://huggingface.co/settings/tokens",
            "desc": "🎨 Images, audio, translation — FREE",
            "priority": 4
        },
        {
            "name": "Replicate",
            "env": "REPLICATE_API_TOKEN",
            "url": "https://replicate.com",
            "desc": "🎬 Video generation, advanced models — FREE tier",
            "priority": 5
        },
        {
            "name": "OpenRouter",
            "env": "OPENROUTER_API_KEY",
            "url": "https://openrouter.ai",
            "desc": "🔀 Access many free models — FREE",
            "priority": 6
        }
    ]

    env_lines = []

    for p in providers:
        print(f"\033[1;36m{p['name']}\033[0m")
        print(f"  {p['desc']}")
        print(f"  Get key at: \033[4m{p['url']}\033[0m")

        key = input(f"  Enter API key (or press Enter to skip): ").strip()

        if key:
            env_lines.append(f'{p["env"]}="{key}"')
            print(f"  ✅ {p['name']} configured!\n")
        else:
            print(f"  ⏭️  Skipped\n")

    # Telegram bot setup
    print("\033[1;36mTelegram Bot\033[0m (optional)")
    print("  Chat with O.M.N.I. AI via Telegram!")
    print("  Get token from: @BotFather on Telegram")
    tg_token = input("  Enter bot token (or press Enter to skip): ").strip()
    if tg_token:
        env_lines.append(f'TELEGRAM_BOT_TOKEN="{tg_token}"')
        print("  ✅ Telegram bot configured!\n")

    # Save .env file
    with open(env_file, 'w') as f:
        f.write("# O.M.N.I. AI — API Keys Configuration\n")
        f.write(f"# Generated: {__import__('datetime').datetime.now().isoformat()}\n\n")
        for line in env_lines:
            f.write(line + '\n')

    print(f"\n\033[1;32m✅ Setup complete! Configuration saved to:\033[0m")
    print(f"   {env_file}")
    print(f"\n\033[1;33m🚀 To start O.M.N.I. AI:\033[0m")
    print(f"   python3 main.py          # CLI mode")
    print(f"   python3 main.py --web    # Web UI mode")
    print(f"   python3 main.py --all    # All interfaces\n")


def start_cli():
    """Start the CLI interface."""
    from interfaces.cli import CLIInterface
    cli = CLIInterface()
    cli.start()


def start_telegram():
    """Start the Telegram bot."""
    from interfaces.telegram_bot import TelegramBot
    bot = TelegramBot()
    bot.start()


def start_web(port=5000):
    """Start the Web UI."""
    from interfaces.web_ui import WebUI
    webui = WebUI()
    webui.start(port=port)


def start_all(port=5000):
    """Start all interfaces in parallel."""
    import threading

    print_banner()
    print("\033[1;32m🚀 Starting all interfaces...\033[0m\n")

    # Start web UI in background thread
    def run_web():
        try:
            from interfaces.web_ui import WebUI
            webui = WebUI()
            webui.start(port=port)
        except Exception as e:
            print(f"Web UI error: {e}")

    web_thread = threading.Thread(target=run_web, daemon=True)
    web_thread.start()

    # Start Telegram bot in background thread
    def run_telegram():
        try:
            from interfaces.telegram_bot import TelegramBot
            bot = TelegramBot()
            bot.start()
        except Exception as e:
            print(f"Telegram error: {e}")

    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if tg_token:
        tg_thread = threading.Thread(target=run_telegram, daemon=True)
        tg_thread.start()
    else:
        print("⏭️  Telegram bot skipped (no token set)")

    print(f"\n✅ Web UI: http://localhost:{port}")
    print(f"✅ CLI: Ready (see below)\n")

    # Start CLI in main thread
    start_cli()


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="O.M.N.I. AI — Open Multi-Network Intelligence"
    )
    parser.add_argument('--cli', action='store_true', help='Start CLI interface')
    parser.add_argument('--telegram', action='store_true', help='Start Telegram bot')
    parser.add_argument('--web', action='store_true', help='Start Web UI')
    parser.add_argument('--all', action='store_true', help='Start all interfaces')
    parser.add_argument('--setup', action='store_true', help='Run setup wizard')
    parser.add_argument('--port', type=int, default=5000, help='Web UI port')

    args = parser.parse_args()

    if args.setup:
        run_setup()
    elif args.telegram:
        print_banner()
        start_telegram()
    elif args.web:
        print_banner()
        start_web(args.port)
    elif args.all:
        start_all(args.port)
    else:
        # Default: CLI mode
        start_cli()


if __name__ == "__main__":
    main()
