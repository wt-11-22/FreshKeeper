/* 手机离线引擎单元测试：node tests/webui_engine.test.js */
"use strict";
const assert = require("node:assert/strict");
const { LocalEngine, createMemoryStorage, DB_KEY } = require("../freshkeeper/webui/local-engine.js");

let passed = 0;
function test(name, fn) {
  try { fn(); passed++; console.log("  ok", name); }
  catch (e) { console.error("  FAIL", name, "\n", e.stack); process.exitCode = 1; }
}
const fresh = () => new LocalEngine(createMemoryStorage());
const today = () => new Date().toLocaleDateString("sv-SE");
const addDays = (iso, n) => new Date(Date.parse(iso + "T00:00:00Z") + n * 86400000).toISOString().slice(0, 10);

console.log("FreshKeeper offline engine tests");

test("预设匹配按最长关键词、显式参数优先", () => {
  const e = fresh();
  const d = e.handle("GET", "/api/presets", { q: ["小青菜"] });
  assert.equal(d.preset.matched_key, "青菜");
  assert.equal(d.preset.shelf_life_days, 3);
  const a = e.addItem({ name: "牛奶", days: 1 });
  assert.equal(a.days_left, 1);
  assert.equal(a.status_key, "urgent");
});

test("添加、编辑、部分消耗与金额折算", () => {
  const e = fresh();
  const a = e.addItem({ name: "鸡蛋", quantity: 10, unit: "个", days: 10, price: 12 });
  e.updateItem(a.id, { price: 20 });
  const half = e.consumeItem(a.id, { quantity: 5 });
  assert.equal(half.quantity, 5);
  assert.equal(half.price, 10);
  const events = e.handle("GET", "/api/events");
  assert.equal(events[0].amount, 10);
  assert.equal(events[0].action, "consume");
  const done = e.consumeItem(a.id, {});
  assert.equal(done.consumed_at, today());
  assert.equal(e.handle("GET", "/api/state").items.length, 0);
});

test("保质期状态分级与今日提醒排序", () => {
  const e = fresh();
  e.addItem({ name: "苹果", days: 20 });
  e.addItem({ name: "青菜", days: 0 });
  e.addItem({ name: "过期奶", expires_at: addDays(today(), -2) });
  const s = e.snapshot();
  assert.equal(s.items.length, 3);
  assert.equal(s.alerts[0].item.name, "过期奶");
  assert.equal(s.alerts[1].status, "今天到期");
  assert.equal(s.stats.expired_count, 1);
});

test("菜谱推荐优先临期食材且一键做菜扣减库存", () => {
  const e = fresh();
  e.addItem({ name: "西红柿", quantity: 3, days: 1 });
  e.addItem({ name: "鸡蛋", quantity: 4, days: 20 });
  const s = e.snapshot();
  assert.equal(s.suggestions[0].name, "西红柿炒蛋");
  const res = e.handle("POST", "/api/cook", {}, { name: "西红柿炒蛋" });
  assert.equal(res.used.length, 2);
  const items = e.handle("GET", "/api/items");
  assert.equal(items.find((i) => i.name === "西红柿").quantity, 2);
});

test("常备清单、采购缺口与买入库闭环", () => {
  const e = fresh();
  e.addStaple({ name: "鸡蛋", min_quantity: 6, unit: "个" });
  e.addItem({ name: "鸡蛋", quantity: 2, days: 20, unit: "个" });
  const shop = e.handle("GET", "/api/shopping");
  assert.equal(shop.length, 1);
  assert.equal(shop[0].needed, 4);
  e.handle("POST", "/api/shopping/purchase", {}, { name: "鸡蛋", quantity: 4, unit: "个" });
  assert.equal(e.handle("GET", "/api/shopping").length, 0);
  e.handle("DELETE", "/api/staples/" + encodeURIComponent("鸡蛋"));
  assert.equal(e.handle("GET", "/api/staples").length, 0);
});

test("统计口径与周期切换", () => {
  const e = fresh();
  e.seedDemo();
  const s = e.snapshot(7);
  assert.equal(s.stats.days, 7);
  assert.ok(s.stats.consume_count > 0);
  assert.ok(s.stats.waste_amount > 0);
  assert.ok(s.stats.waste_rate > 0 && s.stats.waste_rate < 1);
});

test("备份导出与合并恢复、清空", () => {
  const e = fresh();
  e.addItem({ name: "豆腐", days: 3, price: 3.5 });
  const backup = e.handle("GET", "/api/backup");
  assert.equal(backup.format, "freshkeeper-backup");
  e.handle("POST", "/api/reset", {});
  assert.equal(e.handle("GET", "/api/items").length, 0);
  const res = e.handle("POST", "/api/backup", {}, { payload: backup, merge: true });
  assert.equal(res.items, 1);
  assert.ok(e.handle("GET", "/api/items").some((i) => i.name === "豆腐"));
});

test("数据持久化到 localStorage 后可重新加载", () => {
  const backend = createMemoryStorage();
  const e1 = new LocalEngine(backend);
  e1.addItem({ name: "牛奶", days: 5 });
  assert.ok(backend.getItem(DB_KEY));
  const e2 = new LocalEngine(backend);
  assert.equal(e2.handle("GET", "/api/items").length, 1);
});

test("未知接口与非法输入返回错误", () => {
  const e = fresh();
  assert.throws(() => e.handle("GET", "/api/nope"), /未知接口/);
  assert.throws(() => e.addItem({ name: "" }), /食材名称不能为空/);
  assert.throws(() => e.addItem({ name: "苹果", days: -1 }), /不能为负数/);
});

test("别名与拼音首字母检索、开封后保质期", () => {
  const e = fresh();
  const p = e.handle("GET", "/api/presets", { q: ["洋芋"] });
  assert.equal(p.preset.matched_key, "土豆");
  assert.equal(e.handle("GET", "/api/presets", { q: ["xhs"] }).preset.matched_key, "西红柿");
  const hits = e.handle("GET", "/api/presets", { q: ["番茄"], mode: ["search"] });
  assert.ok(hits.items.some((x) => x.name === "西红柿"));
  const milk = e.addItem({ name: "鲜奶", opened_at: e.snapshot().today });
  assert.equal(milk.opened_shelf_life_days, 3);
  assert.notEqual(milk.effective_expires_at, milk.expires_at);
  const opened = e.handle("PUT", `/api/items/${milk.id}`, {}, { opened: true });
  assert.ok(opened.opened_at);
  const backup = e.handle("GET", "/api/backup");
  assert.equal(backup.version, 2);
  e.markBackedUp();
  assert.equal(e.snapshot().last_backup_at, e.snapshot().today);
});

console.log(`passed ${passed} tests`);
