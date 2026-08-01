"""
O.M.N.I. AI — AI Provider Manager
Integrates every free AI provider on the planet.
Handles fallback, rate limiting, and provider selection.
"""

import os
import json
import time
import asyncio
import hashlib
import requests
from typing import Dict, List, Optional, Any, AsyncGenerator
from dataclasses import dataclass
from enum import Enum
import base64
import io


class ProviderType(Enum):
    TEXT = "text"
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"
    SEARCH = "search"
    CODE = "code"
    MULTIMODAL = "multimodal"


@dataclass
class ProviderConfig:
    """Configuration for an AI provider."""
    name: str
    provider_type: ProviderType
    api_key_env: str  # Environment variable name for API key
    base_url: str
    models: List[str]
    rate_limit: int  # Requests per day
    priority: int  # Lower = higher priority
    enabled: bool = True
    requests_today: int = 0
    last_request_time: float = 0


class AIProviderManager:
    """
    Manages all free AI providers.
    Automatically selects the best available provider for each task.
    Handles rate limiting, fallbacks, and load balancing.
    """

    def __init__(self, config_dir: str = "config"):
        self.config_dir = config_dir
        self.env_file = os.path.join(config_dir, ".env")
        self.providers: Dict[str, ProviderConfig] = {}
        self.api_keys: Dict[str, str] = {}
        self._init_providers()
        self._load_api_keys()

    def _init_providers(self):
        """Initialize all supported AI providers."""

        # === TEXT / LLM PROVIDERS ===

        self.providers["groq"] = ProviderConfig(
            name="Groq",
            provider_type=ProviderType.TEXT,
            api_key_env="GROQ_API_KEY",
            base_url="https://api.groq.com/openai/v1",
            models=["llama-3.3-70b-versatile", "llama-3.1-8b-instant",
                    "mixtral-8x7b-32768", "gemma2-9b-it"],
            rate_limit=14400,  # 14,400 req/day
            priority=1
        )

        self.providers["gemini"] = ProviderConfig(
            name="Google Gemini",
            provider_type=ProviderType.MULTIMODAL,
            api_key_env="GEMINI_API_KEY",
            base_url="https://generativelanguage.googleapis.com/v1beta",
            models=["gemini-1.5-flash", "gemini-1.5-pro", "gemini-2.0-flash"],
            rate_limit=1500,  # ~60 req/min
            priority=2
        )

        self.providers["together"] = ProviderConfig(
            name="Together AI",
            provider_type=ProviderType.CODE,
            api_key_env="TOGETHER_API_KEY",
            base_url="https://api.together.xyz/v1",
            models=["meta-llama/Meta-Llama-3.1-70B-Instruct-Turbo",
                    "deepseek-ai/DeepSeek-V3",
                    "Qwen/Qwen2.5-72B-Instruct-Turbo"],
            rate_limit=10000,
            priority=3
        )

        self.providers["huggingface"] = ProviderConfig(
            name="HuggingFace",
            provider_type=ProviderType.MULTIMODAL,
            api_key_env="HF_API_KEY",
            base_url="https://api-inference.huggingface.co/models",
            models=["meta-llama/Llama-3.3-70B-Instruct",
                    "stabilityai/stable-diffusion-xl-base-1.0",
                    "black-forest-labs/FLUX.1-schnell",
                    "openai/whisper-large-v3",
                    "facebook/musicgen-small"],
            rate_limit=1000,
            priority=4
        )

        self.providers["replicate"] = ProviderConfig(
            name="Replicate",
            provider_type=ProviderType.VIDEO,
            api_key_env="REPLICATE_API_TOKEN",
            base_url="https://api.replicate.com/v1",
            models=["stability-ai/sdxl",
                    "minimax/video-01-live",
                    "meta/musicgen"],
            rate_limit=500,
            priority=5
        )

        self.providers["openrouter"] = ProviderConfig(
            name="OpenRouter",
            provider_type=ProviderType.TEXT,
            api_key_env="OPENROUTER_API_KEY",
            base_url="https://openrouter.ai/api/v1",
            models=["meta-llama/llama-3.3-70b-instruct:free",
                    "google/gemini-2.0-flash-exp:free",
                    "deepseek/deepseek-chat:free",
                    "qwen/qwen-2.5-72b-instruct:free"],
            rate_limit=200,
            priority=6
        )

        self.providers["anthropic_free"] = ProviderConfig(
            name="Anthropic (Free)",
            provider_type=ProviderType.TEXT,
            api_key_env="ANTHROPIC_API_KEY",
            base_url="https://api.anthropic.com/v1",
            models=["claude-3-5-haiku-20241022"],
            rate_limit=100,
            priority=7
        )

        # === ADDITIONAL FREE PROVIDERS ===

        self.providers["deepseek"] = ProviderConfig(
            name="DeepSeek",
            provider_type=ProviderType.CODE,
            api_key_env="DEEPSEEK_API_KEY",
            base_url="https://api.deepseek.com/v1",
            models=["deepseek-chat", "deepseek-coder", "deepseek-reasoner"],
            rate_limit=10000,
            priority=3
        )

        self.providers["qwen"] = ProviderConfig(
            name="Qwen (Alibaba)",
            provider_type=ProviderType.TEXT,
            api_key_env="DASHSCOPE_API_KEY",
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
            models=["qwen-plus", "qwen-turbo", "qwen-max", "qwen-long"],
            rate_limit=10000,
            priority=4
        )

        self.providers["mistral"] = ProviderConfig(
            name="Mistral AI",
            provider_type=ProviderType.TEXT,
            api_key_env="MISTRAL_API_KEY",
            base_url="https://api.mistral.ai/v1",
            models=["mistral-large-latest", "mistral-small-latest",
                    "codestral-latest", "open-mistral-nemo"],
            rate_limit=5000,
            priority=5
        )

        self.providers["cerebras"] = ProviderConfig(
            name="Cerebras",
            provider_type=ProviderType.TEXT,
            api_key_env="CEREBRAS_API_KEY",
            base_url="https://api.cerebras.ai/v1",
            models=["llama3.1-8b", "llama3.1-70b"],
            rate_limit=10000,
            priority=4
        )

        self.providers["sambanova"] = ProviderConfig(
            name="SambaNova",
            provider_type=ProviderType.TEXT,
            api_key_env="SAMBANOVA_API_KEY",
            base_url="https://api.sambanova.ai/v1",
            models=["Meta-Llama-3.1-8B-Instruct",
                    "DeepSeek-V3-0324",
                    "QwQ-32B"],
            rate_limit=1000,
            priority=5
        )

        self.providers["fireworks"] = ProviderConfig(
            name="Fireworks AI",
            provider_type=ProviderType.TEXT,
            api_key_env="FIREWORKS_API_KEY",
            base_url="https://api.fireworks.ai/inference/v1",
            models=["accounts/fireworks/models/llama-v3p3-70b-instruct",
                    "accounts/fireworks/models/deepseek-v3",
                    "accounts/fireworks/models/qwen2p5-72b-instruct"],
            rate_limit=1000,
            priority=6
        )

        self.providers["novita"] = ProviderConfig(
            name="Novita AI",
            provider_type=ProviderType.TEXT,
            api_key_env="NOVITA_API_KEY",
            base_url="https://api.novita.ai/v3/openai",
            models=["meta-llama/llama-3.1-70b-instruct",
                    "deepseek/deepseek-v3-0324",
                    "google/gemma-2-27b-it"],
            rate_limit=500,
            priority=7
        )

        self.providers["chutes"] = ProviderConfig(
            name="Chutes AI",
            provider_type=ProviderType.TEXT,
            api_key_env="CHUTES_API_KEY",
            base_url="https://api.chutes.ai/v1",
            models=["deepseek-ai/DeepSeek-V3-0324",
                    "meta-llama/Llama-3.3-70B-Instruct"],
            rate_limit=1000,
            priority=7
        )

        self.providers["hf_router"] = ProviderConfig(
            name="HuggingFace Router (Free)",
            provider_type=ProviderType.TEXT,
            api_key_env="HF_API_KEY",
            base_url="https://router.huggingface.co/v1",
            models=["meta-llama/Llama-3.3-70B-Instruct:cerebras",
                    "meta-llama/Llama-3.3-70B-Instruct:sambanova",
                    "Qwen/Qwen2.5-72B-Instruct:novita"],
            rate_limit=1000,
            priority=4
        )

        # === SEARCH PROVIDERS ===

        self.providers["duckduckgo"] = ProviderConfig(
            name="DuckDuckGo",
            provider_type=ProviderType.SEARCH,
            api_key_env="",
            base_url="https://duckduckgo.com",
            models=["default"],
            rate_limit=999999,  # Unlimited
            priority=1
        )

        self.providers["serper"] = ProviderConfig(
            name="Serper (Google Search)",
            provider_type=ProviderType.SEARCH,
            api_key_env="SERPER_API_KEY",
            base_url="https://google.serper.dev",
            models=["search"],
            rate_limit=2500,
            priority=2
        )

        # === IMAGE PROVIDERS ===

        self.providers["pollinations"] = ProviderConfig(
            name="Pollinations AI",
            provider_type=ProviderType.IMAGE,
            api_key_env="",
            base_url="https://image.pollinations.ai/prompt",
            models=["default"],
            rate_limit=999999,  # Unlimited free
            priority=1
        )

        self.providers["craiyon"] = ProviderConfig(
            name="Craiyon",
            provider_type=ProviderType.IMAGE,
            api_key_env="",
            base_url="https://api.craiyon.com/v3",
            models=["art", "photo", "drawing", "none"],
            rate_limit=999999,
            priority=2
        )

    def _load_api_keys(self):
        """Load API keys from environment or .env file."""
        # Load from .env file first
        if os.path.exists(self.env_file):
            with open(self.env_file, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#') and '=' in line:
                        key, value = line.split('=', 1)
                        os.environ[key.strip()] = value.strip().strip('"\'')

        # Load from environment
        for name, config in self.providers.items():
            if config.api_key_env:
                key = os.environ.get(config.api_key_env, "")
                if key:
                    self.api_keys[name] = key
                    config.enabled = True
                else:
                    config.enabled = False

        # Providers with no API key needed are always enabled
        for name, config in self.providers.items():
            if not config.api_key_env:
                config.enabled = True

    def save_api_key(self, provider: str, key: str):
        """Save an API key to .env file."""
        config = self.providers.get(provider)
        if not config:
            return False

        env_var = config.api_key_env
        self.api_keys[provider] = key
        config.enabled = True

        # Update .env file
        lines = []
        if os.path.exists(self.env_file):
            with open(self.env_file, 'r') as f:
                lines = f.readlines()

        found = False
        for i, line in enumerate(lines):
            if line.strip().startswith(f"{env_var}="):
                lines[i] = f'{env_var}="{key}"\n'
                found = True
                break

        if not found:
            lines.append(f'{env_var}="{key}"\n')

        os.makedirs(self.config_dir, exist_ok=True)
        with open(self.env_file, 'w') as f:
            f.writelines(lines)

        os.environ[env_var] = key
        return True

    def get_available_providers(
        self, provider_type: ProviderType = None
    ) -> List[ProviderConfig]:
        """Get list of available (enabled) providers, sorted by priority."""
        providers = []
        for name, config in self.providers.items():
            if config.enabled:
                if provider_type is None or config.provider_type == provider_type:
                    providers.append(config)
        providers.sort(key=lambda p: p.priority)
        return providers

    def get_status(self) -> Dict[str, Dict]:
        """Get status of all providers."""
        status = {}
        for name, config in self.providers.items():
            status[name] = {
                "name": config.name,
                "type": config.provider_type.value,
                "enabled": config.enabled,
                "has_key": name in self.api_keys or not config.api_key_env,
                "requests_today": config.requests_today,
                "rate_limit": config.rate_limit,
                "models": config.models[:3]
            }
        return status

    # ==================== TEXT GENERATION ====================

    async def generate_text(
        self,
        prompt: str,
        messages: List[Dict] = None,
        system_prompt: str = None,
        model: str = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        provider: str = None
    ) -> str:
        """Generate text using the best available LLM."""
        if provider:
            providers_to_try = [self.providers[provider]]
        else:
            providers_to_try = self.get_available_providers(ProviderType.TEXT)
            providers_to_try += self.get_available_providers(ProviderType.MULTIMODAL)
            providers_to_try += self.get_available_providers(ProviderType.CODE)

        # Build messages
        if messages is None:
            messages = []
        if system_prompt:
            messages.insert(0, {"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        last_error = None
        for config in providers_to_try:
            if not config.enabled:
                continue
            try:
                result = await self._call_provider(
                    config, messages, max_tokens, temperature, model
                )
                if result:
                    config.requests_today += 1
                    return result
            except Exception as e:
                last_error = e
                continue

        return f"❌ All providers failed. Last error: {last_error}"

    async def _call_provider(
        self,
        config: ProviderConfig,
        messages: List[Dict],
        max_tokens: int,
        temperature: float,
        model: str = None
    ) -> Optional[str]:
        """Call a specific provider."""
        name = config.name.lower().replace(" ", "_").replace("(", "").replace(")", "")

        if "groq" in name:
            return await self._call_groq(config, messages, max_tokens, temperature, model)
        elif "gemini" in name:
            return await self._call_gemini(config, messages, max_tokens, temperature, model)
        elif "together" in name:
            return await self._call_together(config, messages, max_tokens, temperature, model)
        elif "openrouter" in name:
            return await self._call_openrouter(config, messages, max_tokens, temperature, model)
        elif "anthropic" in name:
            return await self._call_anthropic(config, messages, max_tokens, temperature, model)
        elif "huggingface" in name:
            return await self._call_huggingface_text(config, messages, max_tokens, temperature)
        elif any(p in name for p in ["deepseek", "qwen", "mistral", "cerebras",
                                      "sambanova", "fireworks", "novita", "chutes",
                                      "hf_router"]):
            return await self._call_openai_compat(config, messages, max_tokens, temperature, model)
        return None

    async def _call_groq(
        self, config: ProviderConfig, messages: List[Dict],
        max_tokens: int, temperature: float, model: str = None
    ) -> str:
        """Call Groq API."""
        headers = {
            "Authorization": f"Bearer {self.api_keys.get('groq', '')}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": model or config.models[0],
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature
        }
        resp = requests.post(
            f"{config.base_url}/chat/completions",
            headers=headers, json=payload, timeout=60
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    async def _call_gemini(
        self, config: ProviderConfig, messages: List[Dict],
        max_tokens: int, temperature: float, model: str = None
    ) -> str:
        """Call Google Gemini API."""
        api_key = self.api_keys.get("gemini", "")
        model_name = model or config.models[0]
        url = f"{config.base_url}/models/{model_name}:generateContent?key={api_key}"

        # Convert messages to Gemini format
        contents = []
        system_instruction = None
        for msg in messages:
            if msg["role"] == "system":
                system_instruction = {"parts": [{"text": msg["content"]}]}
            else:
                role = "user" if msg["role"] == "user" else "model"
                contents.append({
                    "role": role,
                    "parts": [{"text": msg["content"]}]
                })

        payload = {
            "contents": contents,
            "generationConfig": {
                "maxOutputTokens": max_tokens,
                "temperature": temperature
            }
        }
        if system_instruction:
            payload["systemInstruction"] = system_instruction

        resp = requests.post(url, json=payload, timeout=60)
        resp.raise_for_status()
        return resp.json()["candidates"][0]["content"]["parts"][0]["text"]

    async def _call_together(
        self, config: ProviderConfig, messages: List[Dict],
        max_tokens: int, temperature: float, model: str = None
    ) -> str:
        """Call Together AI API."""
        return await self._call_openai_compat(config, messages, max_tokens, temperature, model)

    async def _call_openai_compat(
        self, config: ProviderConfig, messages: List[Dict],
        max_tokens: int, temperature: float, model: str = None
    ) -> str:
        """Call any OpenAI-compatible API (works for DeepSeek, Qwen, Mistral, Cerebras, SambaNova, Fireworks, Novita, Chutes, HF Router, Together, etc.)."""
        # Find the API key for this provider
        api_key = ""
        for prov_name, prov_config in self.providers.items():
            if prov_config.name == config.name or prov_name in config.name.lower().replace(" ", "_"):
                api_key = self.api_keys.get(prov_name, "")
                break
        # Fallback: try all keys
        if not api_key:
            api_key = self.api_keys.get(
                config.api_key_env.replace("_API_KEY", "").replace("_API_TOKEN", "").lower(), ""
            )
        # Try by checking the env var directly
        if not api_key:
            api_key = os.environ.get(config.api_key_env, "")

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": model or config.models[0],
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature
        }
        resp = requests.post(
            f"{config.base_url}/chat/completions",
            headers=headers, json=payload, timeout=60
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    async def _call_openrouter(
        self, config: ProviderConfig, messages: List[Dict],
        max_tokens: int, temperature: float, model: str = None
    ) -> str:
        """Call OpenRouter API."""
        headers = {
            "Authorization": f"Bearer {self.api_keys.get('openrouter', '')}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://omni-ai.local",
            "X-Title": "O.M.N.I. AI"
        }
        payload = {
            "model": model or config.models[0],
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature
        }
        resp = requests.post(
            f"{config.base_url}/chat/completions",
            headers=headers, json=payload, timeout=60
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    def get_free_provider_guide(self) -> str:
        """Get a comprehensive guide for all free AI providers."""
        guide = """
╔══════════════════════════════════════════════════════════════╗
║  🌍 COMPLETE FREE AI PROVIDER GUIDE                        ║
╠══════════════════════════════════════════════════════════════╣

🤖 TEXT/LLM PROVIDERS (Chat, Code, Reasoning):

1. ⚡ Groq (PRIORITY: #1 — FASTEST)
   URL: https://console.groq.com
   Free: 14,400 requests/day, instant signup
   Models: Llama3.3-70B, Mixtral-8x7B, Gemma2-9B
   Speed: ~700 tokens/sec (fastest in the world)

2. 🧠 Google Gemini (MULTIMODAL)
   URL: https://aistudio.google.com
   Free: 15 requests/min, generous limits
   Models: Gemini 1.5 Flash, Gemini 1.5 Pro, Gemini 2.0
   Special: Can understand images, audio, video

3. 🔀 OpenRouter (ACCESS 100+ FREE MODELS)
   URL: https://openrouter.ai
   Free: Many models completely free
   Models: Llama, Gemini, DeepSeek, Qwen, Mistral
   Special: One key, access everything

4. 🐋 DeepSeek (BEST CODING AI)
   URL: https://platform.deepseek.com
   Free: 10M tokens free on signup!
   Models: DeepSeek-V3, DeepSeek-Coder, DeepSeek-R1
   Special: Best coding AI, rivals GPT-4

5. 🏭 Qwen by Alibaba (CHINESE POWERHOUSE)
   URL: https://dashscope.console.aliyun.com
   Free: 1M tokens free
   Models: Qwen-Plus, Qwen-Turbo, Qwen-Max
   Special: Excellent multilingual support

6. 🌬️ Mistral AI (EUROPEAN EXCELLENCE)
   URL: https://console.mistral.ai
   Free: Free tier available
   Models: Mistral-Large, Mistral-Small, Codestral
   Special: Great for code generation

7. 🧮 Cerebras (ULTRA-FAST INFERENCE)
   URL: https://cloud.cerebras.ai
   Free: Free tier available
   Models: Llama3.1-8B, Llama3.1-70B
   Special: Fastest inference hardware

8. 🎵 SambaNova (FREE LLAMA3.1-405B)
   URL: https://cloud.sambanova.ai
   Free: Free tier with 405B model!
   Models: Llama3.1-405B, DeepSeek-V3
   Special: Access to largest free model

9. 🎆 Fireworks AI (FAST & FREE)
   URL: https://fireworks.ai
   Free: Free tier available
   Models: Llama, DeepSeek, Qwen
   Special: Very fast inference

10. 💻 Together AI ($25 FREE CREDIT)
    URL: https://api.together.xyz
    Free: $25 credit on signup
    Models: Llama, DeepSeek, Qwen, Mixtral
    Special: Great for code generation

11. 🤗 HuggingFace (EVERYTHING)
    URL: https://huggingface.co/settings/tokens
    Free: 1000 requests/day
    Models: ALL open-source models
    Special: Images, audio, video, translation

🎨 IMAGE GENERATION (FREE & UNLIMITED):

12. 🎨 Pollinations AI — UNLIMITED FREE
    No signup needed! Always works.
    Uses: FLUX, Stable Diffusion

13. 🖼️ HuggingFace Inference — FREE
    Models: Stable Diffusion XL, FLUX.1-schnell

🎬 VIDEO GENERATION:

14. 🎬 Replicate — FREE TIER
    URL: https://replicate.com
    Free: Limited free predictions
    Models: Various video generation models

🔍 WEB SEARCH (FREE):

15. 🦆 DuckDuckGo — UNLIMITED FREE
    No API key needed! Always works.

16. 🔍 Serper (Google Search) — 2500 FREE
    URL: https://serper.dev

══════════════════════════════════════════════════════════════
💡 RECOMMENDED SETUP (get all 3 for max power):
    1. Groq (fastest LLM) — https://console.groq.com
    2. DeepSeek (best coder) — https://platform.deepseek.com
    3. Gemini (multimodal) — https://aistudio.google.com
══════════════════════════════════════════════════════════════
"""
        return guide

    async def _call_anthropic(
        self, config: ProviderConfig, messages: List[Dict],
        max_tokens: int, temperature: float, model: str = None
    ) -> str:
        """Call Anthropic Claude API."""
        headers = {
            "x-api-key": self.api_keys.get("anthropic_free", ""),
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json"
        }
        # Separate system message
        system_msg = ""
        chat_messages = []
        for msg in messages:
            if msg["role"] == "system":
                system_msg = msg["content"]
            else:
                chat_messages.append(msg)

        payload = {
            "model": model or config.models[0],
            "messages": chat_messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        if system_msg:
            payload["system"] = system_msg

        resp = requests.post(
            f"{config.base_url}/messages",
            headers=headers, json=payload, timeout=60
        )
        resp.raise_for_status()
        return resp.json()["content"][0]["text"]

    async def _call_huggingface_text(
        self, config: ProviderConfig, messages: List[Dict],
        max_tokens: int, temperature: float
    ) -> str:
        """Call HuggingFace Inference API for text generation."""
        headers = {
            "Authorization": f"Bearer {self.api_keys.get('huggingface', '')}",
            "Content-Type": "application/json"
        }
        # Build prompt from messages
        prompt = ""
        for msg in messages:
            if msg["role"] == "system":
                prompt += f"<|system|>\n{msg['content']}\n"
            elif msg["role"] == "user":
                prompt += f"<|user|>\n{msg['content']}\n"
            else:
                prompt += f"<|assistant|>\n{msg['content']}\n"
        prompt += "<|assistant|>\n"

        payload = {
            "inputs": prompt,
            "parameters": {
                "max_new_tokens": max_tokens,
                "temperature": temperature,
                "return_full_text": False
            }
        }
        resp = requests.post(
            f"{config.base_url}/{config.models[0]}",
            headers=headers, json=payload, timeout=120
        )
        resp.raise_for_status()
        result = resp.json()
        if isinstance(result, list) and len(result) > 0:
            return result[0].get("generated_text", str(result))
        return str(result)

    # ==================== IMAGE GENERATION ====================

    async def generate_image(
        self,
        prompt: str,
        negative_prompt: str = "",
        width: int = 1024,
        height: int = 1024,
        style: str = "",
        provider: str = None
    ) -> Dict[str, Any]:
        """Generate an image using the best available provider."""
        # Try free unlimited providers first
        providers_to_try = []

        if provider:
            providers_to_try = [self.providers.get(provider)]
        else:
            # Pollinations is unlimited and free
            providers_to_try.append(self.providers.get("pollinations"))
            # HuggingFace with free models
            if "huggingface" in self.api_keys:
                providers_to_try.append(self.providers.get("huggingface"))
            # Replicate
            if "replicate" in self.api_keys:
                providers_to_try.append(self.providers.get("replicate"))

        providers_to_try = [p for p in providers_to_try if p and p.enabled]

        for config in providers_to_try:
            try:
                if "pollinations" in config.name.lower():
                    return await self._generate_pollinations(
                        prompt, width, height, style
                    )
                elif "huggingface" in config.name.lower():
                    return await self._generate_hf_image(
                        prompt, negative_prompt, config
                    )
                elif "replicate" in config.name.lower():
                    return await self._generate_replicate_image(
                        prompt, negative_prompt, config
                    )
            except Exception as e:
                continue

        return {"success": False, "error": "All image providers failed"}

    async def _generate_pollinations(
        self, prompt: str, width: int, height: int, style: str
    ) -> Dict[str, Any]:
        """Generate image using Pollinations (free, unlimited)."""
        import urllib.parse
        styled_prompt = f"{prompt} {style}".strip()
        encoded = urllib.parse.quote(styled_prompt)
        url = f"https://image.pollinations.ai/prompt/{encoded}?width={width}&height={height}&nologo=true"

        resp = requests.get(url, timeout=120)
        if resp.status_code == 200:
            return {
                "success": True,
                "image_data": resp.content,
                "provider": "Pollinations AI",
                "format": "png"
            }
        return {"success": False, "error": f"Status {resp.status_code}"}

    async def _generate_hf_image(
        self, prompt: str, negative_prompt: str, config: ProviderConfig
    ) -> Dict[str, Any]:
        """Generate image using HuggingFace."""
        headers = {
            "Authorization": f"Bearer {self.api_keys.get('huggingface', '')}"
        }
        model = "black-forest-labs/FLUX.1-schnell"  # Free and fast
        payload = {
            "inputs": prompt,
            "parameters": {
                "negative_prompt": negative_prompt,
                "width": 1024,
                "height": 1024
            }
        }
        resp = requests.post(
            f"{config.base_url}/{model}",
            headers=headers, json=payload, timeout=120
        )
        if resp.status_code == 200 and resp.headers.get('content-type', '').startswith('image'):
            return {
                "success": True,
                "image_data": resp.content,
                "provider": "HuggingFace",
                "format": "png"
            }
        return {"success": False, "error": resp.text[:200]}

    async def _generate_replicate_image(
        self, prompt: str, negative_prompt: str, config: ProviderConfig
    ) -> Dict[str, Any]:
        """Generate image using Replicate."""
        headers = {
            "Authorization": f"Bearer {self.api_keys.get('replicate', '')}",
            "Content-Type": "application/json"
        }
        # Start prediction
        payload = {
            "version": "39ed52f2a78e934b3ba6e2a89f5b1c712de7dfea535525255b1aa35c5565e08b",
            "input": {
                "prompt": prompt,
                "negative_prompt": negative_prompt,
                "width": 1024,
                "height": 1024
            }
        }
        resp = requests.post(
            "https://api.replicate.com/v1/predictions",
            headers=headers, json=payload, timeout=30
        )
        if resp.status_code != 201:
            return {"success": False, "error": resp.text[:200]}

        prediction = resp.json()
        prediction_url = prediction["urls"]["get"]

        # Poll for completion
        for _ in range(60):
            time.sleep(2)
            poll_resp = requests.get(prediction_url, headers=headers, timeout=30)
            status = poll_resp.json()
            if status["status"] == "succeeded":
                image_url = status["output"][0]
                img_resp = requests.get(image_url, timeout=60)
                return {
                    "success": True,
                    "image_data": img_resp.content,
                    "provider": "Replicate",
                    "format": "png"
                }
            elif status["status"] == "failed":
                return {"success": False, "error": "Generation failed"}

        return {"success": False, "error": "Timeout"}

    # ==================== VIDEO GENERATION ====================

    async def generate_video(
        self,
        prompt: str,
        duration: int = 5,
        style: str = "",
        provider: str = None
    ) -> Dict[str, Any]:
        """Generate a video using available providers."""
        # Try Replicate for video generation
        if "replicate" in self.api_keys:
            try:
                return await self._generate_replicate_video(prompt, duration, style)
            except Exception as e:
                pass

        return {
            "success": False,
            "error": "Video generation requires Replicate API key (free tier available). "
                     "Set REPLICATE_API_TOKEN in settings."
        }

    async def _generate_replicate_video(
        self, prompt: str, duration: int, style: str
    ) -> Dict[str, Any]:
        """Generate video using Replicate."""
        headers = {
            "Authorization": f"Bearer {self.api_keys.get('replicate', '')}",
            "Content-Type": "application/json"
        }
        payload = {
            "input": {
                "prompt": f"{prompt} {style}".strip(),
                "duration": min(duration, 6)
            }
        }
        # Use a free video model
        resp = requests.post(
            "https://api.replicate.com/v1/models/minimax/video-01/predictions",
            headers=headers, json=payload, timeout=30
        )
        if resp.status_code != 201:
            return {"success": False, "error": resp.text[:200]}

        prediction = resp.json()
        prediction_url = prediction["urls"]["get"]

        for _ in range(120):
            time.sleep(5)
            poll_resp = requests.get(prediction_url, headers=headers, timeout=30)
            status = poll_resp.json()
            if status["status"] == "succeeded":
                video_url = status["output"]
                if isinstance(video_url, list):
                    video_url = video_url[0]
                vid_resp = requests.get(video_url, timeout=120)
                return {
                    "success": True,
                    "video_data": vid_resp.content,
                    "provider": "Replicate",
                    "format": "mp4"
                }
            elif status["status"] == "failed":
                return {"success": False, "error": "Generation failed"}

        return {"success": False, "error": "Timeout"}

    # ==================== WEB SEARCH ====================

    async def search_web(
        self,
        query: str,
        num_results: int = 5,
        provider: str = None
    ) -> List[Dict]:
        """Search the web using available providers."""
        # Try ddgs first, then duckduckgo_search
        for ddgs_module in ['ddgs', 'duckduckgo_search']:
            try:
                DDGS = __import__(ddgs_module, fromlist=['DDGS']).DDGS
                with DDGS() as ddgs:
                    results = list(ddgs.text(query, max_results=num_results))
                    return [
                        {
                            "title": r.get("title", ""),
                            "url": r.get("href", r.get("link", "")),
                            "snippet": r.get("body", r.get("snippet", ""))
                        }
                        for r in results
                    ]
            except Exception:
                continue

        # Fallback to Serper if available
        if "serper" in self.api_keys:
            try:
                headers = {
                    "X-API-KEY": self.api_keys["serper"],
                    "Content-Type": "application/json"
                }
                payload = {"q": query, "num": num_results}
                resp = requests.post(
                    "https://google.serper.dev/search",
                    headers=headers, json=payload, timeout=30
                )
                resp.raise_for_status()
                data = resp.json()
                return [
                    {
                        "title": r.get("title", ""),
                        "url": r.get("link", ""),
                        "snippet": r.get("snippet", "")
                    }
                    for r in data.get("organic", [])[:num_results]
                ]
            except Exception:
                pass

        return [{"title": "Search unavailable", "url": "", "snippet": "No search provider configured."}]

    # ==================== AUDIO GENERATION ====================

    async def generate_audio(
        self,
        text: str,
        model: str = "facebook/musicgen-small"
    ) -> Dict[str, Any]:
        """Generate audio/music using HuggingFace."""
        if "huggingface" not in self.api_keys:
            return {"success": False, "error": "HuggingFace API key required"}

        headers = {
            "Authorization": f"Bearer {self.api_keys['huggingface']}"
        }
        payload = {"inputs": text}
        resp = requests.post(
            f"https://api-inference.huggingface.co/models/{model}",
            headers=headers, json=payload, timeout=120
        )
        if resp.status_code == 200:
            return {
                "success": True,
                "audio_data": resp.content,
                "format": "audio"
            }
        return {"success": False, "error": resp.text[:200]}

    # ==================== TEXT-TO-SPEECH ====================

    async def text_to_speech(
        self,
        text: str,
        model: str = "openai/whisper-large-v3"
    ) -> Dict[str, Any]:
        """Convert text to speech using HuggingFace."""
        if "huggingface" not in self.api_keys:
            return {"success": False, "error": "HuggingFace API key required"}

        headers = {
            "Authorization": f"Bearer {self.api_keys['huggingface']}"
        }
        payload = {"inputs": text}
        resp = requests.post(
            "https://api-inference.huggingface.co/models/facebook/mms-tts-eng",
            headers=headers, json=payload, timeout=60
        )
        if resp.status_code == 200:
            return {
                "success": True,
                "audio_data": resp.content,
                "format": "wav"
            }
        return {"success": False, "error": resp.text[:200]}
