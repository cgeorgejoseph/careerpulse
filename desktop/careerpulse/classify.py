"""Filter rules for version 1: business roles for PGDM and MBA students.

Built from desktop/reference/classify.py (11 Dec 2026), tightened so that
engineering, developer and other technical titles are always dropped.
"""
import re

# ------------------------------------------------------------------ function
FUNCTIONS = {
    "Sales & business development": (
        r"\bsales\b|business development|\bbde\b|\bbdm\b|\bbdr\b|\bsdr\b|pre-?sales|inside sales|"
        r"account (manager|executive)|key account|client acquisition|lead generation|"
        r"channel (sales|partner)|customer success|relationship (manager|executive|officer)|"
        r"business associate|tele-?sales|tele-?calling|telecaller|telemarketing|"
        r"client (servicing|relations)|partnerships? (executive|associate|manager)"
    ),
    "Marketing": (
        r"marketing|\bseo\b|\bsem\b|social media|\bbrand|content (strategist|marketer)|"
        r"growth (hacker|manager|marketer|associate)|campaign|market research|public relations|"
        r"\bpr (executive|manager|associate)|communications? (executive|manager|specialist|associate)|"
        r"product marketing|media (planner|buyer)|events? (executive|coordinator)"
    ),
    "Finance & accounts": (
        r"financ|account(ant|ants|s|ing)\b|audit|\btax|treasury|fp&a|invest(ment|or)|credit|payroll|"
        r"billing (executive|associate|specialist)|accounts? (payable|receivable)|controller|"
        r"\bca\b|chartered|\bcma\b|costing|cost accountant|book ?keep|equity research|valuation|"
        r"\bgst\b|compliance (executive|officer|associate)|underwrit"
    ),
    "HR": (
        r"\bhr\b|\bhrbp\b|human resource|talent acquisition|recruit|people (ops|operations|partner)|"
        r"learning (and|&) development|\bl&d\b|\bta (executive|associate|specialist)|"
        r"employee (relations|engagement)|compensation|onboarding"
    ),
    "Operations & supply chain": (
        r"operations|supply chain|logistic|procure|purchase|vendor|inventory|warehouse|back ?office|"
        r"process (associate|executive)|admin(istration|istrative)? (executive|officer|assistant)|"
        r"office (admin|manager|executive|assistant)|project coordinator|coordinator|"
        r"merchandis|sourcing|\bexim\b|export|import|documentation (executive|officer)|"
        r"order (management|processing)|dispatch|fleet|shipping|planning (executive|associate)|"
        r"demand plann|e-?commerce (executive|associate|operations)|category (executive|associate)"
    ),
    "Strategy & consulting": (
        r"strateg|management consult|business consultant|business analyst|corporate development|"
        r"chief of staff|business planning|\bm&a\b|founder'?s office|\bceo'?s office|"
        r"management trainee|\bmba\b|\bpgdm\b|program(me)? (associate|analyst)|"
        r"consulting (analyst|associate)"
    ),
}
_FUNCTION_RX = {name: re.compile(rx, re.I) for name, rx in FUNCTIONS.items()}

# Technical titles are always dropped, even when a business word also appears
# ("Backend Engineer - Billing & Account Management", "BIM Coordinator").
TECH = re.compile(
    r"devops|dev ?sec ?ops|it operations|techops|\bnoc\b|network|\bsre\b|developer|engineer|"
    r"programmer|\bqa\b|tester|testing|test automation|data scien|data engineer|machine learning|"
    r"\bai\b|\bml\b|\bllm|\bsap\b|salesforce|cloud|\bui\b|\bux\b|designer|full ?stack|"
    r"front ?end|back ?end|java|python|\.net|\bphp\b|react|angular|android|\bios\b|flutter|"
    r"node|architect|technical|technician|security|system admin|sysadmin|database|\bdba\b|"
    r"\bbim\b|\bcad\b|autocad|revit|\bmep\b|hvac|\bcivil\b|mechanical|electrical|electronics|"
    r"embedded|firmware|hardware|\bvlsi\b|\bit support|it helpdesk|help ?desk|desktop support|"
    r"software|\bweb\b|wordpress|shopify|odoo|\berp\b|crm (developer|consultant|admin)|"
    r"functional consultant|graphic|video edit|animator|\b3d\b|\bgis\b|scrum|devops|"
    r"\bit (operations|infrastructure)|automation (engineer|tester)|"
    r"medical coder|clinical|nurse|doctor|pharmacist|lab (assistant|technician)|"
    r"\bseo developer|data entry",
    re.I,
)


def classify_function(title: str):
    """Return the business function for a title, or None if not a business role."""
    t = title or ""
    if TECH.search(t):
        return None
    for name, rx in _FUNCTION_RX.items():
        if rx.search(t):
            return name
    return None


# ------------------------------------------------------------------ level
INTERN = re.compile(r"\bintern\b|\binterns\b|internship|summer (intern|associate|analyst)|"
                    r"\bstipend", re.I)
FRESHER = re.compile(r"\btrainee|\bfreshers?\b|graduate (trainee|program|programme|engineer)|"
                     r"\bapprentice|entry[- ]level|\bjunior\b|\bjr\.?\b|campus|"
                     r"management trainee|\bmt\b", re.I)
SENIOR = re.compile(r"\bsenior\b|\bsr\.?\b|\blead\b|\bleader\b|\bhead\b|\bmanager\b|\bdirector\b|"
                    r"\bvp\b|vice president|\bchief\b|\bprincipal\b|\bavp\b|\bgm\b|"
                    r"general manager|\bsupervisor\b|\bexpert\b|\bcontroller\b|"
                    r"\bcfo\b|\bcoo\b|\bceo\b|\bcmo\b|\bchro\b|\bpresident\b|"
                    r"\b(ii|iii|iv)\b", re.I)

LEVELS = ("Internship", "Fresher", "Up to 2 years", "Not stated", "Experienced")
ENTRY_LEVELS = ("Internship", "Fresher", "Up to 2 years", "Not stated")


def level_from_title(title: str):
    t = title or ""
    if INTERN.search(t):
        return "Internship"
    if SENIOR.search(t):
        return "Experienced"
    if FRESHER.search(t):
        return "Fresher"
    return None


# ------------------------------------------------------------------ experience
_NUM = r"(\d{1,2}(?:\.\d)?)"
_UNIT = r"(?:years?|yrs?|yr\.?s?)"
RANGE = re.compile(rf"{_NUM}\s*\+?\s*(?:-|–|—|to|~)\s*{_NUM}\s*\+?\s*{_UNIT}", re.I)
SINGLE = re.compile(rf"{_NUM}\s*\+?\s*{_UNIT}", re.I)
MONTHS = re.compile(rf"{_NUM}\s*(?:-|–|to)?\s*(?:\d{{1,2}})?\s*months?", re.I)
FRESH_TEXT = re.compile(r"\bfreshers?\b|\bno (prior )?experience\b|\bentry[- ]level\b|"
                        r"\b0\s*(?:years?|yrs?)\b|\bnil\b|not required", re.I)
EXP_WORD = re.compile(r"experience|\bexp\b|\bexp\.|\byrs?\b|\byears?\b", re.I)


def min_years_short(text: str):
    """Minimum years asked for, from a short experience string such as '1 - 3 Years'."""
    if not text:
        return None
    m = RANGE.search(text)
    if m:
        return float(m.group(1))
    if FRESH_TEXT.search(text):
        return 0.0
    m = SINGLE.search(text)
    if m:
        return float(m.group(1))
    if MONTHS.search(text):
        return 0.0
    return None


def min_years_from_page(text: str):
    """Look only at lines that talk about experience, and return the first answer."""
    if not text:
        return None, ""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    for i, line in enumerate(lines):
        if not re.search(r"experience|\bexp\b|\bexp\.", line, re.I):
            continue
        # The value is often on the same line ("Experience: 2-4 Years") or the next one.
        for cand in (line, " ".join(lines[i:i + 2])):
            if len(cand) > 400:
                cand = cand[:400]
            y = min_years_short(cand)
            if y is not None:
                return y, cand[:120]
    return None, ""


def level_from_years(years):
    if years is None:
        return None
    if years <= 0:
        return "Fresher"
    if years <= 2:
        return "Up to 2 years"
    return "Experienced"
