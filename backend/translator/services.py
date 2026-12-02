"""Translation pipeline: retrieve glossary terms, then translate with an LLM."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

import httpx
from django.db.models import Count, Max

from . import mt
from .models import GlossaryTerm
from .retrieval import Doc, VectorIndex

# Each server process keeps its own index and rebuilds it when the glossary's
# signature (row count + latest edit) changes, so all processes stay in sync.
_index_state: dict = {"signature": None, "indexes": None}


# ---------- retrieval ----------

def _build_indexes() -> dict[str, VectorIndex]:
    terms = list(GlossaryTerm.objects.values("id", "xhosa", "english"))
    return {
        # For isiXhosa input we search the isiXhosa side, and vice versa.
        "xh-en": VectorIndex([Doc(t["id"], t["xhosa"]) for t in terms]),
        "en-xh": VectorIndex([Doc(t["id"], t["english"]) for t in terms]),
    }


def _signature():
    agg = GlossaryTerm.objects.aggregate(n=Count("id"), latest=Max("updated_at"))
    return (agg["n"], agg["latest"])


def get_indexes() -> dict[str, VectorIndex]:
    sig = _signature()
    if _index_state["signature"] != sig or _index_state["indexes"] is None:
        _index_state.update(signature=sig, indexes=_build_indexes())
    return _index_state["indexes"]


def invalidate_index() -> None:
    _index_state.update(signature=None, indexes=None)


def retrieve_terms(text: str, direction: str) -> list[tuple[GlossaryTerm, float]]:
    hits = get_indexes()[direction].search_sentence(text)
    by_id = GlossaryTerm.objects.in_bulk([h.id for h in hits])
    return [(by_id[h.id], h.score) for h in hits if h.id in by_id]


# ---------- LLM ----------

SYSTEM_PROMPT = """You are a careful professional translator between isiXhosa and English, \
working for South African users.
Rules:
- Translate naturally and faithfully. Keep names, numbers and formatting.
- A GLOSSARY of approved terms is provided. When a source word matches a glossary entry \
(including inflected forms with different prefixes or suffixes), use the glossary translation.
- Use correct isiXhosa noun-class agreement (prefixes) and standard orthography.
- If something is ambiguous (e.g. singular vs plural 'you', formality), choose the most likely \
reading and explain the choice in "notes".
- Reply with JSON only: {"translation": string, "notes": [string], "confidence": "high"|"medium"|"low"}"""


def _glossary_block(terms: list[tuple[GlossaryTerm, float]]) -> str:
    if not terms:
        return "(no matching glossary terms)"
    lines = []
    for t, _ in terms:
        extra = f" ({t.part_of_speech})" if t.part_of_speech else ""
        note = f" — {t.notes}" if t.notes else ""
        lines.append(f"- isiXhosa: {t.xhosa} | English: {t.english}{extra}{note}")
    return "\n".join(lines)


# Vercel AI Gateway: one OpenAI-compatible endpoint for many models. Models are
# tried in order, so if one isn't on the current plan the next one is used.
GATEWAY_URL = "https://ai-gateway.vercel.sh/v1/chat/completions"


def gateway_models() -> list[str]:
    models = [
        os.environ.get("AI_GATEWAY_MODEL", ""),
        "google/gemini-2.5-flash-lite",
        "anthropic/claude-haiku-4.5",
        "openai/gpt-5-nano",
    ]
    return [m for m in models if m]


def ai_provider() -> str | None:
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "anthropic"
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    if os.environ.get("AI_GATEWAY_API_KEY"):
        return "gateway"
    return None


def _call_gateway(client: httpx.Client, system: str, user: str) -> str:
    last: httpx.Response | None = None
    for model in gateway_models():
        r = client.post(
            GATEWAY_URL,
            headers={"Authorization": f"Bearer {os.environ['AI_GATEWAY_API_KEY']}"},
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            },
        )
        if r.is_success:
            return r.json()["choices"][0]["message"]["content"]
        last = r
        if r.status_code in (401, 402):  # account-level problem: other models won't help
            break
    assert last is not None
    last.raise_for_status()
    raise RuntimeError("unreachable")


def _call_llm(system: str, user: str) -> str:
    provider = ai_provider()
    with httpx.Client(timeout=45) as client:
        if provider == "anthropic":
            r = client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": os.environ["ANTHROPIC_API_KEY"],
                    "anthropic-version": "2023-06-01",
                },
                json={
                    "model": os.environ.get("ANTHROPIC_MODEL", "claude-haiku-5-5"),
                    "max_tokens": 1500,
                    "system": system,
                    "messages": [{"role": "user", "content": user}],
                },
            )
            r.raise_for_status()
            return "".join(b.get("text", "") for b in r.json().get("content", []))
        if provider == "openai":
            r = client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"},
                json={
                    "model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                },
            )
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]
        if provider == "gateway":
            return _call_gateway(client, system, user)
    raise RuntimeError("No AI provider configured")


def parse_model_json(text: str) -> dict:
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("Model did not return JSON")
    data = json.loads(text[start : end + 1])
    if not isinstance(data.get("translation"), str):
        raise ValueError("Missing 'translation'")
    notes = data.get("notes") or []
    data["notes"] = [str(n) for n in notes] if isinstance(notes, list) else [str(notes)]
    if data.get("confidence") not in ("high", "medium", "low"):
        data["confidence"] = "medium"
    return data


# ---------- pipeline ----------

@dataclass
class Result:
    translation: str
    mode: str  # "ai", "mt" (free model) or "glossary-only"
    terms: list[tuple[GlossaryTerm, float]]
    notes: list[str] = field(default_factory=list)
    confidence: str | None = None


def glossary_check(translation: str, terms: list[tuple[GlossaryTerm, float]], direction: str) -> list[str]:
    """
    Machine translation can't be told which words to use, so check its output
    instead: for each strongly matched glossary term, note when the approved
    translation doesn't appear.
    """
    target_side = "english" if direction == "xh-en" else "xhosa"
    source_side = "xhosa" if direction == "xh-en" else "english"
    out = translation.lower()
    notes = []
    for term, score in terms:
        if score < 0.8:
            continue
        approved = getattr(term, target_side)
        # Compare on the first 4 letters of each word, so inflected forms still count
        # (e.g. "isikolo" vs "esikolweni" would fail, but "children" vs "children's" passes).
        words = approved.lower().replace("to ", "", 1).split()
        if not all(w[:4] in out for w in words):
            notes.append(f'Glossary: "{getattr(term, source_side)}" is usually "{approved}".')
    return notes


def translate(text: str, direction: str) -> Result:
    terms = retrieve_terms(text, direction)
    notes: list[str] = []

    # 1) Paid LLM, only if a key was deliberately configured.
    if ai_provider():
        src, tgt = ("isiXhosa", "English") if direction == "xh-en" else ("English", "isiXhosa")
        user = (
            f"Translate from {src} to {tgt}.\n\nGLOSSARY:\n{_glossary_block(terms)}\n\n"
            f'TEXT:\n"""{text}"""'
        )
        try:
            data = parse_model_json(_call_llm(SYSTEM_PROMPT, user))
            return Result(data["translation"], "ai", terms, data["notes"], data["confidence"])
        except (httpx.HTTPError, ValueError, KeyError, json.JSONDecodeError) as exc:
            notes.append(f"AI translation failed ({exc.__class__.__name__}); used the free model instead.")

    # 2) Free offline model (default).
    if mt.is_available(direction):
        try:
            translation = mt.translate(text, direction)
            return Result(translation, "mt", terms, notes + glossary_check(translation, terms, direction))
        except Exception as exc:  # model errors shouldn't take the whole request down
            notes.append(f"Translation model failed ({exc.__class__.__name__}).")
    else:
        notes.append("The translation model isn't installed, so only glossary matches are shown.")

    # 3) Glossary-only: list the matched terms so the tool is still useful.
    side = "english" if direction == "xh-en" else "xhosa"
    lines = [f"{getattr(t, 'xhosa' if side == 'english' else 'english')} → {getattr(t, side)}" for t, _ in terms]
    return Result("\n".join(lines) or "No glossary matches found.", "glossary-only", terms, notes)
