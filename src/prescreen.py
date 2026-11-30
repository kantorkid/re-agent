VALUATION_WORDS = ["worth", "value", "apprais", "resale", "overpriced", "underpriced", "comps"]

def prescreen(message):
    text = message.lower()

    for word in VALUATION_WORDS:
        if word in text:
            return {"status": "escalate", "category": "valuation"}

    return {"status": "ok"}