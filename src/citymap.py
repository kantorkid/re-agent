"""City map for the chat page: which Hampton Roads city this turn's search covered, and how many homes matched.

City-level only, never a point per listing: the listings are fictional, and a pin would land on a real house.
Built only from this turn's search_tool calls and their results (never from model text), only for the four
cities drawn on the map, and only alongside listing cards, so a fallback or handoff reply never gets one.
"""
import json
import re

from src.cards import _blocks, _get

CITIES = {
    "virginia beach": ("virginia-beach", "Virginia Beach"),
    "norfolk": ("norfolk", "Norfolk"),
    "chesapeake": ("chesapeake", "Chesapeake"),
    "portsmouth": ("portsmouth", "Portsmouth"),
}
_SUFFIX = re.compile(r",?\s*(va|virginia)\.?$")


def _city(value):
    if not isinstance(value, str):
        return None
    key = _SUFFIX.sub("", " ".join(value.lower().split()))
    return CITIES.get(key)


def build_map(turn_messages, cards):
    if not cards:
        return None
    searched = {}
    for b in _blocks(turn_messages, "assistant"):
        if _get(b, "type") == "tool_use" and _get(b, "name") == "search_tool":
            args = _get(b, "input")
            searched[_get(b, "id")] = _city(args.get("city") if isinstance(args, dict) else None)
    counts = {}
    for b in _blocks(turn_messages, "user"):
        city = searched.get(_get(b, "tool_use_id")) if _get(b, "type") == "tool_result" else None
        if not city:
            continue
        try:
            data = json.loads(_get(b, "content"))
        except (TypeError, ValueError):
            continue
        if not isinstance(data, dict) or data.get("status") != "ok":
            continue
        listings = data.get("listings") if isinstance(data.get("listings"), list) else []
        counts[city] = sum(1 for l in listings if isinstance(l, dict) and _city(l.get("city")) == city)
    found = [c for c, n in counts.items() if n > 0]
    if len(found) != 1:
        return None
    slug, label = found[0]
    return {"city": slug, "label": label, "count": counts[found[0]]}
