"""Start the window, or run a scan without a window for testing (--selftest OUTDIR)."""
import argparse
import json
import logging
import logging.handlers
import sys
import time
from pathlib import Path

from . import __version__
from .paths import log_dir


def setup_logging():
    handler = logging.handlers.RotatingFileHandler(log_dir() / "careerpulse.log", maxBytes=2_000_000,
                                                   backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    if sys.stderr:
        root.addHandler(logging.StreamHandler())
    logging.getLogger("careerpulse").info("CareerPulse %s starting", __version__)


def selftest(outdir: Path, firm_limit=None):
    """Full scan without the window; writes summary.json, jobs.json, unread.json and an Excel file."""
    from .classify import ENTRY_LEVELS
    from .export import export_xlsx
    from .scanner import Scanner
    from .store import Store

    outdir.mkdir(parents=True, exist_ok=True)
    stages = []
    last = [0.0]

    def prog(d):
        if time.time() - last[0] > 5:
            last[0] = time.time()
            stages.append(d)

    res = Scanner(on_progress=prog, firm_limit=firm_limit).run()
    store = Store()
    sid = store.save_scan(res)
    jobs = store.jobs(sid)
    entry = [j for j in jobs if j.level in ENTRY_LEVELS]
    export_xlsx(outdir / "export-test.xlsx", entry, store.unread(sid), "selftest")
    by = lambda key, items: {k: sum(1 for j in items if getattr(j, key) == k)
                             for k in sorted({getattr(j, key) for j in items})}
    unread = store.unread(sid)
    reasons = {}
    for u in unread:
        reasons[u.reason] = reasons.get(u.reason, 0) + 1
    summary = {
        "version": __version__, "seconds": round(res.stats.seconds), "stats": res.stats.__dict__,
        "entry_jobs": len(entry), "all_business_jobs": len(jobs),
        "entry_by_source": by("source", entry), "entry_by_function": by("function", entry),
        "entry_by_level": by("level", entry), "unread_count": len(unread), "unread_reasons": reasons,
        "progress_samples": stages[-5:],
    }
    (outdir / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    (outdir / "jobs.json").write_text(json.dumps([j.as_dict() for j in jobs], indent=1, ensure_ascii=False),
                                      encoding="utf-8")
    (outdir / "unread.json").write_text(json.dumps([u.__dict__ for u in unread], indent=1, ensure_ascii=False),
                                        encoding="utf-8")
    store.close()
    return summary


def main(argv=None):
    ap = argparse.ArgumentParser(prog="CareerPulse")
    ap.add_argument("--selftest", metavar="OUTDIR")
    ap.add_argument("--firms", type=int, default=None, help="selftest: only the first N firms")
    args, _ = ap.parse_known_args(argv)
    setup_logging()
    if args.selftest:
        selftest(Path(args.selftest), args.firms)
        return 0
    from .gui import run_gui

    return run_gui()
