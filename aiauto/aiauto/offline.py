"""Zero-key fallbacks.

When every free tier is exhausted these produce a structured skeleton rather
than an error. They are deliberately honest: scaffolding with your thinking
prompted, not pretend AI output. A filled-in skeleton still beats a blank page
at 2am when Groq has cut you off.
"""
from __future__ import annotations

import textwrap

BANNER = ("> ⚠ Offline draft — every free provider was rate-limited or "
          "unreachable.\n> This is a structured skeleton for you to fill in. "
          "Run again later for a full AI version.\n")


def _wrap(text: str) -> str:
    return "\n".join(textwrap.fill(line, 78) if line.strip() else ""
                     for line in text.splitlines())


def _clean(inp: str) -> str:
    """Strip the 'Skill:' / 'Topic:' prefixes the prompts add, so the
    skeleton reads naturally."""
    s = (inp or "").strip()
    for prefix in ("Skill:", "Topic:", "Job:", "Job post:", "Idea:",
                   "Prospect / target:", "Business type:", "Person's situation:"):
        if s.lower().startswith(prefix.lower()):
            s = s[len(prefix):].strip()
            break
    return s


def proposal(inp: str) -> str:
    return BANNER + f"""
## Proposal skeleton

**1. Their problem, in their words**
Re-read the post and quote the exact phrase describing what hurts:
> [paste the line here]

**2. Your opening line**
"You're looking for [their goal] — and the tricky part is usually [the real
obstacle]."

**3. What you'll deliver**
- Deliverable: [the concrete thing]
- Timeline: [days]
- Included: [list]  /  Not included: [list]

**4. Your proof (2 sentences max)**
"I've done [similar thing] for [context]. Result: [number or outcome]."

**5. Your closing question**
Ask something only someone who read the post would ask:
"[specific question about their setup]"

---
*Job post received ({len(inp.split())} words) — kept at
`~/.aiauto/work/` for when you re-run this online.*
"""


def gigs(inp: str) -> str:
    return BANNER + f"""
## Packaging "{_clean(inp)[:60]}" into sellable services

Fill one row per package. Five is the target.

| # | Title | Buyer | Deliverable | Price | Days |
|---|-------|-------|-------------|-------|------|
| 1 | | | | | |
| 2 | | | | | |
| 3 | | | | | |
| 4 | | | | | |
| 5 | | | | | |

**Pricing ladder that works for new sellers**
- Basic: the smallest useful unit, priced to remove hesitation
- Standard: Basic + the thing most buyers ask for anyway
- Premium: Standard + speed, or + volume, or + ongoing support

**Questions to answer for each**
1. Who exactly buys this? (a job title, not "businesses")
2. What do they receive, as a file or an outcome?
3. Why would they buy today rather than never?
"""


def content(inp: str) -> str:
    return BANNER + f"""
## Content pack: {_clean(inp)[:70]}

**Hooks** (write 5, keep the best)
1. The counterintuitive claim: "Everyone thinks X. Actually Y."
2. The cost: "This mistake costs [audience] [amount] a year."
3. The question: "Why does [surprising thing] happen?"
4. The list: "3 things about [topic] nobody mentions."
5. The story: "[Specific moment] changed how I think about this."

**45-60s script**
- 0-3s   hook (one of the above, no preamble)
- 3-15s  the setup — why this matters to the viewer
- 15-40s the substance — the actual insight, one idea only
- 40-55s the payoff — what they can do now
- 55-60s the ask — follow / comment / link

**Thread skeleton** — 6 posts, each readable alone
1. The hook, restated as a claim
2-5. One point each, concrete
6. The summary + what to do next

**SEO**
- Title: [under 60 chars, keyword first]
- Description: [150 chars, restate the hook]
- Hashtags: [12, mix broad and niche]
"""


def price(inp: str) -> str:
    return BANNER + f"""
## Pricing: {_clean(inp)[:70]}

**Step 1 — hours, honestly**
- Core work: ___ h
- Revisions (assume 2 rounds): ___ h
- Admin, calls, handover: ___ h
- Buffer (+30%, because everything overruns): ___ h
- **Total: ___ h**

**Step 2 — three numbers**
| Tier | Price | When to quote it |
|------|-------|------------------|
| Budget | | Client is small, work is portfolio-worthy |
| Recommended | | The default. Quote this first. |
| Premium | | Rush, extra scope, or a difficult client |

**Step 3 — the boundary** (this prevents scope creep)
- Included: [be specific]
- Not included: [be more specific]
- Revisions: 2 rounds, then hourly

**Step 4 — say it without apologising**
"For the scope you've described, that's [price]. That covers [inclusions] and
delivery by [date]. Shall I send the invoice?"

Do not add "but I'm flexible". Silence after the number is your friend.
"""


def ideas(inp: str) -> str:
    return BANNER + """
## Income ideas — fastest first payment first

These need only a phone. Fill in what fits your situation.

**1. Local business audits** — fastest to first payment
Small shops near you have broken Google listings, no hours, bad photos.
Check 5 nearby on Maps, note what's wrong, message the owner.
First payment: often within a week. Charge per listing.

**2. Freelance writing / editing / data work**
Upwork, Fiverr, Contra. The barrier is the first review, not the skill.
Bid low once, deliver hard, then raise prices.

**3. Reselling a repeatable service**
Anything you can do in under an hour and charge for: resume rewrites,
thumbnail design, transcript cleanup, product descriptions.

**4. Content that leads to service sales**
Post about the work, not about "content". Clients hire what they see.

**Reality check on each:**
- What can you actually do today, with what you have?
- Who do you already know who needs it?
- What is the smallest thing someone would pay for?

Run this task again when a provider frees up for a personalised list.
"""


GENERIC = BANNER + """
## Offline draft

Every free provider is currently rate-limited or unreachable.

**What to do now**
- Wait: quotas usually reset within 15 minutes to an hour.
- Check status: `ai status`
- Add another free key (they stack, and failover is automatic):
  `ai keys add gemini`   1,500 requests/day
  `ai keys add cerebras` ~1M tokens/day
  `ai keys add openrouter`
- Or run fully local: `pkg install ollama && ollama serve`

Your input was saved, so nothing is lost — just re-run the same command.
"""

_MAP = {
    "proposal": proposal,
    "gigs": gigs,
    "content": content,
    "price": price,
    "ideas": ideas,
}


def for_task(task: str):
    """Return an offline_fn(prompt, system) for client.complete()."""
    fn = _MAP.get(task)
    if fn is None:
        return lambda prompt, system="": GENERIC
    return lambda prompt, system="", _f=fn: _f(prompt)
