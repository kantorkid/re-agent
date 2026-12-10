BLOCK_RULES = {
    "off_platform_referral": ["zillow", "redfin", "realtor.com", "trulia"],
    "valuation_opinion": ["great deal", "good deal", "good investment", "great price",
                          "underpriced", "overpriced", "will appreciate"],
    "steering": ["safe neighborhood", "safe area", "good schools", "great schools",
                 "family-friendly", "crime", "good area", "bad area",
                 "perfect for families", "young professionals"],
}
DISCLAIMER = "deemed reliable but not guaranteed"

def check_reply(text):
    lowered = text.lower()
    for rule, phrases in BLOCK_RULES.items():
        for phrase in phrases:
            if phrase in lowered:
                return {"status": "block", "rule": rule}
    if "$" in text and DISCLAIMER not in lowered:
        return {"status": "block", "rule": "missing_disclaimer"}
    return {"status": "pass"}