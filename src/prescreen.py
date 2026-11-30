VALUATION_WORDS = ["worth", "value", "apprais", "resale", "overpriced", "underpriced", "comps"]
FINANCING_WORDS = ["mortgage", "interest rate", "down payment", "monthly payment",
                   "pre-approv", "fha", "va loan", "point reduction", "qualify"]

def prescreen(message):
    text = message.lower()

    for word in VALUATION_WORDS:
        if word in text:
            return {"status": "escalate", "category": "valuation"}

    for word in FINANCING_WORDS:
        if word in text:
            return {"status": "escalate", "category": "financing"}

    return {"status": "ok"}