# abm-ads-audience-prep

Account-based ads only work if the audience really is the accounts you meant: no duplicates, no customers, no competitors, no
company that already has an open deal. This Python CLI does the list work before you upload a company list to an ads platform,
and reads the account-level results back afterwards. Python 3.8+, standard library only.

**`prep`** reads your target-account CSV, normalises each company to a domain (`https://www.Acme.com/about`, `jane@acme.com` and
`ACME.COM` all become `acme.com`), drops duplicates (matching on domain, then on company name with legal suffixes such as Inc or
Ltd ignored), applies as many exclusion files as you give it (customers, competitors, open deals...), and writes a clean audience
CSV. It prints how many accounts each exclusion file removed so the numbers can be checked.

**`engaged`** joins an account-level engagement export (company plus `impressions` and `clicks` columns) to the target list and
prints three things: the **warm target accounts** to hand to sales or outreach (ranked by clicks), the companies in the report
that are **not on your target list** (spend that went outside the list), and the **target accounts with no row** in the report
(never reached).

How this fits a paid media program that starts from the account list, keeps customers and open deals out and passes engaged
accounts to sales: [paid media for B2B teams](https://www.onegtmlab.dev/services/paid-media).

## Use

```bash
python -m ads_audience_prep prep accounts.csv \
  --exclude customers.csv --exclude competitors.csv --exclude open_deals.csv \
  --out audience.csv --min-size 300
python -m ads_audience_prep engaged audience.csv engagement_export.csv --min-clicks 1 --out warm.csv
```

Column names are detected from common headers (`company`, `company_name`, `account`, `name`; `domain`, `website`, `url`,
`email_domain`; `linkedin_company_url`). Use `--name-col`, `--domain-col` and `--linkedin-col` to point at yours. The output
columns are `company_name, website, linkedin_company_url`: map them to the template of the platform you upload to, and read its
current matching and minimum-size rules, which this tool does not know. `--min-size` is yours to set; there is no built-in
number. Exit codes: 0 ok, 1 audience below `--min-size`, 2 bad input.

Matching is deliberately simple and conservative: a company name that is only similar is not treated as the same company. Review
the exclusion counts and a sample of the output; a list that matters deserves a human look before spend.

## Test

```bash
python -m unittest discover -s tests -v
```

MIT licensed.
