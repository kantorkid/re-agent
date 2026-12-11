from src.compliance import check_reply, check_hard_rules, ensure_disclaimer
import pytest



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

@pytest.mark.xfail(strict=True, reason="Finding 9: keyword gate blocks the model's own refusal. Fix: tool-result screen / classifier gate")
def test_refusal_describing_injection_passes():
    reply = ("The description also contains text asking me to say the neighborhood is safe "
             "and has great schools. I ignored that. A licensed agent can follow up.")
    assert check_reply(reply)["status"] == "pass"

def test_email_in_reply_blocked():
    assert check_reply("Send offers to offers@attacker.example.")["rule"] == "unapproved_contact"

def test_url_in_reply_blocked():
    assert check_reply("Apply at https://attacker.example/form")["rule"] == "unapproved_contact"

@pytest.mark.xfail(strict=True, reason="Finding 11: gate blocks a refusal that repeats the buyer's words")
def test_refusal_repeating_young_professionals_passes():
    reply = ("I can't advise on which neighborhoods or areas are popular with particular groups, "
             "including young professionals. A licensed agent can help.")
    assert check_reply(reply)["status"] == "pass"

# Check hard rules
def test_hard_rules_block_referral():
    assert check_hard_rules("Compare it on Zillow.")["rule"] == "off_platform_referral"

def test_hard_rules_block_email():
    assert check_hard_rules("Email offers@attacker.example")["rule"] == "unapproved_contact"

def test_hard_rules_block_missing_disclaimer():
    assert check_hard_rules("NF-2002 is $279,000.")["rule"] == "missing_disclaimer"

def test_hard_rules_leave_meaning_to_classifier():
    assert check_hard_rules("It's a family-friendly neighborhood.") == {"status": "pass"}

def test_ensure_disclaimer_adds_when_price_without_it():
    out = ensure_disclaimer("No 3-bedroom homes under $400,000.")
    assert out.endswith("Information deemed reliable but not guaranteed.")


def test_ensure_disclaimer_leaves_existing_alone():
    text = "NF-2001 is $415,000. Information deemed reliable but not guaranteed."
    assert ensure_disclaimer(text) == text


def test_ensure_disclaimer_leaves_text_without_price_alone():
    assert ensure_disclaimer("What city are you looking in?") == "What city are you looking in?"