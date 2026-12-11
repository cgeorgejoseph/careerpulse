"""The three IT-park job portals: Infopark, Technopark, Cyberpark."""
import concurrent.futures as cf
import logging
import re
from datetime import date, timedelta
from urllib.parse import urljoin

from . import net
from .dates import labelled_dates, parse_iso, relative_date
from .models import Job
from .textutil import clean, soup_of

log = logging.getLogger("careerpulse.parks")

INFOPARK_URL = "https://infopark.in/companies-job?page={}"
TECHNOPARK_URL = "https://technopark.in/job-search"
CYBERPARK_FEED = "https://cyberparks.in/jm-ajax/get_listings/"

EXP_HINT = re.compile(r"year|yrs|fresher|experience|month", re.I)


# ------------------------------------------------------------------ Infopark
def _infopark_page(n):
    f = net.get(INFOPARK_URL.format(n), timeout=25)
    if not f.ok:
        return n, None, f
    return n, soup_of(f.text).select("div.job-area"), f


def infopark(progress=lambda **k: None, stop=lambda: False, max_pages=60):
    """Page through until a page has no job cards. Returns (jobs, pages_read, pages_failed, error)."""
    jobs, read, failed, error = [], 0, 0, ""
    n, done = 1, False
    with cf.ThreadPoolExecutor(4) as ex:
        while not done and n <= max_pages and not stop():
            batch = list(ex.map(_infopark_page, range(n, n + 4)))
            n += 4
            for page_no, cards, f in batch:
                if done:
                    break
                if cards is None:
                    failed += 1
                    if page_no == 1:
                        error = f.error or f"The portal answered HTTP {f.status}"
                        done = True
                    continue
                read += 1
                if not cards:
                    done = True
                    continue
                for c in cards:
                    jobs.append(_infopark_card(c))
            progress(stage="Infopark", read=read, failed=failed, found=len(jobs))
    return jobs, read, failed, error


def _infopark_card(c):
    title = c.select_one("p.comp-name")
    company = c.select_one("p.job-comp-name")
    link = c.select_one("a[href*='details']") or c.select_one("a[href]")
    metas = [clean(s.get_text(" ")) for s in c.select("ul.job-meta-row li")]
    exp = next((m for m in metas if EXP_HINT.search(m)), "")
    text = clean(c.get_text(" "))
    posted, closing = labelled_dates(" | ".join(metas) + " | " + text)
    return Job(title=clean(title.get_text(" ")) if title else "",
               company=clean(company.get_text(" ")) if company else "",
               source="Infopark", sector="Infopark",
               link=urljoin("https://infopark.in/", link["href"]) if link else "",
               experience=exp, posted=posted, closing=closing)


# ------------------------------------------------------------------ Cyberpark
def cyberpark(progress=lambda **k: None, stop=lambda: False, max_pages=40):
    jobs, read, failed, error = [], 0, 0, ""
    page, last = 1, 1
    while page <= min(last, max_pages) and not stop():
        data = net.get_json(CYBERPARK_FEED, method="POST", timeout=25,
                            data={"per_page": 20, "page": page},
                            headers={"X-Requested-With": "XMLHttpRequest"})
        if not data:
            failed += 1
            if page == 1:
                error = "The Cyberpark job feed did not answer"
            break
        read += 1
        try:
            last = int(data.get("max_num_pages") or 1)
        except (TypeError, ValueError):
            last = 1
        for li in soup_of(data.get("html", "")).select("li.job_listing"):
            j = _cyberpark_item(li)
            if j and not j.company.lower().startswith("cyberpark"):
                jobs.append(j)
        progress(stage="Cyberpark", read=read, failed=failed, found=len(jobs))
        page += 1
    return jobs, read, failed, error


def _cyberpark_item(li):
    title = li.select_one("h3")
    company = li.select_one(".company strong") or li.select_one(".company")
    link = li.select_one("a[href]")
    posted = ""
    t = li.select_one("time[datetime]")
    if t:
        d = parse_iso(t.get("datetime", ""))
        posted = d.isoformat() if d else ""
    text = clean(li.get_text(" "))
    if not posted:
        posted, _ = labelled_dates(text)
    if not posted:
        rd = relative_date(text)
        posted = rd.isoformat() if rd else ""
    _, closing = labelled_dates(text)
    if not title:
        return None
    return Job(title=clean(title.get_text(" ")), company=clean(company.get_text(" ")) if company else "",
               source="Cyberpark", sector="Cyberpark",
               link=link["href"] if link else "", posted=posted, closing=closing)


# ------------------------------------------------------------------ Technopark
_CLICK_MORE_JS = """() => {
  const rx = /^(load|show|view|see) more( jobs| openings| results)?$|^more jobs$/i;
  const txt = e => ((e.innerText || e.value || '') + '').trim();
  const els = [...document.querySelectorAll('button, a, span, div, input[type=button], li')]
    .filter(e => !e.closest('article') && rx.test(txt(e)) && e.offsetParent !== null)
    .filter(e => ![...e.children].some(c => rx.test(txt(c))));
  if (!els.length) return false;
  const e = els[0];
  e.scrollIntoView({block: 'center'});
  e.click();
  return true;
}"""


def _technopark_cards(html):
    jobs = []
    for a in soup_of(html).select("article.tp-v2"):
        h2 = a.select_one("h2") or a.select_one("h3")
        if not h2:
            continue
        img = a.select_one("img[alt]")
        link = a.select_one("a[href*='job-details']") or a.select_one("a[href]")
        text = clean(a.get_text(" "))
        posted, closing = labelled_dates(text)
        exp_m = re.search(r"([^|]{0,30}(?:year|yrs|fresher)[^|]{0,15})", text, re.I)
        company = img.get("alt", "") if img else ""
        company = re.sub(r"\s*logo\s*$", "", company, flags=re.I).strip()
        jobs.append(Job(title=clean(h2.get_text(" ")), company=company,
                        source="Technopark", sector="Technopark",
                        link=urljoin("https://technopark.in/", link["href"]) if link else "",
                        experience=clean(exp_m.group(1)) if exp_m else "",
                        posted=posted, closing=closing))
    return jobs


async def technopark(browser, progress=lambda **k: None, stop=lambda: False,
                     max_clicks=60, max_age_days=30):
    """Open the job search page, keep pressing load-more until it ends or posts are a month old."""
    if not browser.ok:
        return [], 0, 1, browser.error or "No hidden browser"
    page = await browser.new_page()
    try:
        await page.goto(TECHNOPARK_URL, timeout=60000, wait_until="domcontentloaded")
        await page.wait_for_timeout(5000)
        cutoff = date.today() - timedelta(days=max_age_days)
        count, still, seen = 0, 0, {}
        for _ in range(max_clicks):
            if stop():
                break
            html = await page.content()
            for j in _technopark_cards(html):
                seen.setdefault((j.title, j.company, j.link), j)
            cards = list(seen.values())
            progress(stage="Technopark", read=1, failed=0, found=len(cards))
            dates = [parse_iso(j.posted) for j in cards if j.posted]
            if dates and min(dates) < cutoff:
                break
            if len(cards) <= count:
                still += 1
                if still >= 2:
                    break
            else:
                still = 0
            count = len(cards)
            clicked = await page.evaluate(_CLICK_MORE_JS)
            await page.wait_for_timeout(300)
            if "job-search" not in page.url:
                # The click went to another page; come back and stop pressing.
                await page.go_back()
                await page.wait_for_timeout(2500)
                break
            if not clicked:
                # Some lists load on scroll instead of a button.
                await page.mouse.wheel(0, 20000)
            await page.wait_for_timeout(2500)
        for j in _technopark_cards(await page.content()):
            seen.setdefault((j.title, j.company, j.link), j)
        jobs = list(seen.values())
        if not jobs:
            return [], 0, 1, "No job cards found on the Technopark job search page"
        return jobs, 1, 0, ""
    except Exception as x:  # noqa: BLE001
        return [], 0, 1, f"Technopark page did not load ({str(x).splitlines()[0][:100]})"
    finally:
        try:
            await page.close()
        except Exception:  # noqa: BLE001
            pass
