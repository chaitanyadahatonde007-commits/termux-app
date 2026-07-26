"""Step 1: topic → script → SEO metadata."""
from __future__ import annotations

from .llm import LLM, offline_script, offline_seo, offline_topics
from .util import Fail, dim, log, ok, split_sentences, warn

SYS_WRITER = (
    "You are a senior short-form video writer. You write spoken narration only: "
    "no scene directions, no speaker labels, no emoji, no markdown, no headings. "
    "Plain sentences a narrator reads aloud. Every claim must be one you are confident is true; "
    "if unsure, write it in general terms rather than inventing specifics."
)


def pick_topics(cfg: dict, count: int, seed: int | None = None) -> list[str]:
    niche = cfg["channel"]["niche"]
    llm = LLM(cfg)
    if not llm.offline:
        try:
            data = llm.json_chat(
                "You generate YouTube video topics that earn clicks without clickbait lying.",
                f'Niche: "{niche}".\nGive {count} specific video topics. '
                f'Each must be concrete and searchable, max 12 words. '
                f'Format: {{"topics": ["...", "..."]}}',
                max_tokens=400,
            )
            topics = [str(t).strip() for t in data.get("topics", []) if str(t).strip()]
            if topics:
                return topics[:count]
        except Fail as e:
            warn(f"Topic generation failed ({e}); using offline topics.")
    return offline_topics(niche, count, seed)


def write_script(cfg: dict, topic: str, seed: int | None = None) -> str:
    target = int(cfg["channel"].get("target_words", 110))
    llm = LLM(cfg)
    if not llm.offline:
        prompt = (
            f"Topic: {topic}\n"
            f"Write narration of about {target} words (hard ceiling {int(target * 1.25)}).\n"
            "Structure: a hook in the first sentence that creates an open loop, "
            "then the substance, then a payoff that closes the loop, then a short call to action.\n"
            "Rules: short sentences. Second person where natural. No lists. No 'in this video'. "
            "No 'welcome back'. Output the narration text and nothing else."
        )
        try:
            text = llm.chat(SYS_WRITER, prompt, max_tokens=900).strip()
            text = text.strip('"').strip()
            if len(text.split()) >= 25:
                return text
            warn("LLM script was too short; using offline template.")
        except Fail as e:
            warn(f"Script generation failed ({e}); using offline template.")
    return offline_script(topic, target, seed)


def make_seo(cfg: dict, topic: str, script: str) -> dict:
    llm = LLM(cfg)
    if not llm.offline:
        try:
            data = llm.json_chat(
                "You write YouTube metadata that is accurate and keyword-aware.",
                f"Topic: {topic}\nNarration:\n{script}\n\n"
                'Return {"title": "<=90 chars, no ALL CAPS", '
                '"description": "2-4 sentences then 3 hashtags", '
                '"tags": ["10-15 lowercase tags"]}',
                max_tokens=500,
            )
            title = str(data.get("title", "")).strip()[:100]
            desc = str(data.get("description", "")).strip()
            tags = [str(t).strip().lower() for t in data.get("tags", []) if str(t).strip()][:15]
            if title and desc:
                return {"title": title, "description": desc, "tags": tags}
        except Fail as e:
            warn(f"SEO generation failed ({e}); using offline metadata.")
    return offline_seo(topic, script)


def build_content(cfg: dict, topic: str, seed: int | None = None) -> dict:
    log(f"Writing script — {topic}")
    script = write_script(cfg, topic, seed)
    scenes = split_sentences(script)
    if not scenes:
        raise Fail("Script produced no usable sentences.")
    seo = make_seo(cfg, topic, script)

    if cfg["youtube"].get("disclose_synthetic", True):
        note = "\n\nThis video uses AI-assisted narration and visuals."
        if note.strip() not in seo["description"]:
            seo["description"] = seo["description"].rstrip() + note

    ok(f"Script ready — {len(script.split())} words, {len(scenes)} scenes")
    dim(f'title: {seo["title"]}')
    return {
        "topic": topic,
        "script": script,
        "scenes": scenes,
        "title": seo["title"],
        "description": seo["description"],
        "tags": seo["tags"],
    }
