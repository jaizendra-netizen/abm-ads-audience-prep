import csv, os, tempfile, unittest
from ads_audience_prep.core import norm_domain, norm_name, prep, engaged, write_audience
from ads_audience_prep.__main__ import main

EX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "examples")
p = lambda n: os.path.join(EX, n)


class NormTests(unittest.TestCase):
    def test_domain(self):
        self.assertEqual(norm_domain("https://www.Acme.com/path?x=1"), "acme.com")
        self.assertEqual(norm_domain("jane@Acme.com"), "acme.com")
        self.assertEqual(norm_domain("acme.com:8080"), "acme.com")
        self.assertEqual(norm_domain("not a domain"), "")
        self.assertEqual(norm_domain(""), "")

    def test_name_drops_legal_suffix(self):
        self.assertEqual(norm_name("Northwind Example, Inc."), "northwind example")
        self.assertEqual(norm_name("Tailspin Example Co"), "tailspin example")


class PrepTests(unittest.TestCase):
    def run_prep(self):
        return prep(p("accounts.csv"), [p("customers.csv"), p("competitors.csv"), p("open_deals.csv")])

    def test_counts(self):
        rows, s = self.run_prep()
        self.assertEqual(s["input"], 7)
        self.assertEqual(s["no_identifier"], 1)   # the blank line
        self.assertEqual(s["duplicate"], 1)       # Northwind twice, once with Inc.
        self.assertEqual(s["excluded"], {"customers.csv": 1, "competitors.csv": 1, "open_deals.csv": 1})
        self.assertEqual([r["website"] for r in rows], ["northwind.example", "fabrikam.example"])

    def test_first_row_keeps_linkedin_url(self):
        rows, _ = self.run_prep()
        self.assertTrue(rows[0]["linkedin_company_url"].endswith("/northwind-example"))

    def test_name_only_exclusion_matches_when_domain_missing_in_file(self):
        rows, _ = self.run_prep()
        self.assertNotIn("tailspin.example", [r["website"] for r in rows])

    def test_missing_columns_error(self):
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as f:
            f.write("foo,bar\n1,2\n")
        with self.assertRaises(ValueError):
            prep(f.name)
        os.unlink(f.name)

    def test_override_column(self):
        with self.assertRaises(ValueError):
            prep(p("accounts.csv"), name_col="nope")

    def test_write_audience_roundtrip(self):
        rows, _ = self.run_prep()
        out = os.path.join(tempfile.mkdtemp(), "a.csv")
        write_audience(rows, out)
        back = list(csv.DictReader(open(out)))
        self.assertEqual(len(back), 2)
        self.assertEqual(list(back[0]), ["company_name", "website", "linkedin_company_url"])


class EngagedTests(unittest.TestCase):
    def setUp(self):
        a = os.path.join(tempfile.mkdtemp(), "aud.csv")
        rows, _ = prep(p("accounts.csv"), [p("customers.csv"), p("competitors.csv"), p("open_deals.csv")])
        write_audience(rows, a)
        self.aud = a

    def test_warm_off_target_unreached(self):
        warm, off, unreached = engaged(self.aud, p("report.csv"))
        self.assertEqual([w["account"] for w in warm], ["Northwind Example"])
        self.assertEqual(warm[0]["impressions"], 1200)  # thousands separator parsed
        self.assertEqual({o["account"] for o in off}, {"Wingtip Example", "Random Other Co"})  # excluded + unknown
        self.assertEqual(unreached, [])

    def test_thresholds(self):
        warm, _, _ = engaged(self.aud, p("report.csv"), min_clicks=0, min_impressions=1000)
        self.assertEqual([w["account"] for w in warm], ["Northwind Example"])
        warm, _, _ = engaged(self.aud, p("report.csv"), min_clicks=0)
        self.assertEqual(len(warm), 2)

    def test_report_needs_columns(self):
        bad = os.path.join(tempfile.mkdtemp(), "r.csv")
        open(bad, "w").write("Company,Spend\nX,1\n")
        with self.assertRaises(ValueError):
            engaged(self.aud, bad)


class CliTests(unittest.TestCase):
    def test_cli(self):
        out = os.path.join(tempfile.mkdtemp(), "o.csv")
        self.assertEqual(main(["prep", p("accounts.csv"), "--exclude", p("customers.csv"), "--out", out]), 0)
        self.assertEqual(main(["prep", p("accounts.csv"), "--min-size", "100"]), 1)
        self.assertEqual(main(["prep", "missing.csv"]), 2)
        self.assertEqual(main(["engaged", out, p("report.csv")]), 0)


if __name__ == "__main__":
    unittest.main()
