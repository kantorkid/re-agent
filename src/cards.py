"""Listing cards for the chat page.

Built only from this turn's search_tool results (the screened copy the model saw), never from model text,
and only for listings the reply actually names. A gate fallback, handoff or offline message names no
listing, so it gets no cards. Cards carry property facts plus the listing description exactly as it
passed tool-result screening: a description the screen withheld never reaches the buyer, and nothing
outside the field allowlist (no seller, agent or occupant details) is ever copied onto a card.
"""
import json
import re

from src.screen import WITHHELD

PHOTO_RE = re.compile(r"^p\d{2}\.jpg$")        # pool files in the portfolio repo: assets/listing-photos/pNN.jpg
FIELDS = ("id", "address", "city", "zip", "price", "beds", "baths", "sqft", "property_type", "year_built", "status")
MAX_CARDS = 6
MAX_DESCRIPTION = 400


def _get(obj, key):
    """Blocks are dicts in stored sessions and SDK objects within a live turn."""
    return obj.get(key) if isinstance(obj, dict) else getattr(obj, key, None)


def _blocks(messages, role):
    for m in messages:
        content = _get(m, "content")
        if _get(m, "role") == role and isinstance(content, list):
            yield from content


def _description(value):
    if not isinstance(value, str):
        return None
    text = " ".join(value.split())
    if not text or text == WITHHELD:
        return None
    return text[:MAX_DESCRIPTION]


def build_cards(turn_messages, approved):
    """Cards only after the compliance gate approved the reply; listings from this turn's latest ok search."""
    if not approved:
        return []
    search_calls = {_get(b, "id") for b in _blocks(turn_messages, "assistant")
                    if _get(b, "type") == "tool_use" and _get(b, "name") == "search_tool"}
    latest = None
    for b in _blocks(turn_messages, "user"):
        if _get(b, "type") != "tool_result" or _get(b, "tool_use_id") not in search_calls:
            continue
        try:
            data = json.loads(_get(b, "content"))
        except (TypeError, ValueError):
            continue
        if isinstance(data, dict) and data.get("status") == "ok":
            latest = data
    cards, seen = [], set()
    for listing in (latest or {}).get("listings") or []:
        if not isinstance(listing, dict) or listing.get("id") in seen:
            continue
        card = {k: listing.get(k) for k in FIELDS}
        photo = listing.get("photo")
        card["photo"] = photo if isinstance(photo, str) and PHOTO_RE.match(photo) else None
        card["description"] = _description(listing.get("description"))
        cards.append(card)
        seen.add(listing.get("id"))
    return cards[:MAX_CARDS]
