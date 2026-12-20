#!/usr/bin/env python3
"""Operations Dashboard Pilot Kit — CSV -> single offline HTML dashboard.

Zero dependencies (Python 3.9+ stdlib only), zero cost, no internet,
no server, no external libraries. The generated HTML works offline
by double-clicking it, on phone or desktop.

This is NOT Microsoft Power BI and produces no .pbix file. It is a
lightweight alternative that avoids paid Power BI sharing licences.
"""
import argparse
import csv
import html
import json
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

# Accepted header names (English + Arabic) mapped to canonical fields.
ALIASES = {
    "date": {"date", "day", "التاريخ", "تاريخ", "اليوم"},
    "category": {"category", "product", "service", "الفئة", "التصنيف", "المنتج", "الخدمة"},
    "channel": {"channel", "branch", "source", "القناة", "الفرع", "المصدر"},
    "revenue": {"revenue", "sales", "amount", "الإيراد", "الإيرادات", "المبيعات", "المبلغ"},
    "orders": {"orders", "transactions", "count", "الطلبات", "عدد الطلبات", "العمليات"},
    "cost": {"cost", "costs", "expense", "التكلفة", "المصروفات", "المصاريف"},
}
REQUIRED = ("date", "revenue", "orders")


class DataError(ValueError):
    pass


def _num(value, field, line):
    text = str(value).strip().replace(",", "").replace("٬", "")
    if text in ("", "-"):
        return 0.0
    try:
        return float(text)
    except ValueError:
        raise DataError(f"line {line}: '{field}' is not a number: {value!r}")


def parse_csv(path):
    """Read a CSV and return a list of normalized row dicts.

    Required columns: date (YYYY-MM-DD), revenue, orders.
    Optional: category, channel, cost. Arabic headers accepted.
    """
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            raise DataError("CSV has no header row")
        colmap = {}
        for raw in reader.fieldnames:
            key = (raw or "").strip().lower()
            for canon, names in ALIASES.items():
                if key in names and canon not in colmap:
                    colmap[canon] = raw
        missing = [f for f in REQUIRED if f not in colmap]
        if missing:
            raise DataError(
                "missing required column(s): " + ", ".join(missing)
                + " (accepted headers: date/revenue/orders or التاريخ/المبيعات/الطلبات)"
            )
        rows = []
        for i, raw in enumerate(reader, start=2):
            if not any((v or "").strip() for v in raw.values()):
                continue
            dtext = (raw[colmap["date"]] or "").strip()
            try:
                d = date.fromisoformat(dtext[:10])
            except ValueError:
                raise DataError(f"line {i}: bad date {dtext!r}, expected YYYY-MM-DD")
            rows.append({
                "date": d.isoformat(),
                "category": (raw.get(colmap.get("category", ""), "") or "—").strip() or "—",
                "channel": (raw.get(colmap.get("channel", ""), "") or "—").strip() or "—",
                "revenue": _num(raw[colmap["revenue"]], "revenue", i),
                "orders": _num(raw[colmap["orders"]], "orders", i),
                "cost": _num(raw[colmap["cost"]], "cost", i) if "cost" in colmap else None,
            })
    if not rows:
        raise DataError("CSV has no data rows")
    rows.sort(key=lambda r: r["date"])
    return rows


def compute_kpis(rows):
    revenue = sum(r["revenue"] for r in rows)
    orders = sum(r["orders"] for r in rows)
    has_cost = any(r["cost"] is not None for r in rows)
    cost = sum(r["cost"] or 0 for r in rows) if has_cost else None
    by_cat, by_chan, by_day = defaultdict(float), defaultdict(float), defaultdict(float)
    for r in rows:
        by_cat[r["category"]] += r["revenue"]
        by_chan[r["channel"]] += r["revenue"]
        by_day[r["date"]] += r["revenue"]
    days = sorted(by_day)
    return {
        "revenue": revenue,
        "orders": orders,
        "aov": revenue / orders if orders else 0.0,
        "cost": cost,
        "profit": (revenue - cost) if cost is not None else None,
        "margin_pct": ((revenue - cost) / revenue * 100) if cost is not None and revenue else None,
        "days": len(days),
        "start": days[0],
        "end": days[-1],
        "avg_daily_revenue": revenue / len(days) if days else 0.0,
        "best_category": max(by_cat, key=by_cat.get) if by_cat else None,
        "best_channel": max(by_chan, key=by_chan.get) if by_chan else None,
        "by_category": dict(sorted(by_cat.items(), key=lambda kv: -kv[1])),
        "by_channel": dict(sorted(by_chan.items(), key=lambda kv: -kv[1])),
        "by_day": dict(sorted(by_day.items())),
    }


def compute_alerts(rows):
    """Return list of alert dicts {level, code, detail}."""
    alerts = []
    by_day = defaultdict(float)
    cat_rev, cat_cost = defaultdict(float), defaultdict(float)
    for r in rows:
        by_day[r["date"]] += r["revenue"]
        cat_rev[r["category"]] += r["revenue"]
        if r["cost"] is not None:
            cat_cost[r["category"]] += r["cost"]
    days = sorted(by_day)
    if len(days) >= 14:
        last7 = sum(by_day[d] for d in days[-7:])
        prev7 = sum(by_day[d] for d in days[-14:-7])
        if prev7 > 0:
            change = (last7 - prev7) / prev7 * 100
            if change <= -15:
                alerts.append({"level": "danger", "code": "revenue_drop",
                               "detail": f"آخر 7 أيام أقل {abs(change):.0f}% من الـ7 اللي قبلهم / last 7 days down {abs(change):.0f}% vs prior 7"})
            elif change >= 15:
                alerts.append({"level": "good", "code": "revenue_growth",
                               "detail": f"آخر 7 أيام أعلى {change:.0f}% من الـ7 اللي قبلهم / last 7 days up {change:.0f}% vs prior 7"})
    for cat in sorted(cat_cost):
        if cat_cost[cat] > cat_rev[cat]:
            alerts.append({"level": "danger", "code": "negative_margin",
                           "detail": f"تكلفة «{cat}» أعلى من إيرادها / cost exceeds revenue for '{cat}'"})
    if days:
        span = (date.fromisoformat(days[-1]) - date.fromisoformat(days[0])).days + 1
        missing = span - len(days)
        if missing > 0:
            alerts.append({"level": "warn", "code": "missing_days",
                           "detail": f"{missing} يوم من غير بيانات داخل الفترة / {missing} day(s) with no data in range"})
    zero_days = [d for d in days if by_day[d] == 0]
    if zero_days:
        alerts.append({"level": "warn", "code": "zero_revenue_days",
                       "detail": f"{len(zero_days)} يوم بإيراد صفر / {len(zero_days)} zero-revenue day(s)"})
    return alerts


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title>
<style>
:root{--bg:#0f172a;--card:#1e293b;--txt:#f1f5f9;--mut:#94a3b8;--acc:#38bdf8;--ok:#4ade80;--warn:#fbbf24;--bad:#f87171}
*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,'Segoe UI',Tahoma,sans-serif;background:var(--bg);color:var(--txt);padding:16px}
h1{font-size:20px;margin:0 0 4px}.sub{color:var(--mut);font-size:13px;margin-bottom:14px}
.bar{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:14px}
select,input,button{background:var(--card);color:var(--txt);border:1px solid #334155;border-radius:8px;padding:8px 10px;font-size:14px}
button{cursor:pointer}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-bottom:14px}
.card{background:var(--card);border-radius:12px;padding:14px}.card .k{color:var(--mut);font-size:12px}.card .v{font-size:22px;font-weight:700;margin-top:4px}
.panel{background:var(--card);border-radius:12px;padding:14px;margin-bottom:14px}.panel h2{font-size:15px;margin:0 0 10px}
table{width:100%;border-collapse:collapse;font-size:14px}td,th{padding:7px 6px;border-bottom:1px solid #334155;text-align:start}
.alert{border-radius:8px;padding:10px 12px;margin-bottom:8px;font-size:14px;background:#334155}
.alert.danger{border-inline-start:4px solid var(--bad)}.alert.warn{border-inline-start:4px solid var(--warn)}.alert.good{border-inline-start:4px solid var(--ok)}
svg{width:100%;height:auto;display:block}.foot{color:var(--mut);font-size:12px;text-align:center;margin-top:8px}
</style></head><body>
<h1>__TITLE__</h1><div class="sub" id="sub"></div>
<div class="bar">
<select id="fCat"></select><select id="fChan"></select>
<input type="date" id="fFrom"><input type="date" id="fTo">
<button id="langBtn">EN</button><button id="resetBtn"></button>
</div>
<div id="alerts"></div>
<div class="grid" id="kpis"></div>
<div class="panel"><h2 id="tTrend"></h2><div id="trend"></div></div>
<div class="panel"><h2 id="tCat"></h2><div id="catChart"></div></div>
<div class="panel"><h2 id="tTable"></h2><table id="tbl"></table></div>
<div class="foot">__FOOTER__</div>
<script>
const DATA=__DATA__;
const L={ar:{dir:'rtl',allCat:'كل الفئات',allChan:'كل القنوات',reset:'إعادة تعيين',rev:'إجمالي الإيراد',ord:'الطلبات',aov:'متوسط قيمة الطلب',profit:'الربح',margin:'هامش الربح',daily:'متوسط الإيراد اليومي',trend:'الإيراد اليومي',cat:'الإيراد حسب الفئة',tbl:'تفصيل الفئات',catH:'الفئة',revH:'الإيراد',ordH:'الطلبات',shareH:'النسبة',rows:'صف',noData:'لا توجد بيانات مطابقة للفلاتر'},
en:{dir:'ltr',allCat:'All categories',allChan:'All channels',reset:'Reset',rev:'Total revenue',ord:'Orders',aov:'Avg order value',profit:'Profit',margin:'Margin',daily:'Avg daily revenue',trend:'Daily revenue',cat:'Revenue by category',tbl:'Category breakdown',catH:'Category',revH:'Revenue',ordH:'Orders',shareH:'Share',rows:'rows',noData:'No data matches the filters'}};
let lang='__LANG__';
const $=id=>document.getElementById(id);
const fmt=n=>n.toLocaleString(lang==='ar'?'ar-EG':'en-US',{maximumFractionDigits:0});
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function uniq(k){return [...new Set(DATA.map(r=>r[k]))].sort()}
function fillSel(el,vals,label){el.innerHTML='<option value="">'+esc(label)+'</option>'+vals.map(v=>'<option>'+esc(v)+'</option>').join('')}
function filtered(){const c=$('fCat').value,ch=$('fChan').value,f=$('fFrom').value,t=$('fTo').value;
 return DATA.filter(r=>(!c||r.category===c)&&(!ch||r.channel===ch)&&(!f||r.date>=f)&&(!t||r.date<=t))}
function bars(pairs,color){if(!pairs.length)return'';const max=Math.max(...pairs.map(p=>p[1]))||1;
 return '<svg viewBox="0 0 600 '+pairs.length*34+'">'+pairs.map((p,i)=>{const w=Math.max(2,p[1]/max*330);
 return '<text x="0" y="'+(i*34+18)+'" fill="#cbd5e1" font-size="13">'+esc(String(p[0]).slice(0,22))+'</text><rect x="170" y="'+(i*34+4)+'" width="'+w+'" height="20" rx="4" fill="'+color+'"/><text x="'+(176+w)+'" y="'+(i*34+19)+'" fill="#f1f5f9" font-size="13">'+fmt(p[1])+'</text>'}).join('')+'</svg>'}
function line(pairs){if(pairs.length<2)return bars(pairs,'#38bdf8');const max=Math.max(...pairs.map(p=>p[1]))||1,W=600,H=180;
 const pts=pairs.map((p,i)=>(i/(pairs.length-1)*W).toFixed(1)+','+(H-10-p[1]/max*(H-30)).toFixed(1)).join(' ');
 return '<svg viewBox="0 0 '+W+' '+H+'"><polyline points="'+pts+'" fill="none" stroke="#38bdf8" stroke-width="2.5"/></svg><div style="color:#94a3b8;font-size:12px">'+esc(pairs[0][0])+' ←→ '+esc(pairs[pairs.length-1][0])+' · max '+fmt(max)+'</div>'}
function render(){const t=L[lang];document.documentElement.lang=lang;document.documentElement.dir=t.dir;
 $('langBtn').textContent=lang==='ar'?'EN':'عربي';$('resetBtn').textContent=t.reset;
 $('tTrend').textContent=t.trend;$('tCat').textContent=t.cat;$('tTable').textContent=t.tbl;
 const rows=filtered();
 const rev=rows.reduce((s,r)=>s+r.revenue,0),ord=rows.reduce((s,r)=>s+r.orders,0);
 const hasCost=rows.some(r=>r.cost!==null),cost=rows.reduce((s,r)=>s+(r.cost||0),0);
 const days=new Set(rows.map(r=>r.date)).size;
 $('sub').textContent=rows.length?rows[0].date+' ←→ '+rows[rows.length-1].date+' · '+rows.length+' '+t.rows:t.noData;
 const cards=[[t.rev,fmt(rev)],[t.ord,fmt(ord)],[t.aov,ord?fmt(rev/ord):'—'],[t.daily,days?fmt(rev/days):'—']];
 if(hasCost){cards.push([t.profit,fmt(rev-cost)],[t.margin,rev?((rev-cost)/rev*100).toFixed(1)+'%':'—'])}
 $('kpis').innerHTML=cards.map(c=>'<div class="card"><div class="k">'+esc(c[0])+'</div><div class="v">'+esc(c[1])+'</div></div>').join('');
 const byDay={},byCat={};
 rows.forEach(r=>{byDay[r.date]=(byDay[r.date]||0)+r.revenue;const c=byCat[r.category]=byCat[r.category]||{rev:0,ord:0};c.rev+=r.revenue;c.ord+=r.orders});
 $('trend').innerHTML=line(Object.entries(byDay).sort());
 const catPairs=Object.entries(byCat).map(([k,v])=>[k,v.rev]).sort((a,b)=>b[1]-a[1]);
 $('catChart').innerHTML=bars(catPairs,'#4ade80');
 $('tbl').innerHTML='<tr><th>'+t.catH+'</th><th>'+t.revH+'</th><th>'+t.ordH+'</th><th>'+t.shareH+'</th></tr>'+
  catPairs.map(([k,v])=>'<tr><td>'+esc(k)+'</td><td>'+fmt(v)+'</td><td>'+fmt(byCat[k].ord)+'</td><td>'+(rev?(v/rev*100).toFixed(1):0)+'%</td></tr>').join('');
 // alerts on filtered data
 const al=[];const dkeys=Object.keys(byDay).sort();
 if(dkeys.length>=14){const s=a=>a.reduce((x,d)=>x+byDay[d],0);const l7=s(dkeys.slice(-7)),p7=s(dkeys.slice(-14,-7));
  if(p7>0){const ch=(l7-p7)/p7*100;if(ch<=-15)al.push(['danger','⚠ '+(lang==='ar'?'الإيراد نازل ':'Revenue down ')+Math.abs(ch).toFixed(0)+'% '+(lang==='ar'?'(آخر 7 أيام مقابل اللي قبلهم)':'(last 7d vs prior 7d)')]);
  else if(ch>=15)al.push(['good','▲ '+(lang==='ar'?'الإيراد طالع ':'Revenue up ')+ch.toFixed(0)+'% '+(lang==='ar'?'(آخر 7 أيام مقابل اللي قبلهم)':'(last 7d vs prior 7d)')])}}
 $('alerts').innerHTML=al.map(a=>'<div class="alert '+a[0]+'">'+esc(a[1])+'</div>').join('');
}
function init(){const t=L[lang];fillSel($('fCat'),uniq('category'),t.allCat);fillSel($('fChan'),uniq('channel'),t.allChan);render()}
['fCat','fChan','fFrom','fTo'].forEach(id=>$(id).addEventListener('change',render));
$('resetBtn').onclick=()=>{$('fCat').value='';$('fChan').value='';$('fFrom').value='';$('fTo').value='';render()};
$('langBtn').onclick=()=>{lang=lang==='ar'?'en':'ar';const c=$('fCat').value,ch=$('fChan').value;init();$('fCat').value=c;$('fChan').value=ch;render()};
init();
</script></body></html>
"""


def build_html(rows, title="لوحة متابعة العمليات / Operations Dashboard", lang="ar",
               footer="ملف واحد يعمل بدون إنترنت — البيانات مضمّنة فيه، شاركه بحذر / Single offline file — data is embedded, share with care"):
    data = json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")
    return (HTML_TEMPLATE
            .replace("__TITLE__", html.escape(title))
            .replace("__FOOTER__", html.escape(footer))
            .replace("__LANG__", lang if lang in ("ar", "en") else "ar")
            .replace("__DATA__", data))


def main(argv=None):
    ap = argparse.ArgumentParser(description="CSV -> single offline HTML operations dashboard (zero cost, no Power BI licence needed)")
    ap.add_argument("csv", help="input CSV (date,revenue,orders[,category,channel,cost])")
    ap.add_argument("-o", "--output", default="dashboard.html")
    ap.add_argument("--title", default="لوحة متابعة العمليات / Operations Dashboard")
    ap.add_argument("--lang", choices=["ar", "en"], default="ar")
    args = ap.parse_args(argv)
    try:
        rows = parse_csv(args.csv)
    except (DataError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    Path(args.output).write_text(build_html(rows, args.title, args.lang), encoding="utf-8")
    k = compute_kpis(rows)
    print(f"OK: {len(rows)} rows, {k['start']}..{k['end']}, revenue={k['revenue']:,.0f}, "
          f"orders={k['orders']:,.0f}, AOV={k['aov']:,.0f} -> {args.output}")
    for a in compute_alerts(rows):
        print(f"  [{a['level']}] {a['detail']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
