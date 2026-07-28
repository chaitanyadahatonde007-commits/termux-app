# aiauto — every free AI model, and automation that earns

One command (`ai`) that talks to **13 AI providers**, all on free tiers, and a
set of tasks aimed at one thing: turning the model into money.

**No credit card. No paid API. No subscription.** When one provider hits its
free limit, aiauto silently moves to the next. When they are all exhausted, it
falls back to offline templates so you are never blocked.

```
ai "why do capacitors fail"          ask whichever free model has quota
ai proposal "<paste a job post>"     a proposal worth sending
ai gigs "video editing"              5 sellable packages, priced
ai ideas "phone only, 2h a day"      income ideas ranked by time-to-first-payment
ai do "clean up old downloads"       agent mode, you approve each step
ai job add am content "my niche" 09:00 && ai run
```

---

## Install

```bash
pkg install -y git python
git clone https://github.com/chaitanyadahatonde007-commits/termux-app.git
cd termux-app/aiauto
bash setup-termux.sh
ai setup
```

`setup-termux.sh` installs Python, `termux-api`, and an `ai` launcher so the
command works from any directory. **aiauto itself has zero Python
dependencies** — standard library only, so a broken pip never stops you.

---

## Getting a free key (2 minutes)

`ai setup` walks you through it. Start with one; add more later and failover
gets stronger.

| Provider | Free allowance | Card? | Get a key |
|---|---|---|---|
| **Groq** | 1,000 req/day, very fast | No | console.groq.com/keys |
| **Google AI Studio** | up to 1,500 req/day | No | aistudio.google.com/apikey |
| **Cerebras** | ~1M tokens/day | No | cloud.cerebras.ai |
| **OpenRouter** | 50 req/day, many models | No | openrouter.ai/keys |
| **Mistral** | large monthly allowance | No | console.mistral.ai |
| **GitHub Models** | any GitHub account | No | github.com/settings/tokens |
| **NVIDIA NIM** | 1,000 credits | No | build.nvidia.com |
| **SambaNova** | free tier, big models | No | cloud.sambanova.ai |
| **Hugging Face** | monthly credit | No | huggingface.co/settings/tokens |
| **Cloudflare** | 10k neurons/day | No | dash.cloudflare.com |
| **Ollama / llama.cpp** | unlimited, on-device | No | `pkg install ollama` |
| **Offline templates** | always available | No | built in |

```bash
ai keys                # see them all and what's configured
ai keys add groq       # paste a key, it gets tested immediately
```

Keys are stored in `~/.aiauto/config.json` with `600` permissions. Environment
variables (`GROQ_API_KEY`, `GEMINI_API_KEY`, …) are picked up automatically, so
you can keep them out of the file entirely.

---

## The money tasks

`ai earn` lists them. Every result is saved to `~/.aiauto/work/<date>/`.

| Task | What it gives you |
|---|---|
| `proposal` | A freelance proposal that reads like you read the post |
| `gigs` | A skill turned into 5 packages with prices and delivery times |
| `outreach` | A 3-message cold sequence that isn't spam |
| `content` | Script, X thread, LinkedIn post, SEO, thumbnail text |
| `price` | What to charge, and the sentence to say it without flinching |
| `reply` | Three replies to a client message: warm, direct, firm |
| `product` | A small digital product you could ship this weekend |
| `localbiz` | Local business problems, an audit, and a pitch |
| `resume` | A CV rewritten to get shortlisted |
| `invoice` | An invoice plus the polite and the overdue chaser |
| `rewrite` | Any text, made clearer and shorter |
| `ideas` | Income ideas ranked by how fast the first payment lands |

Input can come from anywhere:

```bash
ai proposal "Need a Python scraper, budget $150"
cat job.txt | ai proposal
ai proposal --clip                # straight from your clipboard
ai proposal --clip --copy         # result back to the clipboard, ready to paste
```

**Set your profile first** — it makes the difference between generic output and
something sendable:

```bash
ai profile
```

---

## Automation

### Scheduled jobs

```bash
ai job add morning ideas "phone only, 2h a day" 09:00
ai job add hourly-content content "home workouts" every:2h
ai job list
ai run                       # foreground scheduler, minute-accurate
ai run --once                # run whatever is due, then exit
```

Schedules: `HH:MM`, `every:30m`, `every:2h`, `hourly`, `daily`.

To survive reboots and a closed Termux, hand the job to Android:

```bash
ai job install morning       # uses termux-job-scheduler
ai job pending
```

Android enforces a 15-minute minimum period and decides exact timing.

### One-tap home screen shortcuts

```bash
ai widget add proposal       # copy a job post, tap, get a proposal
ai widget add run            # tap to run due jobs
```

Install the **Termux:Widget** app, then long-press your home screen →
Widgets → Termux. The task reads your clipboard and writes the result back to
it.

### Agent mode

The model proposes shell commands; you stay in charge.

```bash
ai do "find the 5 biggest files in my downloads"
ai do "set up a python project here" --confirm    # ask every time
ai do "check disk usage" --yes                    # unattended
```

Three policies, set with `config.agent.policy` or per run:

- `confirm` — every command needs Enter
- `allowlist` *(default)* — read-only commands run automatically, anything that
  writes asks first
- `yes` — no prompting, for scheduled jobs

A hard blocklist is enforced under **all** policies: `rm -rf`, disk formatting,
fork bombs, `curl … | sh`, force pushes, `git reset --hard`, and power control
are refused outright.

---

## Managing free limits

```bash
ai status            # what's ready, what's cooling down, usage today
ai doctor --test     # full check plus a live call
ai reset-limits      # clear cooldowns manually
```

When a provider returns 429, aiauto marks it for 15 minutes and skips it. You
only pay for that discovery once, not on every call.

Model IDs change as free tiers evolve. Refresh them from the live APIs:

```bash
ai models --refresh
ai models groq
```

### Quality tiers

```bash
ai --tier deep "harder question"    # best free reasoning model
ai --tier code "write a function"
ai --tier fast "quick lookup"       # default
ai -p gemini "use this provider"    # force one
```

---

## Honest expectations

These tasks do not pay you. They remove the slow part — the blank page, the
research, the third rewrite — so you can send twenty proposals in the time one
used to take. The earning still comes from you sending them, following up, and
doing the work well.

What the tool genuinely changes:

- **Volume.** Twenty tailored proposals an evening instead of three.
- **Pricing.** Most freelancers undercharge because quoting is uncomfortable.
  `ai price` gives you the number and the sentence.
- **Consistency.** Scheduled content jobs keep output flowing on the days you
  don't feel like it.
- **Speed of reply.** Clients hire whoever answers first and clearly.

What it will not do: find clients for you, guarantee income, or make bad work
good.

**A note on free tiers:** they change. Providers deprecate models and adjust
limits — Groq retires `llama-3.3-70b-versatile` in August 2026, for instance.
That is exactly why `ai models --refresh` exists and why failover spans a dozen
providers. If one dries up, the others carry you.

Also check each provider's terms before selling output commercially. Cohere's
free tier, for example, is non-commercial — aiauto flags that when you add it.

---

## Files

```
aiauto/
  ai.py                 the CLI
  aiauto/
    providers.py        13 providers, endpoints and free-tier metadata
    client.py           failover, cooldowns, usage tracking
    earn.py             the money tasks
    agent.py            shell agent with the safety policies
    jobs.py             scheduler + Android JobScheduler handoff
    termux.py           notifications, clipboard, widgets, wake-lock
    offline.py          zero-key fallback templates
    parsing.py          tolerant JSON/list/code extraction
    util.py             config, paths, logging
  setup-termux.sh
```

Your data lives in `~/.aiauto/` — config, saved work, logs, jobs. Nothing is
written into the repo, so `git pull` never touches your keys.
