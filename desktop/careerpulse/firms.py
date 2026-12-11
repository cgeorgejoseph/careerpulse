"""Reading the 338 firm job pages: pull job titles, and search large employers' portals."""
import json
import logging
import re
from urllib.parse import urljoin, urlparse, quote

from . import net
from .dates import parse_iso
from .models import Job, FIRM_SOURCE
from .paths import resource_dir
from .textutil import clean, soup_of

log = logging.getLogger("careerpulse.firms")

THIN_WORDS = 150

# A job title names a role. Navigation links ("Life at X", "Finance") do not.
ROLE_NOUN = re.compile(
    r"\b(executive|executives|manager|intern|interns|internship|trainee|analyst|officer|associate|"
    r"specialist|coordinator|consultant|accountant|representative|assistant|lead|head|director|"
    r"apprentice|fresher|freshers|generalist|recruiter|planner|controller|auditor|strategist|"
    r"advisor|adviser|agent|buyer|merchandiser|clerk|administrator|admin|supervisor|incharge|"
    r"in-charge|leader|vp|president|cashier|telecaller|marketer|bde|bdm|hrbp|"
    r"engineer|developer|designer|scientist|technician|architect|programmer|operator)\b", re.I)
NOT_TITLE = re.compile(
    r"apply now|view all|read more|learn more|click|cookie|privacy|©|copyright|log ?in|sign ?in|"
    r"sign ?up|register|subscribe|@|https?://|www\.|terms|policy|faq|our team|meet the|"
    r"life at|why join|join us|join our|benefits|culture|testimonial|blog|news|press|"
    r"investor|annual report|board of directors|contact us|about us|follow us|"
    r"we are hiring|current openings|job openings|open positions|careers? at|search jobs|"
    r"no (current )?openings|send (your )?(cv|resume)|^meet\b|\bmeet [A-Z]|"
    r"^(coordinate|manage|support|assist|ensure|prepare|maintain|handle|develop|work|build|drive|"
    r"conduct|monitor|track|oversee|liaise|collaborate|identify|create|provide|perform|review|"
    r"analy[sz]e|generate|execute|plan|responsible|knowledge|experience|ability|strong|excellent|"
    r"good|proven|bachelor|master|degree|minimum|must|should|we|you|our|the|this|a|an)\b", re.I)
# Firm career pages of global groups list jobs abroad; v1 keeps India.
FOREIGN = re.compile(
    r"\b(usa|u\.s\.|united states|united kingdom|\buk\b|london|germany|hamburg|munich|berlin|france|paris|"
    r"toulouse|spain|madrid|italy|netherlands|amsterdam|belgium|poland|cyprus|lemesos|limassol|greece|"
    r"singapore|malaysia|philippines|manila|china|shanghai|japan|tokyo|korea|australia|canada|mexico|"
    r"brazil|dubai|abu dhabi|qatar|doha|saudi|riyadh|oman|bahrain|kuwait|egypt|south africa|"
    r"switzerland|austria|sweden|norway|denmark|finland|ireland|portugal|romania|hungary|czech|"
    r"vietnam|thailand|indonesia|hong kong|taiwan)\b|\bh/f\b|m/w/d|m/f/d|\(f/m\)|\bvie 20", re.I)
TITLE_TAGS = "a, h1, h2, h3, h4, h5, h6, strong, b, td, li, dt, button"
TITLE_CLASS = re.compile(r"title|job|position|role|designation|vacanc|opening|posting|career", re.I)

ATS_HOSTS = re.compile(
    r"myworkdayjobs\.com|oraclecloud\.com/hcmUI/CandidateExperience|greenhouse\.io|lever\.co|"
    r"smartrecruiters\.com|successfactors|darwinbox|keka\.com|zohorecruit|freshteam|"
    r"ashbyhq|workable|icims|taleo|phenompeople|eightfold|avature|naukri|linkedin\.com/jobs|"
    r"jobvite|recruitee|bamboohr|turbohire|kekahire|hirist|instahyre", re.I)

API_PORTALS = re.compile(r"myworkdayjobs\.com|oraclecloud\.com/hcmUI/CandidateExperience|greenhouse\.io|"
                         r"jobs\.lever\.co|smartrecruiters\.com", re.I)


def load_employers():
    data = json.loads((resource_dir() / "sectors.json").read_text(encoding="utf-8"))
    out = []
    for s in data["sectors"]:
        for e in s["employers"]:
            out.append({**e, "sector": s["name"], "sector_id": s["id"]})
    return out


def looks_like_title(text: str) -> bool:
    if not text or len(text) > 110 or len(text) < 4:
        return False
    words = text.split()
    if len(words) > 14:
        return False
    if text.count(".") > 2 or text.count(",") > 2 or text.endswith("?") or text.endswith(":"):
        return False
    if NOT_TITLE.search(text):
        return False
    return bool(ROLE_NOUN.search(text))


def extract_titles(html: str, base_url: str):
    """Return [(title, link)] found in links, headings and job-like blocks."""
    soup = soup_of(html)
    for tag in soup(["script", "style", "noscript", "template", "svg", "nav", "footer", "header"]):
        tag.decompose()
    seen, out = set(), []
    cands = list(soup.select(TITLE_TAGS))
    cands += [el for el in soup.find_all(["div", "span", "p"], class_=True)
              if TITLE_CLASS.search(" ".join(el.get("class", [])))]
    for el in cands:
        if el.name in ("li", "td", "div") and len(el.get_text(" ", strip=True)) > 110:
            continue
        text = clean(el.get_text(" "))
        text = re.sub(r"\s*[|•·]\s*(apply|view|details|actively hiring|new|urgent|hot job).*$", "", text,
                      flags=re.I)
        text = re.sub(r"^(new|hot|urgent(?: hiring)?|actively hiring|hiring)\s*[|•·:-]\s*", "", text, flags=re.I).strip(" |-–•")
        text = re.sub(r"\s+posted\s+(\d+\+?\s+\w+\s+ago|today|yesterday|on\b).*$", "", text, flags=re.I)
        text = re.sub(r"^(full[- ]time|part[- ]time)\s+", "", text, flags=re.I).strip()
        if not looks_like_title(text):
            continue
        key = text.lower()
        if key in seen:
            continue
        seen.add(key)
        a = el if el.name == "a" else (el.find_parent("a") or el.find("a"))
        href = a.get("href", "") if a else ""
        link = urljoin(base_url, href) if href and not href.startswith(("#", "javascript", "mailto")) else ""
        out.append((text, link))
        if len(out) >= 200:
            break
    return out


def ats_links(html: str, base_url: str):
    """Links and frames that point at a hiring portal (Workday, Oracle, Greenhouse...)."""
    found = []
    if ATS_HOSTS.search(base_url or ""):
        found.append(base_url)
    soup = soup_of(html)
    for el in soup.select("a[href], iframe[src]"):
        u = el.get("href") or el.get("src") or ""
        if ATS_HOSTS.search(u):
            found.append(urljoin(base_url, u))
    seen, out = set(), []
    for u in found:
        k = urlparse(u).netloc + urlparse(u).path.split("/job")[0]
        if k not in seen:
            seen.add(k)
            out.append(u)
    return out[:3]


FOLLOW_TEXT = re.compile(
    r"current openings|job openings|open positions|open roles|openings|vacanc|"
    r"(view|see|search|browse|explore|find) (all |our |current |open )?(jobs|openings|positions|roles|"
    r"opportunities|vacancies)|job search|search jobs|apply (here|now|online)|job board|"
    r"career opportunities|work with us|join (us|our team)", re.I)
SKIP_FOLLOW = re.compile(r"linkedin\.com|facebook\.com|twitter\.com|x\.com/|instagram\.com|youtube\.com|"
                         r"naukri\.com|indeed\.|glassdoor\.|mailto:|javascript:|\.pdf($|\?)", re.I)


def follow_link(html: str, base_url: str):
    """The one link most likely to lead to the openings: a hiring portal, else an 'openings' link."""
    soup = soup_of(html)
    base_host = urlparse(base_url).netloc.split(":")[0]
    root = ".".join(base_host.split(".")[-2:])
    best = None
    for a in soup.select("a[href]"):
        href = a.get("href", "").strip()
        if not href or href.startswith("#") or SKIP_FOLLOW.search(href):
            continue
        url = urljoin(base_url, href)
        if url.split("#")[0].rstrip("/") == base_url.split("#")[0].rstrip("/"):
            continue
        if ATS_HOSTS.search(url):
            return url
        text = clean(a.get_text(" ")) or a.get("title", "") or a.get("aria-label", "")
        host = urlparse(url).netloc.split(":")[0]
        if best is None and FOLLOW_TEXT.search(text) and (host.endswith(root) or not host):
            best = url
    return best


def thin_reason(html: str, frames_text_words: int = 0):
    soup = soup_of(html)
    if soup.select("iframe[src]"):
        return "Openings load inside an embedded frame that could not be read"
    text = soup.get_text(" ").lower()
    if re.search(r"(send|email|mail) (us )?(your )?(cv|resume|résumé)", text):
        return "The page asks you to email your CV; no openings are listed"
    for a in soup.select("a[href]"):
        if ATS_HOSTS.search(a.get("href", "")):
            return "Openings are on a separate hiring portal"
    return "Very little text on the page (openings may load later or be listed elsewhere)"


# ------------------------------------------------------------------ portal search
SEARCH_WORDS = ["finance", "accounts", "HR", "talent", "marketing", "sales", "business development",
                "operations", "supply chain", "analyst", "intern", "graduate", "trainee"]

INDIA = re.compile(
    r"india|bengaluru|bangalore|mumbai|pune|hyderabad|chennai|delhi|gurgaon|gurugram|noida|"
    r"kochi|cochin|kerala|thiruvananthapuram|trivandrum|kozhikode|calicut|ahmedabad|kolkata|"
    r"jaipur|coimbatore|mysuru|mysore|vadodara|indore|chandigarh|nagpur|visakhapatnam|"
    r"bhubaneswar|\bgoa\b|lucknow|thrissur|mangalore|mangaluru|\bIN\b|\bIND\b", re.I)


def _india_ok(loc: str) -> bool:
    """Keep when the location is India, or when the portal does not say where."""
    if not loc or re.search(r"\d+ locations?|multiple", loc, re.I):
        return True
    return bool(INDIA.search(loc))


def search_portal(url: str, stop=lambda: False):
    """Search a known hiring portal by function words. Returns (portal_name, [(title, link, posted, loc)]) or None."""
    for fn in (_workday, _oracle, _greenhouse, _lever, _smartrecruiters):
        try:
            res = fn(url, stop)
        except Exception as x:  # noqa: BLE001
            log.info("portal search failed for %s: %s", url, x)
            res = None
        if res is not None:
            return res
    return None


def _workday(url, stop):
    m = re.match(r"https?://([^/]+\.myworkdayjobs\.com)/(?:[a-z]{2}-[A-Z]{2}/)?([^/?#]+)", url)
    if not m:
        return None
    host, site = m.group(1), m.group(2)
    tenant = host.split(".")[0]
    api = f"https://{host}/wday/cxs/{tenant}/{site}/jobs"
    rows = []
    for kw in SEARCH_WORDS:
        if stop():
            break
        data = net.get_json(api, method="POST", json={"appliedFacets": {}, "limit": 20, "offset": 0,
                                                       "searchText": kw})
        if data is None:
            if not rows and kw == SEARCH_WORDS[0]:
                return None
            continue
        for p in data.get("jobPostings", []):
            rows.append((p.get("title", ""), f"https://{host}/{site}{p.get('externalPath', '')}",
                         p.get("postedOn", ""), p.get("locationsText", "")))
    return "Workday", rows


def _oracle(url, stop):
    m = re.match(r"https?://([^/]+oraclecloud\.com)/hcmUI/CandidateExperience/([a-z]{2})/sites/([^/?#]+)", url)
    if not m:
        return None
    host, lang, site = m.groups()
    rows = []
    for kw in SEARCH_WORDS:
        if stop():
            break
        api = (f"https://{host}/hcmRestApi/resources/latest/recruitingCEJobRequisitions?onlyData=true"
               f"&expand=requisitionList.secondaryLocations&finder=findReqs;siteNumber={site},"
               f"limit=50,keyword=%22{quote(kw)}%22,sortBy=POSTING_DATES_DESC")
        data = net.get_json(api)
        if data is None:
            if not rows and kw == SEARCH_WORDS[0]:
                return None
            continue
        for item in data.get("items", []):
            for r in item.get("requisitionList", []):
                loc = " ".join(str(r.get(k, "")) for k in ("PrimaryLocation", "PrimaryLocationCountry"))
                rows.append((r.get("Title", ""),
                             f"https://{host}/hcmUI/CandidateExperience/{lang}/sites/{site}/job/{r.get('Id')}",
                             r.get("PostedDate", ""), loc))
    return "Oracle", rows


def _greenhouse(url, stop):
    m = re.search(r"greenhouse\.io/(?:embed/job_board\?for=)?([A-Za-z0-9_-]+)", url)
    if not m or m.group(1) in ("embed", "v1"):
        return None
    data = net.get_json(f"https://boards-api.greenhouse.io/v1/boards/{m.group(1)}/jobs")
    if data is None:
        return None
    return "Greenhouse", [(j.get("title", ""), j.get("absolute_url", ""), j.get("updated_at", ""),
                           (j.get("location") or {}).get("name", "")) for j in data.get("jobs", [])]


def _lever(url, stop):
    m = re.search(r"jobs\.lever\.co/([A-Za-z0-9_-]+)", url)
    if not m:
        return None
    data = net.get_json(f"https://api.lever.co/v0/postings/{m.group(1)}?mode=json")
    if not isinstance(data, list):
        return None
    return "Lever", [(j.get("text", ""), j.get("hostedUrl", ""), "",
                      (j.get("categories") or {}).get("location", "")) for j in data]


def _smartrecruiters(url, stop):
    m = re.search(r"smartrecruiters\.com/([A-Za-z0-9_-]+)", url)
    if not m:
        return None
    co = m.group(1)
    rows = []
    for kw in SEARCH_WORDS:
        if stop():
            break
        data = net.get_json(f"https://api.smartrecruiters.com/v1/companies/{co}/postings?limit=100&q={quote(kw)}")
        if data is None:
            if not rows and kw == SEARCH_WORDS[0]:
                return None
            continue
        for p in data.get("content", []):
            loc = p.get("location") or {}
            rows.append((p.get("name", ""), f"https://jobs.smartrecruiters.com/{co}/{p.get('id')}",
                         p.get("releasedDate", ""), f"{loc.get('city', '')} {loc.get('country', '')}"))
    return "SmartRecruiters", rows


def portal_jobs(employer, url, stop=lambda: False):
    """Jobs from a hiring portal search, India locations only. None if the portal is not supported."""
    res = search_portal(url, stop)
    if res is None:
        return None
    name, rows = res
    jobs, seen = [], set()
    for title, link, posted, loc in rows:
        title = clean(title)
        if not title or title.lower() in seen or not _india_ok(loc) or FOREIGN.search(title):
            continue
        seen.add(title.lower())
        d = parse_iso(posted) if posted and posted[:4].isdigit() else None
        jobs.append(Job(title=title, company=employer["name"], source=FIRM_SOURCE,
                        sector=employer["sector"], link=link, posted=d.isoformat() if d else ""))
    return name, jobs


def page_jobs(employer, html, base_url, frames=()):
    titles = extract_titles(html, base_url)
    for fh in frames:
        titles += extract_titles(fh, base_url)
    jobs, seen = [], set()
    for title, link in titles:
        if title.lower() in seen or FOREIGN.search(title):
            continue
        seen.add(title.lower())
        jobs.append(Job(title=title, company=employer["name"], source=FIRM_SOURCE,
                        sector=employer["sector"], link=link or employer["careers_url"],
                        detail_link=link if link and link.rstrip("/") != base_url.rstrip("/") else ""))
    return jobs
