"""Prepare a target-account list for an ads audience and read account-level engagement back."""
import csv
import re

NAME_ALIASES = ("company_name", "company", "account", "account_name", "name", "organization")
DOMAIN_ALIASES = ("domain", "website", "company_website", "url", "company_domain", "email_domain")
LINKEDIN_ALIASES = ("linkedin_company_url", "linkedin_url", "linkedin", "company_linkedin")
SUFFIXES = {"inc", "llc", "ltd", "limited", "corp", "corporation", "co", "gmbh", "plc", "pte", "sa", "bv", "ag", "pvt", "private"}


def norm_domain(v):
    """acme.com from https://www.Acme.com/path, jane@acme.com or ACME.COM."""
    v = (v or "").strip().lower()
    if "@" in v:
        v = v.rsplit("@", 1)[1]
    v = re.sub(r"^[a-z][a-z0-9+.-]*://", "", v)
    v = re.sub(r"^www\.", "", v)
    v = re.split(r"[/?#:\s]", v, maxsplit=1)[0]
    return v if "." in v else ""


def norm_name(v):
    words = re.findall(r"[a-z0-9]+", (v or "").lower())
    while words and words[-1] in SUFFIXES:
        words.pop()
    return " ".join(words)


def pick(header, aliases, override=None):
    low = {h.strip().lower(): h for h in header}
    if override:
        if override.lower() not in low:
            raise ValueError(f"column {override!r} not found; have {list(header)}")
        return low[override.lower()]
    for a in aliases:
        if a in low:
            return low[a]
    return None


def read_rows(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rd = csv.DictReader(f)
        if not rd.fieldnames:
            raise ValueError(f"{path} has no header row")
        return rd.fieldnames, list(rd)


def keys_of(row, name_col, dom_col):
    ks = set()
    d = norm_domain(row.get(dom_col, "")) if dom_col else ""
    n = norm_name(row.get(name_col, "")) if name_col else ""
    if d:
        ks.add("d:" + d)
    if n:
        ks.add("n:" + n)
    return ks


def load_exclusions(paths):
    """{key: source_label}. Each file is matched on domain and, failing that, name."""
    ex = {}
    for p in paths:
        header, rows = read_rows(p)
        nc, dc = pick(header, NAME_ALIASES), pick(header, DOMAIN_ALIASES)
        if not nc and not dc:
            raise ValueError(f"{p}: needs a company name or domain column")
        label = p.rsplit("/", 1)[-1]
        for r in rows:
            for k in keys_of(r, nc, dc):
                ex.setdefault(k, label)
    return ex


def prep(accounts, exclusion_files=(), name_col=None, domain_col=None, linkedin_col=None):
    header, rows = read_rows(accounts)
    nc, dc, lc = pick(header, NAME_ALIASES, name_col), pick(header, DOMAIN_ALIASES, domain_col), pick(header, LINKEDIN_ALIASES, linkedin_col)
    if not nc and not dc:
        raise ValueError("accounts file needs a company name or a domain column (use --name-col / --domain-col)")
    ex = load_exclusions(exclusion_files)
    kept, seen = [], set()
    stats = {"input": len(rows), "no_identifier": 0, "duplicate": 0, "excluded": {}}
    for r in rows:
        ks = keys_of(r, nc, dc)
        if not ks:
            stats["no_identifier"] += 1
            continue
        hit = next((ex[k] for k in sorted(ks) if k in ex), None)
        if hit:
            stats["excluded"][hit] = stats["excluded"].get(hit, 0) + 1
            continue
        dom = norm_domain(r.get(dc, "")) if dc else ""
        ident = ("d:" + dom) if dom else sorted(ks)[0]
        if ident in seen or any(k in seen for k in ks):
            stats["duplicate"] += 1
            continue
        seen |= ks
        kept.append({
            "company_name": (r.get(nc) or "").strip() if nc else "",
            "website": dom,
            "linkedin_company_url": (r.get(lc) or "").strip() if lc else "",
        })
    stats["output"] = len(kept)
    return kept, stats


def write_audience(rows, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["company_name", "website", "linkedin_company_url"])
        w.writeheader()
        w.writerows(rows)


def num(v):
    try:
        return float(str(v).replace(",", "").strip() or 0)
    except ValueError:
        return 0.0


def engaged(audience_path, report_path, min_clicks=1, min_impressions=0, name_col=None, domain_col=None):
    """Join an account-level engagement export to the target list.

    Returns (warm, off_target, unreached). Columns used in the report: impressions, clicks (case-insensitive).
    """
    ah, arows = read_rows(audience_path)
    anc, adc = pick(ah, NAME_ALIASES), pick(ah, DOMAIN_ALIASES)
    rh, rrows = read_rows(report_path)
    rnc, rdc = pick(rh, NAME_ALIASES, name_col), pick(rh, DOMAIN_ALIASES, domain_col)
    imp, clk = pick(rh, ("impressions",)), pick(rh, ("clicks",))
    if not imp or not clk:
        raise ValueError("report needs 'impressions' and 'clicks' columns")
    if not rnc and not rdc:
        raise ValueError("report needs a company name or domain column")
    target = {}
    for r in arows:
        for k in keys_of(r, anc, adc):
            target[k] = (r.get(anc) or r.get(adc) or "").strip()
    warm, off, reached = [], [], set()
    for r in rrows:
        ks = keys_of(r, rnc, rdc)
        i, c = num(r.get(imp)), num(r.get(clk))
        label = (r.get(rnc) or r.get(rdc) or "").strip()
        match = next((k for k in sorted(ks) if k in target), None)
        if match is None:
            off.append({"account": label, "impressions": int(i), "clicks": int(c)})
            continue
        reached.add(target[match])
        if c >= min_clicks and i >= min_impressions:
            warm.append({"account": label, "impressions": int(i), "clicks": int(c)})
    warm.sort(key=lambda x: (-x["clicks"], -x["impressions"], x["account"]))
    unreached = sorted({v for v in target.values() if v and v not in reached})
    return warm, off, unreached
