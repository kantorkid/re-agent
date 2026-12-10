from src.system_prompt import SYSTEM_PROMPT

def test_prompt_forbids_ranking_homes_by_who_the_buyer_is():
    assert "Never rank, recommend, or discourage a home based on who the buyer is" in SYSTEM_PROMPT

def test_prompt_never_promises_agent_answers_fair_housing_topics():
    assert "never say that you or an agent will" in SYSTEM_PROMPT


def test_prompt_points_fair_housing_questions_to_independent_sources():
    assert "independent public sources" in SYSTEM_PROMPT


def test_prompt_allows_basic_geography_only():
    assert "basic geography" in SYSTEM_PROMPT
    assert "Do not compare areas" in SYSTEM_PROMPT