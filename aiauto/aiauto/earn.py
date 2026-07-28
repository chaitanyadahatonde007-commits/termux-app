"""Money tasks — the point of the whole tool.

Each task takes something you have (a skill, a job post, a product, a topic)
and returns something you can send, publish or sell in the next ten minutes.
Output is saved to ~/.aiauto/work/<date>/ so nothing is ever lost.

Honest framing, because it matters: none of this pays you by itself. These
tasks remove the slow part — the blank page, the research, the rewrite — so
you can send twenty proposals in the time one used to take. The earning still
comes from you sending them.
"""
from __future__ import annotations

import time
from pathlib import Path

from .client import complete
from .util import HOME, Fail, ok, slugify, write_json

WORK = HOME / "work"

PROFILE_HINT = """
Write as this freelancer. Never invent credentials they did not list.
  Name: {name}
  Skills: {skills}
  Rate: {rate} {currency}
  Portfolio: {portfolio}
  Niche: {niche}
""".strip()


def _profile_block(cfg: dict) -> str:
    p = cfg.get("profile") or {}
    if not any(p.get(k) for k in ("name", "skills", "portfolio", "niche")):
        return ("The user has not filled in their profile yet. Keep personal "
                "claims generic and mark anything they must personalise with "
                "[SQUARE BRACKETS].")
    return PROFILE_HINT.format(
        name=p.get("name") or "[your name]",
        skills=p.get("skills") or "[your skills]",
        rate=p.get("hourly_rate") or "[your rate]",
        currency=p.get("currency") or "",
        portfolio=p.get("portfolio") or "[your portfolio link]",
        niche=p.get("niche") or "general",
    )


def _save(kind: str, title: str, text: str, meta: dict | None = None) -> Path:
    day = time.strftime("%Y-%m-%d")
    d = WORK / day
    d.mkdir(parents=True, exist_ok=True)
    stem = f"{time.strftime('%H%M%S')}-{kind}-{slugify(title, 40)}"
    path = d / f"{stem}.md"
    path.write_text(text, encoding="utf-8")
    if meta:
        write_json(d / f"{stem}.json", meta)
    return path


# ---------------------------------------------------------------------------
# Each task: (system prompt, user prompt builder, tier, tokens)
# ---------------------------------------------------------------------------

def task_proposal(cfg: dict, job_text: str, **kw) -> str:
    system = f"""You write freelance proposals that win replies on Upwork/Fiverr/LinkedIn.

{_profile_block(cfg)}

Rules that decide whether this gets a reply:
- Open with the client's specific problem in their words. Never "I hope this finds you well".
- Prove you read the post: reference one concrete detail from it.
- State exactly what you will deliver, and in what timeframe.
- One short paragraph of relevant proof. No life story.
- End with one specific question — it doubles reply rates.
- 150 words maximum. Plain text, no markdown headers, ready to paste.
- If the post is vague or looks like a scam, say so in a final NOTE line."""
    return complete(cfg, f"Job post:\n\n{job_text}", system=system,
                    tier="deep", max_tokens=700, **kw).text


def task_gigs(cfg: dict, skill: str, **kw) -> str:
    system = f"""You are a freelance marketplace strategist who knows what actually sells.

{_profile_block(cfg)}

For the given skill, produce 5 sellable service packages. For each:
  TITLE      — how it would appear as a Fiverr gig / Upwork specialised profile
  WHO        — the specific buyer, not "businesses"
  DELIVERABLE— what they receive, concretely
  PRICE      — Basic / Standard / Premium in the user's currency, realistic for a new seller
  TIME       — realistic delivery time
  WHY IT SELLS — the buying trigger, one line

Favour services that are quick to deliver and repeatable. Prefer real demand
over prestige. Output as clean markdown."""
    return complete(cfg, f"Skill: {skill}", system=system,
                    tier="deep", max_tokens=1500, **kw).text


def task_outreach(cfg: dict, target: str, **kw) -> str:
    system = f"""You write cold outreach that gets replies, not blocks.

{_profile_block(cfg)}

Produce a 3-message sequence for the described prospect:
  MESSAGE 1 (day 0)  — under 80 words. Lead with something specific about THEM
                       and one observation they can verify. Soft ask.
  MESSAGE 2 (day 3)  — under 60 words. New angle or a small piece of free value.
  MESSAGE 3 (day 7)  — under 40 words. Graceful close-out that leaves the door open.

Also give a SUBJECT LINE for each if it is email.
No flattery, no "quick question", no fake urgency. Mark personalisation gaps
with [SQUARE BRACKETS]. Output clean markdown."""
    return complete(cfg, f"Prospect / target: {target}", system=system,
                    tier="deep", max_tokens=1200, **kw).text


def task_content(cfg: dict, topic: str, **kw) -> str:
    system = f"""You are a content strategist producing a full multi-platform pack.

{_profile_block(cfg)}

For the given topic produce:
1. HOOKS — 5 scroll-stopping opening lines
2. SHORT SCRIPT — 45-60 seconds, spoken word, for Reels/Shorts/TikTok, with
   the hook in the first 3 seconds and a clear payoff
3. TWITTER/X THREAD — 6 posts, each standing alone
4. LINKEDIN POST — 150 words, professional but human, ends with a question
5. SEO — title, 150-char description, 12 hashtags
6. THUMBNAIL TEXT — 3 options, max 4 words each

Write for a real human reading on a phone. No "in today's digital landscape".
No em-dashes. Output clean markdown."""
    return complete(cfg, f"Topic: {topic}", system=system,
                    tier="deep", max_tokens=2000, **kw).text


def task_rewrite(cfg: dict, text: str, **kw) -> str:
    system = """You are a ruthless editor. Rewrite the text so it is clearer,
shorter and more persuasive, keeping the author's meaning and voice.

Return exactly three sections:
## Rewritten
The improved version, ready to use.
## What changed
3-5 bullets, each naming a specific fix.
## Shorter still
A version at roughly half the length, for when space is tight."""
    return complete(cfg, text, system=system, tier="deep", max_tokens=1800, **kw).text


def task_reply(cfg: dict, message: str, **kw) -> str:
    system = f"""You draft replies to client and customer messages.

{_profile_block(cfg)}

Give THREE options:
## Warm
Friendly, relationship-building.
## Direct
Short and businesslike.
## Firm
For when you must push back, chase payment, or decline — polite but immovable.

Each ready to send, no placeholders except [SQUARE BRACKETS] for facts only the
user knows. If the message contains a red flag (scope creep, late payment,
free-work request), add a final "⚠ Watch out" line explaining it."""
    return complete(cfg, f"Message received:\n\n{message}", system=system,
                    tier="deep", max_tokens=1400, **kw).text


def task_price(cfg: dict, job: str, **kw) -> str:
    system = f"""You are a pricing consultant for freelancers who chronically undercharge.

{_profile_block(cfg)}

For the described job give:
- SCOPE READ: what this really involves, including what the client has not said
- HOURS: realistic estimate, with a range
- THREE PRICES: Budget / Recommended / Premium, in the user's currency, each
  with a one-line justification
- WHAT TO INCLUDE / EXCLUDE: the boundary that prevents scope creep
- REVISION POLICY: one line
- HOW TO SAY IT: the exact sentence to quote the price without apologising
- RED FLAGS: anything suggesting this client will be trouble

Be realistic about market rates for the user's region. Output clean markdown."""
    return complete(cfg, f"Job: {job}", system=system,
                    tier="deep", max_tokens=1500, **kw).text


def task_product(cfg: dict, idea: str, **kw) -> str:
    system = f"""You help people ship small digital products that actually sell.

{_profile_block(cfg)}

For the given idea produce:
- PRODUCT: the tightest version that solves one problem completely
- FORMAT: notion template / PDF / spreadsheet / script / course — and why
- OUTLINE: the full table of contents or feature list
- BUILD PLAN: steps to a first version in under a weekend, phone-friendly
- PRICE: launch price and full price, with reasoning
- WHERE TO SELL: 3 platforms with their cut and audience
- FIRST 10 SALES: exactly where the first ten buyers come from
- SALES PAGE: headline, 3 bullets, and a close

Bias hard toward small and shippable over ambitious. Output clean markdown."""
    return complete(cfg, f"Idea: {idea}", system=system,
                    tier="deep", max_tokens=2000, **kw).text


def task_localbiz(cfg: dict, business: str, **kw) -> str:
    system = f"""You find local-business service opportunities — the most reliable
freelance income there is, because the buyers are non-technical and nearby.

{_profile_block(cfg)}

For the given business type produce:
- PROBLEMS: 5 things this business almost certainly gets wrong online
- AUDIT: how to check each in under 2 minutes from a phone, free
- OFFER: the single service to lead with, priced for a small business
- PITCH: a 60-second in-person or WhatsApp script
- DELIVERY: how to actually do the work, with free tools
- RECURRING: how to turn it into a monthly retainer

Assume the user has a phone and no budget. Output clean markdown."""
    return complete(cfg, f"Business type: {business}", system=system,
                    tier="deep", max_tokens=1800, **kw).text


def task_resume(cfg: dict, text: str, **kw) -> str:
    system = f"""You are a CV and profile writer who gets people shortlisted.

{_profile_block(cfg)}

Rewrite the supplied CV text or profile so it:
- Leads with outcomes and numbers, not duties
- Uses strong verbs, cuts filler and buzzwords
- Passes keyword screening for the target role
- Fits on one page

Return:
## Rewritten
## Bullet upgrades   (before -> after, 5 examples)
## Missing
What they should add to be competitive, and how to phrase it honestly."""
    return complete(cfg, text, system=system, tier="deep", max_tokens=1800, **kw).text


def task_invoice(cfg: dict, details: str, **kw) -> str:
    system = f"""You produce clean, professional invoices and payment chasers.

{_profile_block(cfg)}

From the details given, output:
## Invoice
A complete plain-text invoice: number, date, due date, from/to, itemised lines
with quantity and rate, subtotal, tax line (mark [TAX%] if unknown), total,
payment terms and payment details placeholder.
## Polite reminder
For 3 days before due date.
## Overdue chase
For 7 days past due — firm, professional, states next steps.

Use the user's currency. Mark unknowns with [SQUARE BRACKETS]."""
    return complete(cfg, details, system=system, tier="fast", max_tokens=1500, **kw).text


def task_ideas(cfg: dict, context: str, **kw) -> str:
    system = f"""You generate income ideas that a person with a phone, Termux and
no capital can actually start this week.

{_profile_block(cfg)}

Give 8 ideas. For each:
  IDEA        — one line
  SETUP       — what is needed to start, honestly
  FIRST RUPEE — the specific first action that produces the first payment
  REALISTIC   — what a beginner earns in month 1 and month 3, no hype
  EFFORT      — hours per week
  CEILING     — where it stops scaling

Rank by how fast the first payment arrives. Exclude anything needing capital,
a laptop, or an existing audience. No crypto, no dropshipping fantasies, no
"start a YouTube channel" without specifics. Be blunt about which are grinds."""
    return complete(cfg, f"Person's situation: {context}", system=system,
                    tier="deep", max_tokens=2000, **kw).text


TASKS = {
    "proposal": (task_proposal, "Win a freelance job — paste the job post"),
    "gigs":     (task_gigs,     "Turn a skill into 5 sellable service packages"),
    "outreach": (task_outreach, "3-message cold outreach sequence"),
    "content":  (task_content,  "Full content pack: script, thread, post, SEO"),
    "rewrite":  (task_rewrite,  "Make any text clearer and more persuasive"),
    "reply":    (task_reply,    "Draft 3 replies to a client message"),
    "price":    (task_price,    "Work out what to charge, and how to say it"),
    "product":  (task_product,  "Plan a small digital product you can ship"),
    "localbiz": (task_localbiz, "Find and pitch local business services"),
    "resume":   (task_resume,   "Rewrite a CV or profile to get shortlisted"),
    "invoice":  (task_invoice,  "Generate an invoice plus payment chasers"),
    "ideas":    (task_ideas,    "Income ideas you can start this week"),
}


def run_task(cfg: dict, name: str, text: str, *, save: bool = True,
             **kw) -> tuple[str, Path | None]:
    entry = TASKS.get(name)
    if not entry:
        raise Fail(f"Unknown task '{name}'. Available: {', '.join(sorted(TASKS))}")
    fn, _desc = entry
    if not (text or "").strip():
        raise Fail(f"Task '{name}' needs input. Try:  ai {name} \"your text\"\n"
                   f"or pipe it:  cat post.txt | ai {name}")
    out = fn(cfg, text.strip(), **kw)
    path = _save(name, text[:40], out) if save else None
    return out, path
