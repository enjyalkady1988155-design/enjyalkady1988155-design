import sys, unittest
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import engine

TODAY = date(2026, 12, 20)
P = dict(engine.SAMPLE_PROFILE)

class TestMatch(unittest.TestCase):
    def test_sample_profile_eligible_count(self):
        res = engine.match(P, today=TODAY)
        self.assertEqual(len(res), 12)
        eligible = [r for r in res if r["eligible"]]
        self.assertGreaterEqual(len(eligible), 8)
        self.assertTrue(all(0 < r["score"] <= 100 for r in eligible))
        self.assertTrue(all(r["reasons"] for r in eligible))

    def test_sorted_by_score(self):
        res = [r for r in engine.match(P, today=TODAY) if r["eligible"]]
        self.assertEqual([r["score"] for r in res], sorted((r["score"] for r in res), reverse=True))

    def test_blockers_explained(self):
        weak = {**P, "gpa": 2.0, "ielts": 5.0, "work_years": 0, "age": 45}
        res = engine.match(weak, today=TODAY)
        ineligible = [r for r in res if not r["eligible"]]
        self.assertTrue(ineligible)
        self.assertTrue(all(r["blockers"] for r in ineligible))

    def test_degree_filter(self):
        res = engine.match({**P, "degree_target": "phd"}, today=TODAY)
        chevening = next(r for r in res if r["id"] == "chevening")
        self.assertFalse(chevening["eligible"])

class TestSaveToApply(unittest.TestCase):
    def test_full_flow(self):
        store = {"profile": P, "applications": []}
        top = [r for r in engine.match(P, today=TODAY) if r["eligible"]][:3]
        for r in top:
            engine.save_application(store, r["id"])
        self.assertEqual(len(store["applications"]), 3)
        self.assertTrue(all(a["status"] == "saved" and a["checklist"] for a in store["applications"]))
        engine.set_status(store, top[0]["id"], "preparing")
        engine.set_status(store, top[0]["id"], "submitted")
        rep = engine.report(store, today=TODAY)
        self.assertIn("submitted", rep)
        self.assertIn(top[0]["name"], rep)

    def test_no_duplicates_and_validation(self):
        store = {"profile": P, "applications": []}
        engine.save_application(store, "chevening")
        with self.assertRaises(ValueError):
            engine.save_application(store, "chevening")
        with self.assertRaises(ValueError):
            engine.save_application(store, "nope")
        with self.assertRaises(ValueError):
            engine.set_status(store, "chevening", "bogus")
        with self.assertRaises(ValueError):
            engine.set_status(store, "mext", "saved")

if __name__ == "__main__":
    unittest.main()

class TestVerifiedData(unittest.TestCase):
    def test_all_verified_with_official_source(self):
        sch = engine.load_scholarships()
        self.assertEqual(len(sch), 12)
        for s in sch:
            self.assertIn(s["status"], ("open", "upcoming", "closed"))
            self.assertTrue(s["source_url"].startswith("https://"))
            self.assertEqual(s["verified_at"], "2026-12-20")
            self.assertTrue(s["deadline_note"])
    def test_status_counts(self):
        from collections import Counter
        c = Counter(s["status"] for s in engine.load_scholarships())
        self.assertEqual((c["open"], c["upcoming"], c["closed"]), (5, 2, 5))
