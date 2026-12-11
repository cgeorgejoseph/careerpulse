"""Pull posted and closing dates out of listing text, only when they are labelled."""
import re
from datetime import date, datetime, timedelta

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}

_MON = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
PATTERNS = [
    (re.compile(r"\b(20\d\d)-(\d{1,2})-(\d{1,2})"), "ymd"),
    (re.compile(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](20\d\d)\b"), "dmy"),
    (re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+{_MON},?\s+(20\d\d)\b", re.I), "d_mon_y"),
    (re.compile(rf"\b{_MON}\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(20\d\d)\b", re.I), "mon_d_y"),
]
RELATIVE = re.compile(r"(\d+)\+?\s*(hour|day|week|month)s?\s+ago|\b(today|yesterday|just posted)\b", re.I)

POSTED_LABEL = re.compile(r"posted|published|date of posting|posting date|listed on|opened on", re.I)
CLOSING_LABEL = re.compile(r"last date|closing|closes|deadline|apply (by|before)|expir|valid (till|until)|"
                           r"end date|due date|last day", re.I)


def _mk(y, m, d):
    try:
        return date(int(y), int(m), int(d))
    except ValueError:
        return None


def find_dates(text: str):
    """All (position, date) pairs found in text."""
    out = []
    for rx, kind in PATTERNS:
        for m in rx.finditer(text or ""):
            g = m.groups()
            if kind == "ymd":
                d = _mk(g[0], g[1], g[2])
            elif kind == "dmy":
                d = _mk(g[2], g[1], g[0])
            elif kind == "d_mon_y":
                d = _mk(g[2], MONTHS.get(g[1][:3].lower(), 0), g[0])
            else:
                d = _mk(g[2], MONTHS.get(g[0][:3].lower(), 0), g[1])
            if d:
                out.append((m.start(), d))
    out.sort(key=lambda x: x[0])
    return out


def relative_date(text: str, today=None):
    today = today or date.today()
    m = RELATIVE.search(text or "")
    if not m:
        return None
    if m.group(3):
        return today - timedelta(days=1 if m.group(3).lower() == "yesterday" else 0)
    n, unit = int(m.group(1)), m.group(2).lower()
    days = {"hour": 0, "day": n, "week": 7 * n, "month": 30 * n}[unit]
    return today - timedelta(days=days)


def labelled_dates(text: str, today=None):
    """Return (posted, closing) as ISO strings or '' using labels next to each date."""
    text = text or ""
    posted = closing = None
    for pos, d in find_dates(text):
        before = text[max(0, pos - 40):pos]
        if CLOSING_LABEL.search(before) and not closing:
            closing = d
        elif POSTED_LABEL.search(before) and not posted:
            posted = d
    if not posted and POSTED_LABEL.search(text):
        posted = relative_date(text, today)
    return (posted.isoformat() if posted else "", closing.isoformat() if closing else "")


def parse_iso(s: str):
    try:
        return datetime.fromisoformat(s[:10]).date()
    except (TypeError, ValueError):
        return None
