# SPDX-License-Identifier: MIT
"""Command line interface for mobile-servicing-guard."""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from datetime import date

from .core import audit, job_row, load_jobs, render_text


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="mobile-servicing-guard",
        description="Offline job-card audit for Bangladesh mobile servicing shops.")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("audit", help="Audit a job-cards CSV")
    p.add_argument("jobs_csv", help="Path to jobs CSV (see examples/jobs.csv)")
    p.add_argument("--as-of", default=date.today().isoformat(),
                   help="Audit date YYYY-MM-DD (default: today)")
    p.add_argument("--format", choices=["text", "json", "csv"], default="text")
    p.add_argument("--lang", choices=["en", "bn"], default="en",
                   help="Language for customer message drafts")
    p.add_argument("--advance-ratio", type=float, default=0.5,
                   help="Minimum advance as a share of estimate when parts are ordered")
    p.add_argument("--long-held-days", type=int, default=30)
    p.add_argument("--strict", action="store_true",
                   help="Exit 1 if any job is flagged")
    args = parser.parse_args(argv)

    with open(args.jobs_csv, encoding="utf-8-sig") as fh:
        jobs = load_jobs(fh.read())
    result = audit(jobs, date.fromisoformat(args.as_of),
                   advance_ratio=args.advance_ratio,
                   long_held_days=args.long_held_days)

    if args.format == "json":
        print(json.dumps({"as_of": result.as_of.isoformat(),
                          "summary": result.summary,
                          "jobs": [job_row(j) for j in result.jobs]},
                         ensure_ascii=False, indent=2))
    elif args.format == "csv":
        rows = [job_row(j) for j in result.jobs]
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()) if rows else ["job_id"])
        writer.writeheader()
        writer.writerows(rows)
        sys.stdout.write(buf.getvalue())
    else:
        sys.stdout.write(render_text(result, lang=args.lang))

    if args.strict and result.summary["flagged_jobs"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
