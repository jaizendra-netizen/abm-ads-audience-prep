import argparse
import csv
import sys

from . import __version__
from .core import prep, write_audience, engaged


def cmd_prep(a):
    rows, s = prep(a.accounts, a.exclude or [], a.name_col, a.domain_col, a.linkedin_col)
    print(f"input {s['input']}, no company identifier {s['no_identifier']}, duplicates {s['duplicate']}")
    for label, n in sorted(s["excluded"].items()):
        print(f"  excluded by {label}: {n}")
    print(f"audience: {s['output']} accounts")
    if a.out:
        write_audience(rows, a.out)
        print(f"written to {a.out}")
    if a.min_size and s["output"] < a.min_size:
        print(f"WARNING: audience of {s['output']} is below --min-size {a.min_size}; check your platform's minimum before uploading", file=sys.stderr)
        return 1
    return 0


def cmd_engaged(a):
    warm, off, unreached = engaged(a.audience, a.report, a.min_clicks, a.min_impressions)
    print(f"warm target accounts (clicks >= {a.min_clicks}, impressions >= {a.min_impressions}): {len(warm)}")
    for w in warm:
        print(f"  {w['account']}: {w['clicks']} clicks, {w['impressions']} impressions")
    print(f"accounts in the report that are NOT on the target list: {len(off)}")
    print(f"target accounts with no impressions row: {len(unreached)}")
    if a.out:
        with open(a.out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["account", "impressions", "clicks"])
            w.writeheader()
            w.writerows(warm)
        print(f"warm accounts written to {a.out}")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="ads-audience-prep", description="Clean a target-account list for an ads audience and find warm accounts in an engagement export.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)
    pr = sub.add_parser("prep", help="normalise, dedupe and apply exclusion lists")
    pr.add_argument("accounts")
    pr.add_argument("--exclude", action="append", metavar="CSV", help="customers, competitors, open deals... (repeatable)")
    pr.add_argument("--out")
    pr.add_argument("--min-size", type=int, help="exit 1 with a warning when the audience is smaller")
    pr.add_argument("--name-col"); pr.add_argument("--domain-col"); pr.add_argument("--linkedin-col")
    pr.set_defaults(fn=cmd_prep)
    en = sub.add_parser("engaged", help="join an account-level engagement export to the target list")
    en.add_argument("audience"); en.add_argument("report")
    en.add_argument("--min-clicks", type=int, default=1)
    en.add_argument("--min-impressions", type=int, default=0)
    en.add_argument("--out")
    en.set_defaults(fn=cmd_engaged)
    a = p.parse_args(argv)
    try:
        return a.fn(a)
    except (ValueError, OSError) as e:
        print("error:", e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
