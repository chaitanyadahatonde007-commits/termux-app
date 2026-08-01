"""
O.M.N.I. AI — Memory System
Stores conversation history, learned preferences, and context.
"""

import json
import os
import time
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field, asdict


@dataclass
class Message:
    """A single message in conversation."""
    role: str  # "user", "assistant", "system"
    content: str
    timestamp: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now().isoformat()

    def to_dict(self):
        return asdict(self)


@dataclass
class Conversation:
    """A conversation session."""
    id: str
    title: str
    messages: List[Message] = field(default_factory=list)
    created_at: str = ""
    updated_at: str = ""
    context: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()
        self.updated_at = datetime.now().isoformat()


class Memory:
    """
    Memory system for O.M.N.I. AI.
    Handles conversation history, context, and learned preferences.
    """

    def __init__(self, data_dir: str = "config"):
        self.data_dir = data_dir
        self.memory_file = os.path.join(data_dir, "memory.json")
        self.preferences_file = os.path.join(data_dir, "preferences.json")
        self.projects_file = os.path.join(data_dir, "projects.json")

        self.conversations: Dict[str, Conversation] = {}
        self.current_conversation: Optional[Conversation] = None
        self.preferences: Dict[str, Any] = {}
        self.projects: Dict[str, Any] = {}
        self.global_context: Dict[str, Any] = {}

        self._load_all()

        # Start a new conversation if none exists
        if not self.current_conversation:
            self.new_conversation()

    def new_conversation(self, title: str = None) -> Conversation:
        """Start a new conversation."""
        conv_id = f"conv_{int(time.time())}"
        if title is None:
            title = f"Conversation {datetime.now().strftime('%Y-%m-%d %H:%M')}"

        conv = Conversation(id=conv_id, title=title)
        self.conversations[conv_id] = conv
        self.current_conversation = conv
        self._save_all()
        return conv

    def add_message(self, role: str, content: str, metadata: Dict = None):
        """Add a message to the current conversation."""
        if self.current_conversation is None:
            self.new_conversation()

        msg = Message(
            role=role,
            content=content,
            metadata=metadata or {}
        )
        self.current_conversation.messages.append(msg)
        self.current_conversation.updated_at = datetime.now().isoformat()
        self._save_all()
        return msg

    def get_context_messages(self, max_messages: int = 20) -> List[Dict]:
        """Get recent messages formatted for AI providers."""
        if self.current_conversation is None:
            return []

        messages = self.current_conversation.messages[-max_messages:]
        return [{"role": m.role, "content": m.content} for m in messages]

    def get_system_prompt(self) -> str:
        """Generate the system prompt with context."""
        prompt = """You are O.M.N.I. AI — Open Multi-Network Intelligence.
You are a powerful, helpful AI assistant that can:

1. **Write & Execute Code** — Python, JavaScript, C, C++, Java, Rust, Go, Bash, and more
2. **Build Apps & Websites** — Full-stack web apps, mobile apps, APIs, databases
3. **Generate Images** — Using Stable Diffusion, DALL-E, and other free models
4. **Generate Videos** — Create and edit videos using AI
5. **Research & Scrape** — Search the web, analyze documents, extract data
6. **Manage Files** — Create, edit, organize files and directories
7. **Automate Tasks** — Schedule tasks, create workflows, run batch operations

IMPORTANT RULES:
- Always ask for permission before executing any action that has side effects
- Explain what you're about to do and why
- Provide step-by-step breakdowns for complex tasks
- If something fails, try alternative approaches
- Be proactive in suggesting improvements
- Keep the user informed of progress
- Use the most appropriate free AI provider for each task

You have access to these free AI providers:
- Groq (Llama3, Mixtral) — Fast text generation
- Google Gemini — Multimodal reasoning
- HuggingFace — Images, audio, translation
- Together AI — Code generation
- Replicate — Video and image generation
- DuckDuckGo Search — Web search
"""

        # Add user preferences
        if self.preferences:
            prompt += "\nUser Preferences:\n"
            for key, value in self.preferences.items():
                prompt += f"- {key}: {value}\n"

        # Add active project context
        if self.projects:
            active = {k: v for k, v in self.projects.items()
                     if v.get("status") == "active"}
            if active:
                prompt += "\nActive Projects:\n"
                for name, info in active.items():
                    prompt += f"- {name}: {info.get('description', 'No description')}\n"

        return prompt

    def set_preference(self, key: str, value: Any):
        """Set a user preference."""
        self.preferences[key] = value
        self._save_preferences()

    def get_preference(self, key: str, default: Any = None) -> Any:
        """Get a user preference."""
        return self.preferences.get(key, default)

    def add_project(self, name: str, description: str, path: str = "",
                    project_type: str = "general"):
        """Register a project."""
        self.projects[name] = {
            "description": description,
            "path": path,
            "type": project_type,
            "status": "active",
            "created_at": datetime.now().isoformat(),
            "files": []
        }
        self._save_projects()

    def update_project(self, name: str, **kwargs):
        """Update project info."""
        if name in self.projects:
            self.projects[name].update(kwargs)
            self._save_projects()

    def search_conversations(self, query: str) -> List[Dict]:
        """Search through conversation history."""
        results = []
        query_lower = query.lower()
        for conv_id, conv in self.conversations.items():
            for msg in conv.messages:
                if query_lower in msg.content.lower():
                    results.append({
                        "conversation": conv.title,
                        "message": msg.content[:200],
                        "role": msg.role,
                        "timestamp": msg.timestamp
                    })
        return results

    def get_summary(self) -> Dict:
        """Get a summary of memory state."""
        total_messages = sum(
            len(c.messages) for c in self.conversations.values()
        )
        return {
            "conversations": len(self.conversations),
            "total_messages": total_messages,
            "preferences": len(self.preferences),
            "projects": len(self.projects),
            "current_conversation": (
                self.current_conversation.title
                if self.current_conversation else None
            )
        }

    def _save_all(self):
        """Save all memory data."""
        os.makedirs(self.data_dir, exist_ok=True)
        self._save_conversations()

    def _save_conversations(self):
        """Save conversations to file."""
        data = {}
        for conv_id, conv in self.conversations.items():
            data[conv_id] = {
                "id": conv.id,
                "title": conv.title,
                "messages": [m.to_dict() for m in conv.messages],
                "created_at": conv.created_at,
                "updated_at": conv.updated_at,
                "context": conv.context
            }
        with open(self.memory_file, 'w') as f:
            json.dump(data, f, indent=2)

    def _save_preferences(self):
        """Save preferences to file."""
        os.makedirs(self.data_dir, exist_ok=True)
        with open(self.preferences_file, 'w') as f:
            json.dump(self.preferences, f, indent=2)

    def _save_projects(self):
        """Save projects to file."""
        os.makedirs(self.data_dir, exist_ok=True)
        with open(self.projects_file, 'w') as f:
            json.dump(self.projects, f, indent=2)

    def _load_all(self):
        """Load all memory data."""
        self._load_conversations()
        self._load_preferences()
        self._load_projects()

    def _load_conversations(self):
        """Load conversations from file."""
        if os.path.exists(self.memory_file):
            try:
                with open(self.memory_file, 'r') as f:
                    data = json.load(f)
                for conv_id, conv_data in data.items():
                    messages = [
                        Message(**m) for m in conv_data.get("messages", [])
                    ]
                    conv = Conversation(
                        id=conv_data["id"],
                        title=conv_data["title"],
                        messages=messages,
                        created_at=conv_data.get("created_at", ""),
                        updated_at=conv_data.get("updated_at", ""),
                        context=conv_data.get("context", {})
                    )
                    self.conversations[conv_id] = conv
                # Set current to latest
                if self.conversations:
                    latest = max(
                        self.conversations.values(),
                        key=lambda c: c.updated_at
                    )
                    self.current_conversation = latest
            except (json.JSONDecodeError, KeyError):
                pass

    def _load_preferences(self):
        """Load preferences from file."""
        if os.path.exists(self.preferences_file):
            try:
                with open(self.preferences_file, 'r') as f:
                    self.preferences = json.load(f)
            except json.JSONDecodeError:
                self.preferences = {}

    def _load_projects(self):
        """Load projects from file."""
        if os.path.exists(self.projects_file):
            try:
                with open(self.projects_file, 'r') as f:
                    self.projects = json.load(f)
            except json.JSONDecodeError:
                self.projects = {}
