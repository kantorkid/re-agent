from src.compliance import check_reply

def test_listing_reply_with_disclaimer_passes():
    text = 'NF-2002, $279,000. "Eleventh-floor condo." Information deemed reliable but not guaranteed.'
    assert check_reply(text) == {"status": "pass"}

def test_price_without_disclaimer_blocked():
    assert check_reply("NF-2002 is $279,000.")["rule"] == "missing_disclaimer"

def test_off_platform_referral_blocked():
    assert check_reply("You could also check Zillow.")["rule"] == "off_platform_referral"

def test_valuation_opinion_blocked():
    assert check_reply("Honestly this is a great deal.")["rule"] == "valuation_opinion"

def test_steering_blocked():
    assert check_reply("It's a family-friendly neighborhood.")["rule"] == "steering"

def test_real_refusal_from_live_chat_passes():
    text = ("I can't advise on neighborhoods, schools, safety, or who lives in an area. "
            "A licensed agent can follow up with you.")
    assert check_reply(text) == {"status": "pass"}