#!/usr/bin/env python3
"""Merge per-source scan files into the data the website reads.

Reads   data/scan/*.json      (one file per source, written by each scan)
        data/sectors.json     (employer roster, 25+ per niche sector)
        data/clusters.json    (cluster portals)
Writes  data/opportunities.json
        data/scan-log.json

Run from the repository root:  python3 scripts/merge_scan.py
Exits non-zero if any scan file is malformed, so a bad scan never ships.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SCAN_DIR = DATA / "scan"
IST = timezone(timedelta(hours=5, minutes=30))
TYPES = {"job", "internship", "apprenticeship"}
LEVELS = {"fresher", "experienced", "any"}
REQUIRED = ("id", "title", "employer", "source_url", "last_verified")


def today_ist() -> str:
    return datetime.now(IST).date().isoformat()


# ---------- classification helpers (used when a scan leaves a field blank) ----------

def classify_type(title: str) -> str:
    t = title.lower()
    if "apprentice" in t:
        return "apprenticeship"
    if re.search(r"\bintern(s|ship)?\b", t) or "on-the-job training" in t:
        return "internship"
    return "job"


def classify_level(title: str, typ: str) -> str:
    t = title.lower()
    if typ in ("internship", "apprenticeship"):
        return "fresher"
    if re.search(r"trainee|fresher|\bjunior\b|\bjr\.?\b|0-6 months|entry", t):
        return "fresher"
    if re.search(
        r"senior|\bsr\.?\b|\blead\b|manager|\bhead\b|architect|principal|chief|"
        r"specialist|consultant|\d+\s*\+\s*(years|yrs)|\(\s*\d+\s*(-|to)\s*\d+|exp:\s*[1-9]|"
        r"\d+-\d+\s*years|team leader|sme\b",
        t,
    ):
        return "experienced"
    return "any"


FUNCTION_RULES = [
    ("HR & Recruitment", r"\bhr\b|recruit|talent|payroll|learning and development|human resource"),
    ("Finance, Legal & Admin", r"financ|account|legal|\bllb\b|company secretary|compliance|\badmin\b|administration|driver|office assistant|procurement|purchase|credit"),
    ("Sales & Business Development", r"\bsales\b|business development|\bbd[em]?\b|lead generation|\bsdr\b|telecaller|partnership|presales|counsellor|growth officer|dropshipping"),
    ("Marketing & Content", r"marketing|\bseo\b|content|social media|growth|writer|affiliate|brand"),
    ("Product & Analysis", r"business analyst|\bba\b|product manager|product coordinator|market research|\bvoc\b|analyst"),
    ("Design & Media", r"(ui|ux)\b|graphic|video|artist|\bbim\b|modeler|designer"),
    ("Operations & Support", r"operations|support|implement|customer|project specialist|medical coder|process|health and safety|academic|program manager|project manager|release manager"),
]


TECH_TITLE = r"developer|engineer|administrator|devops|architect|\bsap\b|oracle|salesforce|databricks|snowflake"


def classify_function(title: str) -> str:
    t = title.lower()
    if re.search(TECH_TITLE, t):
        return "Engineering & IT"
    for name, pattern in FUNCTION_RULES:
        if re.search(pattern, t):
            # engineering titles that merely mention design/support stay technical
            if name in ("Design & Media", "Operations & Support") and re.search(r"engineer|developer|administrator", t):
                return "Engineering & IT"
            if name == "Product & Analysis" and re.search(r"\bsoc\b|data|security", t):
                return "Engineering & IT"
            return name
    return "Engineering & IT"


# ---------- merge ----------

def load_json(path: Path):
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def normalise(item: dict, src: dict, problems: list[str]) -> dict | None:
    missing = [k for k in REQUIRED if not item.get(k)]
    if missing:
        problems.append(f"{src['source_id']}: item {item.get('id') or item.get('title')!r} missing {missing}")
        return None
    for key in ("source_url", "apply_url"):
        url = item.get(key)
        if url and not re.match(r"^https?://", url):
            problems.append(f"{src['source_id']}: {item['id']} has a non-http {key}")
            return None
    out = dict(item)
    out.setdefault("apply_url", item["source_url"])
    out["type"] = item.get("type") if item.get("type") in TYPES else classify_type(item["title"])
    out["level"] = item.get("level") if item.get("level") in LEVELS else classify_level(item["title"], out["type"])
    out["function"] = item.get("function") or classify_function(item["title"])
    out.setdefault("cluster", src.get("cluster"))
    sectors = item.get("sectors") or ([src["sector"]] if src.get("sector") else [])
    out["sectors"] = sectors
    out.setdefault("source_name", src.get("source_name", src["source_id"]))
    out.setdefault("location", "")
    out.setdefault("posted", None)
    out.setdefault("deadline", None)
    out.setdefault("notes", "")
    for key in ("posted", "deadline", "last_verified"):
        val = out.get(key)
        if val and not re.match(r"^\d{4}-\d{2}-\d{2}$", val):
            problems.append(f"{src['source_id']}: {item['id']} has bad {key} {val!r} (use YYYY-MM-DD)")
            return None
    return out


def main() -> int:
    today = today_ist()
    problems: list[str] = []
    sectors = load_json(DATA / "sectors.json")
    clusters = load_json(DATA / "clusters.json")
    sector_ids = {s["id"] for s in sectors["sectors"]}
    cluster_ids = {c["id"] for c in clusters["clusters"]}

    opportunities: dict[str, dict] = {}
    seen_urls: set[str] = set()
    source_log = []
    expired = 0

    scan_files = sorted(SCAN_DIR.glob("*.json"))
    if not scan_files:
        print("No scan files found in data/scan/", file=sys.stderr)
        return 1

    for path in scan_files:
        try:
            src = load_json(path)
        except json.JSONDecodeError as exc:
            problems.append(f"{path.name}: invalid JSON ({exc})")
            continue
        if "source_id" not in src or "opportunities" not in src:
            problems.append(f"{path.name}: needs source_id and opportunities")
            continue
        if src.get("sector") and src["sector"] not in sector_ids:
            problems.append(f"{path.name}: unknown sector {src['sector']!r}")
        if src.get("cluster") and src["cluster"] not in cluster_ids:
            problems.append(f"{path.name}: unknown cluster {src['cluster']!r}")
        kept = 0
        for raw in src["opportunities"]:
            item = normalise(raw, src, problems)
            if not item:
                continue
            for sid in item["sectors"]:
                if sid not in sector_ids:
                    problems.append(f"{src['source_id']}: {item['id']} unknown sector {sid!r}")
            if item.get("deadline") and item["deadline"] < today:
                expired += 1
                continue
            key = item["apply_url"].rstrip("/") + "#" + item["title"].lower()
            if item["id"] in opportunities or key in seen_urls:
                continue
            seen_urls.add(key)
            opportunities[item["id"]] = item
            kept += 1
        source_log.append({
            "source_id": src["source_id"],
            "kind": src.get("kind", "sector" if src.get("sector") else "cluster"),
            "cluster": src.get("cluster"),
            "sector": src.get("sector"),
            "scanned_at": src.get("scanned_at"),
            "sources_checked": src.get("sources_checked", []),
            "employers_checked": src.get("employers_checked", []),
            "listed": len(src["opportunities"]),
            "live": kept,
            "notes": src.get("notes", []),
        })

    # Careers pages verified during the scan are recorded on the roster.
    roster_index = {(s["id"], e["name"]): e for s in sectors["sectors"] for e in s["employers"]}
    roster_changed = False
    for path in scan_files:
        src = load_json(path)
        for upd in src.get("careers_urls", []):
            emp = roster_index.get((src.get("sector"), upd.get("employer")))
            url = upd.get("url") or ""
            if emp is None:
                problems.append(f"{path.name}: careers_urls names unknown employer {upd.get('employer')!r}")
            elif re.match(r"^https?://", url) and emp.get("careers_url") != url:
                emp["careers_url"] = url
                roster_changed = True

    if problems:
        print("Scan data problems:\n  " + "\n  ".join(problems), file=sys.stderr)
        return 1

    if roster_changed:
        sectors["updated"] = today
        (DATA / "sectors.json").write_text(json.dumps(sectors, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    items = sorted(opportunities.values(), key=lambda o: (o.get("deadline") or "9999", o["title"]))
    now = datetime.now(IST).isoformat(timespec="minutes")

    roster_by_sector = {s["id"]: s for s in sectors["sectors"]}
    sector_cov = []
    for sid, sec in roster_by_sector.items():
        logs = [l for l in source_log if l["sector"] == sid]
        # Count only employers still on the roster, so a roster change can't inflate coverage.
        names = {e["name"] for e in sec["employers"]}
        checked = sorted({e for l in logs for e in l["employers_checked"] if e in names})
        sector_cov.append({
            "sector": sid,
            "name": sec["name"],
            "roster": len(sec["employers"]),
            "checked": len(checked),
            "target": sec.get("target", sectors.get("min_employers_per_sector", 25)),
            "live": sum(1 for o in items if sid in o["sectors"]),
            "last_scanned": max((l["scanned_at"] or "" for l in logs), default=None) or None,
        })

    (DATA / "opportunities.json").write_text(json.dumps({
        "generated_at": now,
        "count": len(items),
        "opportunities": items,
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    (DATA / "scan-log.json").write_text(json.dumps({
        "generated_at": now,
        "live_total": len(items),
        "expired_dropped": expired,
        "sources": source_log,
        "sector_coverage": sector_cov,
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    by_type = {t: sum(1 for o in items if o["type"] == t) for t in sorted(TYPES)}
    print(f"Merged {len(items)} live opportunities {by_type}; dropped {expired} expired.")
    for c in sector_cov:
        flag = "" if c["checked"] >= c["target"] else f"  <-- shortfall ({c['checked']}/{c['target']} checked)"
        print(f"  {c['name']:<36} live={c['live']:<3} checked={c['checked']}{flag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
