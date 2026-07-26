#!/data/data/com.termux/files/usr/bin/bash
# ytauto — one-shot Termux installer.
#   curl -fsSL <raw-url>/setup-termux.sh | bash
# or, from a clone:  bash setup-termux.sh
set -euo pipefail

say() { printf '\033[36m›\033[0m %s\n' "$*"; }
ok()  { printf '\033[32m✓\033[0m %s\n' "$*"; }
die() { printf '\033[31m✗\033[0m %s\n' "$*" >&2; exit 1; }

say "Updating package lists (this can take a minute)"
pkg update -y >/dev/null 2>&1 || true

say "Installing system packages: python, ffmpeg, git, espeak-ng"
pkg install -y python ffmpeg git espeak-ng >/dev/null || \
  die "pkg install failed. Run 'pkg update' manually and retry."

command -v ffmpeg >/dev/null || die "ffmpeg still missing after install."
ok "ffmpeg $(ffmpeg -version 2>/dev/null | head -1 | cut -d' ' -f3)"

say "Upgrading pip"
python -m pip install --upgrade pip >/dev/null 2>&1 || true

say "Installing Python packages (pillow may compile — be patient)"
pip install --upgrade edge-tts pillow >/dev/null || \
  die "pip install failed. Try: pkg install -y libjpeg-turbo libpng && pip install pillow"

say "Installing YouTube upload libraries"
pip install --upgrade google-api-python-client google-auth-oauthlib google-auth-httplib2 \
  >/dev/null || printf '\033[33m!\033[0m upload libs failed — local video generation will still work\n'

# storage access so you can copy finished videos to your gallery
if [ ! -d "$HOME/storage" ]; then
  say "Requesting storage permission (approve the Android popup)"
  termux-setup-storage || true
  sleep 2
fi

ok "Setup complete."
echo
echo "Next:"
echo "  cd \$(dirname \"$0\")"
echo "  python yta.py doctor      # verify"
echo "  python yta.py make        # first video"
