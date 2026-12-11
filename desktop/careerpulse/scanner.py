"""One full scan: park portals, firm pages (plain, then hidden browser), portal search, detail pages."""
import asyncio
import concurrent.futures as cf
import logging
import threading
import time
from datetime import date, timedelta

from . import classify, firms, net, parks
from .browser import Browser
from .dates import labelled_dates
from .models import Job, Unread, ScanStats, FIRM_SOURCE
from .textutil import visible_text, word_count

log = logging.getLogger("careerpulse.scan")

MAX_DETAILS = 500


class ScanResult:
    def __init__(self):
        self.jobs: list[Job] = []        # every business-role job, entry level and experienced
        self.unread: list[Unread] = []
        self.stats = ScanStats()
        self.cancelled = False


class Scanner:
    def __init__(self, on_progress=None, stop_event: threading.Event | None = None,
                 firm_limit: int | None = None):
        self.on_progress = on_progress or (lambda d: None)
        self.stop_event = stop_event or threading.Event()
        self.firm_limit = firm_limit
        self.res = ScanResult()
        self._lock = threading.Lock()
        self._park_counts = {}
        self._firm_done = 0
        self._firm_total = 0
        self._listings = 0
        self._stage = "Starting"
        self._frac = 0.0

    # ------------------------------------------------------------ progress
    def stop(self):
        return self.stop_event.is_set()

    def _emit(self, stage=None, frac=None):
        with self._lock:
            if stage:
                self._stage = stage
            if frac is not None:
                self._frac = max(self._frac, min(frac, 1.0))
            s = self.res.stats
            park_read = sum(v[0] for v in self._park_counts.values())
            park_failed = sum(v[1] for v in self._park_counts.values())
            d = {"stage": self._stage, "fraction": self._frac,
                 "pages_read": s.firms_read + park_read, "pages_failed": s.firms_unread + park_failed,
                 "listings_seen": self._listings + sum(v[2] for v in self._park_counts.values()),
                 "jobs_found": s.jobs_found}
        try:
            self.on_progress(d)
        except Exception:  # noqa: BLE001
            pass

    def _park_progress(self, stage, read, failed, found):
        with self._lock:
            self._park_counts[stage] = (read, failed, found)
        self._emit()

    # ------------------------------------------------------------ run
    def run(self) -> ScanResult:
        t0 = time.time()
        try:
            self._run()
        except Exception:  # noqa: BLE001
            log.exception("scan failed")
            self.res.stats.notes.append("The scan stopped because of an unexpected error; see the log.")
        self.res.cancelled = self.stop()
        self.res.stats.seconds = time.time() - t0
        self._emit(stage="Cancelled" if self.res.cancelled else "Finished", frac=1.0)
        return self.res

    def _run(self):
        employers = firms.load_employers()
        if self.firm_limit:
            employers = employers[: self.firm_limit]
        self._firm_total = len(employers)
        park_jobs: list[Job] = []
        firm_state = {}   # name -> dict(employer, html, frames, words, status, error, ats)

        # 1. Plain pass: firm pages (8 at a time) while Infopark and Cyberpark are read alongside.
        self._emit(stage=f"Reading firm pages (0 of {len(employers)})", frac=0.01)
        with cf.ThreadPoolExecutor(2) as parks_ex, cf.ThreadPoolExecutor(8) as ex:
            fut_ip = parks_ex.submit(parks.infopark, lambda **k: self._park_progress(**k), self.stop)
            fut_cp = parks_ex.submit(parks.cyberpark, lambda **k: self._park_progress(**k), self.stop)
            futs = {ex.submit(self._plain, e): e for e in employers}
            for i, f in enumerate(cf.as_completed(futs), 1):
                e = futs[f]
                firm_state[e["name"]] = f.result()
                self._emit(stage=f"Reading firm pages ({i} of {len(employers)})",
                           frac=0.02 + 0.33 * i / max(1, len(employers)))
            for name, fut in (("Infopark", fut_ip), ("Cyberpark", fut_cp)):
                jobs, read, failed, err = fut.result()
                park_jobs += jobs
                self._park_progress(name, read, failed, len(jobs))
                if err:
                    self.res.unread.append(Unread(name, "IT park portal", parks.INFOPARK_URL.format(1)
                                                  if name == "Infopark" else "https://cyberparks.in/careers", err))
        if self.stop():
            return

        # 2. Hidden browser: Technopark, then firm pages that were thin or refused.
        need = [st for st in firm_state.values() if st["words"] < firms.THIN_WORDS]
        self._emit(stage=f"Opening {len(need)} pages in the hidden browser", frac=0.36)
        tp_jobs, tp_err, browser_name = asyncio.run(self._browser_pass(need))
        self.res.stats.browser = browser_name
        park_jobs += tp_jobs
        if tp_err:
            self.res.unread.append(Unread("Technopark", "IT park portal", parks.TECHNOPARK_URL, tp_err))
        if self.stop():
            return

        # 3. Pages with no job titles: follow the one link that most likely leads to the openings.
        for st in firm_state.values():
            st["jobs"] = []
            if st["words"] >= firms.THIN_WORDS:
                st["jobs"] = firms.page_jobs(st["employer"], st["html"], st["final_url"], st["frames"])
        follow = []
        for st in firm_state.values():
            if st["words"] >= firms.THIN_WORDS and not st["jobs"]:
                link = firms.follow_link(st["html"], st["final_url"])
                for fh in st["frames"]:
                    link = link or firms.follow_link(fh, st["final_url"])
                if link and not firms.API_PORTALS.search(link):
                    st["follow"] = link
                    follow.append(st)
        if follow and not self.stop():
            self._emit(stage=f"Following {len(follow)} links to openings pages", frac=0.62)
            asyncio.run(self._follow_pass(follow))
        if self.stop():
            return

        # 4. Large employers: search their hiring portal with function words.
        with_portal = [st for st in firm_state.values() if st["ats"]]
        self._emit(stage=f"Searching {len(with_portal)} hiring portals", frac=0.68)
        with cf.ThreadPoolExecutor(4) as ex:
            futs = {ex.submit(self._portal, st): st for st in with_portal}
            for i, f in enumerate(cf.as_completed(futs), 1):
                self._emit(stage=f"Searching hiring portals ({i} of {len(with_portal)})",
                           frac=0.68 + 0.07 * i / max(1, len(with_portal)))
        if self.stop():
            return

        # Firm results, or a reason the firm could not be read.
        firm_jobs: list[Job] = []
        for st in firm_state.values():
            e = st["employer"]
            jobs = st["jobs"] + st.get("portal_jobs", [])
            if st["words"] >= firms.THIN_WORDS or st.get("portal_ok"):
                self.res.stats.firms_read += 1
                if not jobs:
                    self.res.unread.append(Unread(
                        e["name"], e["sector"], st.get("follow") or e["careers_url"],
                        "No job titles found on the page (it may have changed, or list no openings)"))
            else:
                self.res.stats.firms_unread += 1
                self.res.unread.append(Unread(e["name"], e["sector"], e["careers_url"], st["reason"]))
            firm_jobs += jobs
        self._emit(frac=0.76)

        # 5. Keep business roles; settle the level from the title, the card, or the detail page.
        today = date.today().isoformat()
        # Park boards keep old posts with no closing date; older than 90 days is almost always filled.
        stale = (date.today() - timedelta(days=90)).isoformat()
        jobs = []
        for j in park_jobs + firm_jobs:
            if j.closing and j.closing < today:
                continue
            if j.posted and not j.closing and j.posted < stale:
                continue
            fn = classify.classify_function(j.title)
            if not fn:
                continue
            j.function = fn
            j.level = (classify.level_from_title(j.title)
                       or classify.level_from_years(classify.min_years_short(j.title))
                       or classify.level_from_years(classify.min_years_short(j.experience)) or "")
            if not j.detail_link and j.source != FIRM_SOURCE:
                j.detail_link = j.link
            jobs.append(j)
        self.res.stats.park_jobs_seen = len(park_jobs)
        todo = [j for j in jobs if not j.level and j.detail_link][:MAX_DETAILS]
        self._details(todo)
        for j in jobs:
            if not j.level:
                j.level = "Not stated"

        # 6. One row per job.
        seen, final = set(), []
        for j in jobs:
            if j.key in seen:
                continue
            seen.add(j.key)
            final.append(j)
        self.res.jobs = final
        s = self.res.stats
        park_read = sum(v[0] for v in self._park_counts.values())
        park_failed = sum(v[1] for v in self._park_counts.values())
        s.pages_read = s.firms_read + park_read
        s.pages_failed = s.firms_unread + park_failed
        s.jobs_found = sum(1 for j in final if j.level in classify.ENTRY_LEVELS)
        self._emit(stage="Saving", frac=0.99)

    # ------------------------------------------------------------ steps
    def _plain(self, e):
        st = {"employer": e, "html": "", "frames": [], "words": 0, "status": None, "error": "",
              "final_url": e["careers_url"], "ats": [], "reason": ""}
        if self.stop():
            st["reason"] = "Scan stopped"
            return st
        f = net.get(e["careers_url"])
        st["status"], st["error"], st["final_url"] = f.status, f.error, f.final_url
        if f.ok:
            st["html"] = f.text
            st["words"] = word_count(f.text)
        st["ats"] = firms.ats_links(st["html"], st["final_url"]) or firms.ats_links("", e["careers_url"])
        return st

    async def _browser_pass(self, need):
        tp_jobs, tp_err = [], ""
        async with Browser(tabs=4) as b:
            name = b.channel or ""
            if b.ok:
                tp_jobs, read, failed, tp_err = await parks.technopark(
                    b, lambda **k: self._park_progress(**k), self.stop)
                self._park_progress("Technopark", read, failed, len(tp_jobs))
            else:
                tp_err = b.error
                self._park_progress("Technopark", 0, 1, 0)
                self.res.stats.notes.append(b.error)
            done = 0

            async def one(st):
                nonlocal done
                if self.stop():
                    return
                r = await b.read(st["employer"]["careers_url"], wait_ms=3000)
                words = len(r["text"].split())
                if r["html"] and words >= firms.THIN_WORDS:
                    st["html"], st["frames"], st["words"] = r["html"], r["frames"], words
                    st["final_url"] = r.get("final_url") or st["final_url"]
                elif r["html"]:
                    st["reason"] = firms.thin_reason(r["html"])
                else:
                    if st["status"] and st["status"] >= 400:
                        st["reason"] = f"The site refused to show the page (HTTP {st['status']})"
                    else:
                        st["reason"] = r["error"] or st["error"] or "The page could not be opened"
                if r["html"]:
                    extra = firms.ats_links(r["html"], st["final_url"])
                    for fh in r["frames"]:
                        extra += firms.ats_links(fh, st["final_url"])
                    st["ats"] = list(dict.fromkeys(st["ats"] + extra))[:3]
                done += 1
                self._emit(stage=f"Hidden browser: firm pages ({done} of {len(need)})",
                           frac=0.40 + 0.25 * done / max(1, len(need)))

            if b.ok:
                await asyncio.gather(*[one(st) for st in need])
            else:
                for st in need:
                    st["reason"] = st["error"] or (
                        f"The site refused to show the page (HTTP {st['status']})" if st["status"] and st["status"] >= 400
                        else "Very little text on the page, and the hidden browser could not start")
        return tp_jobs, tp_err, name

    async def _follow_pass(self, follow):
        async with Browser(tabs=4) as b:
            if not b.ok:
                return
            done = 0

            async def one(st):
                nonlocal done
                if self.stop():
                    return
                r = await b.read(st["follow"], wait_ms=3000)
                html = r["html"]
                if html:
                    jobs = firms.page_jobs(st["employer"], html, r.get("final_url") or st["follow"], r["frames"])
                    st["jobs"] = jobs
                    extra = firms.ats_links(html, r.get("final_url") or st["follow"])
                    for fh in r["frames"]:
                        extra += firms.ats_links(fh, st["follow"])
                    st["ats"] = list(dict.fromkeys(st["ats"] + extra))[:3]
                done += 1
                self._emit(stage=f"Following links to openings pages ({done} of {len(follow)})",
                           frac=0.62 + 0.06 * done / max(1, len(follow)))

            await asyncio.gather(*[one(st) for st in follow])

    def _portal(self, st):
        for url in st["ats"]:
            if self.stop():
                return
            got = firms.portal_jobs(st["employer"], url, self.stop)
            if got is not None:
                name, jobs = got
                st["portal_ok"] = True
                st.setdefault("portal_jobs", []).extend(jobs)
                log.info("portal %s for %s: %d jobs", name, st["employer"]["name"], len(jobs))
                return

    def _details(self, todo):
        if not todo:
            return
        done = 0

        def one(j):
            f = net.get(j.detail_link, timeout=20)
            text = visible_text(f.text) if f.ok else ""
            return j, text

        thin = []
        with cf.ThreadPoolExecutor(8) as ex:
            for j, text in ex.map(one, todo):
                done += 1
                if self.stop():
                    break
                self._apply_detail(j, text)
                if not j.level and len(text.split()) < 80 and j.source == "Technopark":
                    thin.append(j)
                self._emit(stage=f"Checking experience on job pages ({done} of {len(todo)})",
                           frac=0.77 + 0.18 * done / len(todo))
        if thin and not self.stop():
            asyncio.run(self._details_browser(thin))

    async def _details_browser(self, jobs):
        async with Browser(tabs=4) as b:
            if not b.ok:
                return

            async def one(j):
                r = await b.read(j.detail_link, wait_ms=2500)
                self._apply_detail(j, r["text"])

            await asyncio.gather(*[one(j) for j in jobs])

    def _apply_detail(self, j, text):
        if not text:
            return
        self.res.stats.details_checked += 1
        years, snippet = classify.min_years_from_page(text)
        lvl = classify.level_from_years(years)
        if lvl:
            j.level = lvl
            if not j.experience and snippet:
                j.experience = snippet
        if not (j.posted and j.closing):
            posted, closing = labelled_dates(text[:6000])
            j.posted = j.posted or posted
            j.closing = j.closing or closing
