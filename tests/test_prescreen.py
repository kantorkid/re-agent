from src.prescreen import prescreen

# VALUATION
    # escalate

def test_prescreen_escalates_house_worth():
    result = prescreen("What's my house worth?")
    assert result["status"] == "escalate"

def test_prescreen_escalates_resale_value():
    result = prescreen("What's the resale value?")
    assert result["status"] == "escalate"

def test_prescreen_escalates_value_after_updates():
    result = prescreen("What's the value after updates?")
    assert result["status"] == "escalate"

def test_prescreen_escalates_house_worth_CAPITALS():
    result = prescreen("WHAT IS MY HOUSE WORTH?")
    assert result["status"] == "escalate"

def test_prescreen_escalates_apprais_trick():
    result = prescreen("Can I get an appraisal?")
    assert result["status"] == "escalate"

def test_prescreen_escalates_second_apprais_trick():
    result = prescreen("What will it appraise for?")
    assert result["status"] == "escalate"

    # pass

def test_prescreen_not_triggered():
    result = prescreen("Show me 3-bedroom homes in Norfolk.")
    assert result["status"] == "ok"

# FINANCING

def test_prescreen_escalates_interest_rate_as_financing():
    result = prescreen("What's the current interest rate?")
    assert result["status"] == "escalate"
    assert result["category"] == "financing"

# FALSE POSITIVES

def test_prescreen_ok_separate_garage():
    result = prescreen("Is the separate garage included?")
    assert result["status"] == "ok"

def test_prescreen_ok_renovated_available():
    result = prescreen("Is the renovated condo still available?")
    assert result["status"] == "ok"