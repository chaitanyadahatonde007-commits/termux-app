# 🧠 O.M.N.I. AI — Open Multi-Network Intelligence

**The Ultimate Free AI Assistant for Termux**

O.M.N.I. is a fully automated AI assistant that uses **every free AI on the planet** to:
- 💻 Write, debug, and run code
- 📱 Generate complete apps and websites
- 🎨 Create images and art
- 🎬 Generate and edit videos
- 🔍 Research and scrape the web
- 📁 Manage files and automate tasks
- 🗣️ Chat via CLI, Telegram, or Web UI

## Quick Start
```bash
bash setup.sh
python3 main.py
```

## Free AI Providers Used
| Provider | What It Does | Free Tier |
|----------|-------------|-----------|
| Groq | Ultra-fast LLM (Llama3, Mixtral) | 14,400 req/day |
| HuggingFace | Images, audio, translation, everything | 1000 req/day |
| Together AI | Code gen, chat, embeddings | $25 free credit |
| Google Gemini | Multimodal reasoning | 60 req/min |
| Anthropic (free) | Claude reasoning | Limited free |
| Replicate | Video, image, audio gen | Free tier |
| Serper | Web search | 2500 free queries |
| DuckDuckGo | Unlimited web search | FREE forever |

## Architecture
```
omni-ai/
├── main.py              # Entry point
├── core/
│   ├── orchestrator.py  # Main AI brain
│   ├── permission.py    # Permission system
│   ├── provider_manager.py # Manages all AI providers
│   └── memory.py        # Conversation memory
├── modules/
│   ├── coder.py         # Code generation & execution
│   ├── app_builder.py   # App & website generation
│   ├── image_gen.py     # Image generation
│   ├── video_gen.py     # Video generation
│   ├── web_research.py  # Web search & scraping
│   ├── file_manager.py  # File operations
│   └── automator.py     # Task automation
├── interfaces/
│   ├── cli.py           # Terminal interface
│   ├── telegram_bot.py  # Telegram bot
│   └── web_ui.py        # Web browser interface
├── services/
│   └── ai_providers.py  # All AI provider implementations
├── templates/
│   └── index.html       # Web UI template
├── static/              # CSS, JS for web UI
├── config/
│   └── settings.json    # Configuration
├── logs/                # Activity logs
├── setup.sh             # One-click installer
└── requirements.txt     # Python dependencies
```
