import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import dashboard as db  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def write_csv(tmp, header, rows, name="in.csv"):
    p = Path(tmp) / name
    with open(p, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)
    return p


class TestParse(unittest.TestCase):
    def test_english_headers(self):
        with tempfile.TemporaryDirectory() as t:
            p = write_csv(t, ["date", "category", "channel", "revenue", "orders", "cost"],
                          [["2026-01-01", "A", "web", "1,000", 10, 400],
                           ["2026-01-02", "B", "branch", 500, 5, 200]])
            rows = db.parse_csv(p)
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["revenue"], 1000.0)

    def test_arabic_headers(self):
        with tempfile.TemporaryDirectory() as t:
            p = write_csv(t, ["التاريخ", "الفئة", "المبيعات", "الطلبات"],
                          [["2026-01-01", "تجميل", 2000, 20]])
            rows = db.parse_csv(p)
            self.assertEqual(rows[0]["category"], "تجميل")
            self.assertIsNone(rows[0]["cost"])

    def test_missing_required_column(self):
        with tempfile.TemporaryDirectory() as t:
            p = write_csv(t, ["date", "revenue"], [["2026-01-01", 100]])
            with self.assertRaises(db.DataError):
                db.parse_csv(p)

    def test_bad_date_and_bad_number(self):
        with tempfile.TemporaryDirectory() as t:
            p = write_csv(t, ["date", "revenue", "orders"], [["01/01/2026", 100, 2]])
            with self.assertRaises(db.DataError):
                db.parse_csv(p)
            p2 = write_csv(t, ["date", "revenue", "orders"], [["2026-01-01", "abc", 2]], "b.csv")
            with self.assertRaises(db.DataError):
                db.parse_csv(p2)

    def test_empty_csv(self):
        with tempfile.TemporaryDirectory() as t:
            p = write_csv(t, ["date", "revenue", "orders"], [])
            with self.assertRaises(db.DataError):
                db.parse_csv(p)


class TestKpisAlerts(unittest.TestCase):
    def rows(self, days=20, rev=100.0, last_week_factor=1.0, cost_ratio=0.5):
        from datetime import date, timedelta
        out = []
        for i in range(days):
            r = rev * (last_week_factor if i >= days - 7 else 1.0)
            out.append({"date": (date(2026, 1, 1) + timedelta(days=i)).isoformat(),
                        "category": "A", "channel": "web", "revenue": r,
                        "orders": 10.0, "cost": r * cost_ratio})
        return out

    def test_kpi_math(self):
        k = db.compute_kpis(self.rows(days=10, rev=100))
        self.assertEqual(k["revenue"], 1000)
        self.assertEqual(k["orders"], 100)
        self.assertEqual(k["aov"], 10)
        self.assertEqual(k["profit"], 500)
        self.assertAlmostEqual(k["margin_pct"], 50.0)
        self.assertEqual(k["best_category"], "A")

    def test_revenue_drop_alert(self):
        codes = [a["code"] for a in db.compute_alerts(self.rows(last_week_factor=0.5))]
        self.assertIn("revenue_drop", codes)

    def test_negative_margin_alert(self):
        codes = [a["code"] for a in db.compute_alerts(self.rows(cost_ratio=1.4))]
        self.assertIn("negative_margin", codes)

    def test_missing_days_alert(self):
        rows = self.rows(days=5)
        del rows[2]
        codes = [a["code"] for a in db.compute_alerts(rows)]
        self.assertIn("missing_days", codes)

    def test_no_false_drop_alert(self):
        codes = [a["code"] for a in db.compute_alerts(self.rows())]
        self.assertNotIn("revenue_drop", codes)


class TestHtmlAndCli(unittest.TestCase):
    def test_html_offline_and_escaped(self):
        rows = [{"date": "2026-01-01", "category": "<script>alert(1)</script>",
                 "channel": "web", "revenue": 100.0, "orders": 2.0, "cost": None}]
        page = db.build_html(rows, title="<b>x</b>")
        self.assertNotIn("http://", page)
        self.assertNotIn("https://", page)
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertIn("&lt;b&gt;", page)
        self.assertIn('dir="rtl"', page)

    def test_cli_end_to_end_on_synthetic_sample(self):
        sample = ROOT / "examples" / "sample_synthetic.csv"
        self.assertTrue(sample.exists(), "run examples/make_sample.py first")
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "dash.html"
            r = subprocess.run([sys.executable, str(ROOT / "dashboard.py"), str(sample),
                                "-o", str(out)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("OK:", r.stdout)
            page = out.read_text(encoding="utf-8")
            self.assertGreater(len(page), 5000)
            self.assertIn("خدمات تجميل", page)

    def test_cli_bad_input_exit_code(self):
        with tempfile.TemporaryDirectory() as t:
            p = write_csv(t, ["x"], [[1]])
            r = subprocess.run([sys.executable, str(ROOT / "dashboard.py"), str(p)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("ERROR", r.stderr)


if __name__ == "__main__":
    unittest.main()
