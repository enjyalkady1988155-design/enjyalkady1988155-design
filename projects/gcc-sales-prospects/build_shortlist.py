#!/usr/bin/env python3
"""Build qualified_shortlist.csv from a read-only export of the official sheet.

Input: JSON from `sheets spreadsheets values get` on 'Sales Prospects' tab.
Usage: python3 build_shortlist.py /tmp/gcc_sheet.json
Internal use only: consent_basis stays 'undocumented' for every row, so
Tier A = 0 by design. This file is NOT a mailing list and must not be sold
or emailed from until a documented consent/legal basis exists per row.
Decision-maker names are deliberately excluded.
"""
import csv, json, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from prospects_tool import COLS, score, gates, norm, EMAIL_RE

def main():
    data = json.load(open(sys.argv[1], encoding="utf-8"))
    values = data["values"]
    header, raw = values[0], values[1:]
    rows = [dict(zip(header, r + [""] * (len(header) - len(r))))
            for r in raw if any(c.strip() for c in r)]
    strong = [r for r in rows if r["Sales Fit"].strip().upper().startswith("STRONG FIT")]

    out_rows, seen_company, seen_email, dupes = [], {}, {}, []
    for r in strong:
        o = {c: "" for c in COLS}
        o.update({
            "company": r["Company"].strip(),
            "country": r["Country"].strip(),
            "city": r["City / Coverage"].strip(),
            "sector": r["Sector"].strip(),
            "website": r["Website"].strip(),
            "email": r["Public Email"].strip(),
            "phone": r["Public Phone"].strip(),
            "source": "Official sheet 'Global B2B Lead Database — GCC + Egypt + USA (Master v1)'"
                      " Sales Prospects tab (read-only export 2026-12-20); "
                      + (r["Source URLs"].split("|")[0].strip() or "no source URL"),
            "consent_basis": "undocumented",
            "contact_status": "not_contacted",
            "next_action": "verify_source_and_consent_basis_before_any_contact",
        })
        key = (norm(o["company"]), norm(o["country"]))
        if key in seen_company: dupes.append((o["company"], "company+country"))
        else: seen_company[key] = 1
        em = o["email"].lower()
        if em and em in seen_email: dupes.append((o["company"], "email"))
        elif em: seen_email[em] = 1
        o["a_class_score"], _ = score(o)
        fails = gates(o)
        o["tier"] = "A" if o["a_class_score"] >= 80 and not fails else \
                    "B" if o["a_class_score"] >= 60 else "C"
        o["gate_fails"] = ",".join(fails)
        out_rows.append(o)

    out_rows.sort(key=lambda r: -r["a_class_score"])
    here = Path(__file__).parent
    with (here / "qualified_shortlist.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS + ["gate_fails"])
        w.writeheader(); w.writerows(out_rows)

    tiers = Counter(r["tier"] for r in out_rows)
    stats = {
        "sheet_rows_scanned": len(rows),
        "strong_fit": len(strong),
        "shortlist_rows": len(out_rows),
        "duplicates": len(dupes),
        "missing_email": sum(1 for r in out_rows if not r["email"]),
        "invalid_email": sum(1 for r in out_rows if r["email"] and not EMAIL_RE.match(r["email"])),
        "missing_phone": sum(1 for r in out_rows if not r["phone"]),
        "missing_website": sum(1 for r in out_rows if not r["website"]),
        "tier_A": tiers.get("A", 0), "tier_B": tiers.get("B", 0), "tier_C": tiers.get("C", 0),
    }
    lines = ["# تقرير الـShortlist المؤهل (STRONG FIT) — داخلي فقط", "",
             f"- صفوف الشيت الرسمي المفحوصة: **{stats['sheet_rows_scanned']}**",
             f"- STRONG FIT حسب عمود Sales Fit: **{stats['strong_fit']}**",
             f"- مكرر داخل الـshortlist: **{stats['duplicates']}**",
             f"- بلا إيميل: **{stats['missing_email']}** | إيميل غير صالح: **{stats['invalid_email']}**"
             f" | بلا تليفون: **{stats['missing_phone']}** | بلا موقع: **{stats['missing_website']}**",
             f"- Tier A: **{stats['tier_A']}** | B: {stats['tier_B']} | C: {stats['tier_C']}"
             " — A=0 لأن consent_basis=undocumented لكل صف (بوابة صلبة).", "",
             "## حسب الدولة",
             *[f"- {k}: {v}" for k, v in Counter(r['country'] for r in out_rows).most_common()], "",
             "## حسب القطاع",
             *[f"- {k}: {v}" for k, v in Counter(r['sector'] for r in out_rows).most_common()], "",
             "> ملاحظة صادقة: صفر STRONG FIT من السعودية في الشيت الحالي؛"
             " كل الصفوف السعودية لسه POTENTIAL/بحث. الـshortlist ده فرز داخلي،"
             " مش قائمة إرسال ولا منتج بيانات للبيع."]
    (here / "shortlist_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(" ".join(f"{k}={v}" for k, v in stats.items()))
    print("countries:", dict(Counter(r["country"] for r in out_rows)))
    print("sectors:", dict(Counter(r["sector"] for r in out_rows)))
    if dupes: print("dupes:", dupes)

if __name__ == "__main__":
    main()
