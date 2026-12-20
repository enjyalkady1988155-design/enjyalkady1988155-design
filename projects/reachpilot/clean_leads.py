#!/usr/bin/env python3
"""ReachPilot Lead Cleanup — offline, Python stdlib only, zero cost.

Reads a CSV of leads, normalizes phones (EG/AE/GCC), emails and Arabic/English
names, removes duplicates, and writes clean.csv + duplicates.csv + summary.md.

Usage:
    python3 clean_leads.py leads.csv --outdir out --default-country EG
"""
import argparse, csv, json, re, sys, unicodedata
from difflib import SequenceMatcher
from pathlib import Path

COUNTRIES = {  # dial code -> (iso, national significant number length(s))
    "20": ("EG", {10}), "971": ("AE", {9}), "966": ("SA", {9}),
    "965": ("KW", {8}), "974": ("QA", {8}), "973": ("BH", {8}),
    "968": ("OM", {8}), "962": ("JO", {9}), "961": ("LB", {7, 8}),
    "212": ("MA", {9}), "213": ("DZ", {9}), "216": ("TN", {8}),
    "964": ("IQ", {10}), "970": ("PS", {9}), "249": ("SD", {9}),
    "218": ("LY", {9}), "967": ("YE", {9}), "963": ("SY", {9}),
}
ISO_TO_DIAL = {v[0]: k for k, v in COUNTRIES.items()}
AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

ALIASES = {
    "name": ["name", "full name", "fullname", "contact", "contact name", "الاسم", "اسم", "اسم العميل", "العميل"],
    "phone": ["phone", "mobile", "tel", "telephone", "whatsapp", "number", "phone number",
              "التليفون", "الهاتف", "الموبايل", "رقم الهاتف", "رقم الموبايل", "واتساب", "رقم"],
    "email": ["email", "e-mail", "mail", "البريد", "الإيميل", "الايميل", "بريد إلكتروني"],
    "company": ["company", "business", "organization", "organisation", "clinic", "الشركة", "شركة", "العيادة", "المنشأة"],
    "city": ["city", "location", "المدينة", "مدينة", "المحافظة"],
    "source": ["source", "المصدر", "مصدر"],
}

def norm_header(h):
    return re.sub(r"\s+", " ", (h or "").strip().lower().replace("_", " "))

def map_columns(fieldnames):
    mapping, used = {}, set()
    lookup = {norm_header(a): canon for canon, al in ALIASES.items() for a in al}
    for f in fieldnames or []:
        canon = lookup.get(norm_header(f))
        if canon and canon not in used:
            mapping[f] = canon; used.add(canon)
    return mapping

def clean_phone(raw, default_iso="EG"):
    """Return (e164_or_'', is_valid). Handles +20/0020/010.../050... forms."""
    if not raw:
        return "", False
    s = str(raw).translate(AR_DIGITS).strip()
    s = re.sub(r"(?:ext|تحويلة|x)\.?\s*\d+$", "", s, flags=re.I)
    intl = s.startswith("+") or s.startswith("00")
    digits = re.sub(r"\D", "", s)
    if s.startswith("00"):
        digits = digits[2:]
    if not digits:
        return "", False
    if intl:
        for dial in sorted(COUNTRIES, key=len, reverse=True):
            if digits.startswith(dial):
                nsn = digits[len(dial):].lstrip("0") if dial != "20" else digits[len(dial):]
                if dial == "20" and nsn.startswith("0"):
                    nsn = nsn[1:]
                return f"+{dial}{nsn}", len(nsn) in COUNTRIES[dial][1]
        return f"+{digits}", 7 <= len(digits) <= 15
    # Local form. Unambiguous patterns win over the default country:
    # 01xxxxxxxxx is an Egyptian mobile; 05xxxxxxxx is AE/SA (default decides,
    # falling back to AE when the default is neither).
    if re.fullmatch(r"01\d{9}", digits):
        return f"+20{digits[1:]}", True
    if re.fullmatch(r"05\d{8}", digits) and default_iso.upper() not in ("AE", "SA"):
        return f"+971{digits[1:]}", True
    dial = ISO_TO_DIAL.get(default_iso.upper(), "20")
    nsn = digits[1:] if digits.startswith("0") else digits
    # Already carries dial code without +/00, e.g. 201012345678
    if digits.startswith(dial) and len(digits) - len(dial) in COUNTRIES[dial][1]:
        return f"+{digits}", True
    return f"+{dial}{nsn}", len(nsn) in COUNTRIES[dial][1]

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")

def clean_email(raw):
    e = (raw or "").strip().lower().replace(" ", "")
    return e, bool(EMAIL_RE.match(e))

def email_key(e):
    """Canonical key for dedup: gmail/googlemail dots and +tags ignored."""
    if "@" not in e:
        return e
    local, domain = e.split("@", 1)
    local = local.split("+")[0]
    if domain in ("gmail.com", "googlemail.com"):
        local = local.replace(".", ""); domain = "gmail.com"
    return f"{local}@{domain}"

AR_MAP = str.maketrans({"إ": "ا", "أ": "ا", "آ": "ا", "ى": "ي", "ة": "ه",
                        "ؤ": "و", "ئ": "ي", "ـ": "", "ٰ": ""})
LEGAL = {"llc", "ltd", "limited", "inc", "co", "company", "group", "holding",
         "شركه", "شركة", "مجموعه", "مجموعة", "ذمم", "للمقاولات", "للتجاره", "للتجارة"}

def norm_text(s, drop_legal=False):
    s = unicodedata.normalize("NFKC", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))  # accents/tashkeel
    s = s.translate(AR_MAP).lower()
    s = re.sub(r"[^\w\s؀-ۿ]", " ", s)
    words = [w for w in s.split() if not (drop_legal and w in LEGAL)]
    return " ".join(words)

def display_name(s):
    return re.sub(r"\s+", " ", (s or "").strip())

def sim(a, b):
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    # Token-sorted compare catches "Ahmed Mohamed" vs "Mohamed Ahmed".
    return max(SequenceMatcher(None, a, b).ratio(),
               SequenceMatcher(None, " ".join(sorted(a.split())),
                               " ".join(sorted(b.split()))).ratio())

class DSU:
    def __init__(self, n): self.p = list(range(n))
    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]; x = self.p[x]
        return x
    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb: self.p[rb] = ra

def completeness(r):
    return sum(1 for k in ("name", "phone", "email", "company", "city") if r.get(k)) \
        + (1 if r["_phone_valid"] else 0) + (1 if r["_email_valid"] else 0)

def main(argv=None):
    ap = argparse.ArgumentParser(description="ReachPilot lead cleanup (offline, stdlib only)")
    ap.add_argument("input", help="input CSV")
    ap.add_argument("--outdir", default="out")
    ap.add_argument("--default-country", default="EG",
                    help="ISO code for local numbers without country code (EG, AE, SA, ...)")
    args = ap.parse_args(argv)

    inp = Path(args.input)
    if not inp.exists():
        print(f"ERROR: file not found: {inp}", file=sys.stderr); return 2
    with inp.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        rows_raw = list(reader)
        fieldnames = reader.fieldnames or []
    colmap = map_columns(fieldnames)
    if not colmap:
        print("ERROR: no recognizable columns (need name/phone/email/company...)", file=sys.stderr)
        return 2
    extra_cols = [f for f in fieldnames if f not in colmap]

    rows = []
    for i, raw in enumerate(rows_raw, 1):
        r = {"_id": i}
        for src, canon in colmap.items():
            r[canon] = (raw.get(src) or "").strip()
        for c in ("name", "phone", "email", "company", "city", "source"):
            r.setdefault(c, "")
        r["name"] = display_name(r["name"])
        r["company"] = display_name(r["company"])
        r["city"] = display_name(r["city"])
        phone, pvalid = clean_phone(r["phone"], args.default_country)
        r["_phone_raw"], r["phone"], r["_phone_valid"] = r["phone"], phone, pvalid
        email, evalid = clean_email(r["email"])
        r["_email_raw"], r["email"], r["_email_valid"] = r["email"], email, evalid
        r["_name_key"] = norm_text(r["name"])
        r["_company_key"] = norm_text(r["company"], drop_legal=True)
        r["_city_key"] = norm_text(r["city"])
        r["_extra"] = {c: (raw.get(c) or "").strip() for c in extra_cols}
        rows.append(r)

    dsu, reasons = DSU(len(rows)), {}
    def link(i, j, why):
        if dsu.find(i) != dsu.find(j):
            dsu.union(i, j); reasons.setdefault((min(i, j), max(i, j)), why)

    by_phone, by_email = {}, {}
    for idx, r in enumerate(rows):
        if r["phone"] and r["_phone_valid"]:
            by_phone.setdefault(r["phone"], []).append(idx)
        if r["email"] and r["_email_valid"]:
            by_email.setdefault(email_key(r["email"]), []).append(idx)
    for key, idxs in by_phone.items():
        for j in idxs[1:]: link(idxs[0], j, f"same phone {key}")
    for key, idxs in by_email.items():
        for j in idxs[1:]: link(idxs[0], j, f"same email {key}")

    # Fuzzy pass, blocked by first name token / phone suffix to stay fast.
    blocks = {}
    for idx, r in enumerate(rows):
        if r["_name_key"]:
            blocks.setdefault(r["_name_key"].split()[0][:4], []).append(idx)
            blocks.setdefault("~" + " ".join(sorted(r["_name_key"].split()))[:4], []).append(idx)
        if r["phone"]:
            blocks.setdefault("p" + r["phone"][-7:], []).append(idx)
    seen_pairs = set()
    for idxs in blocks.values():
        for a in range(len(idxs)):
            for b in range(a + 1, len(idxs)):
                i, j = idxs[a], idxs[b]
                if (i, j) in seen_pairs or dsu.find(i) == dsu.find(j):
                    continue
                seen_pairs.add((i, j))
                ri, rj = rows[i], rows[j]
                ns = sim(ri["_name_key"], rj["_name_key"])
                cs = sim(ri["_company_key"], rj["_company_key"])
                same_city = ri["_city_key"] and ri["_city_key"] == rj["_city_key"]
                suffix = ri["phone"] and rj["phone"] and ri["phone"][-9:] == rj["phone"][-9:]
                if suffix and ns >= 0.80:
                    link(i, j, f"same phone suffix + similar name ({ns:.2f})")
                elif ns >= 0.90 and cs >= 0.85:
                    link(i, j, f"similar name+company ({ns:.2f}/{cs:.2f})")
                elif ns >= 0.94 and same_city:
                    link(i, j, f"similar name+same city ({ns:.2f})")

    groups = {}
    for idx in range(len(rows)):
        groups.setdefault(dsu.find(idx), []).append(idx)

    clean, dupes = [], []
    for gid, (_, idxs) in enumerate(sorted(groups.items(), key=lambda kv: min(kv[1])), 1):
        idxs_sorted = sorted(idxs, key=lambda i: (-completeness(rows[i]), rows[i]["_id"]))
        keep = dict(rows[idxs_sorted[0]])
        for other in idxs_sorted[1:]:
            for k in ("name", "phone", "email", "company", "city", "source"):
                if not keep.get(k) and rows[other].get(k):
                    keep[k] = rows[other][k]
                    if k == "phone": keep["_phone_valid"] = rows[other]["_phone_valid"]
                    if k == "email": keep["_email_valid"] = rows[other]["_email_valid"]
        keep["_group"] = gid; keep["_merged"] = len(idxs) - 1
        clean.append(keep)
        for other in idxs_sorted[1:]:
            r = dict(rows[other]); r["_group"] = gid; r["_kept_id"] = keep["_id"]
            pair = (min(other, idxs_sorted[0]), max(other, idxs_sorted[0]))
            r["_reason"] = reasons.get(pair) or next(
                (v for (a, b), v in reasons.items() if other in (a, b)), "duplicate group member")
            dupes.append(r)
    clean.sort(key=lambda r: r["_id"]); dupes.sort(key=lambda r: r["_id"])

    out = Path(args.outdir); out.mkdir(parents=True, exist_ok=True)
    base = ["id", "name", "phone", "email", "company", "city", "source"]
    def flags(r):
        f = []
        if not r["name"]: f.append("missing_name")
        if not r["phone"]: f.append("missing_phone")
        elif not r["_phone_valid"]: f.append("invalid_phone")
        if not r["email"]: f.append("missing_email")
        elif not r["_email_valid"]: f.append("invalid_email")
        if not r["company"]: f.append("missing_company")
        return ";".join(f)
    with (out / "clean.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(base + extra_cols + ["quality_flags", "duplicates_merged"])
        for r in clean:
            w.writerow([r["_id"], r["name"], r["phone"], r["email"], r["company"],
                        r["city"], r["source"]] + [r["_extra"].get(c, "") for c in extra_cols]
                       + [flags(r), r["_merged"]])
    with (out / "duplicates.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(base + ["kept_id", "duplicate_reason"])
        for r in dupes:
            w.writerow([r["_id"], r["name"], r["phone"], r["email"], r["company"],
                        r["city"], r["source"], r["_kept_id"], r["_reason"]])

    n, m = len(rows), len(clean)
    stats = {
        "input_rows": n, "clean_rows": m, "duplicates_removed": n - m,
        "duplicate_pct": round(100 * (n - m) / n, 1) if n else 0.0,
        "duplicate_groups": sum(1 for g in groups.values() if len(g) > 1),
        "missing_phone": sum(1 for r in clean if not r["phone"]),
        "invalid_phone": sum(1 for r in clean if r["phone"] and not r["_phone_valid"]),
        "missing_email": sum(1 for r in clean if not r["email"]),
        "invalid_email": sum(1 for r in clean if r["email"] and not r["_email_valid"]),
        "missing_name": sum(1 for r in clean if not r["name"]),
        "missing_company": sum(1 for r in clean if not r["company"]),
        "reachable_phone_or_email": sum(1 for r in clean if r["_phone_valid"] or r["_email_valid"]),
        "default_country": args.default_country.upper(),
    }
    (out / "summary.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "summary.md").write_text(
        f"""# Lead Cleanup — Summary / ملخص التنظيف

| Metric | Count |
|---|---|
| Rows before / قبل | {n} |
| Rows after (clean) / بعد | {m} |
| Duplicates removed / تكرارات اتشالت | {n-m} ({stats['duplicate_pct']}%) |
| Duplicate groups / مجموعات تكرار | {stats['duplicate_groups']} |
| Reachable (valid phone or email) / قابل للتواصل | {stats['reachable_phone_or_email']} |
| Missing phone / تليفون ناقص | {stats['missing_phone']} |
| Invalid phone / تليفون غير صالح | {stats['invalid_phone']} |
| Missing email / إيميل ناقص | {stats['missing_email']} |
| Invalid email / إيميل غير صالح | {stats['invalid_email']} |
| Missing name / اسم ناقص | {stats['missing_name']} |
| Missing company / شركة ناقصة | {stats['missing_company']} |

Files: `clean.csv` (ready to use), `duplicates.csv` (removed rows + reason + kept id).
Phones normalized to international format (+20/+971/+966...). Local numbers
without a country code were treated as {stats['default_country']}.
""", encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False))
    print(f"Wrote {out/'clean.csv'}, {out/'duplicates.csv'}, {out/'summary.md'}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
