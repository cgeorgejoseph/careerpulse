"""Print a short scan report as GitHub Actions notices (readable in the run's annotations)."""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
out = Path(sys.argv[1])
s = json.loads((out / "summary.json").read_text(encoding="utf-8"))
jobs = json.loads((out / "jobs.json").read_text(encoding="utf-8"))
unread = json.loads((out / "unread.json").read_text(encoding="utf-8"))


def notice(title, text):
    text = text.replace("%", "%25").replace("\r", "").replace("\n", "%0A")
    print(f"::notice title={title}::{text[:3800]}")


st = s["stats"]
notice("Scan summary", json.dumps({k: s[k] for k in ("seconds", "entry_jobs", "all_business_jobs",
                                                      "entry_by_source", "entry_by_level", "unread_count")}
                                  | {"pages_read": st["pages_read"], "pages_failed": st["pages_failed"],
                                     "firms_read": st["firms_read"], "park_jobs_seen": st["park_jobs_seen"],
                                     "details_checked": st["details_checked"], "browser": st["browser"],
                                     "notes": st["notes"]}))
notice("Unread reasons", json.dumps(s["unread_reasons"]))
entry = [j for j in jobs if j["level"] != "Experienced"]
for src in ("Infopark", "Technopark", "Cyberpark", "Firm pages"):
    rows = [f"{j['title']} | {j['company']} | {j['function'][:12]} | {j['level']} | {j['experience'][:40]} | "
            f"{j['posted']} | {j['closing']}" for j in entry if j["source"] == src]
    notice(f"Sample {src} ({len(rows)})", "\n".join(rows[:45]))
exp = [f"{j['title']} | {j['company']} | {j['experience'][:40]}" for j in jobs if j["level"] == "Experienced"]
notice(f"Experienced, hidden ({len(exp)})", "\n".join(exp[:40]))
notice("Unread sample", "\n".join(f"{u['name']} | {u['reason'][:30]} | {u['link']}" for u in unread[:70]))
firm_counts = {}
for j in entry:
    if j["source"] == "Firm pages":
        firm_counts[j["company"]] = firm_counts.get(j["company"], 0) + 1
top = sorted(firm_counts.items(), key=lambda x: -x[1])[:25]
ns = [f"{j['source'][:4]} | {j['title']} | {j['link']}" for j in entry if j["level"] == "Not stated"]
notice("Firms with most rows; Not stated sample", json.dumps(top) + "\n---\n" + "\n".join(ns[:35]))
