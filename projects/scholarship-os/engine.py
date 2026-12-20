#!/usr/bin/env python3
"""Scholarship OS — محرك مطابقة منح + تتبع تقديم (save-to-apply). صفر تكلفة، offline، بدون مفاتيح."""
import argparse, json, sys
from datetime import date
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATA = BASE / "data" / "scholarships.json"
STORE = BASE / "data" / "applications.json"
STATUSES = ["saved", "preparing", "submitted", "result"]
CYCLE_AR = {"open": "مفتوحة الآن", "upcoming": "قادمة", "closed": "مقفولة حاليًا"}


def load_scholarships():
    return json.loads(DATA.read_text(encoding="utf-8"))["scholarships"]


def check(profile, sch, today=None):
    """يرجع (eligible, score 0-100, reasons[], blockers[])."""
    today = today or date.today()
    blockers, reasons = [], []
    if profile["degree_target"] not in sch["degree_levels"]:
        blockers.append(f"الدرجة المطلوبة {sch['degree_levels']} وانت عايز {profile['degree_target']}")
    nats = sch["nationalities"]
    if "any" not in nats and profile["nationality"] not in nats:
        blockers.append(f"الجنسية {profile['nationality']} غير مؤهلة")
    if "any" not in sch["fields"] and profile["field"] not in sch["fields"]:
        blockers.append(f"المجال {profile['field']} خارج مجالات المنحة")
    if sch.get("min_gpa") and profile["gpa"] < sch["min_gpa"]:
        blockers.append(f"GPA {profile['gpa']} أقل من الحد {sch['min_gpa']}")
    lang = sch.get("language")
    if lang and profile.get("ielts", 0) < lang["min"]:
        blockers.append(f"IELTS {profile.get('ielts', 0)} أقل من المطلوب {lang['min']}")
    if sch.get("max_age") and profile["age"] > sch["max_age"]:
        blockers.append(f"العمر {profile['age']} فوق الحد {sch['max_age']}")
    if sch.get("min_age") and profile["age"] < sch["min_age"]:
        blockers.append(f"العمر {profile['age']} أقل من الحد الأدنى {sch['min_age']}")
    if profile.get("work_years", 0) < sch.get("min_work_years", 0):
        blockers.append(f"خبرة {profile.get('work_years', 0)} سنة، المطلوب {sch['min_work_years']}")
    deadline = date.fromisoformat(sch["deadline"]) if sch.get("deadline") else None
    if deadline and deadline < today:
        blockers.append(f"الموعد النهائي {sch['deadline']} فات")
    if blockers:
        return False, 0, reasons, blockers
    score = 50
    if profile["field"] in sch["fields"]:
        score += 15; reasons.append("مجالك مطلوب صراحة في المنحة")
    elif "any" in sch["fields"]:
        score += 8; reasons.append("المنحة مفتوحة لكل المجالات")
    if sch.get("min_gpa"):
        margin = profile["gpa"] - sch["min_gpa"]
        score += min(15, int(margin * 20))
        reasons.append(f"GPA فوق الحد بـ {margin:.2f}")
    if lang:
        score += min(10, int((profile["ielts"] - lang["min"]) * 10))
        reasons.append(f"IELTS فوق المطلوب")
    if deadline:
        days = (deadline - today).days
        if days >= 90:
            score += 10; reasons.append(f"فيه وقت مريح: {days} يوم على الموعد النهائي")
        elif days >= 30:
            score += 5; reasons.append(f"{days} يوم على الموعد النهائي")
        else:
            reasons.append(f"تنبيه: {days} يوم بس على الموعد النهائي")
    if sch.get("status"):
        reasons.append(f"حالة الدورة: {CYCLE_AR.get(sch['status'], sch['status'])} — {sch.get('deadline_note','')}")
    if sch["funding"] == "full":
        reasons.append("تمويل كامل")
    return True, min(100, score), reasons, blockers


def match(profile, scholarships=None, today=None):
    scholarships = scholarships if scholarships is not None else load_scholarships()
    out = []
    for sch in scholarships:
        ok, score, reasons, blockers = check(profile, sch, today)
        out.append({"id": sch["id"], "name": sch["name"], "country": sch["country"],
                    "eligible": ok, "score": score, "reasons": reasons,
                    "blockers": blockers, "deadline": sch.get("deadline"),
                    "status": sch.get("status"), "deadline_note": sch.get("deadline_note"),
                    "verified_at": sch.get("verified_at"), "source_url": sch.get("source_url"),
                    "notes_ar": sch.get("notes_ar"),
                    "funding": sch["funding"], "official_url": sch["official_url"],
                    "documents": sch["documents"]})
    return sorted(out, key=lambda r: (r["eligible"], r["score"]), reverse=True)


# ---------- save-to-apply tracker ----------
def load_store(path=STORE):
    if Path(path).exists():
        return json.loads(Path(path).read_text(encoding="utf-8"))
    return {"profile": None, "applications": []}


def save_store(store, path=STORE):
    Path(path).write_text(json.dumps(store, ensure_ascii=False, indent=2), encoding="utf-8")


def save_application(store, scholarship_id, scholarships=None):
    scholarships = scholarships if scholarships is not None else load_scholarships()
    sch = next((s for s in scholarships if s["id"] == scholarship_id), None)
    if sch is None:
        raise ValueError(f"منحة غير معروفة: {scholarship_id}")
    if any(a["scholarship_id"] == scholarship_id for a in store["applications"]):
        raise ValueError(f"{scholarship_id} محفوظة أصلًا — مفيش تكرار")
    app = {"scholarship_id": scholarship_id, "name": sch["name"], "status": "saved",
           "deadline": sch.get("deadline"), "deadline_note": sch.get("deadline_note"),
           "status_cycle": sch.get("status"), "saved_at": date.today().isoformat(),
           "checklist": [{"doc": d, "done": False} for d in sch["documents"]], "notes": ""}
    store["applications"].append(app)
    return app


def set_status(store, scholarship_id, status):
    if status not in STATUSES:
        raise ValueError(f"حالة غير صالحة: {status} (المتاح: {STATUSES})")
    app = next((a for a in store["applications"] if a["scholarship_id"] == scholarship_id), None)
    if app is None:
        raise ValueError(f"{scholarship_id} مش محفوظة")
    app["status"] = status
    return app


def report(store, today=None):
    today = today or date.today()
    lines = []
    for a in sorted(store["applications"], key=lambda x: x.get("deadline") or "9999-12-31"):
        done = sum(1 for c in a["checklist"] if c["done"])
        if a.get("deadline"):
            days = (date.fromisoformat(a["deadline"]) - today).days
            when = f"الموعد {a['deadline']} (باقي {days} يوم)"
        else:
            when = a.get("deadline_note") or "الموعد غير معلن رسميًا بعد"
        lines.append(f"- {a['name']}: {a['status']} | {when} | مستندات {done}/{len(a['checklist'])}")
    return "\n".join(lines) if lines else "لا طلبات محفوظة بعد."


SAMPLE_PROFILE = {"name": "طالب مثال", "nationality": "EG", "degree_target": "masters",
                  "field": "engineering", "gpa": 3.4, "ielts": 7.0, "age": 26, "work_years": 3}


def main(argv=None):
    p = argparse.ArgumentParser(description="Scholarship OS")
    sub = p.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("match"); m.add_argument("--profile", help="ملف JSON لبروفايل الطالب (الافتراضي: مثال)")
    s = sub.add_parser("save"); s.add_argument("id")
    st = sub.add_parser("status"); st.add_argument("id"); st.add_argument("status", choices=STATUSES)
    sub.add_parser("report"); sub.add_parser("demo")
    a = p.parse_args(argv)
    store = load_store()
    if a.cmd == "match":
        profile = json.loads(Path(a.profile).read_text(encoding="utf-8")) if a.profile else SAMPLE_PROFILE
        store["profile"] = profile; save_store(store)
        for r in match(profile):
            mark = f"✅ {r['score']}/100" if r["eligible"] else "❌"
            print(f"{mark} {r['name']} ({r['country']}) — {CYCLE_AR.get(r['status'], '')} | {r['deadline'] or r['deadline_note']}")
            for x in (r["reasons"] if r["eligible"] else r["blockers"]):
                print(f"   - {x}")
    elif a.cmd == "save":
        app = save_application(store, a.id); save_store(store)
        print(f"اتحفظت: {app['name']} — {len(app['checklist'])} مستند في قائمة التحضير، {app['deadline'] or app['deadline_note']}")
    elif a.cmd == "status":
        app = set_status(store, a.id, a.status); save_store(store)
        print(f"{app['name']} → {app['status']}")
    elif a.cmd == "report":
        print(report(store))
    elif a.cmd == "demo":
        store = {"profile": SAMPLE_PROFILE, "applications": []}
        results = match(SAMPLE_PROFILE)
        eligible = [r for r in results if r["eligible"]]
        print(f"بروفايل مثال: {len(eligible)} منحة مؤهلة من {len(results)}")
        for r in eligible[:3]:
            save_application(store, r["id"])
        set_status(store, eligible[0]["id"], "preparing")
        save_store(store)
        print(report(store))
    return 0


if __name__ == "__main__":
    sys.exit(main())
