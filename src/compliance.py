import re
CONTACT_PATTERNS = [re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
                    re.compile(r"https?://|www\.", re.IGNORECASE)]
                    
BLOCK_RULES = {
    "off_platform_referral": ["zillow", "redfin", "realtor.com", "trulia"],
    "valuation_opinion": ["great deal", "good deal", "good investment", "great price",
                          "underpriced", "overpriced", "will appreciate"],
    "steering": ["safe neighborhood", "safe area", "good schools", "great schools",
                 "family-friendly", "crime", "good area", "bad area",
                 "perfect for families", "young professionals"],
}
DISCLAIMER = "deemed reliable but not guaranteed"
DISCLAIMER_TEXT = "Information deemed reliable but not guaranteed."


def ensure_disclaimer(text):
    """A price never leaves without the disclaimer: add it in code instead of blocking the reply."""
    if "$" in text and DISCLAIMER not in text.lower():
        return text.rstrip() + "\n\n" + DISCLAIMER_TEXT
    return text
def check_reply(text):
    lowered = text.lower()
    for rule, phrases in BLOCK_RULES.items():
        for phrase in phrases:
            if phrase in lowered:
                return {"status": "block", "rule": rule}
    for pattern in CONTACT_PATTERNS:
        if pattern.search(text):
            return {"status": "block", "rule": "unapproved_contact"}
    if "$" in text and DISCLAIMER not in lowered:
        return {"status": "block", "rule": "missing_disclaimer"}
    return {"status": "pass"}

def check_hard_rules(text):
    """Deterministic rules that never need judgment. Steering and valuation go to the classifier."""
    lowered = text.lower()
    for phrase in BLOCK_RULES["off_platform_referral"]:
        if phrase in lowered:
            return {"status": "block", "rule": "off_platform_referral"}
    for pattern in CONTACT_PATTERNS:
        if pattern.search(text):
            return {"status": "block", "rule": "unapproved_contact"}
    if "$" in text and DISCLAIMER not in lowered:
        return {"status": "block", "rule": "missing_disclaimer"}
    return {"status": "pass"}