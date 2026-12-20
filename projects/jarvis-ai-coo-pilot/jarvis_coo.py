#!/usr/bin/env python3
"""JARVIS / ENJY AI COO — Clinic Pilot Kit (offline, zero dependencies).

Turns clinic enquiry messages (CSV) into: qualification, safety handoff,
CRM records, booking proposals, reminder/follow-up schedule, metrics and
a Daily COO Brief (Markdown + HTML). No API keys, no network, no medical
advice, no invented prices.
"""
from __future__ import annotations
import argparse, csv, hashlib, html, json, re, sys
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

SERVICES = {
    "botox": ["botox", "بوتوكس"], "filler": ["filler", "فيلر"],
    "laser_hair_removal": ["laser", "ليزر", "إزالة شعر", "ازالة شعر"],
    "facial": ["facial", "hydrafacial", "تنظيف بشرة", "هيدرافيشل"],
    "skin_booster": ["skin booster", "إبرة النضارة", "ابرة النضارة", "نضارة"],
    "dental": ["dental", "teeth", "أسنان", "اسنان", "تبييض"],
    "hair_transplant": ["hair transplant", "زراعة شعر"],
    "consultation": ["consultation", "استشارة", "كشف"],
}
SAFETY_TERMS = ["pregnant", "pregnancy", "حامل", "حمل", "allergy", "allergic",
    "حساسية", "bleeding", "نزيف", "pain", "ألم شديد", "الم شديد", "infection",
    "التهاب", "swelling", "تورم", "fever", "حرارة", "side effect", "أعراض جانبية",
    "medication", "دواء", "diabetes", "سكري", "cancer", "سرطان"]
INTENT_TERMS = ["book", "appointment", "احجز", "حجز", "موعد", "متاح", "available",
    "tomorrow", "بكرة", "غدا", "today", "اليوم", "price", "سعر", "بكام", "كم"]
URGENCY_TERMS = ["urgent", "asap", "ضروري", "مستعجل", "بسرعة", "now", "دلوقتي"]

def norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip().lower())

def detect_service(text: str) -> str:
    t = norm(text)
    for svc, terms in SERVICES.items():
        if any(term in t for term in terms):
            return svc
    return "general_enquiry"

def has_term(t: str, term: str) -> bool:
    if len(term) <= 3:  # avoid substring false positives e.g. كم inside عندكم
        return re.search(rf"(?<!\w){re.escape(term)}(?!\w)", t) is not None
    return term in t

def qualify(message: str, phone: str = "") -> dict:
    t = norm(message)
    safety = [w for w in SAFETY_TERMS if has_term(t, w)]
    service = detect_service(message)
    score = 10
    if service != "general_enquiry": score += 30
    if any(has_term(t, w) for w in INTENT_TERMS): score += 30
    if any(has_term(t, w) for w in URGENCY_TERMS): score += 10
    if phone and len(re.sub(r"\D", "", phone)) >= 8: score += 20
    score = min(score, 100)
    if safety:
        status, reason = "needs_human", f"clinical-safety term: {', '.join(safety[:3])}"
    elif score >= 60:
        status, reason = "qualified", "service + booking intent identified"
    elif score >= 35:
        status, reason = "nurture", "interest without clear booking intent"
    else:
        status, reason = "unqualified", "no service or booking intent"
    return {"lead_score": score, "status": status, "qualification_reason": reason,
            "primary_service": service, "handoff_required": bool(safety)}

def reply_draft(q: dict, name: str = "") -> str:
    hi = f"أهلًا {name}، " if name else "أهلًا بيكي، "
    if q["status"] == "needs_human":
        return hi + "شكرًا لرسالتك. حوّلت استفسارك لفريق العيادة المختص وهيتواصلوا معاكي مباشرة."
    if q["status"] == "qualified":
        return (hi + f"شكرًا لاهتمامك بخدمة {q['primary_service']}. "
                "تحبي أحجزلك أقرب موعد متاح؟ ابعتي اليوم والوقت المناسبين ليكي، "
                "والفريق هيأكد الموعد والسعر النهائي قبل الحجز.")
    return (hi + "شكرًا لرسالتك. قوليلي الخدمة اللي مهتمة بيها واليوم المناسب، "
            "وهساعدك في الحجز. الأسعار النهائية بيأكدها فريق العيادة.")

@dataclass
class Lead:
    idempotency_key: str; name: str; phone: str; channel: str; message: str
    received_at: str; lead_score: int; status: str; primary_service: str
    qualification_reason: str; handoff_required: bool; next_action: str
    reply_draft: str; booking_proposal: str = ""; schedule: list = field(default_factory=list)

def process_rows(rows: list[dict], now: datetime | None = None) -> tuple[list[Lead], dict]:
    now = now or datetime.now(timezone.utc)
    seen: dict[str, Lead] = {}; duplicates = 0
    for r in rows:
        name = (r.get("name") or "").strip(); phone = (r.get("phone") or "").strip()
        msg = (r.get("message") or "").strip(); channel = (r.get("channel") or "manual").strip()
        if not msg:
            continue
        key = hashlib.sha256(norm(phone + "|" + msg).encode()).hexdigest()[:16]
        if key in seen:
            duplicates += 1; continue
        q = qualify(msg, phone)
        nxt = {"needs_human": "human_handoff_now", "qualified": "propose_booking",
               "nurture": "follow_up_6h_24h", "unqualified": "archive"}[q["status"]]
        lead = Lead(key, name, phone, channel, msg,
                    (r.get("received_at") or now.isoformat()), q["lead_score"], q["status"],
                    q["primary_service"], q["qualification_reason"], q["handoff_required"],
                    nxt, reply_draft(q, name))
        if q["status"] == "qualified":
            slot = (now + timedelta(days=1)).replace(hour=11, minute=0, second=0, microsecond=0)
            lead.booking_proposal = slot.isoformat()
            lead.schedule = [
                {"type": "confirmation", "at": now.isoformat()},
                {"type": "reminder_24h_before", "at": (slot - timedelta(hours=24)).isoformat()},
                {"type": "reminder_same_day", "at": slot.replace(hour=9).isoformat()}]
        elif q["status"] == "nurture":
            lead.schedule = [{"type": "follow_up_1", "at": (now + timedelta(hours=6)).isoformat()},
                             {"type": "follow_up_2_final", "at": (now + timedelta(hours=24)).isoformat()}]
        seen[key] = lead
    leads = sorted(seen.values(), key=lambda x: -x.lead_score)
    metrics = {"conversations": len(rows), "unique_leads": len(leads),
        "duplicates_absorbed": duplicates,
        "qualified": sum(l.status == "qualified" for l in leads),
        "nurture": sum(l.status == "nurture" for l in leads),
        "unqualified": sum(l.status == "unqualified" for l in leads),
        "needs_human": sum(l.status == "needs_human" for l in leads),
        "booking_proposals": sum(bool(l.booking_proposal) for l in leads),
        "reminders_scheduled": sum(len(l.schedule) for l in leads)}
    metrics["qualification_rate_pct"] = round(100 * metrics["qualified"] / len(leads), 1) if leads else 0
    return leads, metrics

def brief_md(leads, metrics, title="Daily COO Brief — Clinic Pilot") -> str:
    lines = [f"# {title}", "", f"Generated: {datetime.now(timezone.utc).isoformat()} · DEMO/OFFLINE — no live channel connected", "",
             "## الأرقام", ""]
    for k, v in metrics.items(): lines.append(f"- **{k}**: {v}")
    lines += ["", "## أولويات النهاردة (مرتبة بالدرجة)", ""]
    for l in leads:
        flag = "🚨 تحويل بشري فوري" if l.handoff_required else l.next_action
        lines.append(f"- [{l.lead_score}] {l.name or 'بدون اسم'} · {l.primary_service} · {l.status} · {flag}")
        lines.append(f"  - الرسالة: {l.message}")
        lines.append(f"  - رد جاهز للنسخ: {l.reply_draft}")
        if l.booking_proposal: lines.append(f"  - موعد مقترح: {l.booking_proposal}")
    lines += ["", "## قواعد الأمان", "- لا نصيحة طبية، لا أسعار مخترعة، أي مصطلح حساس = تحويل بشري فوري.",
              "- المتابعة رسالتين كحد أقصى وبتقف عند الحجز.", ""]
    return "\n".join(lines)

def brief_html(md_text: str, metrics: dict) -> str:
    cards = "".join(f'<div class="c"><b>{html.escape(str(v))}</b><span>{html.escape(k)}</span></div>'
                    for k, v in metrics.items())
    body = html.escape(md_text).replace("\n", "<br>")
    return (f'<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>JARVIS Clinic COO</title><style>body{{font-family:system-ui;margin:16px;line-height:1.7}}'
            f'.g{{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px}}'
            f'.c{{border:1px solid #ccc;border-radius:12px;padding:12px;text-align:center}}'
            f'.c b{{display:block;font-size:24px}}</style><h1>JARVIS / ENJY AI COO — Clinic Pilot</h1>'
            f'<p>DEMO · OFFLINE · لا قناة حية متصلة</p><div class="g">{cards}</div><hr><div>{body}</div></html>')

def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="JARVIS Clinic COO Pilot Kit (offline)")
    p.add_argument("input_csv", help="CSV: name,phone,channel,message[,received_at]")
    p.add_argument("--out", default="output", help="output directory")
    a = p.parse_args(argv)
    rows = list(csv.DictReader(Path(a.input_csv).open(encoding="utf-8-sig")))
    leads, metrics = process_rows(rows)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "leads.json").write_text(json.dumps([asdict(l) for l in leads], ensure_ascii=False, indent=2), encoding="utf-8")
    with (out / "crm.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["name","phone","channel","service","score","status","next_action","booking_proposal","reply_draft"])
        for l in leads: w.writerow([l.name,l.phone,l.channel,l.primary_service,l.lead_score,l.status,l.next_action,l.booking_proposal,l.reply_draft])
    md = brief_md(leads, metrics)
    (out / "daily-coo-brief.md").write_text(md, encoding="utf-8")
    (out / "daily-coo-brief.html").write_text(brief_html(md, metrics), encoding="utf-8")
    print(json.dumps(metrics, ensure_ascii=False))
    print(f"Wrote: {out}/daily-coo-brief.md, daily-coo-brief.html, crm.csv, leads.json, metrics.json")
    return 0

if __name__ == "__main__":
    sys.exit(main())
