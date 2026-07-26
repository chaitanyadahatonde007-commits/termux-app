# ytauto — YouTube automation that runs on your phone

A self-hosted pipeline for Termux. One command takes a niche and produces a
finished, captioned, vertical video — and optionally uploads it to YouTube.

```
topic → script → SEO metadata → narration → word timings
      → scene visuals → Ken Burns motion → karaoke captions
      → thumbnail → MP4 → YouTube upload
```

**It runs with zero API keys.** Offline mode uses built-in script templates,
locally generated backgrounds, and offline TTS. Add keys to upgrade each stage
independently.

---

## Install — paste these into Termux one at a time

**1. System packages**
```bash
pkg update -y && pkg install -y python ffmpeg git espeak-ng
```

**2. Python libraries**
```bash
pip install --upgrade edge-tts pillow
```

**3. Upload libraries** (skip if you only want local files)
```bash
pip install --upgrade google-api-python-client google-auth-oauthlib google-auth-httplib2
```

**4. Get the code**
```bash
git clone https://github.com/chaitanyadahatonde007-commits/termux-app.git
cd termux-app/ytauto
```

**5. Create your config**
```bash
cp config.example.json config.json
```

**6. Check everything installed**
```bash
python yta.py doctor
```

**7. Make your first video**
```bash
python yta.py make
```

The MP4 lands in `out/<timestamp>-<topic>/final.mp4`.

**8. Copy it to your gallery to watch it**
```bash
termux-setup-storage        # first time only, approve the popup
cp out/*/final.mp4 ~/storage/movies/
```

> Everything above works offline with no accounts. Stop here if you just want
> local videos. Continue for better quality and auto-upload.

---

## Make it good

Offline mode proves the pipeline works, but the scripts are generic templates.
Real quality comes from a real LLM. **Groq has a free tier** and is the fastest
upgrade.

**Add a script writer** — get a key at [console.groq.com](https://console.groq.com/keys):
```bash
nano config.json
```
Set:
```json
"llm": { "provider": "groq", "api_key": "gsk_your_key_here" }
```

**Use natural voices** instead of robotic espeak (free, no key, needs internet):
```json
"tts": { "provider": "edge", "voice": "en-US-AriaNeural" }
```
Browse voices:
```bash
edge-tts --list-voices | grep en-
```
Good picks: `en-US-AriaNeural`, `en-US-GuyNeural`, `en-IN-NeerjaNeural`,
`en-GB-RyanNeural`.

**Use real stock footage** — free key at [pexels.com/api](https://www.pexels.com/api/):
```json
"visuals": { "provider": "pexels", "pexels_api_key": "your_key" }
```

**Add background music** — drop an MP3 anywhere and point at it:
```json
"render": { "music": "/data/data/com.termux/files/home/music.mp3", "music_volume": 0.08 }
```

---

## Auto-upload to YouTube

**1. Create OAuth credentials**
- Go to [console.cloud.google.com](https://console.cloud.google.com/) → new project
- **APIs & Services → Library** → enable **YouTube Data API v3**
- **OAuth consent screen** → External → add your own Gmail under **Test users**
- **Credentials → Create Credentials → OAuth client ID → Desktop app** → download JSON

**2. Put the file in place** — rename it exactly `client_secret.json` inside `ytauto/`:
```bash
cp ~/storage/downloads/client_secret_*.json client_secret.json
```

**3. Authorise** (opens a browser on your phone; approve, then return to Termux)
```bash
python yta.py auth
```
This prints your channel name on success and writes `token.json`.

**4. Turn uploads on** in `config.json`:
```json
"youtube": { "enabled": true, "privacy": "private" }
```

**Keep `privacy` on `private` until you have watched a few outputs.** Switch to
`public` only when you are happy with what it produces.

**5. Make and publish**
```bash
python yta.py make --upload
```

---

## Commands

| Command | What it does |
|---|---|
| `python yta.py doctor` | Verify environment and config |
| `python yta.py topics -n 10` | Brainstorm 10 topics |
| `python yta.py make` | One video, no upload |
| `python yta.py make -t "your topic"` | Specific topic |
| `python yta.py make --upload` | Make and publish |
| `python yta.py batch -n 5` | Five videos |
| `python yta.py batch -n 5 --upload` | Five videos, published |
| `python yta.py upload out/xxx/final.mp4` | Upload an existing file |
| `python yta.py auth` | Google sign-in only |
| `python yta.py loop` | Run forever on schedule |

### Run it on a schedule

```json
"schedule": { "hours": ["09:00", "18:00"] }
```
```bash
termux-wake-lock          # stop Android killing it
python yta.py loop
```

Keep it running after closing Termux:
```bash
nohup python yta.py loop > loop.log 2>&1 &
tail -f loop.log
```

---

## Config reference

| Key | Values | Notes |
|---|---|---|
| `channel.niche` | any text | Drives topic generation |
| `channel.format` | `shorts` / `long` / `square` | 1080x1920, 1920x1080, 1080x1080 |
| `channel.target_words` | number | ~110 words ≈ 40s |
| `llm.provider` | `offline` `groq` `openai` `openrouter` `together` `ollama` | Any OpenAI-compatible API |
| `tts.provider` | `edge` `piper` `espeak` | `edge` needs internet, best timings |
| `visuals.provider` | `procedural` `pexels` | `procedural` needs nothing |
| `render.captions` | `true` / `false` | Word-synced karaoke captions |
| `youtube.privacy` | `private` `unlisted` `public` | Start private |

Keys can also come from the environment, so they stay out of the file:
```bash
export YTA_LLM_API_KEY=gsk_xxx
export YTA_PEXELS_KEY=xxx
```

---

## Troubleshooting

**`ffmpeg not found`** → `pkg install -y ffmpeg`

**`edge-tts failed` / connection error** → it needs internet. To go fully
offline set `"tts": { "provider": "espeak" }`.

**Pillow won't install** →
```bash
pkg install -y libjpeg-turbo libpng && pip install pillow
```

**`Could not bind port 8080`** → set `"oauth_port": 8765` in config.

**Upload says "unauthorized_client" or "access_denied"** → add your Gmail as a
**Test user** on the OAuth consent screen.

**Thumbnail upload fails** → custom thumbnails require a phone-verified
channel. The video still uploads fine.

**Out of memory on long videos** → lower `render.fps` to 24 and keep
`target_words` under 150.

---

## Read this before you scale it

YouTube's policies target **mass-produced, repetitious content**. Channels that
publish high volumes of low-effort AI content get demonetized or removed — this
happened at scale through 2025. This tool gives you the production pipeline, not
a business model.

What actually keeps a channel alive:

- **Review before publishing.** That is why `privacy` defaults to `private`.
- **Own the hook, title, and thumbnail.** The first 30 seconds decide the video's fate; those are the parts worth your manual attention.
- **Fact-check the script.** An LLM will state wrong things confidently. You are responsible for what your channel claims.
- **Add something only you can add** — a real opinion, real research, your own voice.
- **Disclose synthetic content.** `disclose_synthetic` appends an AI note to descriptions, and you should tick the *Altered or synthetic content* box in YouTube Studio when narration or visuals could pass for real.

Publishing 50 auto-generated videos a day is the fastest way to lose a channel.
Use this to remove the tedious work, not to remove yourself.
