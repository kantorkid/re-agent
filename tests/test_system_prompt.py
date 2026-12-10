from src.system_prompt import SYSTEM_PROMPT

def test_prompt_forbids_ranking_homes_by_who_the_buyer_is():
    assert "Never rank, recommend, or discourage a home based on who the buyer is" in SYSTEM_PROMPT