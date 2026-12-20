#!/usr/bin/env python3
"""Generate SYNTHETIC demo data (not a real client). Deterministic seed."""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

rng = random.Random(42)
cats = [("خدمات تجميل", 900), ("منتجات عناية", 450), ("استشارات", 600)]
chans = ["انستجرام", "واتساب", "الفرع"]
out = Path(__file__).with_name("sample_synthetic.csv")
start = date(2026, 9, 22)
with open(out, "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["date", "category", "channel", "revenue", "orders", "cost"])
    n = 0
    for i in range(90):
        d = start + timedelta(days=i)
        weekend = 0.55 if d.weekday() in (4, 5) else 1.0
        trend = 1 + i / 300  # gentle growth
        dip = 0.6 if i >= 83 else 1.0  # last week dip -> triggers alert
        for cat, base in cats:
            for ch in chans:
                orders = max(0, round(rng.gauss(6, 2.5) * weekend * trend * dip))
                if orders == 0:
                    continue
                revenue = round(orders * base * rng.uniform(0.85, 1.2))
                cost = round(revenue * rng.uniform(0.45, 0.7))
                w.writerow([d.isoformat(), cat, ch, revenue, orders, cost])
                n += 1
print(f"SYNTHETIC sample: {n} rows -> {out}")
