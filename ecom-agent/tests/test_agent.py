import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent.config import Config, DEFAULTS, _merge  # noqa: E402
from agent.guardrails import check_action, landed_cost, min_viable_price  # noqa: E402
from agent.listings import generate, keywords  # noqa: E402
from agent.pricing import suggest_price  # noqa: E402
from agent.store import Store  # noqa: E402
from agent.triage import classify, triage_all  # noqa: E402


@pytest.fixture
def cfg():
    return Config(_merge(DEFAULTS, {
        "business": {"min_margin_pct": 35, "niche": "leather wallets"},
        "pricing": {"shipping_cost": 60, "packaging_cost": 20,
                    "payment_fee_pct": 2.5, "charm_ending": 9},
        "limits": {"daily_spend_cap": 0, "require_approval": True},
    }))


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "test.db")
    yield s
    s.close()


# -- pricing --------------------------------------------------------------

def test_landed_cost_includes_fixed_costs(cfg):
    assert landed_cost(cfg, 450) == 530  # 450 + 60 + 20


def test_min_viable_price_clears_margin_after_fees(cfg):
    price = min_viable_price(cfg, 450)
    net = price * (1 - 0.025) - 530
    assert net / price == pytest.approx(0.35, abs=1e-6)


def test_suggested_price_is_above_floor(cfg):
    s = suggest_price(cfg, 450)
    assert s.suggested > s.floor
    assert s.stretch > s.suggested
    assert s.margin_pct >= 35


def test_charm_ending_applied(cfg):
    s = suggest_price(cfg, 450)
    assert int(s.suggested) % 10 == 9


def test_impossible_margin_falls_back(cfg):
    cfg.business["min_margin_pct"] = 99
    cfg.pricing["payment_fee_pct"] = 5
    assert min_viable_price(cfg, 100) == 360.0  # (100+60+20) * 2


def test_competitor_below_floor_is_flagged(cfg):
    s = suggest_price(cfg, 450, competitor=100)
    assert any("cannot win this on price" in n for n in s.notes)
    assert s.suggested >= s.floor


def test_competitor_above_floor_undercuts_safely(cfg):
    s = suggest_price(cfg, 450, competitor=1200)
    assert s.suggested >= s.floor


# -- guardrails -----------------------------------------------------------

def test_zero_cap_blocks_all_spending(cfg, store):
    d = check_action(cfg, store, kind="purchase", cost=1.0)
    assert not d.allowed
    assert any("not permitted to spend" in r for r in d.reasons)


def test_spend_within_cap_needs_approval(cfg, store):
    cfg.limits["daily_spend_cap"] = 500
    d = check_action(cfg, store, kind="purchase", cost=100)
    assert d.allowed and d.needs_approval


def test_cumulative_spend_respects_cap(cfg, store):
    cfg.limits["daily_spend_cap"] = 500
    store.record_spend(450, "earlier")
    d = check_action(cfg, store, kind="purchase", cost=100)
    assert not d.allowed
    assert any("exceed daily spend cap" in r for r in d.reasons)


def test_below_cost_price_always_refused(cfg, store):
    d = check_action(cfg, store, kind="price_change", price=100, unit_cost=450)
    assert not d.allowed
    assert any("below unit cost" in r for r in d.reasons)


def test_below_margin_floor_refused(cfg, store):
    floor = min_viable_price(cfg, 450)
    d = check_action(cfg, store, kind="price_change",
                     price=floor - 50, unit_cost=450)
    assert not d.allowed


def test_healthy_price_allowed(cfg, store):
    floor = min_viable_price(cfg, 450)
    d = check_action(cfg, store, kind="price_change",
                     price=floor + 100, unit_cost=450)
    assert d.allowed


def test_disabling_approval_still_blocks_bad_price(cfg, store):
    cfg.limits["require_approval"] = False
    d = check_action(cfg, store, kind="price_change", price=10, unit_cost=450)
    assert not d.allowed


# -- store ----------------------------------------------------------------

def test_product_roundtrip(store):
    store.add_product("A1", "Wallet", 450, stock=5)
    p = store.get_product("A1")
    assert p["name"] == "Wallet" and p["cost"] == 450 and p["stock"] == 5


def test_queue_approve_flow(store):
    qid = store.enqueue("purchase", "Buy stock", cost=200)
    assert len(store.pending()) == 1
    assert store.decide(qid, "approved")
    assert store.pending() == []
    assert not store.decide(qid, "approved")  # no double decide


def test_spend_ledger(store):
    assert store.spent_today() == 0
    store.record_spend(120, "ads")
    store.record_spend(80, "stock")
    assert store.spent_today() == 200


# -- listings -------------------------------------------------------------

def test_template_listing_offline(cfg):
    listing, warning = generate(cfg, "Tan bifold wallet", 899)
    assert warning is None
    assert listing.source == "template"
    assert listing.title and listing.bullets and listing.tags
    assert "899" in listing.render()


def test_keywords_drops_stopwords():
    kw = keywords("the wallet and the bag")
    assert "the" not in kw and "and" not in kw
    assert "wallet" in kw and "bag" in kw


def test_keywords_deduplicates():
    assert keywords("wallet wallet wallet").count("wallet") == 1


# -- triage ---------------------------------------------------------------

@pytest.mark.parametrize("text,expected", [
    ("I want a refund now", "refund"),
    ("The item arrived damaged", "damaged"),
    ("Where is my order?", "shipping"),
    ("Do you have this in size L?", "presale"),
    ("Any discount available?", "discount"),
    ("I will go to consumer court", "legal"),
    ("You sent the wrong item", "wrong_item"),
])
def test_classification(text, expected):
    assert classify(text) == expected


def test_money_messages_escalate():
    msgs = triage_all([
        "I want a refund",
        "Where is my order",
        "This is a scam, I'm calling a lawyer",
    ])
    by_cat = {m.category: m for m in msgs}
    assert by_cat["refund"].escalate
    assert by_cat["legal"].escalate
    assert not by_cat["shipping"].escalate


def test_discount_reply_does_not_offer_money():
    m = triage_all(["give me best price discount"])[0]
    assert not m.escalate
    assert "do not invent" in m.suggestion.lower()


# -- config ---------------------------------------------------------------

def test_defaults_are_restrictive():
    c = Config.load("/nonexistent/config.yaml")
    assert c.daily_spend_cap == 0
    assert c.require_approval is True
    assert c.llm["provider"] == "none"


def test_partial_config_keeps_safe_defaults():
    c = Config(_merge(DEFAULTS, {"business": {"niche": "candles"}}))
    assert c.business["niche"] == "candles"
    assert c.daily_spend_cap == 0
    assert c.require_approval is True


def test_do_you_have_is_presale():
    assert classify("Do you have this in dark brown?") == "presale"
    assert classify("Can I get this in size 10") == "presale"


def test_discount_beats_presale_ordering():
    # "available" appears in both intents; discount must win.
    assert classify("any discount available bro") == "discount"
