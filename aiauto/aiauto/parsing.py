"""Tolerant parsing of model output. Models add prose and fences; we cope."""
from __future__ import annotations

import json
import re

from .util import Fail


def strip_fences(raw: str) -> str:
    s = (raw or "").strip()
    s = re.sub(r"^```[a-zA-Z0-9_-]*\s*\n?", "", s)
    s = re.sub(r"\n?```$", "", s)
    return s.strip()


def parse_json(raw: str):
    """Get JSON out of a model reply, however it was wrapped."""
    s = strip_fences(raw)
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        pass

    # find the outermost balanced object/array
    for opener, closer in (("{", "}"), ("[", "]")):
        start = s.find(opener)
        if start < 0:
            continue
        depth = 0
        in_str = False
        esc = False
        for i in range(start, len(s)):
            ch = s[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == opener:
                depth += 1
            elif ch == closer:
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(s[start:i + 1])
                    except json.JSONDecodeError:
                        break
    # last resort: trailing commas are the usual culprit
    cleaned = re.sub(r",(\s*[}\]])", r"\1", s)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as e:
        raise Fail(f"Model did not return usable JSON: {e}\n---\n{s[:300]}") from e


def parse_list(raw: str) -> list[str]:
    """Pull a clean list out of numbered/bulleted/JSON output."""
    s = strip_fences(raw)
    try:
        data = json.loads(s)
        if isinstance(data, list):
            return [str(x).strip() for x in data if str(x).strip()]
        if isinstance(data, dict):
            for v in data.values():
                if isinstance(v, list):
                    return [str(x).strip() for x in v if str(x).strip()]
    except json.JSONDecodeError:
        pass

    out = []
    for line in s.splitlines():
        line = line.strip()
        if not line:
            continue
        line = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", line)
        line = line.strip(" \t\"'")
        if line and not line.endswith(":"):
            out.append(line)
    return out


def extract_code(raw: str) -> str:
    """Return the first fenced code block, or the whole reply if unfenced."""
    m = re.search(r"```[a-zA-Z0-9_-]*\s*\n(.*?)```", raw or "", re.DOTALL)
    return (m.group(1) if m else (raw or "")).strip()
