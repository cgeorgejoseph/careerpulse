# CareerPulse desktop app — build brief (v1)

Written 11 Dec 2026. Everything measured below was measured on that day.

## Goal

A Windows desktop app, installed from a single installer (.exe), used at the office at Rajagiri Business School. The user opens it, presses **Scan**, waits a few minutes, and gets a list of current openings suitable for **PGDM and MBA students**, drawn from a fixed list of employers and IT-park job portals.

- No website, no server, no login. The scan runs entirely on the user's laptop.
- No Claude or other AI calls in v1. A scan must cost nothing to run.
- Do not change the existing website files (`index.html`, `assets/`, `data/opportunities.json`) and do not restart the daily website scan. Put all new code under `desktop/`.

## What to scan

| Source | Where it is defined | How many |
|---|---|---|
| Firm job pages | `data/sectors.json`: 21 sectors, each employer has `name`, `url`, `careers_url`, `type`, `listing`, `base`, `kerala` | 338 firms, every one with a `careers_url` that was checked to load |
| IT-park job portals | `data/clusters.json` | 3: Infopark (one portal for Kochi, Thrissur and Cherthala), Technopark, Cyberpark |

Government employers have been removed on purpose; do not add any. Parks without a shared job board (SmartCity Kochi, CSEZ, KINFRA, KSUM, Digital Science Park, UL Cyberpark) are left out on purpose.

## How to read each source (tested)

Working reference code for all of this is in `desktop/reference/scan_reference.py`.

**Firm job pages**
1. Plain HTTP GET first: browser User-Agent, 20 s timeout, 8 at a time. On 11 Dec, 322 of 338 answered in about 64 seconds in total; 16 refused.
2. Of those, 53 had under 150 words of visible text (the openings load with JavaScript). For these and the 16 refusals (69 pages), load the page in a hidden browser: Playwright driving the Microsoft Edge that is already on Windows (`channel="msedge"`, so no bundled Chromium), 4 tabs at a time, wait about 3 s after the page loads. That took about 2 minutes and made 28 of them readable.
3. About 40 pages still show very little text (openings in an iframe, on a separate hiring portal, or "email your CV"). Do not guess for these. List them in a "Couldn't read" panel with the link and the reason. Fixing them one by one is later work.
4. From a readable page, pull job titles from the listing's links and headings. If no titles can be found, show the firm as "page changed since last scan" with the link.
5. **Large employers** (the global capability centres and big listed firms whose portals have hundreds of openings, mostly engineering): the first page will not show business roles. Use the portal's own search with function words (finance, accounts, HR, talent, marketing, sales, business development, operations, supply chain, analyst, intern, graduate, trainee) and filter the results.

**Infopark** (plain HTTP works)
- `https://infopark.in/companies-job?page=N`, N = 1, 2, … until a page has no job cards (19 pages, 382 jobs on 11 Dec). The old address `/companies/job-search` now gives page not found.
- Card: `div.job-area`; title `p.comp-name`; company `p.job-comp-name`; experience, when shown, in `ul.job-meta-row li span`; each card links to its detail page.

**Technopark** (needs the hidden browser)
- `https://technopark.in/job-search`. Cards are `article.tp-v2`; title in `h2`; company is the logo image's `alt` text minus " logo"; detail link `/job-details/<id>`.
- 20 jobs show on first load, with a load-more control. Keep loading until there is no more, or until posting dates are older than 30 days.

**Cyberpark** (the page refuses automated browsers; use its listing feed)
- POST `https://cyberparks.in/jm-ajax/get_listings/` with `per_page=20&page=N`, N = 1 up to the returned `max_num_pages`. The reply is JSON whose `html` holds `li.job_listing` items: title in `h3`, company in `.company`.
- Skip Cyberpark's own staff posts (company "Cyberpark Kozhikode", such as CEO vacancies). 38 jobs on 11 Dec.

## Filter (v1)

Reference rules are in `desktop/reference/classify.py`.

1. **Function.** Keep only: sales and business development, marketing, finance and accounts, HR, operations and supply chain, strategy and consulting. On 11 Dec this kept 156 of 440 park jobs, with about 8 wrong picks such as "Backend Engineer – Billing & Account Management" and "BIM Coordinator". Tighten it so that engineering, developer and other technical titles are always dropped.
2. **Level.** Keep internships, trainee and fresher roles, and roles asking for at most 2 years' experience. Drop manager, lead, head, senior and roles asking for 3 or more years. When the title does not settle it (60 of 150 on 11 Dec, for example "Business Development Executive"), open the posting's detail page and read the experience it asks for.
3. **Experienced roles** are wanted later: keep the rule behind a setting that is off by default.

## The app

- One window: a **Scan** button and a progress bar with counts (pages read, pages failed, jobs found).
- Results table: job title, company, sector or park, function, level, posted and closing dates when known, and a link that opens in the default browser. Filters for function, sector and source, and a search box.
- A **New** marker on jobs not seen in the previous scan. The first scan only records what is there.
- **Export to Excel** (.xlsx).
- A **Couldn't read** panel: firm, link, reason.
- Store results and the last scan locally (SQLite in `%LOCALAPPDATA%\CareerPulse`).
- Target: a full scan in under 10 minutes on office internet. On 11 Dec the reading itself took about 3 minutes from a cloud server.

## Packaging

- Python 3.12, PySide6 or Tkinter for the window, requests and BeautifulSoup for plain pages, Playwright with the installed Edge for the hidden browser, openpyxl for Excel.
- Build the .exe with PyInstaller on GitHub Actions (`windows-latest`), wrap it in a per-user installer (Inno Setup, no admin rights needed), and publish it as a GitHub Release asset.
- The app will not be code-signed, so Windows will show "Windows protected your PC". Tell the user to click More info, then Run anyway.

## Done when (v1)

- It installs on Windows 10 or 11 without admin rights and opens.
- Scan finishes, reporting pages read, pages failed and time taken.
- Results include the three parks' entry-level business roles, plus firm-page openings where they can be read.
- Excel export works, and a second scan marks new jobs.

## Ground rules

- Never ask the user for a GitHub password or access token in chat. Use the GitHub connection the user sets up.
- The user tests at the office and sends feedback in batches. Keep each round small.
