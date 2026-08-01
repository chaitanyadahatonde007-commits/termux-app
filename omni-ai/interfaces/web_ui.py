"""
O.M.N.I. AI — Web UI Interface
Beautiful browser-based interface for O.M.N.I. AI.
"""

import os
import sys
import asyncio
import json
import threading
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.orchestrator import Orchestrator


class WebUI:
    """
    Web-based UI for O.M.N.I. AI.
    Runs a Flask server with a beautiful chat interface.
    """

    def __init__(self):
        self.orchestrator = None

    def start(self, host: str = "0.0.0.0", port: int = 5000):
        """Start the web UI server."""
        print(f"🌐 Starting O.M.N.I. AI Web UI on http://localhost:{port}")

        # Initialize orchestrator
        self.orchestrator = Orchestrator()

        try:
            from flask import Flask, render_template_string, request, jsonify

            app = Flask(__name__)
            app.secret_key = os.urandom(24)

            HTML_TEMPLATE = get_html_template()

            @app.route('/')
            def index():
                return render_template_string(HTML_TEMPLATE)

            @app.route('/api/chat', methods=['POST'])
            def chat():
                data = request.json
                user_message = data.get('message', '')

                if not user_message:
                    return jsonify({"error": "No message provided"}), 400

                # Run async processing
                loop = asyncio.new_event_loop()
                try:
                    response = loop.run_until_complete(
                        self.orchestrator.process(user_message)
                    )
                finally:
                    loop.close()

                if response == "__QUIT__":
                    response = "👋 Session ended. Refresh to start new."

                return jsonify({"response": response})

            @app.route('/api/status')
            def status():
                provider_status = self.orchestrator.providers.get_status()
                perm_stats = self.orchestrator.permission.get_stats()
                mem_summary = self.orchestrator.memory.get_summary()

                return jsonify({
                    "providers": provider_status,
                    "permissions": perm_stats,
                    "memory": mem_summary
                })

            @app.route('/api/settings', methods=['GET', 'POST'])
            def settings():
                if request.method == 'POST':
                    data = request.json
                    provider = data.get('provider', '')
                    key = data.get('key', '')
                    if provider and key:
                        success = self.orchestrator.providers.save_api_key(provider, key)
                        return jsonify({"success": success})
                    return jsonify({"error": "Missing provider or key"}), 400
                else:
                    return jsonify(self.orchestrator.providers.get_status())

            @app.route('/webhook', methods=['POST'])
            def webhook():
                """Webhook endpoint for external integrations."""
                data = request.json
                message = data.get('message', data.get('text', ''))
                if message:
                    loop = asyncio.new_event_loop()
                    try:
                        response = loop.run_until_complete(
                            self.orchestrator.process(message)
                        )
                    finally:
                        loop.close()
                    return jsonify({"response": response})
                return jsonify({"error": "No message"}), 400

            print(f"✅ Web UI running at http://localhost:{port}")
            print(f"   Open in your browser to start chatting!")
            print(f"   Webhook endpoint: http://localhost:{port}/webhook")

            app.run(host=host, port=port, debug=False, use_reloader=False)

        except ImportError:
            print("❌ Flask not installed!")
            print("Run: pip install flask")
        except Exception as e:
            print(f"❌ Web UI error: {str(e)}")


def get_html_template():
    """Get the HTML template for the web UI."""
    return '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>O.M.N.I. AI — Open Multi-Network Intelligence</title>
    <style>
        :root {
            --bg-primary: #0a0a0f;
            --bg-secondary: #12121a;
            --bg-tertiary: #1a1a2e;
            --text-primary: #e0e0e0;
            --text-secondary: #8888aa;
            --accent: #00d4ff;
            --accent-hover: #00b8d4;
            --success: #00e676;
            --warning: #ffd740;
            --error: #ff5252;
            --user-bg: #1a237e;
            --ai-bg: #1a1a2e;
        }

        * { margin: 0; padding: 0; box-sizing: border-box; }

        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: var(--bg-primary);
            color: var(--text-primary);
            height: 100vh;
            display: flex;
            flex-direction: column;
        }

        .header {
            background: var(--bg-secondary);
            padding: 15px 20px;
            border-bottom: 1px solid var(--bg-tertiary);
            display: flex;
            align-items: center;
            justify-content: space-between;
        }

        .header h1 {
            font-size: 1.3em;
            color: var(--accent);
        }

        .header .subtitle {
            font-size: 0.8em;
            color: var(--text-secondary);
        }

        .header-buttons {
            display: flex;
            gap: 10px;
        }

        .header-buttons button {
            background: var(--bg-tertiary);
            border: 1px solid #333;
            color: var(--text-primary);
            padding: 8px 12px;
            border-radius: 8px;
            cursor: pointer;
            font-size: 0.85em;
        }

        .header-buttons button:hover {
            background: var(--accent);
            color: #000;
        }

        .chat-container {
            flex: 1;
            overflow-y: auto;
            padding: 20px;
            display: flex;
            flex-direction: column;
            gap: 15px;
        }

        .message {
            max-width: 85%;
            padding: 12px 16px;
            border-radius: 16px;
            line-height: 1.5;
            font-size: 0.95em;
            white-space: pre-wrap;
            word-wrap: break-word;
        }

        .message.user {
            align-self: flex-end;
            background: var(--user-bg);
            border-bottom-right-radius: 4px;
        }

        .message.ai {
            align-self: flex-start;
            background: var(--ai-bg);
            border: 1px solid #222;
            border-bottom-left-radius: 4px;
        }

        .message.ai code {
            background: #0d0d15;
            padding: 2px 6px;
            border-radius: 4px;
            font-family: 'Fira Code', monospace;
            font-size: 0.9em;
        }

        .message.ai pre {
            background: #0d0d15;
            padding: 12px;
            border-radius: 8px;
            overflow-x: auto;
            margin: 8px 0;
        }

        .message.ai pre code {
            background: none;
            padding: 0;
        }

        .typing-indicator {
            align-self: flex-start;
            padding: 12px 16px;
            background: var(--ai-bg);
            border: 1px solid #222;
            border-radius: 16px;
            display: none;
        }

        .typing-indicator span {
            display: inline-block;
            width: 8px;
            height: 8px;
            background: var(--accent);
            border-radius: 50%;
            margin: 0 2px;
            animation: typing 1.4s infinite;
        }

        .typing-indicator span:nth-child(2) { animation-delay: 0.2s; }
        .typing-indicator span:nth-child(3) { animation-delay: 0.4s; }

        @keyframes typing {
            0%, 60%, 100% { transform: translateY(0); opacity: 0.4; }
            30% { transform: translateY(-5px); opacity: 1; }
        }

        .input-container {
            background: var(--bg-secondary);
            padding: 15px 20px;
            border-top: 1px solid var(--bg-tertiary);
            display: flex;
            gap: 10px;
        }

        .input-container textarea {
            flex: 1;
            background: var(--bg-tertiary);
            border: 1px solid #333;
            color: var(--text-primary);
            padding: 12px 16px;
            border-radius: 12px;
            font-size: 0.95em;
            font-family: inherit;
            resize: none;
            outline: none;
            max-height: 150px;
        }

        .input-container textarea:focus {
            border-color: var(--accent);
        }

        .input-container button {
            background: var(--accent);
            color: #000;
            border: none;
            padding: 12px 20px;
            border-radius: 12px;
            cursor: pointer;
            font-weight: bold;
            font-size: 0.95em;
            transition: background 0.2s;
        }

        .input-container button:hover {
            background: var(--accent-hover);
        }

        .input-container button:disabled {
            opacity: 0.5;
            cursor: not-allowed;
        }

        .quick-actions {
            display: flex;
            gap: 8px;
            padding: 10px 20px;
            overflow-x: auto;
            background: var(--bg-secondary);
            border-top: 1px solid var(--bg-tertiary);
        }

        .quick-actions button {
            background: var(--bg-tertiary);
            border: 1px solid #333;
            color: var(--text-secondary);
            padding: 6px 12px;
            border-radius: 20px;
            cursor: pointer;
            font-size: 0.8em;
            white-space: nowrap;
        }

        .quick-actions button:hover {
            border-color: var(--accent);
            color: var(--accent);
        }

        .modal {
            display: none;
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0,0,0,0.8);
            z-index: 100;
            justify-content: center;
            align-items: center;
        }

        .modal.active { display: flex; }

        .modal-content {
            background: var(--bg-secondary);
            border: 1px solid #333;
            border-radius: 16px;
            padding: 24px;
            max-width: 500px;
            width: 90%;
            max-height: 80vh;
            overflow-y: auto;
        }

        .modal-content h2 {
            color: var(--accent);
            margin-bottom: 16px;
        }

        .modal-content input {
            width: 100%;
            background: var(--bg-tertiary);
            border: 1px solid #333;
            color: var(--text-primary);
            padding: 10px 12px;
            border-radius: 8px;
            margin-bottom: 12px;
            font-family: inherit;
        }

        .modal-content label {
            color: var(--text-secondary);
            font-size: 0.85em;
            display: block;
            margin-bottom: 4px;
        }

        .provider-row {
            display: flex;
            gap: 8px;
            align-items: center;
            margin-bottom: 8px;
        }

        .provider-row input { flex: 1; margin-bottom: 0; }
        .provider-row button {
            background: var(--accent);
            color: #000;
            border: none;
            padding: 10px 16px;
            border-radius: 8px;
            cursor: pointer;
        }

        @media (max-width: 600px) {
            .message { max-width: 95%; }
            .header h1 { font-size: 1.1em; }
        }
    </style>
</head>
<body>
    <div class="header">
        <div>
            <h1>🧠 O.M.N.I. AI</h1>
            <div class="subtitle">Open Multi-Network Intelligence</div>
        </div>
        <div class="header-buttons">
            <button onclick="showSettings()">⚙️ Settings</button>
            <button onclick="newChat()">🆕 New Chat</button>
            <button onclick="showStatus()">📊 Status</button>
        </div>
    </div>

    <div class="chat-container" id="chatContainer">
        <div class="message ai">
🧠 **Welcome to O.M.N.I. AI!**

I'm your personal AI assistant. I can:
• 💻 Write & execute code in any language
• 📱 Build complete apps & websites
• 🎨 Generate images & art
• 🎬 Create videos & music
• 🔍 Research the web
• 📁 Manage files & automate tasks

Just type anything to get started! 🚀
        </div>
    </div>

    <div class="typing-indicator" id="typingIndicator">
        <span></span><span></span><span></span>
    </div>

    <div class="quick-actions">
        <button onclick="sendQuick('Write a Python hello world')">💻 Hello World</button>
        <button onclick="sendQuick('Generate an image of a sunset')">🎨 Generate Image</button>
        <button onclick="sendQuick('Search for latest AI news')">🔍 Search Web</button>
        <button onclick="sendQuick('Build me a todo app')">📱 Build App</button>
        <button onclick="sendQuick('Show system status')">📊 Status</button>
        <button onclick="sendQuick('help')">❓ Help</button>
    </div>

    <div class="input-container">
        <textarea id="messageInput" placeholder="Type your message..." rows="1"
                  onkeydown="handleKeyDown(event)"></textarea>
        <button id="sendBtn" onclick="sendMessage()">Send ➤</button>
    </div>

    <!-- Settings Modal -->
    <div class="modal" id="settingsModal">
        <div class="modal-content">
            <h2>⚙️ API Keys Settings</h2>
            <p style="color: var(--text-secondary); margin-bottom: 16px;">
                All keys are FREE! Get them from the links below.
            </p>

            <label>Groq (Fast LLM) — <a href="https://console.groq.com" target="_blank" style="color:var(--accent)">Get Key</a></label>
            <div class="provider-row">
                <input type="password" id="key_groq" placeholder="gsk_...">
                <button onclick="saveKey('groq')">Save</button>
            </div>

            <label>Google Gemini — <a href="https://aistudio.google.com" target="_blank" style="color:var(--accent)">Get Key</a></label>
            <div class="provider-row">
                <input type="password" id="key_gemini" placeholder="AIza...">
                <button onclick="saveKey('gemini')">Save</button>
            </div>

            <label>Together AI ($25 free) — <a href="https://api.together.xyz" target="_blank" style="color:var(--accent)">Get Key</a></label>
            <div class="provider-row">
                <input type="password" id="key_together" placeholder="tok_...">
                <button onclick="saveKey('together')">Save</button>
            </div>

            <label>HuggingFace — <a href="https://huggingface.co/settings/tokens" target="_blank" style="color:var(--accent)">Get Key</a></label>
            <div class="provider-row">
                <input type="password" id="key_huggingface" placeholder="hf_...">
                <button onclick="saveKey('huggingface')">Save</button>
            </div>

            <label>Replicate (Video Gen) — <a href="https://replicate.com" target="_blank" style="color:var(--accent)">Get Key</a></label>
            <div class="provider-row">
                <input type="password" id="key_replicate" placeholder="r8_...">
                <button onclick="saveKey('replicate')">Save</button>
            </div>

            <label>OpenRouter (Free Models) — <a href="https://openrouter.ai" target="_blank" style="color:var(--accent)">Get Key</a></label>
            <div class="provider-row">
                <input type="password" id="key_openrouter" placeholder="sk-or-...">
                <button onclick="saveKey('openrouter')">Save</button>
            </div>

            <br>
            <button onclick="closeModals()" style="background:var(--bg-tertiary);color:var(--text-primary);border:1px solid #333;padding:10px 20px;border-radius:8px;cursor:pointer;width:100%">Close</button>
        </div>
    </div>

    <!-- Status Modal -->
    <div class="modal" id="statusModal">
        <div class="modal-content">
            <h2>📊 System Status</h2>
            <div id="statusContent">Loading...</div>
            <br>
            <button onclick="closeModals()" style="background:var(--bg-tertiary);color:var(--text-primary);border:1px solid #333;padding:10px 20px;border-radius:8px;cursor:pointer;width:100%">Close</button>
        </div>
    </div>

    <script>
        const chatContainer = document.getElementById('chatContainer');
        const messageInput = document.getElementById('messageInput');
        const sendBtn = document.getElementById('sendBtn');
        const typingIndicator = document.getElementById('typingIndicator');

        // Auto-resize textarea
        messageInput.addEventListener('input', function() {
            this.style.height = 'auto';
            this.style.height = Math.min(this.scrollHeight, 150) + 'px';
        });

        function handleKeyDown(e) {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                sendMessage();
            }
        }

        async function sendMessage() {
            const message = messageInput.value.trim();
            if (!message) return;

            // Add user message
            addMessage(message, 'user');
            messageInput.value = '';
            messageInput.style.height = 'auto';

            // Show typing
            typingIndicator.style.display = 'block';
            sendBtn.disabled = true;
            chatContainer.scrollTop = chatContainer.scrollHeight;

            try {
                const response = await fetch('/api/chat', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({message: message})
                });

                const data = await response.json();
                addMessage(data.response || data.error, 'ai');
            } catch (error) {
                addMessage('❌ Error: Could not connect to server.', 'ai');
            }

            typingIndicator.style.display = 'none';
            sendBtn.disabled = false;
            chatContainer.scrollTop = chatContainer.scrollHeight;
        }

        function sendQuick(message) {
            messageInput.value = message;
            sendMessage();
        }

        function addMessage(text, type) {
            const div = document.createElement('div');
            div.className = `message ${type}`;

            // Simple markdown rendering
            let html = text
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
                .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
                .replace(/\*(.*?)\*/g, '<em>$1</em>')
                .replace(/`([^`]+)`/g, '<code>$1</code>')
                .replace(/```(\w*)\n([\s\S]*?)```/g, '<pre><code>$2</code></pre>')
                .replace(/\n/g, '<br>');

            div.innerHTML = html;
            chatContainer.appendChild(div);
            chatContainer.scrollTop = chatContainer.scrollHeight;
        }

        function showSettings() {
            document.getElementById('settingsModal').classList.add('active');
        }

        async function showStatus() {
            document.getElementById('statusModal').classList.add('active');
            try {
                const resp = await fetch('/api/status');
                const data = await resp.json();
                let html = '<pre style="font-size:0.85em;white-space:pre-wrap;">';
                html += JSON.stringify(data, null, 2);
                html += '</pre>';
                document.getElementById('statusContent').innerHTML = html;
            } catch(e) {
                document.getElementById('statusContent').textContent = 'Failed to load status.';
            }
        }

        function closeModals() {
            document.querySelectorAll('.modal').forEach(m => m.classList.remove('active'));
        }

        async function saveKey(provider) {
            const input = document.getElementById(`key_${provider}`);
            const key = input.value.trim();
            if (!key) return;

            try {
                const resp = await fetch('/api/settings', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({provider, key})
                });
                const data = await resp.json();
                if (data.success) {
                    input.value = '';
                    input.placeholder = '✅ Key saved!';
                    setTimeout(() => { input.placeholder = ''; }, 2000);
                }
            } catch(e) {
                alert('Failed to save key');
            }
        }

        function newChat() {
            if (confirm('Start a new conversation?')) {
                fetch('/api/chat', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({message: 'new chat'})
                });
                chatContainer.innerHTML = '';
                addMessage('🆕 New conversation started!', 'ai');
            }
        }

        // Close modals on background click
        document.querySelectorAll('.modal').forEach(modal => {
            modal.addEventListener('click', (e) => {
                if (e.target === modal) closeModals();
            });
        });
    </script>
</body>
</html>'''


def main():
    """Entry point for Web UI."""
    import sys
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5000
    webui = WebUI()
    webui.start(port=port)


if __name__ == "__main__":
    main()
