# CareerPulse daily scan protocol

The site is static. A scheduled Claude task runs this protocol every morning (about 7:40 AM IST), rewrites the files in `data/scan/`, merges them with `scripts/merge_scan.py`, and pushes to `main`. GitHub Pages republishes automatically.

## Ground rules

1. **Official sources only.** List an opening only if it is visible on an official source: a park portal, the employer's own careers page, or the employer's official notification PDF. Job aggregators and "sarkari" sites may be used to *discover* a notice, never as the only proof. If an opening can't be confirmed on an official page but two or more independent reputable reports agree on title, employer and last date, it may be listed with `source_url` set to the employer's official site and `notes` starting "Confirm on the official site:".
2. **Never invent data.** Leave a field out rather than guess it.
3. **Dates** are `YYYY-MM-DD`. Skip anything whose last date is before today (IST).
4. **"Checked" means loaded.** An employer goes into `employers_checked` only if its careers or recruitment page (or a search restricted to its official domain) was actually read in this run.
5. **Report shortfalls.** If fewer than 25 employers in a sector were checked, say so in `notes`. The site shows coverage publicly.
6. **Prioritise students.** Internships, apprenticeships, graduate/trainee programmes and entry-level roles come first. Record at most 10 openings per employer.

## Steps

0. `git pull --rebase` in the repository.
1. **Clusters**
   - **Infopark:** read `https://infopark.in/companies-job` (the old /companies/job-search address now gives page not found), then `https://infopark.in/companies-job?page=2`, `?page=3`, … Stop after the first page where every listing's last date is before today, or at page 25. For each listing record title, company, posted date, last date and the detail URL `https://infopark.in/company-jobs/details/<company_id>/<job_id>`. Use `id = "infopark-<job_id>"`, `location = "Infopark, Kerala"` unless the title names another place. Overwrite `data/scan/infopark.json`.
   - **Technopark** (`https://technopark.in/job-search`): the list loads with JavaScript, so read it in a browser and record each posting (title, company, posted and closing dates, detail link). Overwrite `data/scan/technopark.json`.
   - **Cyberpark** (`https://cyberparks.in/careers`): the page refuses automated browsers, so read its job list from the site's listing feed: POST `https://cyberparks.in/jm-ajax/get_listings/` with `per_page=20&page=1`, then page 2 and so on up to `max_num_pages`. Skip Cyberpark's own staff posts (such as CEO vacancies). Overwrite `data/scan/cyberpark.json`.
   - Only these three parks are scanned. Parks without a shared job board (SmartCity Kochi, CSEZ, KINFRA, KSUM, Digital Science Park, UL Cyberpark) were dropped on 11 Dec 2026.
2. **Sectors** — there are 21 sectors in `data/sectors.json` with 338 employers in all (7 to 25 per sector), each with a verified `careers_url`; no government employers, listed firms first. Start **one subagent per sector, in parallel**, and give each this brief:
   > You are scanning the *<sector name>* sector for CareerPulse. For each employer in this roster (attached), open its official careers or recruitment page (use `careers_url` when present; otherwise find it from the official website) and list current openings that you can see on that official page, entry-level first, up to 10 per employer. Follow the ground rules in SCAN_PROTOCOL.md. Return JSON in the scan-file schema with `employers_checked`, `sources_checked`, `opportunities`, `careers_urls` (careers pages you verified) and `notes`.
   Write each result to `data/scan/sector-<sector_id>.json`, overwriting the previous file. If an applicant-tracking page (Workday, SuccessFactors, Greenhouse, Lever, Taleo…) doesn't render, try a search restricted to that employer's official domain; if that also fails, mark the source `js-only` and still count the employer only if something official was read.
3. Run `python3 scripts/merge_scan.py`. It validates every scan file, drops expired listings, rebuilds `data/opportunities.json` and `data/scan-log.json`, and records verified careers pages on the roster. If it reports problems, fix the scan file(s) and run it again. **Never push while it fails.**
4. Commit and push:
   `git add data && git commit -m "Daily scan YYYY-MM-DD: <live> live, <interns> internships, <checked>/<roster> employers checked"` then `git push` (on rejection: `git pull --rebase`, re-run the merge, push again).
5. Finish with a five-line summary: live total, internships/apprenticeships, new since the previous scan, employers checked per sector (flag any below 25), and sources that failed.

## Scan-file schema (`data/scan/*.json`)

```json
{
  "source_id": "sector-space",            // or "infopark", "technopark", "cyberpark"
  "kind": "sector",                       // "cluster" or "sector"
  "sector": "space",                      // for sector files; use "cluster": "<id>" for cluster files
  "source_name": "Official career pages",
  "scanned_at": "2026-12-04T07:55+05:30",
  "employers_checked": ["ISRO", "Skyroot Aerospace"],
  "sources_checked": [
    {"name": "ISRO careers", "url": "https://www.isro.gov.in/Careers.html", "status": "ok", "openings_found": 1}
  ],
  "careers_urls": [{"employer": "Skyroot Aerospace", "url": "https://skyroot.in/careers"}],
  "notes": ["Agnikul careers page did not load"],
  "opportunities": [
    {
      "id": "isro-ursc-05-2026-ta",       // stable, unique, lowercase
      "title": "Technical Assistant (Electronics)",
      "employer": "ISRO",                 // must match the roster name for sector files
      "type": "job",                      // job | internship | apprenticeship (optional: inferred from title)
      "level": "fresher",                 // fresher | experienced | any (optional: inferred)
      "function": "Engineering & IT",     // optional: inferred
      "sectors": ["space"],               // optional; defaults to the file's sector
      "location": "Bengaluru",
      "posted": "2026-12-01",
      "deadline": "2026-12-21",
      "qualification": "Diploma in Electronics",
      "stipend": "",
      "notes": "",
      "source_url": "https://…official notice…",
      "apply_url": "https://…official apply page…",
      "last_verified": "2026-12-04"
    }
  ]
}
```

`status` values: `ok`, `no-openings`, `js-only`, `unreachable`.
