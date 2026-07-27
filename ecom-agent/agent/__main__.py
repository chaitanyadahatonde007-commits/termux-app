"""Command line interface for ecom-agent."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

from .config import Config
from .guardrails import check_action, min_viable_price
from .listings import generate as generate_listing
from .pricing import suggest_price
from .store import Store
from .triage import triage_all

ROOT = Path(__file__).resolve().parent.parent
OUTBOX = ROOT / "data" / "outbox"


def _notify(title: str, content: str) -> None:
    """Android notification via termux-api, silently skipped elsewhere."""
    if not shutil.which("termux-notification"):
        return
    try:
        subprocess.run(
            ["termux-notification", "--title", title, "--content", content],
            check=False, timeout=10,
        )
    except Exception:  # noqa: BLE001
        pass


# -- commands -------------------------------------------------------------

def cmd_status(cfg: Config, store: Store, args) -> int:
    b = cfg.business
    spent = store.spent_today()
    cap = cfg.daily_spend_cap
    products = store.list_products()
    pending = store.pending()

    print(f"Store        : {b.get('name')}")
    print(f"Niche        : {b.get('niche')}")
    print(f"Currency     : {cfg.currency}")
    print(f"Min margin   : {b.get('min_margin_pct')}%")
    print(f"Config file  : {cfg.path or '(defaults - no config.yaml found)'}")
    print(f"Database     : {store.path}")
    print(f"Products     : {len(products)}")
    print(f"Pending queue: {len(pending)}")
    print(f"Spend today  : {spent:.2f} / {cap:.2f} {cfg.currency}")
    if cap <= 0:
        print("               (cap 0 - the agent cannot spend money)")
    print(f"Approval req.: {'yes' if cfg.require_approval else 'NO - risky'}")
    print(f"LLM provider : {cfg.llm.get('provider')}")
    if (cfg.llm.get("provider") or "none").lower() not in ("none", "ollama"):
        print(f"API key      : {'found' if cfg.api_key() else 'MISSING'}"
              f" (env ${cfg.llm.get('api_key_env')})")
    return 0


def cmd_add_product(cfg: Config, store: Store, args) -> int:
    store.add_product(args.sku, args.name, args.cost, args.stock, args.notes or "")
    floor = min_viable_price(cfg, args.cost)
    print(f"Added {args.sku}: {args.name}")
    print(f"  cost {args.cost:.2f} {cfg.currency}, stock {args.stock}")
    print(f"  minimum viable price: {floor:.2f} {cfg.currency}")
    print(f"  run: python -m agent price --sku {args.sku}")
    store.log("add_product", args.sku)
    return 0


def cmd_price(cfg: Config, store: Store, args) -> int:
    product = store.get_product(args.sku)
    if not product:
        print(f"No product with SKU {args.sku}. Add it first.", file=sys.stderr)
        return 1

    s = suggest_price(cfg, product["cost"], args.competitor)
    cur = cfg.currency

    print(f"{product['name']} ({args.sku})")
    print(f"  landed cost : {s.landed:.2f} {cur}")
    print(f"  floor       : {s.floor:.2f} {cur}  <- never go below this")
    print(f"  suggested   : {s.suggested:.2f} {cur}  ({s.margin_pct}% margin)")
    print(f"  stretch     : {s.stretch:.2f} {cur}")
    for note in s.notes:
        print(f"  - {note}")

    if args.set:
        decision = check_action(cfg, store, kind="price_change",
                                price=s.suggested, unit_cost=product["cost"])
        if not decision.allowed:
            print("\nREFUSED:")
            for r in decision.reasons:
                print(f"  - {r}")
            return 2
        if decision.needs_approval:
            qid = store.enqueue(
                "price_change",
                f"Set {args.sku} price to {s.suggested:.2f} {cur}",
                payload=str(s.suggested),
            )
            print(f"\nQueued as #{qid}. Approve with: python -m agent approve {qid}")
        else:
            store.set_price(args.sku, s.suggested)
            print(f"\nPrice set to {s.suggested:.2f} {cur}")
    return 0


def cmd_listing(cfg: Config, store: Store, args) -> int:
    product = store.get_product(args.sku)
    if not product:
        print(f"No product with SKU {args.sku}. Add it first.", file=sys.stderr)
        return 1

    listing, warning = generate_listing(
        cfg, product["name"], product.get("price"), product.get("notes", "")
    )
    if warning:
        print(f"note: {warning}\n", file=sys.stderr)

    text = listing.render()
    print(text)

    OUTBOX.mkdir(parents=True, exist_ok=True)
    out = OUTBOX / f"listing-{args.sku}.txt"
    out.write_text(text, encoding="utf-8")
    print(f"\nSaved to {out}")
    print("Review it, then paste into your storefront. Nothing was published.")
    store.log("listing", args.sku)
    return 0


def cmd_triage(cfg: Config, store: Store, args) -> int:
    path = Path(args.inbox)
    if not path.exists():
        print(f"No such file: {path}", file=sys.stderr)
        print("Create it with one customer message per line.", file=sys.stderr)
        return 1

    messages = triage_all(path.read_text(encoding="utf-8").splitlines())
    if not messages:
        print("Inbox is empty.")
        return 0

    escalations = [m for m in messages if m.escalate]
    for i, m in enumerate(messages, 1):
        print(m.render(i))

    print(f"{len(messages)} message(s): {len(escalations)} need you personally, "
          f"{len(messages) - len(escalations)} have safe drafts.")
    if escalations:
        print("\nDo the escalations first. Those are the ones that cost money "
              "when handled badly.")
    store.log("triage", f"{len(messages)} messages")
    return 0


def cmd_report(cfg: Config, store: Store, args) -> int:
    products = store.list_products()
    pending = store.pending()
    spent = store.spent_today()
    cur = cfg.currency

    unpriced = [p for p in products if not p.get("price")]
    low_stock = [p for p in products if (p.get("stock") or 0) <= 2]

    lines = [
        f"Daily report - {date.today().isoformat()}",
        f"Store: {cfg.business.get('name')} ({cfg.business.get('niche')})",
        "",
        f"Products      : {len(products)}",
        f"Unpriced      : {len(unpriced)}",
        f"Low stock (<3): {len(low_stock)}",
        f"Pending approv: {len(pending)}",
        f"Spend today   : {spent:.2f} / {cfg.daily_spend_cap:.2f} {cur}",
    ]
    if unpriced:
        lines += ["", "Needs a price:"] + [
            f"  - {p['sku']} {p['name']}" for p in unpriced[:10]
        ]
    if low_stock:
        lines += ["", "Low stock:"] + [
            f"  - {p['sku']} {p['name']} (stock {p.get('stock', 0)})"
            for p in low_stock[:10]
        ]
    if pending:
        lines += ["", "Waiting on you:"] + [
            f"  - #{q['id']} {q['summary']}" for q in pending[:10]
        ]

    text = "\n".join(lines)
    print(text)

    OUTBOX.mkdir(parents=True, exist_ok=True)
    (OUTBOX / f"report-{date.today().isoformat()}.txt").write_text(text, encoding="utf-8")

    if args.notify:
        _notify(
            "ecom-agent",
            f"{len(pending)} pending, {len(unpriced)} unpriced, "
            f"{len(low_stock)} low stock",
        )
    return 0


def cmd_queue(cfg: Config, store: Store, args) -> int:
    pending = store.pending()
    if not pending:
        print("Queue is empty.")
        return 0
    for q in pending:
        cost = f"  cost {q['cost']:.2f} {cfg.currency}" if q["cost"] else ""
        print(f"#{q['id']:<4} [{q['kind']}] {q['summary']}{cost}")
    print(f"\n{len(pending)} pending. Approve with: python -m agent approve <id>")
    return 0


def cmd_approve(cfg: Config, store: Store, args) -> int:
    item = store.get_queued(args.id)
    if not item:
        print(f"No queue item #{args.id}", file=sys.stderr)
        return 1
    if item["status"] != "pending":
        print(f"#{args.id} is already {item['status']}", file=sys.stderr)
        return 1

    cost = float(item["cost"] or 0)
    if cost > 0:
        decision = check_action(cfg, store, kind=item["kind"], cost=cost)
        if not decision.allowed:
            print("REFUSED even with your approval:")
            for r in decision.reasons:
                print(f"  - {r}")
            print("\nRaise limits.daily_spend_cap in config.yaml if this is "
                  "genuinely what you want.")
            return 2
        store.record_spend(cost, item["summary"])

    if item["kind"] == "price_change" and item["payload"]:
        sku = item["summary"].split()[1]
        try:
            store.set_price(sku, float(item["payload"]))
            print(f"Applied price {item['payload']} to {sku}")
        except (ValueError, IndexError):
            print("Could not apply price automatically; do it manually.",
                  file=sys.stderr)

    store.decide(args.id, "approved")
    store.log("approve", item["summary"])
    print(f"Approved #{args.id}: {item['summary']}")
    return 0


def cmd_reject(cfg: Config, store: Store, args) -> int:
    if store.decide(args.id, "rejected"):
        print(f"Rejected #{args.id}")
        return 0
    print(f"No pending queue item #{args.id}", file=sys.stderr)
    return 1


# -- wiring ---------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="agent",
        description="Guard-railed e-commerce automation. Suggests; you approve.",
    )
    p.add_argument("--config", help="path to config.yaml")
    p.add_argument("--db", help="path to sqlite db")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="show config and health").set_defaults(fn=cmd_status)

    ap = sub.add_parser("add-product", help="add a SKU")
    ap.add_argument("--sku", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--cost", required=True, type=float, help="your unit cost")
    ap.add_argument("--stock", type=int, default=0)
    ap.add_argument("--notes", default="")
    ap.set_defaults(fn=cmd_add_product)

    pr = sub.add_parser("price", help="suggest a margin-safe price")
    pr.add_argument("--sku", required=True)
    pr.add_argument("--competitor", type=float, help="competitor price")
    pr.add_argument("--set", action="store_true", help="apply the suggestion")
    pr.set_defaults(fn=cmd_price)

    ls = sub.add_parser("listing", help="generate listing copy")
    ls.add_argument("--sku", required=True)
    ls.set_defaults(fn=cmd_listing)

    tr = sub.add_parser("triage", help="sort customer messages")
    tr.add_argument("--inbox", default="inbox.txt")
    tr.set_defaults(fn=cmd_triage)

    rp = sub.add_parser("report", help="daily summary")
    rp.add_argument("--notify", action="store_true", help="Android notification")
    rp.set_defaults(fn=cmd_report)

    sub.add_parser("queue", help="list pending actions").set_defaults(fn=cmd_queue)

    apv = sub.add_parser("approve", help="approve a queued action")
    apv.add_argument("id", type=int)
    apv.set_defaults(fn=cmd_approve)

    rj = sub.add_parser("reject", help="reject a queued action")
    rj.add_argument("id", type=int)
    rj.set_defaults(fn=cmd_reject)

    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    cfg = Config.load(args.config)
    store = Store(args.db)
    try:
        return args.fn(cfg, store, args)
    finally:
        store.close()


if __name__ == "__main__":
    raise SystemExit(main())
