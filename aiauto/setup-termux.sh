#!/data/data/com.termux/files/usr/bin/bash
# aiauto — one-shot Termux installer.
#   bash setup-termux.sh
set -euo pipefail

say()  { printf '\033[36m›\033[0m %s\n' "$*"; }
ok()   { printf '\033[32m✓\033[0m %s\n' "$*"; }
warn() { printf '\033[33m!\033[0m %s\n' "$*"; }
die()  { printf '\033[31m✗\033[0m %s\n' "$*" >&2; exit 1; }

HERE="$(cd "$(dirname "$0")" && pwd)"

say "Updating package lists (can take a minute)"
pkg update -y >/dev/null 2>&1 || true

say "Installing python"
pkg install -y python >/dev/null || die "pkg install python failed. Run 'pkg update' and retry."
ok "python $(python3 --version 2>&1 | cut -d' ' -f2)"

# aiauto's core needs nothing but the standard library — that is deliberate,
# so a bad pip day never stops you working.
ok "No Python dependencies required (standard library only)"

say "Installing termux-api (notifications, clipboard, scheduling)"
if pkg install -y termux-api >/dev/null 2>&1; then
  ok "termux-api installed"
  warn "Also install the Termux:API *app* from F-Droid, or these stay inert."
else
  warn "termux-api failed to install — aiauto still works, minus notifications."
fi

# Make `ai` work from anywhere.
BIN="$PREFIX/bin/ai"
say "Installing the 'ai' command"
cat > "$BIN" <<EOF
#!/data/data/com.termux/files/usr/bin/bash
exec python3 "$HERE/ai.py" "\$@"
EOF
chmod +x "$BIN"
ok "You can now run 'ai' from any directory"

if [ ! -d "$HOME/storage" ]; then
  say "Requesting storage access (approve the Android popup)"
  termux-setup-storage || true
  sleep 2
fi

echo
ok "Setup complete."
echo
echo "Next — get a free API key (no credit card, 2 minutes):"
echo "  ai setup"
echo
echo "Then try:"
echo "  ai \"explain compound interest simply\""
echo "  ai ideas \"phone only, 2 hours a day\""
echo "  ai earn"
