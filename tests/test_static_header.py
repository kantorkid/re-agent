"""Chat page header: what the app is, plus exactly two outbound links (the code and the essay), opened safely."""
import re
from pathlib import Path

PAGE = (Path(__file__).resolve().parents[1] / "src" / "static" / "index.html").read_text()
GITHUB = "https://github.com/kantorkid/re-agent"
ESSAY = "https://www.jakekantor.io/assets/AI.Agent_Real.Estate.pdf"


def _about():
    m = re.search(r'<div class="about">(.*?)</div>\s*<!-- /about -->', PAGE, re.S)
    assert m, "about block missing"
    return m.group(1)


def test_page_describes_the_app():
    text = re.sub(r"<[^>]+>", " ", _about())
    assert "fictional" in text.lower() and "licensed agent" in text.lower()


def test_links_to_code_and_essay():
    hrefs = re.findall(r'<a [^>]*href="([^"]+)"', _about())
    assert hrefs == [GITHUB, ESSAY]


def test_outbound_links_open_safely():
    for tag in re.findall(r"<a [^>]*>", _about()):
        assert 'target="_blank"' in tag and 'rel="noopener noreferrer"' in tag


def test_page_links_nowhere_else():
    # the only absolute links on the page are the two above (plus the SVG namespace)
    urls = set(re.findall(r'https?://[^\s"\'<>)]+', PAGE)) - {"http://www.w3.org/2000/svg"}
    assert urls == {GITHUB, ESSAY}
