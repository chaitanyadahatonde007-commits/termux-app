"""
O.M.N.I. AI — Local LLM Module
Run AI models locally on your device. No internet needed!
Supports: llama.cpp, ollama, and Python-based inference.
"""

import os
import json
import re
import subprocess
import time
import platform
from typing import Dict, Any, List, Optional


class LocalLLMModule:
    """
    Run AI models locally on your device.
    Supports multiple backends:
    - llama.cpp (C++ inference, fastest)
    - Ollama (easiest setup)
    - Python transformers (most compatible)
    
    Works completely offline after initial model download.
    """

    # Pre-quantized models optimized for mobile devices
    MODELS = {
        # === TINY MODELS (< 1GB RAM) ===
        "tinyllama-1.1b": {
            "name": "TinyLlama 1.1B",
            "size": "637 MB",
            "ram": "1 GB",
            "quality": "⭐⭐",
            "speed": "⚡⚡⚡⚡⚡",
            "desc": "Fastest model, good for simple tasks",
            "gguf": "TheBloke/TinyLlama-1.1B-Chat-v1.0-GGUF",
            "file": "tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf",
            "category": "tiny"
        },
        "phi-2": {
            "name": "Phi-2 (Microsoft)",
            "size": "1.5 GB",
            "ram": "2 GB",
            "quality": "⭐⭐⭐",
            "speed": "⚡⚡⚡⚡",
            "desc": "Great coding model for its size",
            "gguf": "TheBloke/phi-2-GGUF",
            "file": "phi-2.Q4_K_M.gguf",
            "category": "tiny"
        },
        "gemma-2b": {
            "name": "Gemma 2B (Google)",
            "size": "1.4 GB",
            "ram": "2 GB",
            "quality": "⭐⭐⭐",
            "speed": "⚡⚡⚡⚡",
            "desc": "Google's efficient small model",
            "gguf": "TheBloke/gemma-2b-GGUF",
            "file": "gemma-2b.Q4_K_M.gguf",
            "category": "tiny"
        },
        "qwen2-1.5b": {
            "name": "Qwen2 1.5B",
            "size": "900 MB",
            "ram": "1.5 GB",
            "quality": "⭐⭐⭐",
            "speed": "⚡⚡⚡⚡⚡",
            "desc": "Excellent multilingual small model",
            "gguf": "Qwen/Qwen2-1.5B-Instruct-GGUF",
            "file": "qwen2-1_5b-instruct-q4_k_m.gguf",
            "category": "tiny"
        },

        # === SMALL MODELS (2-4GB RAM) ===
        "llama3.2-3b": {
            "name": "Llama 3.2 3B (Meta)",
            "size": "2 GB",
            "ram": "3 GB",
            "quality": "⭐⭐⭐⭐",
            "speed": "⚡⚡⚡",
            "desc": "Meta's latest efficient model",
            "gguf": "bartowski/Llama-3.2-3B-Instruct-GGUF",
            "file": "Llama-3.2-3B-Instruct-Q4_K_M.gguf",
            "category": "small"
        },
        "mistral-7b": {
            "name": "Mistral 7B",
            "size": "4.1 GB",
            "ram": "5 GB",
            "quality": "⭐⭐⭐⭐",
            "speed": "⚡⚡⚡",
            "desc": "Excellent all-around model",
            "gguf": "TheBloke/Mistral-7B-Instruct-v0.2-GGUF",
            "file": "mistral-7b-instruct-v0.2.Q4_K_M.gguf",
            "category": "small"
        },
        "phi-3-mini": {
            "name": "Phi-3 Mini (Microsoft)",
            "size": "2.2 GB",
            "ram": "3 GB",
            "quality": "⭐⭐⭐⭐",
            "speed": "⚡⚡⚡⚡",
            "desc": "Microsoft's best small model, great for coding",
            "gguf": "bartowski/Phi-3.5-mini-instruct-GGUF",
            "file": "Phi-3.5-mini-instruct-Q4_K_M.gguf",
            "category": "small"
        },
        "gemma-2-9b": {
            "name": "Gemma 2 9B (Google)",
            "size": "5.4 GB",
            "ram": "7 GB",
            "quality": "⭐⭐⭐⭐⭐",
            "speed": "⚡⚡",
            "desc": "Google's best open model",
            "gguf": "bartowski/gemma-2-9b-it-GGUF",
            "file": "gemma-2-9b-it-Q4_K_M.gguf",
            "category": "small"
        },

        # === MEDIUM MODELS (4-8GB RAM) ===
        "llama3.1-8b": {
            "name": "Llama 3.1 8B (Meta)",
            "size": "4.7 GB",
            "ram": "6 GB",
            "quality": "⭐⭐⭐⭐⭐",
            "speed": "⚡⚡",
            "desc": "Meta's best open model, excellent all-around",
            "gguf": "bartowski/Meta-Llama-3.1-8B-Instruct-GGUF",
            "file": "Meta-Llama-3.1-8B-Instruct-Q4_K_M.gguf",
            "category": "medium"
        },
        "qwen2.5-7b": {
            "name": "Qwen 2.5 7B",
            "size": "4.4 GB",
            "ram": "6 GB",
            "quality": "⭐⭐⭐⭐⭐",
            "speed": "⚡⚡⚡",
            "desc": "Best coding model in this size",
            "gguf": "bartowski/Qwen2.5-7B-Instruct-GGUF",
            "file": "Qwen2.5-7B-Instruct-Q4_K_M.gguf",
            "category": "medium"
        },
        "deepseek-r1-8b": {
            "name": "DeepSeek R1 8B (Reasoning)",
            "size": "4.9 GB",
            "ram": "6 GB",
            "quality": "⭐⭐⭐⭐⭐",
            "speed": "⚡⚡",
            "desc": "Advanced reasoning model, great for complex tasks",
            "gguf": "bartowski/DeepSeek-R1-Distill-Llama-8B-GGUF",
            "file": "DeepSeek-R1-Distill-Llama-8B-Q4_K_M.gguf",
            "category": "medium"
        },

        # === LARGE MODELS (8GB+ RAM) ===
        "llama3.1-70b": {
            "name": "Llama 3.1 70B (Needs 8GB+ RAM)",
            "size": "40 GB",
            "ram": "48 GB",
            "quality": "⭐⭐⭐⭐⭐+",
            "speed": "⚡",
            "desc": "GPT-4 level quality (desktop/server only)",
            "gguf": "bartowski/Meta-Llama-3.1-70B-Instruct-GGUF",
            "file": "Meta-Llama-3.1-70B-Instruct-Q4_K_M.gguf",
            "category": "large"
        },
    }

    def __init__(self, permission_manager, provider_manager, memory):
        self.permission = permission_manager
        self.providers = provider_manager
        self.memory = memory
        self.models_dir = os.path.expanduser("~/omni-ai-models")
        self.llama_cpp_dir = os.path.expanduser("~/llama.cpp")
        self.ollama_available = False
        self.llama_cpp_available = False
        self.active_model = None
        self.active_process = None
        os.makedirs(self.models_dir, exist_ok=True)

        # Check available backends
        self._check_backends()

    def _check_backends(self):
        """Check which inference backends are available."""
        # Check llama.cpp
        llama_paths = [
            os.path.join(self.llama_cpp_dir, "build", "bin", "llama-cli"),
            os.path.join(self.llama_cpp_dir, "main"),
            "/usr/local/bin/llama-cli",
            "llama-cli",
        ]
        for path in llama_paths:
            if os.path.exists(path) or self._command_exists(path):
                self.llama_cpp_available = True
                self.llama_cpp_path = path
                break

        # Check ollama
        if self._command_exists("ollama"):
            self.ollama_available = True

    def _command_exists(self, cmd: str) -> bool:
        """Check if a command exists."""
        try:
            result = subprocess.run(
                ["which", cmd] if not os.path.exists(cmd) else [cmd, "--help"],
                capture_output=True, timeout=5
            )
            return result.returncode == 0
        except:
            return False

    def get_description(self) -> str:
        tiny_models = [f"  • {m['name']} ({m['size']}, {m['ram']} RAM)" 
                      for m in self.MODELS.values() if m['category'] == 'tiny']
        small_models = [f"  • {m['name']} ({m['size']}, {m['ram']} RAM)"
                       for m in self.MODELS.values() if m['category'] == 'small']

        return f"""🏠 **Local LLM Module** — Run AI models ON YOUR DEVICE, completely offline!

**Why Local?**
- 🔒 100% private — data never leaves your device
- 🌐 Works offline — no internet needed
- 💰 Free forever — no API keys, no limits
- ⚡ No rate limits — use as much as you want

**Backends:**
- 🏎️ llama.cpp — Fastest, recommended
- 🦙 Ollama — Easiest setup
- 🐍 Transformers — Most compatible

**Tiny Models (< 2GB RAM):**
{chr(10).join(tiny_models[:4])}

**Small Models (2-5GB RAM):**
{chr(10).join(small_models[:4])}

**Commands:**
- "list local models" — See all available models
- "download [model]" — Download a model
- "use [model]" — Switch to a model
- "setup local llm" — Install llama.cpp
- "local status" — Check backend status

**Examples:**
- "Download tinyllama for quick tasks"
- "Use phi-3-mini for coding"
- "Setup local llm and download qwen2.5-7b"
"""

    async def process(self, query: str, context: Dict = None) -> Dict[str, Any]:
        """Process a local LLM request."""
        query_lower = query.lower()

        if any(w in query_lower for w in ["list", "show", "available"]):
            return await self._list_models(query)
        elif any(w in query_lower for w in ["download", "get", "pull", "install model"]):
            return await self._download_model(query)
        elif any(w in query_lower for w in ["use", "switch", "load", "activate"]):
            return await self._switch_model(query)
        elif any(w in query_lower for w in ["setup", "install backend", "install llama"]):
            return await self._setup_backend(query)
        elif any(w in query_lower for w in ["status", "check", "info"]):
            return await self._check_status(query)
        elif any(w in query_lower for w in ["delete", "remove model", "free space"]):
            return await self._delete_model(query)
        elif any(w in query_lower for w in ["benchmark", "test", "speed"]):
            return await self._benchmark(query)
        else:
            # Try to run with local model
            return await self._generate_local(query)

    async def _list_models(self, query: str) -> Dict[str, Any]:
        """List all available local models."""
        # Check downloaded models
        downloaded = self._get_downloaded_models()

        message = "🏠 **Local AI Models**\n\n"
        message += f"**Downloaded:** {len(downloaded)} models\n"
        message += f"**Backends:** llama.cpp: {'✅' if self.llama_cpp_available else '❌'} | "
        message += f"Ollama: {'✅' if self.ollama_available else '❌'}\n\n"

        categories = {"tiny": "🟢 Tiny (< 2GB RAM)", "small": "🟡 Small (2-5GB RAM)",
                      "medium": "🟠 Medium (5-8GB RAM)", "large": "🔴 Large (8GB+ RAM)"}

        for cat, label in categories.items():
            models = {k: v for k, v in self.MODELS.items() if v['category'] == cat}
            if models:
                message += f"**{label}:**\n"
                for key, model in models.items():
                    status = "✅" if key in downloaded else "⬜"
                    active = " 🟢 ACTIVE" if self.active_model == key else ""
                    message += f"  {status} **{model['name']}** — {model['size']} — "
                    message += f"Quality: {model['quality']} Speed: {model['speed']}{active}\n"
                    message += f"     _{model['desc']}_\n"
                message += "\n"

        if downloaded:
            message += f"**💾 Used Storage:** {self._get_models_size()}\n"

        return {"success": True, "message": message}

    async def _download_model(self, query: str) -> Dict[str, Any]:
        """Download a model."""
        # Detect which model
        model_key = self._detect_model(query)
        if not model_key:
            return {
                "success": False,
                "message": "❓ Which model? Say 'list local models' to see options.\n\n"
                          "Example: 'download tinyllama' or 'download phi-3-mini'"
            }

        model = self.MODELS[model_key]

        perm = self.permission.request_permission(
            module="local_llm",
            action="download_file",
            description=f"Download model: {model['name']} ({model['size']})",
            details={
                "model": model['name'],
                "size": model['size'],
                "ram_needed": model['ram'],
                "source": f"HuggingFace: {model['gguf']}"
            }
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        # Check if already downloaded
        model_path = os.path.join(self.models_dir, model['file'])
        if os.path.exists(model_path):
            return {
                "success": True,
                "message": f"✅ **{model['name']}** is already downloaded!\n\n"
                          f"Say 'use {model_key}' to activate it."
            }

        # Download using huggingface-cli or wget
        message = f"⬇️ **Downloading {model['name']}...**\n\n"
        message += f"**Size:** {model['size']}\n"
        message += f"**Source:** HuggingFace\n\n"
        message += "This may take a while depending on your connection.\n"

        # Try huggingface-cli first
        hf_url = f"https://huggingface.co/{model['gguf']}/resolve/main/{model['file']}"

        try:
            # Check if wget or curl is available
            if self._command_exists("wget"):
                dl_cmd = f"wget -q --show-progress -O {model_path} '{hf_url}'"
            elif self._command_exists("curl"):
                dl_cmd = f"curl -L -o {model_path} '{hf_url}'"
            else:
                return {
                    "success": False,
                    "message": "❌ Neither wget nor curl found.\nInstall with: pkg install wget"
                }

            message += f"**Command:** `{dl_cmd}`\n\n"
            message += "💡 Run this command in your terminal to download.\n"
            message += "Or I can run it for you (may take 10-30 minutes)."

            # Offer to run the download
            run_perm = self.permission.request_permission(
                module="local_llm",
                action="execute_command",
                description=f"Download model via wget/curl",
                details={"command": dl_cmd[:100]}
            )

            if run_perm.status.value in ("approved", "auto_approved"):
                result = subprocess.run(
                    dl_cmd, shell=True, capture_output=True, text=True, timeout=3600
                )
                if result.returncode == 0 and os.path.exists(model_path):
                    return {
                        "success": True,
                        "message": f"✅ **{model['name']} downloaded!**\n\n"
                                  f"**Size on disk:** {os.path.getsize(model_path) / (1024**3):.1f} GB\n\n"
                                  f"Say 'use {model_key}' to start using it!"
                    }
                else:
                    return {
                        "success": False,
                        "message": f"❌ Download failed.\n{result.stderr[:200]}\n\n"
                                  f"Try manually: `{dl_cmd}`"
                    }

            return {"success": True, "message": message}

        except Exception as e:
            return {"success": False, "message": f"❌ Download error: {str(e)}"}

    async def _setup_backend(self, query: str) -> Dict[str, Any]:
        """Set up the llama.cpp backend."""
        perm = self.permission.request_permission(
            module="local_llm",
            action="install_package",
            description="Install llama.cpp for local AI inference",
            details={"what": "llama.cpp (C++ LLM inference engine)"}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        steps = []

        # Step 1: Install dependencies
        steps.append("**Step 1: Install dependencies**")
        deps_cmd = "pkg install -y git cmake clang make"
        steps.append(f"```bash\n{deps_cmd}\n```")

        # Step 2: Clone llama.cpp
        steps.append("\n**Step 2: Clone llama.cpp**")
        clone_cmd = f"git clone https://github.com/ggerganov/llama.cpp.git {self.llama_cpp_dir}"
        steps.append(f"```bash\n{clone_cmd}\n```")

        # Step 3: Build
        steps.append("\n**Step 3: Build**")
        build_cmd = f"cd {self.llama_cpp_dir} && cmake -B build && cmake --build build --config Release -j$(nproc)"
        steps.append(f"```bash\n{build_cmd}\n```")

        # Step 4: Download a tiny model
        steps.append("\n**Step 4: Download a starter model**")
        steps.append("```bash\npython3 main.py  # Then say 'download tinyllama'\n```")

        message = "🔧 **Local LLM Setup Guide**\n\n"
        message += "Run these commands in order:\n\n"
        message += "\n".join(steps)
        message += "\n\n**Or run the auto-setup:**\n"
        message += "```bash\nbash setup.sh --local-llm\n```"
        message += "\n\n💡 **Easier option — Use Ollama:**\n"
        message += "```bash\npkg install ollama\nollama pull tinyllama\n```\n"
        message += "Ollama handles everything automatically!"

        return {"success": True, "message": message}

    async def _switch_model(self, query: str) -> Dict[str, Any]:
        """Switch to a different local model."""
        model_key = self._detect_model(query)
        if not model_key:
            return {"success": False, "message": "❓ Which model to use?"}

        downloaded = self._get_downloaded_models()
        if model_key not in downloaded:
            return {
                "success": False,
                "message": f"❌ **{self.MODELS[model_key]['name']}** is not downloaded.\n\n"
                          f"Say 'download {model_key}' first."
            }

        self.active_model = model_key
        model = self.MODELS[model_key]

        # Save preference
        self.memory.set_preference("local_model", model_key)

        return {
            "success": True,
            "message": f"✅ **Switched to {model['name']}!**\n\n"
                      f"**Quality:** {model['quality']}\n"
                      f"**Speed:** {model['speed']}\n"
                      f"**RAM:** {model['ram']}\n\n"
                      f"All requests will now use this local model."
        }

    async def _generate_local(self, query: str) -> Dict[str, Any]:
        """Generate text using a local model."""
        model_key = self.active_model or self.memory.get_preference("local_model")

        if not model_key:
            downloaded = self._get_downloaded_models()
            if downloaded:
                model_key = downloaded[0]
            else:
                return {
                    "success": False,
                    "message": "❌ No local model available.\n\n"
                              "Say 'list local models' to see options,\n"
                              "then 'download [model]' to get one."
                }

        model = self.MODELS.get(model_key)
        if not model:
            return {"success": False, "message": "❌ Model not found."}

        model_path = os.path.join(self.models_dir, model['file'])
        if not os.path.exists(model_path):
            return {
                "success": False,
                "message": f"❌ Model file not found: {model_path}\n"
                          f"Say 'download {model_key}' to get it."
            }

        # Try to generate using llama.cpp
        if self.llama_cpp_available:
            return await self._run_llama_cpp(query, model_path, model)

        # Try ollama
        if self.ollama_available:
            return await self._run_ollama(query, model_key)

        return {
            "success": False,
            "message": "❌ No inference backend available.\n\n"
                      "Say 'setup local llm' to install llama.cpp,\n"
                      "or install Ollama: `pkg install ollama`"
        }

    async def _run_llama_cpp(
        self, prompt: str, model_path: str, model: Dict
    ) -> Dict[str, Any]:
        """Run inference using llama.cpp."""
        perm = self.permission.request_permission(
            module="local_llm",
            action="run_code",
            description=f"Run local AI: {model['name']}",
            details={"model": model['name'], "prompt": prompt[:100]}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        try:
            cmd = [
                self.llama_cpp_path,
                "-m", model_path,
                "-p", prompt,
                "-n", "512",
                "--temp", "0.7",
                "-ngl", "0",  # No GPU on most phones
                "--no-display-prompt"
            ]

            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=120
            )

            output = result.stdout.strip()
            if output:
                return {
                    "success": True,
                    "message": f"🏠 **Local AI ({model['name']})**\n\n{output}",
                    "model": model['name'],
                    "local": True
                }
            else:
                return {"success": False, "message": f"❌ No output.\n{result.stderr[:200]}"}

        except subprocess.TimeoutExpired:
            return {"success": False, "message": "⏱️ Generation timed out (120s)"}
        except Exception as e:
            return {"success": False, "message": f"❌ Error: {str(e)}"}

    async def _run_ollama(self, prompt: str, model_key: str) -> Dict[str, Any]:
        """Run inference using Ollama."""
        try:
            # Map model key to ollama model name
            ollama_map = {
                "tinyllama-1.1b": "tinyllama",
                "mistral-7b": "mistral",
                "llama3.1-8b": "llama3.1",
                "llama3.2-3b": "llama3.2",
                "phi-3-mini": "phi3",
                "gemma-2-9b": "gemma2",
                "qwen2.5-7b": "qwen2.5",
            }
            ollama_model = ollama_map.get(model_key, model_key)

            result = subprocess.run(
                ["ollama", "run", ollama_model, prompt],
                capture_output=True, text=True, timeout=120
            )

            if result.returncode == 0:
                return {
                    "success": True,
                    "message": f"🏠 **Local AI (Ollama)**\n\n{result.stdout.strip()}",
                    "local": True
                }
            return {"success": False, "message": f"❌ {result.stderr[:200]}"}

        except Exception as e:
            return {"success": False, "message": f"❌ Error: {str(e)}"}

    async def _check_status(self, query: str) -> Dict[str, Any]:
        """Check local LLM status."""
        downloaded = self._get_downloaded_models()
        active = self.active_model or self.memory.get_preference("local_model", "None")

        message = "📊 **Local LLM Status**\n\n"
        message += f"**Active Model:** {active}\n"
        message += f"**Downloaded Models:** {len(downloaded)}\n"
        message += f"**Models Directory:** `{self.models_dir}`\n"
        message += f"**Storage Used:** {self._get_models_size()}\n\n"
        message += f"**Backends:**\n"
        message += f"  🏎️ llama.cpp: {'✅ Ready' if self.llama_cpp_available else '❌ Not installed'}\n"
        message += f"  🦙 Ollama: {'✅ Ready' if self.ollama_available else '❌ Not installed'}\n"

        if downloaded:
            message += f"\n**Downloaded Models:**\n"
            for key in downloaded:
                model = self.MODELS.get(key, {})
                active_mark = " 🟢" if key == active else ""
                message += f"  ✅ {model.get('name', key)} ({model.get('size', '?')}){active_mark}\n"

        return {"success": True, "message": message}

    async def _delete_model(self, query: str) -> Dict[str, Any]:
        """Delete a downloaded model."""
        model_key = self._detect_model(query)
        if not model_key:
            return {"success": False, "message": "❓ Which model to delete?"}

        model = self.MODELS.get(model_key)
        model_path = os.path.join(self.models_dir, model['file'])

        if not os.path.exists(model_path):
            return {"success": False, "message": f"❌ {model['name']} is not downloaded."}

        perm = self.permission.request_permission(
            module="local_llm",
            action="delete_file",
            description=f"Delete model: {model['name']} ({model['size']})",
            details={"path": model_path}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        os.remove(model_path)
        if self.active_model == model_key:
            self.active_model = None

        return {
            "success": True,
            "message": f"🗑️ **Deleted {model['name']}**\n\nFreed {model['size']} of storage."
        }

    async def _benchmark(self, query: str) -> Dict[str, Any]:
        """Benchmark local inference speed."""
        if not self.active_model:
            return {"success": False, "message": "❌ No active model. Say 'use [model]' first."}

        model = self.MODELS[self.active_model]
        model_path = os.path.join(self.models_dir, model['file'])

        if not os.path.exists(model_path):
            return {"success": False, "message": "❌ Model file not found."}

        if not self.llama_cpp_available:
            return {"success": False, "message": "❌ llama.cpp not installed."}

        perm = self.permission.request_permission(
            module="local_llm", action="run_code",
            description=f"Benchmark {model['name']}",
            details={"model": model['name']}
        )

        if perm.status.value not in ("approved", "auto_approved"):
            return {"success": False, "message": "❌ Permission denied."}

        try:
            cmd = [
                self.llama_cpp_path,
                "-m", model_path,
                "-p", "Hello, how are you? Tell me a joke.",
                "-n", "128",
                "--no-display-prompt"
            ]

            start = time.time()
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            elapsed = time.time() - start

            # Parse tokens per second from stderr
            tps_match = re.search(r'(\d+\.?\d*)\s*tokens?/s', result.stderr)
            tps = tps_match.group(1) if tps_match else f"{128/elapsed:.1f}"

            return {
                "success": True,
                "message": f"⚡ **Benchmark Results: {model['name']}**\n\n"
                          f"**Tokens/second:** {tps}\n"
                          f"**Total time:** {elapsed:.1f}s\n"
                          f"**Model size:** {model['size']}\n\n"
                          f"{'🚀 Excellent!' if float(tps) > 20 else '👍 Good' if float(tps) > 10 else '🐢 Slow — try a smaller model'}"
            }
        except Exception as e:
            return {"success": False, "message": f"❌ Benchmark failed: {str(e)}"}

    def _detect_model(self, query: str) -> Optional[str]:
        """Detect which model from query."""
        query_lower = query.lower()

        # Direct match
        for key in self.MODELS:
            if key in query_lower or key.replace("-", " ").replace(".", " ") in query_lower:
                return key

        # Partial match
        for key, model in self.MODELS.items():
            name_parts = model['name'].lower().split()
            if any(part in query_lower for part in name_parts if len(part) > 2):
                return key

        # Category match
        if "tiny" in query_lower or "small" in query_lower or "fast" in query_lower:
            tiny = [k for k, v in self.MODELS.items() if v['category'] == 'tiny']
            return tiny[0] if tiny else None
        if "best" in query_lower or "quality" in query_lower:
            medium = [k for k, v in self.MODELS.items() if v['category'] == 'medium']
            return medium[0] if medium else None
        if "code" in query_lower or "coding" in query_lower:
            return "qwen2.5-7b"
        if "reason" in query_lower or "think" in query_lower:
            return "deepseek-r1-8b"

        return None

    def _get_downloaded_models(self) -> List[str]:
        """Get list of downloaded model keys."""
        downloaded = []
        for key, model in self.MODELS.items():
            path = os.path.join(self.models_dir, model['file'])
            if os.path.exists(path):
                downloaded.append(key)
        return downloaded

    def _get_models_size(self) -> str:
        """Get total size of downloaded models."""
        total = 0
        for key, model in self.MODELS.items():
            path = os.path.join(self.models_dir, model['file'])
            if os.path.exists(path):
                total += os.path.getsize(path)

        if total == 0:
            return "0 B"
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if total < 1024:
                return f"{total:.1f} {unit}"
            total /= 1024
        return f"{total:.1f} PB"
