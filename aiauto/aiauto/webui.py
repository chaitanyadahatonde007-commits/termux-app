"""Interactive Web UI & Permission Gate for aiauto Termux Agent Mode.

Zero-dependency HTTP server that provides:
1. Live Permission Approvals Card (Approve/Reject shell & web automation tasks from Android browser)
2. Agent Mode Chat & Task Launcher (run `ai do` goals with step-by-step progress)
3. Multi-Model & Local LLM Manager (switch between Groq, Gemini, Ollama, llama.cpp, etc.)
4. Website Apps & Android Automation Toolbox (SMS, battery, web scraping, clipboard, notifications)
"""
from __future__ import annotations

import http.server
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
from pathlib import Path

from .agent import run_agent, is_read_only, is_blocked
from .providers import PROVIDERS
from .util import log, ok, warn, err, bold, dim

# Global state for Web UI
APPROVAL_QUEUE: dict[str, dict] = {}
APPROVAL_LOCK = threading.Lock()
TASK_HISTORY: list[dict] = []
ACTIVE_TASKS: dict[str, dict] = {}

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>aiauto — Termux Agent Mode</title>
<style>
:root {
  --bg: #0d1117; --card: #161b22; --border: #30363d; --text: #c9d1d9;
  --accent: #2f81f7; --success: #238636; --warn: #d29922; --danger: #f85149;
  --font: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body { background: var(--bg); color: var(--text); font-family: var(--font); padding: 16px; line-height: 1.5; }
header { display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid var(--border); padding-bottom: 12px; margin-bottom: 20px; flex-wrap: wrap; gap: 12px; }
h1 { font-size: 20px; color: #fff; display: flex; align-items: center; gap: 8px; }
.badge { background: #21262d; border: 1px solid var(--border); padding: 4px 10px; border-radius: 12px; font-size: 12px; }
.badge.online { border-color: var(--success); color: #3fb950; }
.badge.local { border-color: var(--accent); color: #58a6ff; }
.tabs { display: flex; gap: 8px; margin-bottom: 16px; overflow-x: auto; padding-bottom: 4px; }
.tab-btn { background: #21262d; border: 1px solid var(--border); color: var(--text); padding: 8px 16px; border-radius: 8px; cursor: pointer; font-size: 14px; white-space: nowrap; }
.tab-btn.active { background: var(--accent); color: #fff; border-color: var(--accent); }
.tab-content { display: none; }
.tab-content.active { display: block; }
.card { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 16px; margin-bottom: 16px; }
h2 { font-size: 16px; color: #fff; margin-bottom: 12px; }
input, select, textarea { width: 100%; background: #0d1117; border: 1px solid var(--border); color: var(--text); padding: 10px; border-radius: 6px; font-size: 14px; margin-bottom: 12px; }
button { background: var(--accent); color: #fff; border: none; padding: 10px 18px; border-radius: 6px; cursor: pointer; font-size: 14px; font-weight: 500; }
button:hover { opacity: 0.9; }
button.btn-success { background: var(--success); }
button.btn-danger { background: var(--danger); }
button.btn-secondary { background: #21262d; border: 1px solid var(--border); }
.approval-card { border: 2px solid var(--warn); background: #1c170d; }
.approval-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
.cmd-box { background: #000; padding: 12px; border-radius: 6px; font-family: monospace; font-size: 13px; color: #58a6ff; overflow-x: auto; margin: 8px 0; }
.actions { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 12px; }
.log-item { border-left: 3px solid var(--border); padding-left: 12px; margin-bottom: 12px; }
.log-item.cmd { border-color: var(--accent); }
.log-item.out { font-family: monospace; font-size: 12px; color: #8b949e; white-space: pre-wrap; }
.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 16px; }
.status-row { display: flex; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid #21262d; }
</style>
</head>
<body>

<header>
  <h1><span>🤖 aiauto Agent</span> <span class="badge online" id="status-badge">Termux Online</span></h1>
  <div>
    <span class="badge" id="model-badge">Provider: Loading...</span>
    <span class="badge" id="battery-badge">Battery: --%</span>
  </div>
</header>

<div id="approval-section"></div>

<div class="tabs">
  <button class="tab-btn active" onclick="switchTab('agent')">⚡ Agent & Automation</button>
  <button class="tab-btn" onclick="switchTab('models')">🧠 AI & Local LLM</button>
  <button class="tab-btn" onclick="switchTab('toolbox')">🛠️ Web & Android Toolbox</button>
  <button class="tab-btn" onclick="switchTab('status')">📊 System & Jobs</button>
</div>

<!-- AGENT & AUTOMATION TAB -->
<div id="tab-agent" class="tab-content active">
  <div class="card">
    <h2>Run Automation Goal (with Explicit Permission Gate)</h2>
    <input type="text" id="agent-goal" placeholder="e.g. Find top 5 files in ~ and save report to summary.txt">
    <div style="display:flex; gap:12px; flex-wrap:wrap; margin-bottom:12px;">
      <div style="flex:1;">
        <label style="font-size:12px; color:#8b949e;">Permission Policy</label>
        <select id="agent-policy">
          <option value="web">Web UI Approval (Ask here in browser)</option>
          <option value="allowlist">Allowlist (Auto-approve read-only)</option>
          <option value="confirm">Confirm via Terminal</option>
          <option value="yes">Always Allow (Unattended)</option>
        </select>
      </div>
      <div style="flex:1;">
        <label style="font-size:12px; color:#8b949e;">Quality Tier</label>
        <select id="agent-tier">
          <option value="fast">Fast (cheap + quick)</option>
          <option value="code" selected>Code / Structural</option>
          <option value="deep">Deep Reasoning</option>
          <option value="long">Long Context</option>
        </select>
      </div>
    </div>
    <button onclick="runAgentTask()">Launch Agent Task</button>
  </div>

  <div class="card">
    <h2>Active & Recent Tasks</h2>
    <div id="task-list"><p style="color:#8b949e;">No tasks executed yet.</p></div>
  </div>
</div>

<!-- MODELS & LOCAL LLM TAB -->
<div id="tab-models" class="tab-content">
  <div class="card">
    <h2>Switch Active AI Provider & Local LLM Engine</h2>
    <p style="font-size:13px; color:#8b949e; margin-bottom:12px;">
      Select from 13 free cloud providers or local on-device models running in Termux (Ollama / llama.cpp).
    </p>
    <div class="grid" id="providers-grid"></div>
  </div>

  <div class="card">
    <h2>Local LLM (On-Device Android) Setup</h2>
    <p style="font-size:13px; margin-bottom:12px;">
      Run AI completely offline on your Android phone with zero network calls:
    </p>
    <div class="cmd-box">
# Install Ollama in Termux:
pkg install -y ollama
ollama serve &
ollama pull llama3.2:3b

# Or compile llama.cpp in Termux:
pkg install -y git cmake clang make
git clone https://github.com/ggerganov/llama.cpp
cd llama.cpp && cmake -B build && cmake --build build --config Release
    </div>
    <button onclick="checkLocalLLM()">Test Local LLM Connection</button>
    <span id="local-status" style="margin-left:12px; font-size:13px;"></span>
  </div>
</div>

<!-- TOOLBOX TAB -->
<div id="tab-toolbox" class="tab-content">
  <div class="grid">
    <div class="card">
      <h2>🌐 Website App Scraper</h2>
      <p style="font-size:13px; color:#8b949e; margin-bottom:10px;">Fetch, inspect, and summarize any web URL using Termux curl + AI.</p>
      <input type="text" id="scrape-url" placeholder="https://example.com/article">
      <button onclick="runToolbox('scrape', document.getElementById('scrape-url').value)">Scrape & Summarize</button>
    </div>

    <div class="card">
      <h2>📱 Android Battery & Sensors</h2>
      <p style="font-size:13px; color:#8b949e; margin-bottom:10px;">Inspect Android battery health, temperature, and charging status via Termux-API.</p>
      <button onclick="runToolbox('battery', '')">Check Battery Status</button>
    </div>

    <div class="card">
      <h2>💬 SMS & Contacts Assistant</h2>
      <p style="font-size:13px; color:#8b949e; margin-bottom:10px;">Read recent SMS or send messages (requires explicit user approval).</p>
      <button onclick="runToolbox('sms_list', '')">List Recent SMS</button>
    </div>

    <div class="card">
      <h2>📋 Clipboard & TTS Voice</h2>
      <p style="font-size:13px; color:#8b949e; margin-bottom:10px;">Read clipboard text or speak text aloud using Android Text-to-Speech.</p>
      <button onclick="runToolbox('clipboard', '')">Read Clipboard</button>
    </div>
  </div>
  <div class="card" id="toolbox-output-card" style="display:none;">
    <h2>Toolbox Output</h2>
    <div class="cmd-box" id="toolbox-output-text"></div>
  </div>
</div>

<!-- STATUS & JOBS TAB -->
<div id="tab-status" class="tab-content">
  <div class="card">
    <h2>Termux Environment Diagnostics</h2>
    <div id="status-rows"></div>
  </div>
</div>

<script>
function switchTab(tab) {
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
  event.target.classList.add('active');
  document.getElementById('tab-' + tab).classList.add('active');
  if (tab === 'models') loadProviders();
  if (tab === 'status') loadDiagnostics();
}

async function fetchStatus() {
  try {
    const res = await fetch('/api/status');
    const data = await res.json();
    document.getElementById('model-badge').innerText = 'Provider: ' + (data.provider || 'default');
    if (data.battery) {
      document.getElementById('battery-badge').innerText = 'Battery: ' + data.battery.percentage + '%';
    }
    renderApprovals(data.approvals || []);
    renderTasks(data.tasks || []);
  } catch(e) {
    console.error(e);
  }
}

function renderApprovals(approvals) {
  const sec = document.getElementById('approval-section');
  if (!approvals || approvals.length === 0) {
    sec.innerHTML = '';
    return;
  }
  sec.innerHTML = approvals.map(a => `
    <div class="card approval-card">
      <div class="approval-header">
        <strong style="color:#d29922;">⚠️ AGENT PERMISSION REQUIRED</strong>
        <span class="badge">${a.assessment}</span>
      </div>
      <p>The AI Agent wants to run the following shell command:</p>
      <div class="cmd-box">${a.cmd}</div>
      <div class="actions">
        <button class="btn-success" onclick="approveCmd('${a.id}', 'approve')">✅ Approve Once</button>
        <button class="btn-danger" onclick="approveCmd('${a.id}', 'reject')">❌ Reject Command</button>
        <button class="btn-secondary" onclick="approveCmd('${a.id}', 'allowlist')">🛡️ Allowlist (Read-Only)</button>
      </div>
    </div>
  `).join('');
}

async function approveCmd(id, action) {
  await fetch('/api/approve', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id, action })
  });
  fetchStatus();
}

async function runAgentTask() {
  const goal = document.getElementById('agent-goal').value;
  if (!goal) return alert('Please enter an automation goal.');
  const policy = document.getElementById('agent-policy').value;
  const tier = document.getElementById('agent-tier').value;
  await fetch('/api/do', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ goal, policy, tier })
  });
  document.getElementById('agent-goal').value = '';
  fetchStatus();
}

function renderTasks(tasks) {
  const cont = document.getElementById('task-list');
  if (!tasks || tasks.length === 0) {
    cont.innerHTML = '<p style="color:#8b949e;">No tasks executed yet.</p>';
    return;
  }
  cont.innerHTML = tasks.slice().reverse().map(t => `
    <div style="border-bottom:1px solid #21262d; padding:10px 0;">
      <strong>Goal: ${t.goal}</strong>
      <span class="badge" style="float:right;">${t.status}</span>
      <p style="font-size:12px; color:#8b949e;">Policy: ${t.policy} | Tier: ${t.tier}</p>
      <div style="margin-top:8px;">
        ${(t.logs || []).map(l => `
          <div class="log-item ${l.type}">
            ${l.text}
          </div>
        `).join('')}
      </div>
    </div>
  `).join('');
}

async function loadProviders() {
  const res = await fetch('/api/providers');
  const data = await res.json();
  const grid = document.getElementById('providers-grid');
  grid.innerHTML = Object.entries(data.providers).map(([k, p]) => `
    <div class="card" style="margin-bottom:0;">
      <strong>${p.label}</strong>
      <p style="font-size:12px; color:#8b949e; margin:6px 0;">${p.free}</p>
      <button class="btn-secondary" style="width:100%;" onclick="switchProvider('${k}')">
        ${data.active === k ? '✓ Active Provider' : 'Use This Provider'}
      </button>
    </div>
  `).join('');
}

async function switchProvider(prov) {
  await fetch('/api/provider', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ provider: prov })
  });
  loadProviders();
  fetchStatus();
}

async function checkLocalLLM() {
  const stat = document.getElementById('local-status');
  stat.innerText = 'Checking local endpoints...';
  const res = await fetch('/api/local_check');
  const data = await res.json();
  if (data.ollama_online || data.llamacpp_online) {
    stat.innerHTML = `<span style="color:#3fb950;">✓ Online (${data.ollama_online ? 'Ollama' : ''} ${data.llamacpp_online ? 'llama.cpp' : ''})</span>`;
  } else {
    stat.innerHTML = `<span style="color:#d29922;">Not detected on 11434 or 8080. Start ollama serve in Termux.</span>`;
  }
}

async function runToolbox(action, param) {
  const card = document.getElementById('toolbox-output-card');
  const text = document.getElementById('toolbox-output-text');
  card.style.display = 'block';
  text.innerText = 'Running ' + action + '...';
  const res = await fetch('/api/automate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ action, param })
  });
  const data = await res.json();
  text.innerText = data.output || 'No output.';
}

async function loadDiagnostics() {
  const res = await fetch('/api/diagnostics');
  const data = await res.json();
  const cont = document.getElementById('status-rows');
  cont.innerHTML = data.map(r => `
    <div class="status-row">
      <span><strong>${r[0]}</strong>: <span style="color:#8b949e;">${r[2]}</span></span>
      <span class="badge ${r[1] ? 'online' : ''}">${r[1] ? 'OK' : 'MISSING'}</span>
    </div>
  `).join('');
}

setInterval(fetchStatus, 2000);
fetchStatus();
</script>
</body>
</html>
"""


def request_web_approval(cmd: str, assessment: str, timeout: int = 300) -> bool:
    """Request permission from the user via the live Web UI modal card."""
    uid = f"appr_{int(time.time() * 1000)}"
    with APPROVAL_LOCK:
        APPROVAL_QUEUE[uid] = {
            "id": uid,
            "cmd": cmd,
            "assessment": assessment,
            "status": "pending",
            "timestamp": time.time(),
        }

    # Optional notification if termux-notification is available
    if shutil.which("termux-notification"):
        subprocess.run(
            ["termux-notification", "--title", "⚠️ aiauto Permission Needed",
             "--content", f"Command: {cmd[:60]}...", "--id", "aiauto_perm"],
            capture_output=True
        )

    log(f"Waiting for Web UI approval for command: {cmd}")
    start = time.time()
    while time.time() - start < timeout:
        with APPROVAL_LOCK:
            item = APPROVAL_QUEUE.get(uid)
            if not item or item["status"] != "pending":
                break
        time.sleep(0.5)

    with APPROVAL_LOCK:
        item = APPROVAL_QUEUE.pop(uid, None)
        if item and item.get("status") in ("approve", "allowlist"):
            return True
    return False


class WebUIHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass  # Suppress default HTTP logging to keep console clean

    def _send_json(self, data: dict | list, status: int = 200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path == "/":
            body = HTML_TEMPLATE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path == "/api/status":
            with APPROVAL_LOCK:
                approvals = list(APPROVAL_QUEUE.values())
            battery = {}
            if shutil.which("termux-battery-status"):
                try:
                    p = subprocess.run(["termux-battery-status"], capture_output=True, text=True, timeout=5)
                    battery = json.loads(p.stdout)
                except Exception:
                    battery = {"percentage": 100, "status": "unknown"}
            prov = self.server.cfg.get("provider", "groq")
            self._send_json({
                "provider": prov,
                "battery": battery,
                "approvals": approvals,
                "tasks": TASK_HISTORY[-10:],
            })
        elif path == "/api/providers":
            self._send_json({
                "providers": {k: {"label": v["label"], "free": v["free"]} for k, v in PROVIDERS.items()},
                "active": self.server.cfg.get("provider", "groq")
            })
        elif path == "/api/local_check":
            ollama_ok = _test_socket(11434)
            llamacpp_ok = _test_socket(8080)
            self._send_json({
                "ollama_online": ollama_ok,
                "llamacpp_online": llamacpp_ok,
            })
        elif path == "/api/diagnostics":
            from .termux import doctor
            self._send_json(doctor())
        else:
            self.send_error(404)

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode("utf-8")
        data = json.loads(raw) if raw else {}

        if path == "/api/approve":
            uid = data.get("id")
            action = data.get("action")
            with APPROVAL_LOCK:
                if uid in APPROVAL_QUEUE:
                    APPROVAL_QUEUE[uid]["status"] = action
            self._send_json({"ok": True})
        elif path == "/api/do":
            goal = data.get("goal", "").strip()
            policy = data.get("policy", "web")
            tier = data.get("tier", "code")
            if goal:
                t = threading.Thread(target=_run_task_thread, args=(self.server.cfg, goal, policy, tier))
                t.daemon = True
                t.start()
            self._send_json({"ok": True})
        elif path == "/api/provider":
            prov = data.get("provider", "groq")
            self.server.cfg["provider"] = prov
            from .util import save_config
            save_config(self.server.cfg)
            self._send_json({"ok": True, "active": prov})
        elif path == "/api/automate":
            action = data.get("action")
            param = data.get("param", "")
            out = _run_automation_tool(action, param)
            self._send_json({"ok": True, "output": out})
        else:
            self.send_error(404)


def _test_socket(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            return True
    except Exception:
        return False


def _run_task_thread(cfg: dict, goal: str, policy: str, tier: str):
    task_id = f"task_{int(time.time())}"
    task_entry = {
        "id": task_id,
        "goal": goal,
        "policy": policy,
        "tier": tier,
        "status": "running",
        "logs": [],
    }
    TASK_HISTORY.append(task_entry)
    ACTIVE_TASKS[task_id] = task_entry

    # Run agent with policy hook
    try:
        from .agent import run_agent
        # If policy is 'web', we inject web approval check
        res = run_agent(cfg, goal, policy=policy, tier=tier, web_task_entry=task_entry)
        task_entry["status"] = "completed"
        task_entry["logs"].append({"type": "out", "text": f"Finished: {res}"})
    except Exception as e:
        task_entry["status"] = "failed"
        task_entry["logs"].append({"type": "out", "text": f"Error: {e}"})


def _run_automation_tool(action: str, param: str) -> str:
    """Built-in Web & Android Automation actions."""
    if action == "scrape":
        if not param:
            return "No URL provided."
        try:
            p = subprocess.run(
                ["curl", "-sL", param],
                capture_output=True, text=True, timeout=15
            )
            html = p.stdout
            # Extract simple title and text snippet
            title_m = re.search(r"<title>(.*?)</title>", html, re.I | re.S)
            title = title_m.group(1).strip() if title_m else "No title"
            clean_text = re.sub(r"<[^>]+>", " ", html[:4000])
            clean_text = re.sub(r"\s+", " ", clean_text).strip()
            return f"URL: {param}\nTitle: {title}\nSnippet: {clean_text[:500]}..."
        except Exception as e:
            return f"Failed to scrape: {e}"
    elif action == "battery":
        if shutil.which("termux-battery-status"):
            p = subprocess.run(["termux-battery-status"], capture_output=True, text=True)
            return p.stdout
        return "termux-battery-status CLI not available. Install Termux:API app."
    elif action == "sms_list":
        if shutil.which("termux-sms-list"):
            p = subprocess.run(["termux-sms-list", "-l", "5"], capture_output=True, text=True)
            return p.stdout
        return "termux-sms-list CLI not available. Install Termux:API app & grant SMS permission."
    elif action == "clipboard":
        if shutil.which("termux-clipboard-get"):
            p = subprocess.run(["termux-clipboard-get"], capture_output=True, text=True)
            return f"Clipboard Content:\n{p.stdout}"
        return "termux-clipboard-get CLI not available."
    return f"Unknown action: {action}"


def serve_webui(cfg: dict, host: str = "0.0.0.0", port: int = 8080):
    """Start the interactive Web UI HTTP server."""
    server = http.server.HTTPServer((host, port), WebUIHandler)
    server.cfg = cfg
    ok(f"aiauto Web UI running at http://localhost:{port} (or http://{host}:{port})")
    print(f"  Open this URL in Chrome or Firefox on your Android phone.")
    print(f"  Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Web UI server.")
        server.server_close()
    return 0


def handle_local_cmd(args, cfg) -> int:
    """Helper for managing Ollama & llama.cpp in Termux."""
    action = getattr(args, "action", "status")
    if action == "status":
        print(bold("On-Device Local LLM Status in Termux:"))
        ollama_ok = _test_socket(11434)
        llamacpp_ok = _test_socket(8080)
        print(f"  Ollama (port 11434)     : {'ONLINE' if ollama_ok else 'offline'}")
        print(f"  llama.cpp (port 8080)   : {'ONLINE' if llamacpp_ok else 'offline'}")
        print()
        print("To start Ollama locally:")
        print("  pkg install -y ollama")
        print("  ollama serve &")
        print("  ollama pull llama3.2:3b")
        return 0
    elif action == "setup":
        print(bold("Installing Ollama for local LLM inference in Termux..."))
        rc = subprocess.call(["pkg", "install", "-y", "ollama"])
        if rc == 0:
            ok("Ollama installed successfully! Run: ollama serve &")
        return rc
    elif action == "test":
        print("Testing local connection...")
        if _test_socket(11434):
            ok("Ollama is reachable at http://127.0.0.1:11434")
            return 0
        elif _test_socket(8080):
            ok("llama.cpp server is reachable at http://127.0.0.1:8080")
            return 0
        else:
            err("No local LLM server detected on port 11434 (ollama) or 8080 (llama.cpp)")
            return 1
    return 0
