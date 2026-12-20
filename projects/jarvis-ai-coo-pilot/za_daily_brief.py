#!/usr/bin/env python3
"""Daily COO Brief for ZA Media outreach pipeline (offline, stdlib only).
Usage: python3 za_daily_brief.py <outreach.csv> [--out output/za-daily-brief.md]"""
import argparse, csv, collections
from pathlib import Path
p = argparse.ArgumentParser(); p.add_argument("csv"); p.add_argument("--out", default="output/za-daily-brief.md")
a = p.parse_args()
rows = list(csv.DictReader(Path(a.csv).open(encoding="utf-8-sig")))
status = collections.Counter(r.get("status_in_crm","?") for r in rows)
replies = [r for r in rows if (r.get("reply") or "").strip()]
top = sorted(rows, key=lambda r: -int(r.get("priority") or 0))[:10]
lines = ["# ZA Media — Daily COO Brief", "", f"- عيادات في القائمة: **{len(rows)}**",
         f"- ردود مسجلة: **{len(replies)}**",
         "- الحالات: " + ", ".join(f"{k}={v}" for k,v in status.items()),
         "", "## أعلى 10 أولوية للمتابعة", ""]
for r in top:
    lines.append(f"- {r.get('clinic')} ({r.get('city')}) · {r.get('status_in_crm')} · أولوية {r.get('priority')} · {r.get('email')}")
lines += ["", "## خطوة النهاردة الواحدة",
          "راجعي أي رد جديد؛ لو مفيش رد، ابعتي follow-up لأعلى 5 في القائمة بس — والباقي على Muse.", ""]
out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
out.write_text("\n".join(lines), encoding="utf-8")
print(f"{len(rows)} clinics, {len(replies)} replies -> {out}")
