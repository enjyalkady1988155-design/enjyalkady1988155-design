// اختبارات خفيفة: node tests/test.js — بدون أي تثبيت
"use strict";
const fs = require("fs"), path = require("path");
const { OPPORTUNITIES, SKILLS } = require("../data.js");
const L = require("../logic.js");
let pass = 0, fail = 0;
function ok(cond, name) { if (cond) { pass++; console.log("✓", name); } else { fail++; console.log("✗ FAIL:", name); } }

// 1) البيانات
ok(OPPORTUNITIES.length >= 24, `عدد الفرص >= 24 (الفعلي: ${OPPORTUNITIES.length})`);
const ids = new Set(OPPORTUNITIES.map(o => o.id));
ok(ids.size === OPPORTUNITIES.length, "كل الـ IDs فريدة");
let complete = true;
for (const o of OPPORTUNITIES) {
  const bad = !o.title || !o.category || !o.market || !o.summary || !o.channels || !o.risk ||
    ![30, 60, 120].includes(o.minutesPerDay) || !(o.skill in SKILLS) ||
    typeof o.costEGP !== "number" || o.costEGP < 0 ||
    !Array.isArray(o.speedDays) || o.speedDays.length !== 2 || o.speedDays[0] > o.speedDays[1] || o.speedDays[0] < 1 ||
    !Array.isArray(o.steps3) || o.steps3.length !== 3 || o.steps3.some(s => !s || s.length < 10);
  if (bad) { complete = false; console.log("  بيانات ناقصة:", o.id); }
}
ok(complete, "كل فرصة مكتملة: فئة/وقت/مهارة/تكلفة/سرعة/3 خطوات/تحذير");
ok(OPPORTUNITIES.filter(o => o.costEGP === 0).length >= 20, "أغلب الفرص صفر تكلفة فعليًا");
ok(OPPORTUNITIES.every(o => /مصر|GCC|الخليج|مغتربين|عالمي/.test(o.market)), "كل الفرص مصر/GCC");

// 2) الفلترة
const base = { minutes: 60, skill: "any", maxSpeedDays: 30, zeroCostOnly: true, category: "any", query: "" };
const r1 = L.filterAndRank(OPPORTUNITIES, base);
ok(r1.length > 0 && r1.every(r => r.opp.minutesPerDay <= 60 && r.opp.costEGP === 0 && r.opp.speedDays[0] <= 30),
   `فلترة (ساعة/صفر/شهر) صحيحة: ${r1.length} نتيجة`);
const rZero = L.filterAndRank(OPPORTUNITIES, { ...base, minutes: 999, maxSpeedDays: 999 });
ok(rZero.every(r => r.opp.costEGP === 0), "فلتر صفر التكلفة يستبعد أي تكلفة");
const rSkill = L.filterAndRank(OPPORTUNITIES, { ...base, skill: "writing" });
ok(rSkill.length > 0 && rSkill.every(r => r.opp.skill === "writing" || r.opp.skill === "none"),
   `فلتر المهارة (كتابة) صحيح: ${rSkill.length} نتيجة`);
const rSearch = L.filterAndRank(OPPORTUNITIES, { ...base, minutes: 999, maxSpeedDays: 999, zeroCostOnly: false, query: "عيادات" });
ok(rSearch.length >= 2 && rSearch.every(r => JSON.stringify(r.opp).includes("عيادات")),
   `البحث (عيادات) صحيح: ${rSearch.length} نتيجة`);
const rNone = L.filterAndRank(OPPORTUNITIES, { ...base, query: "كلمة-مش-موجودة-أبدًا" });
ok(rNone.length === 0, "بحث بلا نتائج يرجع قائمة فارغة بدون خطأ");

// 3) الترتيب والنقاط
ok(r1.every((r, i) => i === 0 || r1[i - 1].score >= r.score), "الترتيب تنازلي بالنقاط");
ok(r1.every(r => r.score >= 0 && r.score <= 100 && r.reasons.length === 4), "النقاط 0–100 مع 4 أسباب شفافة");
const fast = OPPORTUNITIES.find(o => o.id === "whatsapp-bookings");
const slow = OPPORTUNITIES.find(o => o.id === "niche-channel");
ok(L.score(fast, base).total > L.score(slow, base).total, "الأسرع دخلًا يتفوق على الأبطأ في النقاط");

// 4) خطة 7 أيام
const plan = L.plan7(fast);
ok(plan.days.length === 7 && plan.days.every(d => d.length > 15), "الخطة 7 أيام مكتملة");
ok(plan.text.includes(fast.title) && plan.text.includes(fast.risk) && plan.text.includes("اليوم 7"),
   "نص الخطة القابل للنسخ يشمل العنوان والتنبيه واليوم السابع");
ok(OPPORTUNITIES.every(o => L.plan7(o).days.length === 7), "خطة سليمة لكل فرصة");

// 5) ملفات التطبيق: لا CDN/مكتبات خارجية، RTL موجود
const dir = path.join(__dirname, "..");
const html = fs.readFileSync(path.join(dir, "index.html"), "utf8");
ok(html.includes('dir="rtl"') && html.includes('lang="ar"'), "الصفحة عربي RTL");
const allSrc = ["index.html", "app.js", "data.js", "logic.js", "styles.css"]
  .map(f => fs.readFileSync(path.join(dir, f), "utf8")).join("\n");
const srcNoOwnUrl = allSrc.split("https://side-hustle-hub-six.vercel.app/").join("");
ok(!/https?:\/\//.test(srcNoOwnUrl), "صفر روابط خارجية/CDN (عدا رابط الأداة نفسه للمشاركة) — يعمل offline");
ok(html.includes('property="og:title"') && html.includes('id="share-btn"') && html.includes('id="order-btn"'),
   "معاينة مشاركة OG + زر مشاركة + زر طلب خطة مخصصة موجودون");
ok(fs.existsSync(path.join(dir, "manifest.webmanifest")) && fs.existsSync(path.join(dir, "sw.js")),
   "PWA: manifest + service worker موجودان");
JSON.parse(fs.readFileSync(path.join(dir, "manifest.webmanifest"), "utf8"));
ok(true, "manifest JSON سليم");

console.log(`\nالنتيجة: ${pass} ناجح، ${fail} فاشل`);
process.exit(fail ? 1 : 0);
