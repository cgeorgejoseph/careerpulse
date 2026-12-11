# CareerPulse

**Opportunities beyond the usual job portals.** Free, no-login discovery of live jobs, internships and apprenticeships from Kerala's IT clusters and twelve specialist sectors, with every listing linked to its official source.

Live site: https://cgeorgejoseph.github.io/careerpulse/

## What it covers

| Engine | Coverage |
|---|---|
| **Clusters** (where to work) | Only the three IT parks whose shared job portals can be read: Infopark (Kochi · Koratty · Cherthala), Technopark and Cyberpark. Parks without a shared job board (SmartCity Kochi, CSEZ, KINFRA, KSUM, Digital Science Park, UL Cyberpark) are left out |
| **Specialist sectors** (what industry) | Defence, aerospace, space, maritime, semiconductors, renewables, rail & metro, EV & batteries, biotech & pharma, logistics, global capability centres, robotics — plus nine Cluster D sectors (incubators, VC and angel networks, social enterprises, digital and creative, EdTech, sustainability and ESG, family business, tourism, hospitality); 338 employers in total, 7 to 25 per sector, each with a working careers page, no government employers |

## How it stays current

A scheduled Claude task runs [`SCAN_PROTOCOL.md`](SCAN_PROTOCOL.md) every morning: it reads the cluster portals and each sector's employer careers pages, writes `data/scan/*.json`, runs `scripts/merge_scan.py` (validation, expiry, de-duplication) and pushes. GitHub Pages republishes within a minute or two. The [coverage page](https://cgeorgejoseph.github.io/careerpulse/#/coverage) shows exactly what the last scan checked, including shortfalls.

## Files

```
index.html              single-page site (no build step)
assets/style.css
assets/app.js
data/opportunities.json merged, live listings (generated)
data/scan-log.json      what the last scan checked (generated)
data/clusters.json      cluster portals
data/sectors.json       338-employer roster (listing, base, Kerala presence)
data/scan/*.json        raw per-source scan results
scripts/merge_scan.py   merge + validate
```

Run locally: `python3 -m http.server` in this folder, then open http://localhost:8000.

## Ground rules

Official sources only · no fabricated listings · expired listings removed automatically · no fees, no ads, no registration.
