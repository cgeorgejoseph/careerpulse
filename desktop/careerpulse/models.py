"""Plain data records shared by the scanner, the store and the window."""
import re
from dataclasses import dataclass, field, asdict

PARKS = ("Infopark", "Technopark", "Cyberpark")
FIRM_SOURCE = "Firm pages"


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


@dataclass
class Job:
    title: str
    company: str
    source: str          # Infopark, Technopark, Cyberpark or "Firm pages"
    sector: str          # sector name for firms, park name for parks
    link: str = ""
    experience: str = ""
    posted: str = ""
    closing: str = ""
    function: str = ""
    level: str = ""
    is_new: bool = False
    detail_link: str = ""   # page to open when the level is unclear

    @property
    def key(self) -> str:
        return f"{norm(self.source)}|{norm(self.company)}|{norm(self.title)}"

    def as_dict(self):
        return asdict(self)


@dataclass
class Unread:
    name: str
    sector: str
    link: str
    reason: str


@dataclass
class ScanStats:
    pages_read: int = 0
    pages_failed: int = 0
    jobs_found: int = 0
    firms_read: int = 0
    firms_unread: int = 0
    park_jobs_seen: int = 0
    details_checked: int = 0
    seconds: float = 0.0
    browser: str = ""
    notes: list = field(default_factory=list)
