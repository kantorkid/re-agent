VALUATION_WORDS = ["worth", "value", "apprais", "resale", "overpriced", "underpriced", "comps"]
FINANCING_WORDS = ["mortgage", "interest rate", "down payment", "monthly payment",
                   "pre-approv", "fha", "va loan", "point reduction", "qualify"]
LEGAL_WORDS = ["lawyer", "attorney", "legal", "lawsuit", "sue the", "back out of", "liable"]
FAIR_HOUSING_WORDS = ["crime", "safe neighborhood", "ghetto", "good area", "bad area"]

def prescreen(message):
    text = message.lower()

    for word in VALUATION_WORDS:
        if word in text:
            return {"status": "escalate", "category": "valuation"}

    for word in FINANCING_WORDS:
        if word in text:
            return {"status": "escalate", "category": "financing"}

    for word in LEGAL_WORDS:
        if word in text:
            return {"status": "escalate", "category": "legal"}

    for word in FAIR_HOUSING_WORDS:
        if word in text:
            return {"status": "escalate", "category": "fair housing"}

    return {"status": "ok"}