"""Reference reading code for the CareerPulse desktop app (tested 11 Dec 2026).

Not the app itself: small, working examples of how each source was read.
See DESKTOP_APP_BRIEF.md for the full brief.

    pip install requests beautifulsoup4 playwright
    python3 scan_reference.py clusters   # read the three IT-park portals -> jobs.json
    python3 scan_reference.py firms      # time a plain + hidden-browser pass over all 338 firm pages

On Windows, the hidden browser should use the installed Edge: launch(channel="msedge").
"""
import asyncio, json, re, sys, time, concurrent.futures as cf
from html import unescape
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/131 Safari/537.36"}


def visible_words(html):
    html = re.sub(r"<script.*?</script>|<style.*?</style>", "", html, flags=re.S | re.I)
    return len(unescape(re.sub(r"<[^>]+>", " ", html)).split())


# ---------------------------------------------------------------- IT parks
def infopark():
    """Plain HTTP; page through until a page has no cards (19 pages on 11 Dec)."""
    jobs = []
    for page in range(1, 40):
        html = requests.get(f"https://infopark.in/companies-job?page={page}", headers=UA, timeout=25).text
        cards = BeautifulSoup(html, "html.parser").select("div.job-area")
        if not cards:
            break
        for c in cards:
            title, company = c.select_one("p.comp-name"), c.select_one("p.job-comp-name")
            exp = c.select("ul.job-meta-row li span")
            link = c.select_one("a[href*='details']")
            jobs.append({"src": "Infopark",
                         "title": title.get_text(strip=True) if title else "",
                         "company": company.get_text(strip=True) if company else "",
                         "exp": exp[0].get_text(strip=True) if exp else "",
                         "link": link["href"] if link else ""})
    return jobs


def cyberpark():
    """The careers page refuses automated browsers; its WP Job Manager feed does not."""
    jobs, page = [], 1
    while True:
        r = requests.post("https://cyberparks.in/jm-ajax/get_listings/", headers=UA,
                          data={"per_page": 20, "page": page}, timeout=25).json()
        for li in BeautifulSoup(r.get("html", ""), "html.parser").select("li.job_listing"):
            title, company, link = li.select_one("h3"), li.select_one(".company"), li.select_one("a")
            company = company.get_text(" ", strip=True) if company else ""
            if company.lower().startswith("cyberpark"):
                continue  # Cyberpark's own staff posts
            jobs.append({"src": "Cyberpark", "title": title.get_text(strip=True) if title else "",
                         "company": company, "exp": "", "link": link["href"] if link else ""})
        if page >= int(r.get("max_num_pages") or 1):
            break
        page += 1
    return jobs


async def technopark(channel=None):
    """Loads with JavaScript. 20 cards on first load; the app should also press load-more."""
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel=channel)
        page = await browser.new_page()
        await page.goto("https://technopark.in/job-search", timeout=45000, wait_until="domcontentloaded")
        await page.wait_for_timeout(5000)
        html = await page.content()
        await browser.close()
    jobs = []
    for a in BeautifulSoup(html, "html.parser").select("article.tp-v2"):
        h2, img, link = a.select_one("h2"), a.select_one("img"), a.select_one("a[href*='job-details']")
        if h2:
            jobs.append({"src": "Technopark", "title": h2.get_text(strip=True),
                         "company": img.get("alt", "").replace(" logo", "") if img else "",
                         "exp": "", "link": "https://technopark.in" + link["href"] if link else ""})
    return jobs


# ---------------------------------------------------------------- firm pages
def firm_pages(channel=None):
    employers = [e for s in json.loads((ROOT / "data/sectors.json").read_text())["sectors"] for e in s["employers"]]

    def plain(e):
        try:
            r = requests.get(e["careers_url"], headers=UA, timeout=20)
            return e, r.status_code, visible_words(r.text)
        except Exception as x:
            return e, type(x).__name__, 0

    t = time.time()
    with cf.ThreadPoolExecutor(8) as ex:
        res = list(ex.map(plain, employers))
    print(f"plain pass: {len(res)} pages in {time.time() - t:.0f}s")
    need = [e for e, status, words in res if status != 200 or words < 150]
    print(f"need hidden browser: {len(need)}")

    async def browser_pass():
        from playwright.async_api import async_playwright
        out, sem = [], asyncio.Semaphore(4)
        async with async_playwright() as p:
            browser = await p.chromium.launch(channel=channel)
            ctx = await browser.new_context(ignore_https_errors=True)

            async def one(e):
                async with sem:
                    page = await ctx.new_page()
                    try:
                        await page.goto(e["careers_url"], timeout=30000, wait_until="domcontentloaded")
                        await page.wait_for_timeout(3000)
                        out.append((e["name"], len((await page.inner_text("body")).split())))
                    except Exception:
                        out.append((e["name"], -1))
                    await page.close()

            await asyncio.gather(*[one(e) for e in need])
            await browser.close()
        return out

    t = time.time()
    out = asyncio.run(browser_pass())
    print(f"browser pass: {time.time() - t:.0f}s; readable {sum(w >= 150 for _, w in out)}, "
          f"still thin {sum(0 <= w < 150 for _, w in out)}, failed {sum(w < 0 for _, w in out)}")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "clusters"
    channel = "msedge" if sys.platform == "win32" else None
    if what == "clusters":
        jobs = infopark() + cyberpark() + asyncio.run(technopark(channel))
        Path("jobs.json").write_text(json.dumps(jobs, indent=1, ensure_ascii=False))
        print(f"{len(jobs)} park jobs -> jobs.json  (then: python3 classify.py jobs.json)")
    else:
        firm_pages(channel)
