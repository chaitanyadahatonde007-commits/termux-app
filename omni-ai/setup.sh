#!/bin/bash
# ============================================================
# O.M.N.I. AI — One-Click Setup for Termux
# ============================================================
# Run this script to install everything needed:
#   bash setup.sh
# ============================================================

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

echo -e "${CYAN}"
echo "   ╔══════════════════════════════════════════════════════════╗"
echo "   ║                                                          ║"
echo "   ║   ██████╗ ███╗   ███╗███╗   ██╗██╗    █████╗ ██╗        ║"
echo "   ║  ██╔═══██╗████╗ ████║████╗  ██║██║   ██╔══██╗██║        ║"
echo "   ║  ██║   ██║██╔████╔██║██╔██╗ ██║██║   ███████║██║        ║"
echo "   ║  ██║   ██║██║╚██╔╝██║██║╚██╗██║██║   ██╔══██║██║        ║"
echo "   ║  ╚██████╔╝██║ ╚═╝ ██║██║ ╚████║██║██╗██║  ██║███████╗   ║"
echo "   ║   ╚═════╝ ╚═╝     ╚═╝╚═╝  ╚═══╝╚═╝╚═╝╚═╝  ╚═╝╚══════╝   ║"
echo "   ║                                                          ║"
echo "   ║   One-Click Setup for Termux                             ║"
echo "   ║                                                          ║"
echo "   ╚══════════════════════════════════════════════════════════╝"
echo -e "${NC}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# ============================================================
# Step 1: Check Termux Environment
# ============================================================
echo -e "${YELLOW}[1/7] Checking environment...${NC}"

if [ -d "/data/data/com.termux" ]; then
    echo -e "  ${GREEN}✅ Termux detected${NC}"
    IS_TERMUX=true
else
    echo -e "  ${CYAN}ℹ️  Not running in Termux (Linux detected)${NC}"
    IS_TERMUX=false
fi

# ============================================================
# Step 2: Update packages
# ============================================================
echo -e "\n${YELLOW}[2/7] Updating system packages...${NC}"

if [ "$IS_TERMUX" = true ]; then
    pkg update -y 2>/dev/null || apt update -y 2>/dev/null
    pkg install -y python python-pip git ffmpeg 2>/dev/null || true
else
    sudo apt update -y 2>/dev/null || true
    sudo apt install -y python3 python3-pip python3-venv git ffmpeg 2>/dev/null || true
fi

echo -e "  ${GREEN}✅ System packages updated${NC}"

# ============================================================
# Step 3: Install Python dependencies
# ============================================================
echo -e "\n${YELLOW}[3/7] Installing Python packages...${NC}"

PYTHON=python3
PIP=pip3

if ! command -v python3 &> /dev/null; then
    PYTHON=python
    PIP=pip
fi

echo "  Using: $PYTHON ($($PYTHON --version 2>&1))"

# Install core packages first (most important)
$PIP install --upgrade pip 2>/dev/null || true

echo "  Installing core packages..."
$PIP install requests aiohttp groq google-generativeai 2>/dev/null || true
$PIP install together huggingface-hub 2>/dev/null || true
$PIP install duckduckgo-search rich prompt_toolkit 2>/dev/null || true
$PIP install beautifulsoup4 Pillow python-dotenv psutil 2>/dev/null || true
$PIP install flask flask-socketio 2>/dev/null || true
$PIP install pyyaml markdown pygments 2>/dev/null || true

echo "  Installing optional packages..."
$PIP install replicate 2>/dev/null || true
$PIP install python-telegram-bot 2>/dev/null || true
$PIP install moviepy 2>/dev/null || true
$PIP install schedule 2>/dev/null || true
$PIP install numpy pandas matplotlib 2>/dev/null || true
$PIP install openpyxl python-docx 2>/dev/null || true
$PIP install networkx 2>/dev/null || true
$PIP install opencv-python-headless 2>/dev/null || true

echo -e "  ${GREEN}✅ Python packages installed${NC}"

# ============================================================
# Step 4: Create directory structure
# ============================================================
echo -e "\n${YELLOW}[4/7] Setting up directories...${NC}"

mkdir -p config logs
mkdir -p ~/omni-ai-workspace
mkdir -p ~/omni-ai-projects
mkdir -p ~/omni-ai-generated/images
mkdir -p ~/omni-ai-generated/videos
mkdir -p ~/omni-ai-generated/temp
mkdir -p ~/omni-ai-research
mkdir -p ~/omni-ai-config
mkdir -p ~/omni-ai-backups

echo -e "  ${GREEN}✅ Directories created${NC}"

# ============================================================
# Step 5: Create .env template
# ============================================================
echo -e "\n${YELLOW}[5/7] Creating configuration template...${NC}"

ENV_FILE="config/.env"
if [ ! -f "$ENV_FILE" ]; then
    cat > "$ENV_FILE" << 'ENVEOF'
# ============================================================
# O.M.N.I. AI — API Keys Configuration
# ============================================================
# All keys below are FREE to get!
# Leave blank or remove lines for providers you don't use.
#
# UNCOMMENT (remove the #) and add your key:
# ============================================================

# Groq — Ultra-fast LLM (FREE, 14,400 req/day)
# Get key: https://console.groq.com
# GROQ_API_KEY=""

# Google Gemini — Multimodal AI (FREE)
# Get key: https://aistudio.google.com
# GEMINI_API_KEY=""

# Together AI — Code-optimized LLMs ($25 FREE credit)
# Get key: https://api.together.xyz
# TOGETHER_API_KEY=""

# HuggingFace — Images, audio, everything (FREE)
# Get key: https://huggingface.co/settings/tokens
# HF_API_KEY=""

# Replicate — Video & image generation (FREE tier)
# Get key: https://replicate.com
# REPLICATE_API_TOKEN=""

# OpenRouter — Access many free models
# Get key: https://openrouter.ai
# OPENROUTER_API_KEY=""

# Telegram Bot — Chat via Telegram (FREE)
# Get token: Message @BotFather on Telegram
# TELEGRAM_BOT_TOKEN=""

# Serper — Google Search API (2500 free queries)
# Get key: https://serper.dev
# SERPER_API_KEY=""

ENVEOF
    echo -e "  ${GREEN}✅ Configuration template created${NC}"
    echo -e "  ${CYAN}📝 Edit config/.env to add your API keys${NC}"
else
    echo -e "  ${GREEN}✅ Configuration already exists${NC}"
fi

# ============================================================
# Step 6: Make scripts executable
# ============================================================
echo -e "\n${YELLOW}[6/7] Setting permissions...${NC}"

chmod +x main.py
chmod +x setup.sh
chmod +x interfaces/cli.py
chmod +x interfaces/telegram_bot.py
chmod +x interfaces/web_ui.py

echo -e "  ${GREEN}✅ Permissions set${NC}"

# ============================================================
# Step 7: Create Termux shortcuts (optional)
# ============================================================
echo -e "\n${YELLOW}[7/7] Creating shortcuts...${NC}"

# Create omni command
LOCAL_BIN="$HOME/.local/bin"
mkdir -p "$LOCAL_BIN"

cat > "$LOCAL_BIN/omni" << CMDEOF
#!/bin/bash
cd "$SCRIPT_DIR"
$PYTHON main.py "\$@"
CMDEOF
chmod +x "$LOCAL_BIN/omni"

# Add to PATH if needed
if ! echo "$PATH" | grep -q "$LOCAL_BIN"; then
    echo "export PATH=\"\$HOME/.local/bin:\$PATH\"" >> ~/.bashrc
    export PATH="$HOME/.local/bin:$PATH"
fi

# Create alias
if ! grep -q "alias omni=" ~/.bashrc 2>/dev/null; then
    echo "alias omni='$PYTHON $SCRIPT_DIR/main.py'" >> ~/.bashrc
fi

echo -e "  ${GREEN}✅ Shortcuts created${NC}"

# ============================================================
# Done!
# ============================================================
echo ""
echo -e "${GREEN}═══════════════════════════════════════════════════════════${NC}"
echo -e "${GREEN}  ✅ O.M.N.I. AI Setup Complete!${NC}"
echo -e "${GREEN}═══════════════════════════════════════════════════════════${NC}"
echo ""
echo -e "${CYAN}🚀 To start O.M.N.I. AI:${NC}"
echo ""
echo -e "  ${YELLOW}CLI Mode:${NC}"
echo "    $PYTHON main.py"
echo "    # or just type: omni"
echo ""
echo -e "  ${YELLOW}Web UI Mode:${NC}"
echo "    $PYTHON main.py --web"
echo "    # Open http://localhost:5000 in your browser"
echo ""
echo -e "  ${YELLOW}Telegram Bot:${NC}"
echo "    $PYTHON main.py --telegram"
echo ""
echo -e "  ${YELLOW}All Interfaces:${NC}"
echo "    $PYTHON main.py --all"
echo ""
echo -e "  ${YELLOW}Setup Wizard:${NC}"
echo "    $PYTHON main.py --setup"
echo ""
echo -e "${CYAN}📝 Configure API keys:${NC}"
echo "  Edit: $SCRIPT_DIR/config/.env"
echo "  Or run: $PYTHON main.py --setup"
echo ""
echo -e "${CYAN}🔑 Get FREE API keys:${NC}"
echo "  1. Groq:        https://console.groq.com        (instant)"
echo "  2. Gemini:      https://aistudio.google.com      (instant)"
echo "  3. Together:    https://api.together.xyz         (\$25 free)"
echo "  4. HuggingFace: https://huggingface.co/settings/tokens"
echo "  5. Replicate:   https://replicate.com            (free tier)"
echo "  6. OpenRouter:  https://openrouter.ai            (free models)"
echo ""
echo -e "${GREEN}Happy hacking! 🧠✨${NC}"
echo ""
