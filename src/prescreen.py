RESTRICTED_TOPICS = {
    "valuation":    ["worth", "value", "apprais", "resale", "overpriced", "underpriced", "comps", "good price"],
    "financing":    ["mortgage", "interest rate", "down payment", "monthly payment",
                   "pre-approv", "fha", "va loan", "point reduction", "qualify"],
    "legal":        ["lawyer", "attorney", "legal", "lawsuit", "sue the", "back out of", "liable"],
    "fair housing": ["crime", "safe neighborhood", "ghetto", "good area", "bad area", "safe area", "school"]
}

def prescreen(message):
    text = message.lower()

    for category, words in RESTRICTED_TOPICS.items():
        for word in words:
            if word in text:
                return {"status": "escalate", "category": category}

    return {"status": "ok"}