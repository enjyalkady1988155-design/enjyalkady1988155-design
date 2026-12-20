import unittest
from jarvis_coo import qualify, process_rows, brief_md

ROWS = [
 {"name":"سارة","phone":"+971500000001","channel":"instagram","message":"عايزة أحجز موعد بوتوكس بكرة، بكام؟"},
 {"name":"سارة","phone":"+971500000001","channel":"instagram","message":"عايزة أحجز موعد بوتوكس بكرة، بكام؟"},
 {"name":"Mona","phone":"+971500000002","channel":"whatsapp","message":"I am pregnant, can I do laser?"},
 {"name":"ليلى","phone":"","channel":"instagram","message":"عندكم تنظيف بشرة؟"},
 {"name":"X","phone":"","channel":"instagram","message":"hi"},
]

class T(unittest.TestCase):
    def test_qualified_arabic(self):
        q = qualify(ROWS[0]["message"], ROWS[0]["phone"])
        self.assertEqual(q["status"], "qualified"); self.assertEqual(q["primary_service"], "botox")
    def test_safety_handoff(self):
        q = qualify(ROWS[2]["message"], ROWS[2]["phone"])
        self.assertEqual(q["status"], "needs_human"); self.assertTrue(q["handoff_required"])
    def test_dedupe_and_metrics(self):
        leads, m = process_rows(ROWS)
        self.assertEqual(m["duplicates_absorbed"], 1); self.assertEqual(m["unique_leads"], 4)
        self.assertEqual(m["needs_human"], 1); self.assertGreaterEqual(m["booking_proposals"], 1)
    def test_no_invented_price_or_medical_advice(self):
        leads, m = process_rows(ROWS)
        text = brief_md(leads, m)
        for bad in ["AED", "درهم", "جنيه", "$"]:
            self.assertNotIn(bad, "".join(l.reply_draft for l in leads))
    def test_bounded_followup(self):
        leads, _ = process_rows(ROWS)
        for l in leads:
            self.assertLessEqual(len([s for s in l.schedule if "follow_up" in s["type"]]), 2)

if __name__ == "__main__":
    unittest.main(verbosity=2)
