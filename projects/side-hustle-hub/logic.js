// Side Hustle Hub — منطق الفلترة والترتيب وخطة 7 أيام (نقي، قابل للاختبار في Node والمتصفح)
(function (root) {
  "use strict";

  // prefs: { minutes: 30|60|120|999, skill: 'any'|skillKey, maxSpeedDays: 7|14|30|999,
  //          zeroCostOnly: bool, query: string, category: 'any'|string }
  function matches(opp, prefs) {
    if (opp.minutesPerDay > prefs.minutes) return false;
    if (prefs.skill !== "any" && opp.skill !== prefs.skill && opp.skill !== "none") return false;
    if (opp.speedDays[0] > prefs.maxSpeedDays) return false;
    if (prefs.zeroCostOnly && opp.costEGP > 0) return false;
    if (prefs.category && prefs.category !== "any" && opp.category !== prefs.category) return false;
    if (prefs.query) {
      var hay = (opp.title + " " + opp.summary + " " + opp.category + " " + opp.market + " " + opp.channels).toLowerCase();
      if (hay.indexOf(prefs.query.trim().toLowerCase()) === -1) return false;
    }
    return true;
  }

  // نقاط شفافة من 100: سرعة أول فلوس 35 + صفر تكلفة 20 + ملاءمة الوقت 20 + ملاءمة المهارة 25
  function score(opp, prefs) {
    var reasons = [];
    var speedScore = Math.max(0, Math.round(35 - opp.speedDays[0] * 0.7));
    reasons.push("سرعة أول دخل (من " + opp.speedDays[0] + " يوم تقريبًا): " + speedScore + "/35");

    var costScore = opp.costEGP === 0 ? 20 : 8;
    reasons.push(opp.costEGP === 0 ? "تكلفة بداية صفر: 20/20" : "تكلفة بداية بسيطة (~" + opp.costEGP + " ج): 8/20");

    var timeScore = opp.minutesPerDay <= prefs.minutes ? 20 : Math.max(0, 20 - Math.round((opp.minutesPerDay - prefs.minutes) / 6));
    reasons.push("محتاجة " + opp.minutesPerDay + " دقيقة/يوم: " + timeScore + "/20");

    var skillScore;
    if (prefs.skill === "any") { skillScore = 15; reasons.push("المهارة: لم تُحدد، نقطة محايدة: 15/25"); }
    else if (opp.skill === prefs.skill) { skillScore = 25; reasons.push("مطابقة لمهارتك: 25/25"); }
    else if (opp.skill === "none") { skillScore = 18; reasons.push("لا تحتاج مهارة خاصة: 18/25"); }
    else { skillScore = 0; reasons.push("مهارة مختلفة عن اختيارك: 0/25"); }

    return { total: speedScore + costScore + timeScore + skillScore, reasons: reasons };
  }

  function filterAndRank(opportunities, prefs) {
    return opportunities
      .filter(function (o) { return matches(o, prefs); })
      .map(function (o) { var s = score(o, prefs); return { opp: o, score: s.total, reasons: s.reasons }; })
      .sort(function (a, b) { return b.score - a.score || a.opp.speedDays[0] - b.opp.speedDays[0]; });
  }

  function plan7(opp) {
    var days = [
      "اليوم 1: " + opp.steps3[0],
      "اليوم 2: " + opp.steps3[1],
      "اليوم 3: " + opp.steps3[2],
      "اليوم 4: تابع كل الردود، ورد على المهتمين بعرض واضح: ماذا سيستلم، في كم يوم، وبكم — مع دفعة مقدمة قبل بدء التنفيذ.",
      "اليوم 5: نفّذ أول نسخة صغيرة لأول عميل/تجربة، ووثّق النتيجة بصورة أو لقطة شاشة (بإذن العميل).",
      "اليوم 6: اطلب تقييمًا مكتوبًا، وكرر التواصل مع قائمة جديدة بنفس القناة: " + opp.channels + ".",
      "اليوم 7: راجع الأرقام بصدق: كم تواصلت، كم رد، كم دفع. إن لم يرد أحد، غيّر العرض أو القناة قبل تغيير الفرصة نفسها."
    ];
    return {
      title: opp.title,
      warning: opp.risk,
      days: days,
      text: "خطة 7 أيام — " + opp.title + "\n" +
        "الوقت اليومي: " + opp.minutesPerDay + " دقيقة | تكلفة البداية: " +
        (opp.costEGP === 0 ? "صفر" : "~" + opp.costEGP + " جنيه") +
        " | أول دخل تقديري: " + opp.speedDays[0] + "–" + opp.speedDays[1] + " يوم (تقدير لا وعد)\n\n" +
        days.join("\n") + "\n\nتنبيه: " + opp.risk
    };
  }

  root.SH_LOGIC = { matches: matches, score: score, filterAndRank: filterAndRank, plan7: plan7 };
  if (typeof module !== "undefined" && module.exports) module.exports = root.SH_LOGIC;
})(typeof window !== "undefined" ? window : globalThis);
