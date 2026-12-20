#!/usr/bin/env python3
"""Stdlib unittest: python3 -m unittest test_clean_leads -v"""
import csv, tempfile, unittest
from pathlib import Path
from clean_leads import clean_phone, clean_email, email_key, norm_text, main

class PhoneTests(unittest.TestCase):
    def test_egypt_forms(self):
        for raw in ("01001234567", "+20 100 123 4567", "00201001234567", "201001234567"):
            self.assertEqual(clean_phone(raw, "EG"), ("+201001234567", True), raw)
    def test_uae_saudi(self):
        self.assertEqual(clean_phone("0501234567", "AE"), ("+971501234567", True))
        self.assertEqual(clean_phone("0551234567", "SA"), ("+966551234567", True))
        self.assertEqual(clean_phone("+965 9912 3456"), ("+96599123456", True))
    def test_arabic_digits_and_invalid(self):
        self.assertEqual(clean_phone("٠١٠٠١٢٣٤٥٦٧"), ("+201001234567", True))
        self.assertFalse(clean_phone("12345")[1])
        self.assertEqual(clean_phone(""), ("", False))

class TextTests(unittest.TestCase):
    def test_email(self):
        self.assertEqual(clean_email("  contact@example.com "), ("contact@example.com", True))
        self.assertEqual(email_key("contact@example.com"), email_key("contact@example.com"))
        self.assertFalse(clean_email("not-an-email")[1])
    def test_arabic_norm(self):
        self.assertEqual(norm_text("أحمد مُحَمَّد"), norm_text("احمد محمد"))
        self.assertEqual(norm_text("ليلى حسن"), norm_text("ليلي حسن"))

class EndToEndTests(unittest.TestCase):
    def test_arabic_headers(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "in.csv"
            src.write_text("الاسم,رقم الموبايل,الإيميل,الشركة,المدينة\n"
                           "أحمد محمد,01001234567,contact@example.com,عيادة النيل,القاهرة\n"
                           "احمد محمد,+201001234567,,عيادة النيل,القاهرة\n"
                           "سارة خالد,0501234567,contact@example.com,Glow,Dubai\n", encoding="utf-8")
            self.assertEqual(main([str(src), "--outdir", str(Path(d) / "out")]), 0)
            with (Path(d) / "out" / "clean.csv").open(encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["phone"], "+201001234567")

if __name__ == "__main__":
    unittest.main()
