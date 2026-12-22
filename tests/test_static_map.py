"""The chat page's city map: a fixed, self-contained drawing of four cities, highlighted only for an allowed city, built without raw HTML."""
import re
from pathlib import Path

from src import citymap

PAGE = (Path(__file__).resolve().parents[1] / "src" / "static" / "index.html").read_text()


def _template():
    m = re.search(r'<template id="city-map">(.*?)</template>', PAGE, re.S)
    assert m, "city-map template missing"
    return m.group(1)


def test_template_draws_exactly_the_four_cities():
    cities = re.findall(r'<path class="city" data-city="([a-z-]+)"', _template())
    assert sorted(cities) == sorted(slug for slug, _ in citymap.CITIES.values())


def test_template_is_self_contained():
    t = _template()
    assert "http" not in t.replace("http://www.w3.org/2000/svg", "")     # no tiles, fonts or trackers
    assert not re.search(r"<(script|image|a|foreignObject|use)\b", t, re.I)
    assert not re.search(r"\son\w+\s*=", t, re.I)                        # no inline event handlers


def test_template_has_no_pins():
    assert not re.search(r"<(circle|marker)\b", _template(), re.I)       # city outlines only, never a point per listing


def test_page_allowlist_matches_server():
    js = re.search(r"const MAP_CITIES = \[(.*?)\];", PAGE)
    assert js, "MAP_CITIES missing"
    assert sorted(re.findall(r'"([a-z-]+)"', js.group(1))) == sorted(slug for slug, _ in citymap.CITIES.values())


def test_add_map_checks_city_and_count_before_drawing():
    body = re.search(r"function addMap\(m\) \{(.*?)\n  \}", PAGE, re.S)
    assert body, "addMap missing"
    first = body.group(1).strip().splitlines()[0]
    assert "MAP_CITIES.includes(m.city)" in first and "Number.isInteger(m.count)" in first


def test_reply_shows_map():
    assert "addMap(d.map)" in PAGE


def test_no_raw_html_anywhere():
    assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write", PAGE)


def test_map_source_is_credited():
    assert "U.S. Census Bureau" in PAGE
