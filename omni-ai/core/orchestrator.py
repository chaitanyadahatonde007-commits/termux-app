"""
O.M.N.I. AI — Orchestrator
The central brain that routes requests to the right module.
"""

import os
import re
import json
import asyncio
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime

from .permission import PermissionManager
from .memory import Memory
from services.ai_providers import AIProviderManager


class Orchestrator:
    """
    Central orchestrator that:
    1. Understands user intent
    2. Routes to the right module
    3. Manages conversations
    4. Handles multi-step tasks
    5. Provides unified interface
    """

    def __init__(self, base_dir: str = None):
        if base_dir is None:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

        self.base_dir = base_dir
        self.config_dir = os.path.join(base_dir, "config")

        # Initialize core components
        self.permission = PermissionManager(self.config_dir)
        self.providers = AIProviderManager(self.config_dir)
        self.memory = Memory(self.config_dir)

        # Initialize modules (lazy loaded)
        self._modules = {}
        self._init_modules()

        # Display callback
        self._display_fn = None
        self._input_fn = None

    def _init_modules(self):
        """Initialize all modules."""
        from modules.coder import CoderModule
        from modules.app_builder import AppBuilderModule
        from modules.image_gen import ImageGenModule
        from modules.video_gen import VideoGenModule
        from modules.web_research import WebResearchModule
        from modules.file_manager import FileManagerModule
        from modules.automator import AutomatorModule
        from modules.deployer import DeployerModule
        from modules.local_llm import LocalLLMModule

        self._modules = {
            "coder": CoderModule(self.permission, self.providers, self.memory),
            "app_builder": AppBuilderModule(self.permission, self.providers, self.memory),
            "image_gen": ImageGenModule(self.permission, self.providers, self.memory),
            "video_gen": VideoGenModule(self.permission, self.providers, self.memory),
            "web_research": WebResearchModule(self.permission, self.providers, self.memory),
            "file_manager": FileManagerModule(self.permission, self.providers, self.memory),
            "automator": AutomatorModule(self.permission, self.providers, self.memory),
            "deployer": DeployerModule(self.permission, self.providers, self.memory),
            "local_llm": LocalLLMModule(self.permission, self.providers, self.memory),
        }

    def set_callbacks(self, display_fn, input_fn):
        """Set display and input callbacks for the current interface."""
        self._display_fn = display_fn
        self._input_fn = input_fn
        self.permission.set_callbacks(input_fn, display_fn)

    async def process(self, user_input: str) -> str:
        """
        Main entry point: process user input and return response.
        """
        user_input = user_input.strip()
        if not user_input:
            return "❓ Please enter a command or question."

        # Save user message to memory
        self.memory.add_message("user", user_input)

        # Check for special commands
        special = self._handle_special_commands(user_input)
        if special:
            return special

        # Classify intent and route to module
        module_name, confidence = await self._classify_intent(user_input)

        if confidence > 0.7 and module_name in self._modules:
            # Route to specific module
            module = self._modules[module_name]
            try:
                result = await module.process(user_input)
                response = result.get("message", str(result))
            except Exception as e:
                response = f"❌ Error in {module_name}: {str(e)}\n\nLet me try a different approach..."
                # Fallback to general AI
                response = await self._general_chat(user_input)
        else:
            # General chat with AI
            response = await self._general_chat(user_input)

        # Save assistant response
        self.memory.add_message("assistant", response)
        return response

    async def _classify_intent(self, query: str) -> Tuple[str, float]:
        """Classify user intent to determine which module to use."""
        query_lower = query.lower()

        # Keyword-based classification (fast, no API call)
        keyword_scores = {
            "coder": [
                "code", "program", "script", "function", "class", "debug",
                "compile", "execute", "run code", "write code", "python",
                "javascript", "bash", "algorithm", "bug", "error in code",
                "write a program", "coding", "developer", "api endpoint",
                "regex", "database query", "sql", "write a", "write me",
                "scraper", "crawler", "parser", "sorting", "calculator",
                "fibonacci", "factorial", "loop", "array", "list",
                "data structure", "linked list", "binary tree", "hash",
                "encryption", "decryption", "websocket", "multithreading",
                "threading", "async", "await", "import", "library",
                "package", "module", "test", "unit test", "pytest",
                "refactor", "optimize", "performance", "memory",
                "recursive", "iteration", "string manipulation",
                "file handler", "json parser", "csv reader", "web server",
                "http", "tcp", "udp", "socket", "api", "rest", "graphql",
                "database", "mysql", "postgres", "sqlite", "mongodb"
            ],
            "app_builder": [
                "app", "website", "web app", "webapp", "landing page",
                "portfolio", "dashboard", "frontend", "backend", "full stack",
                "react", "flask", "django", "express", "nextjs", "build me",
                "create a site", "make a website", "web application",
                "mobile app", "pwa", "rest api", "graphql"
            ],
            "image_gen": [
                "image", "picture", "photo", "illustration", "draw", "paint",
                "art", "logo", "icon", "banner", "thumbnail", "poster",
                "generate image", "create picture", "make art", "design",
                "wallpaper", "avatar", "meme", "infographic", "visual",
                "anime", "cartoon", "pixel art", "sketch", "portrait",
                "landscape", "watercolor", "oil painting", "digital art",
                "3d render", "cyberpunk", "fantasy art", "minimalist",
                "realistic photo", "photograph", "graphic", "illustrate",
                "generate a photo", "create an image", "make a picture",
                "sunset photo", "mountain photo", "nature photo",
                "generate a realistic", "create a realistic",
                "ai art", "ai image", "ai picture", "ai photo",
                "dall-e", "stable diffusion", "midjourney", "flux"
            ],
            "video_gen": [
                "video", "movie", "animation", "gif", "slideshow", "clip",
                "film", "timelapse", "motion", "cinematic", "footage",
                "music", "audio", "sound", "podcast", "voice", "tts",
                "generate video", "create video", "make video",
                "mp4", "avi", "mov", "mkv", "animated", "cartoon video",
                "intro", "outro", "transition", "montage", "edit video",
                "trim video", "merge video", "convert video", "subtitle",
                "ocean waves", "sunset video", "nature video", "timelapse",
                "background music", "generate music", "create music",
                "make a video", "create a video", "generate a video"
            ],
            "web_research": [
                "search", "find", "look up", "research", "scrape", "browse",
                "what is", "who is", "where is", "how to", "latest news",
                "trending", "compare prices", "download from", "fetch",
                "summarize url", "read article", "web page", "website",
                "google", "bing", "wikipedia", "stackoverflow",
                "information about", "tell me about", "learn about",
                "current", "recent", "today", "yesterday", "this week",
                "search for", "look for", "find me", "search the",
                "latest", "news about", "information on", "details about"
            ],
            "file_manager": [
                "file", "folder", "directory", "create file", "read file",
                "delete file", "copy", "move", "rename", "compress", "zip",
                "unzip", "extract", "list files", "organize", "find file",
                "convert csv", "convert json", "pdf", "document"
            ],
            "automator": [
                "automate", "schedule", "cron", "timer", "reminder", "alarm",
                "workflow", "pipeline", "monitor", "backup", "batch",
                "every hour", "every day", "recurring", "notification",
                "set up", "configure", "system", "health", "status",
                "set a reminder", "remind me", "remind", "scheduled",
                "daily task", "hourly check", "weekly backup", "auto",
                "automatic", "repeatedly", "periodically", "interval"
            ],
            "deployer": [
                "deploy", "publish", "host", "put online", "go live",
                "github pages", "netlify", "vercel", "surge", "firebase",
                "cloudflare", "railway", "render", "make public",
                "share online", "upload to", "push to"
            ],
            "local_llm": [
                "local model", "local ai", "local llm", "offline ai",
                "download model", "use model", "ollama", "llama.cpp",
                "tinyllama", "mistral", "phi-3", "llama3", "gemma",
                "qwen", "deepseek", "run locally", "on device",
                "benchmark model", "model status", "switch model",
                "offline", "no internet", "on my phone", "on device",
                "llama.cpp setup", "install llama", "gguf", "quantized"
            ]
        }

        scores = {}
        for module, keywords in keyword_scores.items():
            score = 0
            for keyword in keywords:
                if keyword in query_lower:
                    # Longer keyword matches are more specific
                    score += len(keyword.split())
            scores[module] = score

        if scores:
            best_module = max(scores, key=scores.get)
            max_score = scores[best_module]
            # Normalize confidence
            confidence = min(max_score / 5.0, 1.0)

            if confidence > 0.3:
                return best_module, confidence

        # If no clear intent, use AI to classify
        try:
            classification = await self.providers.generate_text(
                prompt=f"Classify this request into one category: "
                       f"coder, app_builder, image_gen, video_gen, web_research, "
                       f"file_manager, automator, or general_chat.\n\n"
                       f"Request: {query}\n\n"
                       f"Respond with ONLY the category name, nothing else.",
                max_tokens=20,
                temperature=0.1
            )
            category = classification.strip().lower().replace(" ", "_")
            if category in self._modules:
                return category, 0.8
        except:
            pass

        return "general_chat", 0.5

    async def _general_chat(self, query: str) -> str:
        """Handle general conversation using AI."""
        system_prompt = self.memory.get_system_prompt()
        messages = self.memory.get_context_messages(20)

        try:
            response = await self.providers.generate_text(
                prompt=query,
                messages=messages,
                system_prompt=system_prompt,
                max_tokens=4096,
                temperature=0.7
            )
            return response
        except Exception as e:
            return f"❌ I encountered an error: {str(e)}\n\n" \
                   f"Please check your API keys in settings. Use 'setup' to configure."

    def _handle_special_commands(self, query: str) -> Optional[str]:
        """Handle special built-in commands."""
        cmd = query.lower().strip()

        if cmd in ("help", "?", "/help"):
            return self._show_help()
        elif cmd in ("status", "/status"):
            return self._show_status()
        elif cmd in ("modules", "/modules"):
            return self._show_modules()
        elif cmd in ("settings", "/settings", "config"):
            return self._show_settings()
        elif cmd.startswith("set key") or cmd.startswith("add key"):
            return self._handle_set_key(query)
        elif cmd in ("projects", "/projects"):
            return self._show_projects()
        elif cmd in ("history", "/history"):
            return self._show_history()
        elif cmd in ("new chat", "new conversation", "/new"):
            self.memory.new_conversation()
            return "🆕 **New conversation started!**"
        elif cmd in ("clear", "/clear"):
            return "\n" * 50 + "🧹 **Screen cleared!**"
        elif cmd in ("providers", "/providers", "free providers"):
            return self.providers.get_free_provider_guide()
        elif cmd in ("about", "/about"):
            return self._show_about()
        elif cmd in ("quit", "exit", "/quit", "/exit"):
            return "__QUIT__"

        return None

    def _show_help(self) -> str:
        """Show help message."""
        return """🧠 **O.M.N.I. AI — Help**

**🎯 Just tell me what you want!** I'll figure out the best way to do it.

**💻 Coding:**
- "Write a Python script to scrape Wikipedia"
- "Create a REST API with Flask"
- "Debug this code: [paste code]"
- "Convert this JavaScript to Python"

**📱 Apps & Websites:**
- "Build me a portfolio website"
- "Create a todo app with React"
- "Make a Flask blog application"
- "Design a landing page for my startup"

**🎨 Images:**
- "Generate a realistic photo of a sunset"
- "Create a logo for my app"
- "Make an anime character illustration"
- "Design a poster for my event"

**🎬 Videos & Audio:**
- "Generate a video of ocean waves"
- "Create a slideshow from my images"
- "Generate background music"
- "Convert video to GIF"

**🔍 Research:**
- "Search for latest AI developments"
- "Scrape this webpage: [URL]"
- "Summarize this article: [URL]"
- "Find the best Python tutorials"

**📁 Files:**
- "List files in my home directory"
- "Create a new file with content..."
- "Compress this folder into a zip"
- "Organize my downloads by file type"

**🤖 Automation:**
- "Schedule a daily backup"
- "Set a reminder for tomorrow at 10am"
- "Create a workflow to process data"
- "Monitor my website uptime"

**⚙️ Commands:**
- `help` — Show this help
- `status` — System status
- `modules` — List all modules
- `settings` — Show settings
- `set key [provider] [key]` — Set API key
- `projects` — List projects
- `new chat` — Start new conversation
- `about` — About O.M.N.I. AI
- `quit` — Exit
"""

    def _show_status(self) -> str:
        """Show system status."""
        provider_status = self.providers.get_status()
        perm_stats = self.permission.get_stats()
        mem_summary = self.memory.get_summary()

        enabled_count = sum(1 for p in provider_status.values() if p['enabled'])
        total_count = len(provider_status)

        status = f"""📊 **O.M.N.I. AI Status**

**🔌 AI Providers:** {enabled_count}/{total_count} enabled
"""
        for name, info in provider_status.items():
            icon = "✅" if info['enabled'] else "❌"
            key_icon = "🔑" if info['has_key'] else "🔑❌"
            status += f"  {icon} {info['name']} ({info['type']}) {key_icon}\n"

        status += f"""
**🔒 Permissions:**
  Total: {perm_stats['total_requests']}
  Approved: {perm_stats['approved']}
  Denied: {perm_stats['denied']}
  Auto-approved: {perm_stats['auto_approved']}
  Active rules: {perm_stats['active_rules']}

**🧠 Memory:**
  Conversations: {mem_summary['conversations']}
  Total messages: {mem_summary['total_messages']}
  Preferences: {mem_summary['preferences']}
  Projects: {mem_summary['projects']}
"""
        return status

    def _show_modules(self) -> str:
        """Show all available modules."""
        msg = "🧩 **Available Modules:**\n\n"
        for name, module in self._modules.items():
            desc = module.get_description().split('\n')[0]
            msg += f"**{name}:** {desc}\n\n"
        return msg

    def _show_settings(self) -> str:
        """Show current settings."""
        provider_status = self.providers.get_status()

        msg = "⚙️ **Settings**\n\n**API Keys:**\n"
        for name, info in provider_status.items():
            if info['type'] != 'search':  # Skip search providers
                status = "✅ Set" if info['has_key'] else "❌ Not set"
                msg += f"  {info['name']}: {status}\n"

        msg += "\n**To set an API key:**\n"
        msg += "  `set key groq YOUR_API_KEY`\n"
        msg += "  `set key gemini YOUR_API_KEY`\n"
        msg += "  `set key together YOUR_API_KEY`\n"
        msg += "  `set key huggingface YOUR_API_KEY`\n"
        msg += "  `set key replicate YOUR_API_KEY`\n"
        msg += "  `set key openrouter YOUR_API_KEY`\n"
        msg += "  `set key anthropic YOUR_API_KEY`\n"

        msg += "\n**Get Free API Keys:**\n"
        msg += "  🔗 Groq: https://console.groq.com (instant, free)\n"
        msg += "  🔗 Gemini: https://aistudio.google.com (instant, free)\n"
        msg += "  🔗 Together: https://api.together.xyz ($25 free)\n"
        msg += "  🔗 HuggingFace: https://huggingface.co/settings/tokens\n"
        msg += "  🔗 Replicate: https://replicate.com (free tier)\n"
        msg += "  🔗 OpenRouter: https://openrouter.ai (free models)\n"

        return msg

    def _handle_set_key(self, query: str) -> str:
        """Handle setting an API key."""
        parts = query.split()
        if len(parts) < 4:
            return "❌ Usage: `set key [provider] [your-api-key]`\n\n" \
                   "Example: `set key groq gsk_abc123...`"

        provider = parts[2].lower()
        key = parts[3]

        provider_map = {
            "groq": "groq",
            "gemini": "gemini",
            "google": "gemini",
            "together": "together",
            "huggingface": "huggingface",
            "hf": "huggingface",
            "replicate": "replicate",
            "openrouter": "openrouter",
            "anthropic": "anthropic_free",
            "claude": "anthropic_free",
        }

        mapped = provider_map.get(provider)
        if not mapped:
            return f"❌ Unknown provider: {provider}\n\n" \
                   f"Supported: {', '.join(provider_map.keys())}"

        success = self.providers.save_api_key(mapped, key)
        if success:
            return f"✅ **API key saved for {provider}!**\n\n" \
                   f"The provider is now enabled and ready to use."
        return f"❌ Failed to save key for {provider}"

    def _show_projects(self) -> str:
        """Show all projects."""
        from modules.app_builder import AppBuilderModule
        builder = self._modules.get("app_builder")
        if builder:
            projects = builder.list_projects()
            if not projects:
                return "📂 **No projects yet.**\n\nBuild one with: 'Build me a website'"

            msg = "📂 **Your Projects:**\n\n"
            for p in projects:
                msg += f"📁 **{p['name']}** ({p['file_count']} files)\n"
                msg += f"   Path: `{p['path']}`\n\n"
            return msg
        return "❌ App builder module not loaded."

    def _show_history(self) -> str:
        """Show conversation history summary."""
        summary = self.memory.get_summary()
        return f"""📜 **Conversation History**

**Current:** {summary['current_conversation']}
**Total Conversations:** {summary['conversations']}
**Total Messages:** {summary['total_messages']}

Use `new chat` to start a fresh conversation.
"""

    def _show_about(self) -> str:
        """Show about information."""
        return """🧠 **O.M.N.I. AI — Open Multi-Network Intelligence**
**Version:** 1.0.0

The ultimate free AI assistant that uses every AI on the planet.

**Created for Termux** — runs entirely on your Android phone.

**Features:**
- 💻 Code in any language
- 📱 Build complete apps & websites
- 🎨 Generate images & art
- 🎬 Create videos & music
- 🔍 Research the web
- 📁 Manage files
- 🤔 Automate everything
- 🔒 Permission-based safety
- 🧠 Persistent memory
- 🌐 CLI + Telegram + Web UI

**Free AI Providers:**
Groq, Gemini, Together AI, HuggingFace, Replicate,
OpenRouter, DuckDuckGo, Pollinations, and more!

Made with ❤️ for the open-source community.
"""

    async def get_module_info(self, module_name: str) -> str:
        """Get detailed info about a specific module."""
        if module_name in self._modules:
            return self._modules[module_name].get_description()
        return f"❌ Module '{module_name}' not found."
