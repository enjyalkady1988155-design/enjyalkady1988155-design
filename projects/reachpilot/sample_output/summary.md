# Lead Cleanup — Summary / ملخص التنظيف

| Metric | Count |
|---|---|
| Rows before / قبل | 26 |
| Rows after (clean) / بعد | 18 |
| Duplicates removed / تكرارات اتشالت | 8 (30.8%) |
| Duplicate groups / مجموعات تكرار | 7 |
| Reachable (valid phone or email) / قابل للتواصل | 18 |
| Missing phone / تليفون ناقص | 0 |
| Invalid phone / تليفون غير صالح | 1 |
| Missing email / إيميل ناقص | 0 |
| Invalid email / إيميل غير صالح | 1 |
| Missing name / اسم ناقص | 1 |
| Missing company / شركة ناقصة | 1 |

Files: `clean.csv` (ready to use), `duplicates.csv` (removed rows + reason + kept id).
Phones normalized to international format (+20/+971/+966...). Local numbers
without a country code were treated as EG.
