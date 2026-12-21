import re
from pathlib import Path

PAGE = Path(__file__).resolve().parent.parent / "src" / "static" / "index.html"

def test_page_uses_no_absolute_urls():
    # absolute paths escape /agent and hit the S3 site on jakekantor.io
    offenders = re.findall(r'''(?:fetch\(|src=|href=)\s*["']/[^"']*''', PAGE.read_text())
    assert offenders == []