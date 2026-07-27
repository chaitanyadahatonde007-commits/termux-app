"""Config loading with safe defaults.

Defaults are deliberately the *most restrictive* option, so a missing or
partial config never results in the agent spending money or publishing.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

ROOT = Path(__file__).resolve().parent.parent

DEFAULTS: Dict[str, Any] = {
    "business": {
        "name": "My Store",
        "niche": "general goods",
        "currency": "INR",
        "min_margin_pct": 35.0,
        "audience": "",
    },
    "limits": {
        "daily_spend_cap": 0.0,
        "require_approval": True,
        "max_listings_per_day": 20,
    },
    "pricing": {
        "shipping_cost": 0.0,
        "payment_fee_pct": 2.5,
        "packaging_cost": 0.0,
        "charm_ending": 9,
    },
    "llm": {
        "provider": "none",
        "model": "",
        "api_key_env": "ECOM_AGENT_API_KEY",
        "base_url": "",
    },
}


def _merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out


class Config:
    def __init__(self, data: Dict[str, Any], path: Path | None = None):
        self.data = data
        self.path = path

    @classmethod
    def load(cls, path: str | Path | None = None) -> "Config":
        cfg_path = Path(path) if path else ROOT / "config.yaml"
        if not cfg_path.exists():
            return cls(dict(DEFAULTS), None)
        if yaml is None:  # pragma: no cover
            raise RuntimeError("PyYAML is not installed. Run: pip install -r requirements.txt")
        with open(cfg_path, "r", encoding="utf-8") as fh:
            loaded = yaml.safe_load(fh) or {}
        return cls(_merge(DEFAULTS, loaded), cfg_path)

    # -- convenience accessors -------------------------------------------
    @property
    def business(self) -> Dict[str, Any]:
        return self.data["business"]

    @property
    def limits(self) -> Dict[str, Any]:
        return self.data["limits"]

    @property
    def pricing(self) -> Dict[str, Any]:
        return self.data["pricing"]

    @property
    def llm(self) -> Dict[str, Any]:
        return self.data["llm"]

    @property
    def currency(self) -> str:
        return str(self.business.get("currency", "INR"))

    @property
    def daily_spend_cap(self) -> float:
        return float(self.limits.get("daily_spend_cap", 0.0))

    @property
    def require_approval(self) -> bool:
        return bool(self.limits.get("require_approval", True))

    def api_key(self) -> str | None:
        env_name = self.llm.get("api_key_env") or "ECOM_AGENT_API_KEY"
        return os.environ.get(env_name)
