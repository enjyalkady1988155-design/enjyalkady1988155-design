#!/usr/bin/env python3
"""NileCare Partner Clinic Pilot Kit — offline, Python stdlib only, zero cost.
Coordination only: NO diagnosis, NO medical advice, NO payment processing,
NO WhatsApp automation. Stores cases in a local JSON file you control."""
import argparse, json, sys, uuid
from datetime import date, datetime, timedelta
from pathlib import Path

STAGES = ["new", "qualified", "clinic_review", "quote_sent", "confirmed", "follow_up", "closed", "lost"]
# max days a case may sit in a stage before it is flagged overdue in Daily Brief
SLA_DAYS = {"new": 1, "qualified": 2, "clinic_review": 3, "quote_sent": 2, "confirmed": 7, "follow_up": 14}
FORBIDDEN_KEYS = {"diagnosis", "symptoms", "prescription", "medical_history", "treatment_plan", "lab_results"}
REQUIRED = ["name", "contact", "country", "service_requested", "language", "consent_to_contact"]
LANGUAGES = {"ar", "en"}

def validate_intake(d):
    bad = FORBIDDEN_KEYS & set(d)
    if bad:
        raise ValueError(f"Refused medical fields {sorted(bad)}: NileCare coordinates only; the clinic handles all clinical matters.")
    for k in REQUIRED:
        if not str(d.get(k, "")).strip() and d.get(k) is not True:
            raise ValueError(f"Missing required field: {k}")
    if d.get("consent_to_contact") is not True:
        raise ValueError("consent_to_contact must be true before storing/contacting.")
    if d["language"] not in LANGUAGES:
        raise ValueError("language must be 'ar' or 'en'.")
    for k in ("travel_from", "travel_to"):
        if d.get(k):
            date.fromisoformat(d[k])  # raises on bad format
    if d.get("travel_from") and d.get("travel_to") and d["travel_to"] < d["travel_from"]:
        raise ValueError("travel_to is before travel_from.")
    return True

def new_case(d, today=None):
    validate_intake(d)
    today = today or date.today()
    return {"id": uuid.uuid4().hex[:8], "name": d["name"], "contact": d["contact"],
            "country": d["country"], "service_requested": d["service_requested"],
            "travel_from": d.get("travel_from", ""), "travel_to": d.get("travel_to", ""),
            "language": d["language"], "consent_to_contact": True,
            "stage": "new", "stage_since": today.isoformat(), "created": today.isoformat(),
            "history": [{"stage": "new", "on": today.isoformat(), "note": "intake"}]}

def advance(case, to_stage, note="", today=None):
    today = today or date.today()
    if to_stage not in STAGES:
        raise ValueError(f"Unknown stage {to_stage}. Valid: {STAGES}")
    cur = case["stage"]
    if cur in ("closed", "lost"):
        raise ValueError(f"Case is {cur}; reopening is not supported in the pilot.")
    if to_stage == "lost" and not note.strip():
        raise ValueError("Moving to 'lost' requires a reason note.")
    if to_stage not in ("closed", "lost"):
        if STAGES.index(to_stage) != STAGES.index(cur) + 1:
            raise ValueError(f"Stages move one step: {cur} -> {STAGES[STAGES.index(cur)+1]} (or closed/lost).")
    if to_stage == "quote_sent" and not note.strip():
        raise ValueError("quote_sent requires a note confirming the clinic approved the quote (price/terms source).")
    if to_stage == "confirmed" and not note.strip():
        raise ValueError("confirmed requires a note: what the clinic confirmed (date/service), no invented availability.")
    case["stage"] = to_stage; case["stage_since"] = today.isoformat()
    case["history"].append({"stage": to_stage, "on": today.isoformat(), "note": note})
    return case

def overdue(cases, today=None):
    today = today or date.today()
    out = []
    for c in cases:
        sla = SLA_DAYS.get(c["stage"])
        if sla is None:
            continue
        age = (today - date.fromisoformat(c["stage_since"])).days
        if age > sla:
            out.append({**c, "days_in_stage": age, "sla_days": sla, "days_overdue": age - sla})
    return sorted(out, key=lambda x: -x["days_overdue"])

def daily_brief(cases, today=None):
    today = today or date.today()
    counts = {s: sum(1 for c in cases if c["stage"] == s) for s in STAGES}
    od = overdue(cases, today)
    lines = [f"# NileCare Daily Brief — {today.isoformat()}",
             f"Total cases: {len(cases)} | Overdue: {len(od)}",
             "Pipeline: " + " · ".join(f"{s}={counts[s]}" for s in STAGES), ""]
    if od:
        lines.append("## Overdue — act today")
        for c in od:
            lines.append(f"- [{c['id']}] {c['name']} ({c['country']}, {c['language']}) — {c['service_requested']} — "
                         f"stage={c['stage']} for {c['days_in_stage']}d (SLA {c['sla_days']}d, {c['days_overdue']}d overdue) — contact: {c['contact']}")
    else:
        lines.append("No overdue cases. 🎉")
    lines += ["", "Reminder: coordination only — no diagnosis/medical advice; quotes only as approved by the clinic."]
    return "\n".join(lines) + "\n"

def load(path):
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []

def save(path, cases):
    Path(path).write_text(json.dumps(cases, ensure_ascii=False, indent=2), encoding="utf-8")

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", default="cases.json")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add"); a.add_argument("json_file", help="intake JSON file")
    sub.add_parser("list")
    adv = sub.add_parser("advance"); adv.add_argument("id"); adv.add_argument("stage"); adv.add_argument("--note", default="")
    b = sub.add_parser("brief"); b.add_argument("--out", default="")
    args = ap.parse_args(argv)
    cases = load(args.db)
    try:
        if args.cmd == "add":
            c = new_case(json.loads(Path(args.json_file).read_text(encoding="utf-8")))
            cases.append(c); save(args.db, cases); print(f"Added case {c['id']} stage=new")
        elif args.cmd == "list":
            for c in cases:
                print(f"{c['id']}  {c['stage']:<14} {c['name']}  {c['country']}  {c['service_requested']}")
            print(f"{len(cases)} case(s)")
        elif args.cmd == "advance":
            match = [c for c in cases if c["id"] == args.id]
            if not match: raise ValueError(f"No case {args.id}")
            advance(match[0], args.stage, args.note); save(args.db, cases)
            print(f"{args.id} -> {args.stage}")
        elif args.cmd == "brief":
            text = daily_brief(cases)
            if args.out: Path(args.out).write_text(text, encoding="utf-8"); print(f"Wrote {args.out}")
            else: print(text, end="")
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr); return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
