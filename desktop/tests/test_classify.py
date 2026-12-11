import pytest

from careerpulse.classify import (classify_function, level_from_title, level_from_years,
                                  min_years_short, min_years_from_page)


@pytest.mark.parametrize("title,fn", [
    ("Business Development Executive", "Sales & business development"),
    ("Inside Sales Intern", "Sales & business development"),
    ("Digital Marketing Executive", "Marketing"),
    ("Social Media Intern", "Marketing"),
    ("Junior Accountant", "Finance & accounts"),
    ("Accounts Executive", "Finance & accounts"),
    ("HR Recruiter", "HR"),
    ("Talent Acquisition Associate", "HR"),
    ("Operations Executive", "Operations & supply chain"),
    ("Supply Chain Trainee", "Operations & supply chain"),
    ("Business Analyst", "Strategy & consulting"),
    ("Management Trainee", "Strategy & consulting"),
])
def test_business_titles_kept(title, fn):
    assert classify_function(title) == fn


@pytest.mark.parametrize("title", [
    "Backend Engineer – Billing & Account Management",   # wrong pick on 11 Dec
    "BIM Coordinator",                                   # wrong pick on 11 Dec
    "Salesforce Developer",
    "DevOps Engineer",
    "IT Operations Analyst",
    "Senior Software Engineer - Finance Systems",
    "UI/UX Designer (Marketing)",
    "SAP FICO Consultant",
    "Network Operations Engineer",
    "Python Developer",
    "QA Tester",
    "Data Scientist - Marketing Analytics",
    "Technical Support Executive",
    "Odoo Functional Consultant",
    "Flutter Developer",
])
def test_technical_titles_dropped(title):
    assert classify_function(title) is None


def test_levels_from_title():
    assert level_from_title("Marketing Intern") == "Internship"
    assert level_from_title("Management Trainee") == "Fresher"
    assert level_from_title("Sr. Accountant") == "Experienced"
    assert level_from_title("HR Manager") == "Experienced"
    assert level_from_title("Team Lead - Sales") == "Experienced"
    assert level_from_title("Business Development Executive") is None


@pytest.mark.parametrize("text,years", [
    ("1 - 3 Years", 1), ("0-2 yrs", 0), ("Fresher", 0), ("Freshers can apply", 0),
    ("3+ Years", 3), ("5 to 8 years", 5), ("6 months", 0), ("", None), ("Kochi", None),
])
def test_min_years_short(text, years):
    assert min_years_short(text) == years


def test_min_years_from_page():
    page = "About us\nFounded 25 years ago\nExperience: 2 - 4 Years\nLocation: Kochi"
    assert min_years_from_page(page)[0] == 2
    page2 = "Job description\nExperience\n0-1 year\n"
    assert min_years_from_page(page2)[0] == 0
    assert min_years_from_page("We have 30 years of history")[0] is None


def test_level_from_years():
    assert level_from_years(0) == "Fresher"
    assert level_from_years(2) == "1-2 years"
    assert level_from_years(3) == "Experienced"
    assert level_from_years(None) is None


def test_round_three_rules():
    from careerpulse.classify import level_from_title
    assert level_from_title("Lead Generation Executive") is None
    assert level_from_title("Team Lead - Sales") == "Experienced"
    assert classify_function("Test & Evaluation Intern") is None
    assert min_years_short("HR Executive (3+ yrs)") == 3


def test_firm_title_rules():
    from careerpulse.firms import FOREIGN, NOT_TITLE
    assert NOT_TITLE.search("Meet Nathan: Sales Executive")
    assert NOT_TITLE.search("Coordinate with Roster Coordinator for tickets")
    assert not NOT_TITLE.search("Sales Executive")
    assert FOREIGN.search("Marketing Executive Lemesos")
    assert not FOREIGN.search("Marketing Executive, Kochi")
