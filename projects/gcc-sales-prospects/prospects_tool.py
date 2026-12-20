#!/usr/bin/env python3
"""GCC Sales Prospects — dedupe + validation + A-class scoring + quality report.
Stdlib only, zero budget, no network, no scraping.
Usage: python3 prospects_tool.py [prospects.csv]
Writes prospects_scored.csv and quality_report.md next to the input file.
Scoring rubric: see a-class-rubric.md (weights below must match it).
"""
import csv, re, sys
from collections import Counter
from pathlib import Path

COLS = ["company","country","city","sector","website","email","phone","source",
        "consent_basis","contact_status","a_class_score","tier","next_action","last_contacted"]
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
TARGET_COUNTRIES = {"united arab emirates","uae","saudi arabia","ksa"}
SECTOR_POINTS = [("b - medical",25),("a - restaurants",20),("d - law",15),
                 ("c - car",15),("beauty/wellness",15),("unknown",0)]

def norm(s): return re.sub(r"[^a-z0-9]+"," ",(s or "").lower()).strip()

def score(r):
    s, why = 0, []
    if EMAIL_RE.match(r["email"].strip()): s += 20; why.append("email+20")
    digits = re.sub(r"\D","",r["phone"])
    if len(digits) >= 9: s += 15; why.append("phone+15")
    elif digits: s += 5; why.append("phone_partial+5")
    sec = r["sector"].lower().replace("—","-").replace("–","-")
    pts = next((p for k,p in SECTOR_POINTS if sec.startswith(k) or k in sec), 5)
    s += pts; why.append(f"sector+{pts}")
    if r["country"].strip().lower() in TARGET_COUNTRIES: s += 15; why.append("country+15")
    if r["city"].strip(): s += 5; why.append("city+5")
    if r["website"].strip(): s += 10; why.append("website+10")
    if r["source"].strip(): s += 10; why.append("source+10")
    return s, ";".join(why)

def gates(r):
    """Hard gates for tier A. Score alone never makes a prospect contactable."""
    fails = []
    if not r["source"].strip(): fails.append("no_source")
    if r["consent_basis"].strip().lower() in ("","no_consent_documented","none","unknown","undocumented"):
        fails.append("no_consent_basis")
    if not EMAIL_RE.match(r["email"].strip()): fails.append("no_valid_email")
    if r["contact_status"].strip().lower().startswith(("bounced","opted_out","do_not_contact")):
        fails.append("blocked_status")
    return fails

def main():
    path = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent / "prospects.csv")
    rows = list(csv.DictReader(path.open(newline="", encoding="utf-8")))
    missing_cols = [c for c in COLS if rows and c not in rows[0]]
    if missing_cols: sys.exit(f"missing columns: {missing_cols}")

    seen_company, seen_email, dupes = {}, {}, []
    for i, r in enumerate(rows, start=2):
        for c in COLS: r[c] = (r.get(c) or "").strip()
        key = (norm(r["company"]), norm(r["country"]))
        if key in seen_company: dupes.append((i, r["company"], "company+country", seen_company[key]))
        else: seen_company[key] = i
        em = r["email"].lower()
        if em:
            if em in seen_email: dupes.append((i, r["company"], "email", seen_email[em]))
            else: seen_email[em] = i
        r["a_class_score"], _ = score(r)
        fails = gates(r)
        r["tier"] = "A" if r["a_class_score"] >= 80 and not fails else \
                    "B" if r["a_class_score"] >= 60 else "C"
        r["_gate_fails"] = ",".join(fails)

    out = path.parent / "prospects_scored.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS + ["gate_fails"])
        w.writeheader()
        for r in rows:
            w.writerow({**{c: r[c] for c in COLS}, "gate_fails": r["_gate_fails"]})

    n = len(rows)
    stats = {
        "rows": n,
        "duplicates": len(dupes),
        "missing_email": sum(1 for r in rows if not r["email"]),
        "invalid_email": sum(1 for r in rows if r["email"] and not EMAIL_RE.match(r["email"])),
        "missing_phone": sum(1 for r in rows if not r["phone"]),
        "missing_website": sum(1 for r in rows if not r["website"]),
        "missing_source": sum(1 for r in rows if not r["source"]),
        "no_consent_basis": sum(1 for r in rows if "no_consent_basis" in r["_gate_fails"]),
        "contactable_tier_A": sum(1 for r in rows if r["tier"] == "A"),
    }
    tiers = Counter(r["tier"] for r in rows)
    statuses = Counter(r["contact_status"] for r in rows)
    sectors = Counter(r["sector"] for r in rows)
    countries = Counter(r["country"] for r in rows)
    scores = [r["a_class_score"] for r in rows]

    lines = ["# تقرير جودة البيانات — GCC Sales Prospects", "",
             f"- الملف: `{path.name}` — صفوف: **{n}**",
             f"- مكرر (شركة+دولة أو إيميل): **{stats['duplicates']}**",
             f"- بلا إيميل: **{stats['missing_email']}** | إيميل غير صالح الشكل: **{stats['invalid_email']}**",
             f"- بلا تليفون: **{stats['missing_phone']}** | بلا موقع: **{stats['missing_website']}**",
             f"- بلا مصدر: **{stats['missing_source']}** | بلا أساس موافقة موثّق: **{stats['no_consent_basis']}**",
             f"- الدرجات: min={min(scores) if scores else 0} max={max(scores) if scores else 0} "
             f"avg={sum(scores)/n:.1f}" if n else "- لا صفوف",
             f"- Tier A (قابل للتواصل فعليًا): **{stats['contactable_tier_A']}** | "
             f"B: {tiers.get('B',0)} | C: {tiers.get('C',0)}", "",
             "## حسب الدولة", *[f"- {k}: {v}" for k, v in countries.most_common()], "",
             "## حسب القطاع", *[f"- {k}: {v}" for k, v in sectors.most_common()], "",
             "## حسب حالة التواصل", *[f"- {k}: {v}" for k, v in statuses.most_common()], ""]
    if dupes:
        lines += ["## التكرارات", *[f"- صف {i}: {c} ({t}، أول ظهور صف {f})" for i, c, t, f in dupes], ""]
    lines += ["> Tier A يتطلب درجة ≥80 **و** اجتياز كل البوابات (مصدر + أساس موافقة + إيميل صالح + حالة غير محجوبة).",
              "> الدرجة العالية وحدها لا تعني إذن تواصل. لا إرسال من غير موافقة صاحبة الحساب وأساس قانوني."]
    (path.parent / "quality_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(" ".join(f"{k}={v}" for k, v in stats.items()))
    print(f"tiers={dict(tiers)} score_min={min(scores) if scores else 0} "
          f"score_max={max(scores) if scores else 0} score_avg={sum(scores)/n:.1f}" if n else "empty")
    print(f"wrote {out.name} + quality_report.md")

if __name__ == "__main__":
    main()
