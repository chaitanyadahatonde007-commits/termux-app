# ecom-agent — an e-commerce automation agent for Termux

A small, honest automation agent you can run on your phone. It handles the
**repetitive** parts of running a store — listing copy, SEO, pricing checks,
support triage, daily reports — and asks *you* before anything costs money or
goes public.

## What this is NOT

It is not a money printer. There is no AI today that runs a business
unsupervised and profits. Anthropic tested exactly that (Project Vend): their
model sold below cost, gave discounts to anyone who asked, hallucinated a
payment account, and lost money in four weeks. This tool is built with that
result in mind — every action that spends money or publishes is gated.

Where the money actually comes from: you pick the niche and the supplier, you
set the margins. This agent buys back the 15–30 hours/week that go into
listings, replies, and reports.

---

## 1. Install (Termux)

Open Termux and paste:

```bash
pkg update -y && pkg upgrade -y
pkg install -y python git sqlite
termux-setup-storage        # say yes to the prompt
```

Then get the code:

```bash
git clone https://github.com/chaitanyadahatonde007-commits/termux-app.git
cd termux-app/ecom-agent
bash setup.sh
```

`setup.sh` creates a virtualenv, installs deps, and writes a starter config.

## 2. Configure

```bash
nano config.yaml
```

Minimum you must set:

```yaml
business:
  niche: "handmade leather wallets"     # be specific, not "general store"
  currency: INR
  min_margin_pct: 35                    # agent refuses to price below this

limits:
  daily_spend_cap: 0                    # 0 = agent can never spend. Raise later.
  require_approval: true                # never turn this off early on

llm:
  provider: none                        # none | openai | anthropic | ollama
  model: ""
  api_key_env: ECOM_AGENT_API_KEY       # export the key, don't paste it here
```

`provider: none` works fully offline using templates — try that first, it costs
nothing. When you want better copy:

```bash
export ECOM_AGENT_API_KEY="sk-..."      # add to ~/.bashrc to persist
```

## 3. Run it

```bash
source .venv/bin/activate

python -m agent status                  # sanity check config + db
python -m agent add-product --name "Tan bifold wallet" --cost 450 --sku TBW-01
python -m agent price --sku TBW-01      # margin-safe price suggestion
python -m agent listing --sku TBW-01    # title, bullets, description, tags
python -m agent triage --inbox inbox.txt  # sort customer messages
python -m agent report                  # daily summary
```

Everything writes to `data/agent.db` (SQLite) and `data/outbox/`. Nothing is
published anywhere. You copy-paste the output into Shopify / Etsy / Instagram —
or wire up an API later once you trust it.

## 4. Run it on a schedule

Termux can wake up and run jobs:

```bash
pkg install -y termux-services cronie
sv-enable crond
crontab -e
```

Add:

```
0 9 * * * cd ~/termux-app/ecom-agent && .venv/bin/python -m agent report --notify
```

`--notify` sends an Android notification (needs `pkg install termux-api` plus
the Termux:API app).

Keep Termux alive in the background:

```bash
termux-wake-lock
```

## 5. The approval queue

Anything risky lands in a queue instead of executing:

```bash
python -m agent queue              # list pending actions
python -m agent approve 3          # approve action #3
python -m agent reject 3
```

With `daily_spend_cap: 0` the agent physically cannot spend. Raise it only
after you've watched its suggestions for a couple of weeks and agreed with
them.

## Commands

| Command | What it does |
|---|---|
| `status` | Config, DB health, today's spend vs cap |
| `add-product` | Add a SKU with cost price |
| `price --sku X` | Suggest price respecting `min_margin_pct` |
| `listing --sku X` | Generate title / bullets / description / tags |
| `triage --inbox f` | Bucket customer messages, draft replies |
| `report` | Daily summary of products, queue, spend |
| `queue` / `approve` / `reject` | Approval workflow |

## Tests

```bash
python -m pytest tests -q
```

## Honest expectations

- Offline mode costs ₹0 and still saves real hours on listings.
- LLM mode costs a few rupees per listing.
- Neither one finds you customers. Traffic is still your job: your ads, your
  reels, your marketplace ranking.
- A store spun up in five minutes competes with a million identical ones. The
  niche and the supplier are the moat, not the automation.
