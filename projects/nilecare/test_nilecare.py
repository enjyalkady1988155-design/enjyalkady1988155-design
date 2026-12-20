import unittest
from datetime import date
from nilecare import new_case, advance, overdue, daily_brief, validate_intake

BASE = {"name": "Example Person", "contact": "example@example.com", "country": "UAE",
        "service_requested": "dental implant consultation", "travel_from": "2027-01-10",
        "travel_to": "2027-01-20", "language": "en", "consent_to_contact": True}
D = date(2026, 12, 20)

class TestNileCare(unittest.TestCase):
    def test_valid_intake(self):
        c = new_case(dict(BASE), today=D); self.assertEqual(c["stage"], "new"); self.assertEqual(len(c["id"]), 8)
    def test_medical_field_refused(self):
        with self.assertRaises(ValueError): validate_intake({**BASE, "diagnosis": "x"})
    def test_no_consent_refused(self):
        with self.assertRaises(ValueError): validate_intake({**BASE, "consent_to_contact": False})
    def test_bad_language_and_dates(self):
        with self.assertRaises(ValueError): validate_intake({**BASE, "language": "fr"})
        with self.assertRaises(ValueError): validate_intake({**BASE, "travel_to": "2027-01-01"})
    def test_pipeline_one_step(self):
        c = new_case(dict(BASE), today=D)
        with self.assertRaises(ValueError): advance(c, "quote_sent", "x", today=D)
        advance(c, "qualified", today=D); advance(c, "clinic_review", today=D)
        with self.assertRaises(ValueError): advance(c, "quote_sent", "", today=D)  # needs clinic-approved note
        advance(c, "quote_sent", "Clinic approved quote ref Q-1", today=D)
        advance(c, "confirmed", "Clinic confirmed 2027-01-12", today=D)
        advance(c, "follow_up", today=D); advance(c, "closed", today=D)
        self.assertEqual(len(c["history"]), 7)
    def test_lost_needs_reason(self):
        c = new_case(dict(BASE), today=D)
        with self.assertRaises(ValueError): advance(c, "lost", "", today=D)
        advance(c, "lost", "chose another destination", today=D); self.assertEqual(c["stage"], "lost")
    def test_overdue_and_brief(self):
        c = new_case(dict(BASE), today=date(2026, 12, 15))  # 5 days in 'new', SLA 1
        od = overdue([c], today=D)
        self.assertEqual(len(od), 1); self.assertEqual(od[0]["days_overdue"], 4)
        brief = daily_brief([c], today=D)
        self.assertIn("Overdue: 1", brief); self.assertIn("no diagnosis", brief)

if __name__ == "__main__":
    unittest.main(verbosity=2)
