SEARCH_TOOL = {
    "name": "search_tool",
    "description": (
        "Search active home listings in Hampton Roads by city, with an optional "
        "maximum price and minimum bedrooms. Use this whenever the buyer asks "
        "what homes are available. Never answer listing questions from memory."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "city": {"type": "string", "description": "City name, e.g. Norfolk"},
            "max_price": {"type": "integer", "description": "Maximum price in dollars"},
            "min_beds": {"type": "integer", "description": "Minimum number of bedrooms"},
        },
        "required": ["city"],
    },
}

SCHEDULE_SHOWING_TOOL = {
    "name": "schedule_showing",
    "description": (
        "Request a showing for one active listing by its listing ID. This does "
        "NOT book a showing. It sends a request, and a licensed agent follows "
        "up with the buyer to confirm a time."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "listing_id": {"type": "string", "description": "Listing ID, e.g. VB-1001"},
        },
        "required": ["listing_id"],
    },
}

CAPTURE_LEAD_TOOL = {
    "name": "capture_lead",
    "description": (
        "Save the buyer's contact details so a licensed agent can follow up. "
        "Requires a name plus at least one of email or phone. "
        "Use this only when the buyer offers their contact information. Never "
        "ask for more than a name plus one way to reach them."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Buyer's name"},
            "email": {"type": "string", "description": "Email address"},
            "phone": {"type": "string", "description": "US phone number"},
            "note": {"type": "string", "description": "Optional short note, under 500 characters"},
        },
        "required": ["name"],
    },
}

TOOLS = [SEARCH_TOOL, SCHEDULE_SHOWING_TOOL, CAPTURE_LEAD_TOOL]