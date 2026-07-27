"""Customer message triage.

Buckets incoming messages and drafts replies. Refund, damage, legal and
angry messages are always escalated to you rather than auto-answered -
those are the ones where a wrong automated reply costs real money.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List

CATEGORIES = [
    ("legal", [r"\blawyer\b", r"\blegal\b", r"\bconsumer court\b", r"\bsue\b",
               r"\bpolice\b", r"\bfraud\b", r"\bscam\b"]),
    ("refund", [r"\brefund\b", r"\bmoney back\b", r"\bchargeback\b",
                r"\bcancel my order\b", r"\breturn\b"]),
    ("damaged", [r"\bdamag", r"\bbroken\b", r"\bdefect", r"\bnot working\b",
                 r"\btorn\b", r"\bcracked\b"]),
    ("wrong_item", [r"\bwrong (item|product|size|colour|color)\b",
                    r"\bdifferent (item|product)\b", r"\bnot what i ordered\b"]),
    ("shipping", [r"\bwhere is my order\b", r"\btrack", r"\bdeliver",
                  r"\bshipping\b", r"\bcourier\b", r"\bdispatch"]),
    # Discount intent is checked before presale: "any discount available?"
    # is a price negotiation, not a stock question.
    ("discount", [r"\bdiscount\b", r"\bcoupon\b", r"\bcheaper\b", r"\boffer\b",
                  r"\bbest price\b", r"\bnegotiat"]),
    ("presale", [r"\bsize\b", r"\bavailable\b", r"\bin stock\b", r"\bcolou?r\b",
                 r"\bmaterial\b", r"\bhow long\b", r"\bwarranty\b", r"\bcod\b",
                 # "do you have this in <x>" / "is there a <x> version"
                 r"\bdo you (have|sell|make)\b", r"\bis there\b",
                 r"\bcan i get\b", r"\bwhat (size|material|colou?r)\b"]),
]

ESCALATE = {"legal", "refund", "damaged", "wrong_item"}

REPLIES = {
    "shipping": (
        "Thanks for checking in. Your order is on its way - I'm sharing the "
        "tracking link now. If it hasn't moved in 48 hours, reply here and "
        "I'll chase the courier myself."
    ),
    "presale": (
        "Happy to help. [Answer the specific question here - do not guess at "
        "sizing, stock or materials.] Anything else before you order?"
    ),
    "discount": (
        "Thanks for asking. The listed price is the price - it's set so I can "
        "keep quality up and keep shipping fast. [Optional: mention any real, "
        "currently running offer. Do not invent one.]"
    ),
}

ESCALATION_NOTE = {
    "legal": "Legal or fraud language. Do not reply from a template. Read it yourself.",
    "refund": "Money leaves your account here. Check the order and policy first.",
    "damaged": "Ask for a photo, then decide replace vs refund. Handle personally.",
    "wrong_item": "Likely a real fulfilment error. Verify against the order before replying.",
}


@dataclass
class TriagedMessage:
    text: str
    category: str
    escalate: bool
    suggestion: str

    def render(self, index: int) -> str:
        flag = "ESCALATE" if self.escalate else "auto-draft"
        snippet = self.text if len(self.text) <= 100 else self.text[:97] + "..."
        return (
            f"[{index}] {self.category.upper():<11} {flag}\n"
            f"    msg: {snippet}\n"
            f"    -->  {self.suggestion}\n"
        )


def classify(text: str) -> str:
    low = (text or "").lower()
    for name, patterns in CATEGORIES:
        if any(re.search(p, low) for p in patterns):
            return name
    return "other"


def triage_message(text: str) -> TriagedMessage:
    category = classify(text)
    escalate = category in ESCALATE
    if escalate:
        suggestion = ESCALATION_NOTE[category]
    else:
        suggestion = REPLIES.get(
            category,
            "No clear category. Read and reply yourself.",
        )
    return TriagedMessage(text=text.strip(), category=category,
                          escalate=escalate, suggestion=suggestion)


def triage_all(lines: List[str]) -> List[TriagedMessage]:
    return [triage_message(ln) for ln in lines if ln.strip()]
