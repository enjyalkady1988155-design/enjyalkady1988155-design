// اختبار منطق نسخة HTML بنفس بروفايل المثال — يثبت تطابق الواجهة مع المحرك
const fs = require("fs"), assert = require("assert");
const html = fs.readFileSync(__dirname + "/../index.html", "utf8");
const script = html.match(/<script>([\s\S]*)<\/script>/)[1];
global.localStorage = { _d: {}, getItem(k){return this._d[k]||null;}, setItem(k,v){this._d[k]=v;} };
global.document = { getElementById: () => ({ innerHTML: "", value: "" }) };
eval(script.replace("renderTracker();", "") + "\nglobal.match=match;global.saveApp=saveApp;global.setStatus=setStatus;global.toggleDoc=toggleDoc;global.store=store;");
const p = {name:"x",nationality:"EG",degree_target:"masters",field:"engineering",gpa:3.4,ielts:7.0,age:26,work_years:3};
const res = match(p);
assert.strictEqual(res.length, 12);
const eligible = res.filter(r => r.eligible);
assert.ok(eligible.length >= 8, "eligible=" + eligible.length);
saveApp(eligible[0].s.id); saveApp(eligible[0].s.id); // تكرار ممنوع
assert.strictEqual(store.applications.length, 1);
setStatus(eligible[0].s.id, "preparing");
toggleDoc(eligible[0].s.id, 0);
const saved = JSON.parse(localStorage.getItem("scholarship_os"));
assert.strictEqual(saved.applications[0].status, "preparing");
assert.strictEqual(saved.applications[0].checklist[0].done, true);
console.log("HTML OK: eligible=" + eligible.length + "/12, top=" + eligible[0].s.id + " score=" + eligible[0].score + ", save-to-apply persisted");
