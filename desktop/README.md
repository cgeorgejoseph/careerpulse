# CareerPulse desktop app (Windows)

The office app described in [`../DESKTOP_APP_BRIEF.md`](../DESKTOP_APP_BRIEF.md). Version 1 lists internships and
fresher roles (up to 2 years' experience) in business functions for PGDM and MBA students.

## Layout

```
careerpulse/        the app (Python package)
  parks.py          Infopark (plain HTTP), Cyberpark (listing feed), Technopark (hidden browser, load more)
  firms.py          338 firm pages: job titles from links and headings; portal search (Workday, Oracle,
                    Greenhouse, Lever, SmartRecruiters) with function words for large employers
  browser.py        Playwright driving the installed Microsoft Edge (channel "msedge"), 4 tabs
  classify.py       business-function and level rules (from reference/classify.py, tightened)
  scanner.py        one full scan, with progress
  store.py          SQLite in %LOCALAPPDATA%\CareerPulse (last 10 scans, "New" marker, settings)
  export.py         Excel export
  gui.py            the window (PySide6)
tests/              unit tests (pytest)
installer/          Inno Setup script, icon, release notes
tools/ci_notes.py   scan report for the build
reference/          tested reference code from 11 Dec 2026
```

The roster is read from `../data/sectors.json` and bundled into the app at build time.

## Build

GitHub Actions (`.github/workflows/desktop-build.yml`, `windows-latest`) runs the tests, builds `CareerPulse.exe`
with PyInstaller, checks that the window opens, runs a full scan with the built app, builds the per-user Inno Setup
installer and checks that it installs. Pushing a tag `desktop-vX.Y.Z` (matching `__version__` in
`careerpulse/__init__.py`) publishes the installer as a GitHub Release.

Run from source: `pip install -r requirements.txt`, then `python -m careerpulse` in this folder.
A scan without the window: `python -m careerpulse --selftest OUTDIR [--firms N]`.
