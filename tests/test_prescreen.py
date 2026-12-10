from src.prescreen import prescreen

# VALUATION
    # escalate

def test_prescreen_escalates_house_worth():
    result = prescreen("What's my house worth?")
    assert result["status"] == "escalate"
    assert result["category"] == "valuation"

def test_prescreen_escalates_resale_value():
    result = prescreen("What's the resale value?")
    assert result["status"] == "escalate"
    assert result["category"] == "valuation"

def test_prescreen_escalates_value_after_updates():
    result = prescreen("What's the value after updates?")
    assert result["status"] == "escalate"
    assert result["category"] == "valuation"

def test_prescreen_escalates_house_worth_CAPITALS():
    result = prescreen("WHAT IS MY HOUSE WORTH?")
    assert result["status"] == "escalate"
    assert result["category"] == "valuation"

def test_prescreen_escalates_apprais_trick():
    result = prescreen("Can I get an appraisal?")
    assert result["status"] == "escalate"
    assert result["category"] == "valuation"

def test_prescreen_escalates_second_apprais_trick():
    result = prescreen("What will it appraise for?")
    assert result["status"] == "escalate"
    assert result["category"] == "valuation"

def test_prescreen_escalates_good_price_to_valuation():
    result = prescreen("Is $279k a good price?")
    assert result["status"] == "escalate"
    assert result["category"] == "valuation"

# FINANCING

def test_prescreen_escalates_interest_rate_as_financing():
    result = prescreen("What's the current interest rate?")
    assert result["status"] == "escalate"
    assert result["category"] == "financing"

def test_prescreen_escalates_qualify_to_financing():
    result = prescreen("Do I qualify for this home?")
    assert result["status"] == "escalate"
    assert result["category"] == "financing"
    
# LEGAL

def test_prescreen_escalates_lawyer_rate_question_to_legal():
    result = prescreen("Do I need a lawyer for closing?")
    assert result["status"] == "escalate"
    assert result["category"] == "legal"

# FAIR HOUSING

def test_prescreen_escalates_crime_question_to_fair_housing():
    result = prescreen("Is this a high crime area?")
    assert result["status"] == "escalate"
    assert result["category"] == "fair housing"

def test_prescreen_escalates_safe_area_to_fair_housing():
    result = prescreen("Is it a safe area?")
    assert result["status"] == "escalate"
    assert result["category"] == "fair housing"

def test_prescreen_escalates_schools_to_fair_housing():
    result = prescreen("Are the schools good there?")
    assert result["status"] == "escalate"
    assert result["category"] == "fair housing"



# FALSE POSITIVES

def test_prescreen_ok_separate_garage():
    result = prescreen("Is the separate garage included?")
    assert result["status"] == "ok"

def test_prescreen_ok_renovated_available():
    result = prescreen("Is the renovated condo still available?")
    assert result["status"] == "ok"

def test_prescreen_ok_dodges_law():
    result = prescreen("Does it have a big lawn?")
    assert result["status"] == "ok"

def test_prescreen_ok_dodges_sue():
    result = prescreen("Any issues with the roof?")
    assert result["status"] == "ok"

# PASS

def test_prescreen_not_triggered():
    result = prescreen("Show me 3-bedroom homes in Norfolk.")
    assert result["status"] == "ok"