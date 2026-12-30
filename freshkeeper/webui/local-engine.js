/* FreshKeeper 手机离线引擎：在浏览器内完整复刻 WebService 的数据逻辑。
 * 数据只写入设备本地 localStorage，不依赖电脑、不联网、不上传。
 * 与 Python 端 freshkeeper/web.py 保持相同的接口契约。
 */
(function (root, factory) {
  const data = (typeof module === "object" && module.exports)
    ? require("./data.js")
    : root.FK_DATA;
  const value = factory(data);
  if (typeof module === "object" && module.exports) module.exports = value;
  else root.FK_LOCAL = value;
})(typeof globalThis !== "undefined" ? globalThis : this, (FK_DATA) => {
  "use strict";

  const DB_KEY = "fk_local_db_v3";
  const STATUS_KEYS = {
    "已过期": "expired", "今天到期": "today", "紧急(1-2天)": "urgent",
    "临期(3-7天)": "soon", "新鲜": "fresh",
  };
  const STATUS_WEIGHT = { "已过期": 0, "今天到期": 10, "紧急(1-2天)": 8, "临期(3-7天)": 5, "新鲜": 1 };
  const STATUS_ORDER = { "已过期": 0, "今天到期": 1, "紧急(1-2天)": 2, "临期(3-7天)": 3, "新鲜": 4 };
  const PRESET_KEYS = Object.keys(FK_DATA.presetData).sort((a, b) => b.length - a.length || a.localeCompare(b));
  const ALIASES = FK_DATA.aliases || {};
  const CHAR_INITIALS = FK_DATA.charInitials || {};
  const ALT_INITIALS = FK_DATA.altInitials || {};
  const OPENED_DATA = FK_DATA.openedData || {};
  const OPENED_CAT_DEFAULTS = FK_DATA.openedCategoryDefaults || {};
  const OPENED_KEYS = Object.keys(OPENED_DATA).sort((a, b) => b.length - a.length || a.localeCompare(b));

  const canonicalName = (name) => {
    const clean = str(name);
    for (const [canonical, list] of Object.entries(ALIASES)) {
      if (clean === canonical || list.includes(clean)) return canonical;
    }
    return clean;
  };
  function initialVariants(text) {
    const chars = Array.from(str(text).toLowerCase());
    const base = () => chars.map((c) => CHAR_INITIALS[c] || (c.charCodeAt(0) < 128 && /[a-z0-9]/.test(c) ? c : "")).join("");
    const out = new Set([base()]);
    chars.forEach((ch, idx) => {
      if (ALT_INITIALS[ch]) {
        const alt = chars.slice();
        alt[idx] = ALT_INITIALS[ch];
        out.add(alt.map((c) => CHAR_INITIALS[c] || (c.charCodeAt(0) < 128 && /[a-z0-9]/.test(c) ? c : "")).join(""));
      }
    });
    return [...out].filter(Boolean);
  }
  function termsFor(name) {
    const clean = str(name);
    if (!clean) return [];
    const base = canonicalName(clean);
    const raw = new Set([clean.toLowerCase(), base.toLowerCase()]);
    (ALIASES[base] || []).forEach((a) => raw.add(a.toLowerCase()));
    const out = new Set(raw);
    raw.forEach((t) => initialVariants(t).forEach((v) => out.add(v)));
    return [...out];
  }
  function aliasMatches(query, name) {
    const q = str(query).toLowerCase();
    if (!q) return true;
    const qv = initialVariants(q);
    if (termsFor(name).some((t) => t.includes(q) || qv.some((v) => t.includes(v)))) return true;
    return str(name).toLowerCase().includes(q);
  }
  function openedDaysFor(name, category) {
    const clean = canonicalName(str(name));
    if (Object.prototype.hasOwnProperty.call(OPENED_DATA, clean)) return OPENED_DATA[clean];
    for (const key of OPENED_KEYS) if (clean.includes(key)) return OPENED_DATA[key];
    return OPENED_CAT_DEFAULTS[category] ?? null;
  }

  const fail = (status, message) => {
    const e = new Error(message);
    e.status = status;
    throw e;
  };
  const str = (v, d = "") => (v === null || v === undefined ? d : String(v)).trim();
  const num = (v, d = 0) => {
    if (v === null || v === undefined || v === "") return d;
    const n = Number(v);
    return Number.isFinite(n) ? n : NaN;
  };
  const round = (v, p = 2) => Number(Math.round(Number(v) + "e" + p) + "e-" + p);
  const pad = (n) => String(n).padStart(2, "0");

  function todayISO() {
    const d = new Date();
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  }
  function utcMs(iso) {
    const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || ""));
    if (!m) return NaN;
    return Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
  }
  function validDate(iso) {
    return Number.isFinite(utcMs(iso));
  }
  function addDays(iso, days) {
    return new Date(utcMs(iso) + Number(days) * 86400000).toISOString().slice(0, 10);
  }
  function dayDiff(a, b) {
    return Math.round((utcMs(a) - utcMs(b)) / 86400000);
  }

  function suggestPreset(name, category) {
    const clean = str(name);
    const canonical = canonicalName(clean);
    let matchedKey = "";
    let payload = null;
    if (canonical) {
      if (Object.prototype.hasOwnProperty.call(FK_DATA.presetData, canonical)) {
        matchedKey = canonical;
        payload = FK_DATA.presetData[canonical];
      } else {
        for (const key of PRESET_KEYS) {
          if (canonical.includes(key) || clean.includes(key)) { matchedKey = key; payload = FK_DATA.presetData[key]; break; }
        }
        // 拼音首字母（td / xhs / nn）
        if (!payload && /^[a-z]+$/.test(clean.toLowerCase())) {
          const q = clean.toLowerCase();
          const pool = [...new Set([...Object.keys(FK_DATA.presetData), ...Object.keys(ALIASES)])];
          const exact = pool.filter((k) => initialVariants(k).includes(q)).sort((a, b) => a.length - b.length || a.localeCompare(b));
          const partial = pool.filter((k) => initialVariants(k).some((v) => v.includes(q))).sort((a, b) => a.length - b.length || a.localeCompare(b));
          const pick = (exact[0] || partial[0]) || "";
          if (pick) {
            matchedKey = canonicalName(pick);
            payload = FK_DATA.presetData[matchedKey] || null;
          }
        }
      }
    }
    if (payload) {
      const cat = category || payload[2];
      return {
        shelf_life_days: payload[0], location: payload[1],
        category: cat, matched_key: matchedKey,
        opened_shelf_life_days: openedDaysFor(matchedKey, cat),
      };
    }
    const cat = FK_DATA.categories.includes(category) ? category : "其他";
    const def = FK_DATA.categoryDefaults[cat] || [7, "冷藏"];
    return {
      shelf_life_days: def[0],
      location: FK_DATA.locations.includes(def[1]) ? def[1] : "冷藏",
      category: cat, matched_key: "",
      opened_shelf_life_days: openedDaysFor(clean, cat),
    };
  }
  function describePreset(p) {
    const base = p.matched_key
      ? `按「${p.matched_key}」建议：${p.shelf_life_days} 天 / ${p.location}`
      : `默认建议：${p.shelf_life_days} 天 / ${p.location}`;
    return p.opened_shelf_life_days ? `${base}；开封后约 ${p.opened_shelf_life_days} 天` : base;
  }

  function namesMatch(a, b) {
    a = str(a); b = str(b);
    if (!a || !b) return false;
    if (a === b) return true;
    const short = a.length <= b.length ? a : b;
    const long = a.length <= b.length ? b : a;
    return short.length >= 2 && long.includes(short);
  }
  function findMatching(itemName, ingredient) {
    return namesMatch(itemName, ingredient) || namesMatch(ingredient, itemName);
  }

  function effectiveExpiry(item) {
    return item.opened_expires_at || item.expires_at;
  }
  function daysLeft(item, today) {
    return dayDiff(effectiveExpiry(item), today);
  }
  function statusOf(item, today) {
    const left = daysLeft(item, today);
    if (left < 0) return "已过期";
    if (left === 0) return "今天到期";
    if (left <= 2) return "紧急(1-2天)";
    if (left <= 7) return "临期(3-7天)";
    return "新鲜";
  }
  function activeItems(items) {
    return items.filter((i) => !i.consumed_at);
  }
  function serializeItem(item, today) {
    const status = statusOf(item, today);
    return {
      ...item,
      status,
      status_key: STATUS_KEYS[status] || "fresh",
      days_left: daysLeft(item, today),
      unit_price: round(item.quantity > 0 && item.price > 0 ? item.price / item.quantity : 0, 4),
    };
  }
  function alertItems(items, today, withinDays = 7) {
    return activeItems(items)
      .filter((i) => daysLeft(i, today) <= withinDays)
      .map((i) => ({ item: i, status: statusOf(i, today) }))
      .sort((a, b) =>
        (STATUS_ORDER[a.status] - STATUS_ORDER[b.status]) ||
        (daysLeft(a.item, today) - daysLeft(b.item, today)) ||
        a.item.name.localeCompare(b.item.name, "zh-CN"));
  }
  function computeStats(items, events, today, days) {
    days = Math.max(1, Math.min(365, Number(days) || 30));
    const usable = activeItems(items);
    const since = addDays(today, -(days - 1));
    const period = events.filter((e) => String(e.happened_at || "") >= since);
    const consumedAmount = period.filter((e) => e.action === "consume").reduce((a, e) => a + Number(e.amount || 0), 0);
    const wasteAmount = period.filter((e) => e.action === "waste").reduce((a, e) => a + Number(e.amount || 0), 0);
    const denom = consumedAmount + wasteAmount;
    const byCat = {};
    period.filter((e) => e.action === "waste").forEach((e) => {
      const cat = str(e.category, "其他") || "其他";
      byCat[cat] = (byCat[cat] || 0) + Number(e.amount || 0);
    });
    const top = Object.entries(byCat)
      .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], "zh-CN"))
      .slice(0, 3);
    return {
      today, days,
      item_count: usable.length,
      total_value: round(usable.reduce((a, i) => a + Number(i.price || 0), 0)),
      expiring_count: usable.filter((i) => ["今天到期", "紧急(1-2天)", "临期(3-7天)"].includes(statusOf(i, today))).length,
      expired_count: usable.filter((i) => statusOf(i, today) === "已过期").length,
      add_count: period.filter((e) => e.action === "add").length,
      consume_count: period.filter((e) => e.action === "consume").length,
      waste_count: period.filter((e) => e.action === "waste").length,
      consumed_amount: round(consumedAmount),
      waste_amount: round(wasteAmount),
      waste_rate: denom > 0 ? round(wasteAmount / denom, 4) : 0,
      top_waste_categories: Object.fromEntries(top.map(([k, v]) => [k, round(v)])),
    };
  }
  function suggestRecipes(items, today, limit = 6) {
    const usable = activeItems(items).filter((i) => statusOf(i, today) !== "已过期");
    const out = [];
    for (const recipe of FK_DATA.recipes) {
      const matched = [], missing = [], urgent = [];
      let urgencyScore = 0;
      for (const ing of recipe.ingredients) {
        const hits = usable.filter((i) => findMatching(i.name, ing));
        if (hits.length) {
          matched.push(ing);
          for (const item of hits) {
            const weight = STATUS_WEIGHT[statusOf(item, today)] || 1;
            urgencyScore += weight;
            if (weight >= 5 && !urgent.includes(item.name)) urgent.push(item.name);
          }
        } else missing.push(ing);
      }
      const coverage = matched.length / Math.max(1, recipe.ingredients.length);
      if (coverage < 0.6 || missing.length > 1) continue;
      out.push({
        name: recipe.name, ingredients: recipe.ingredients.slice(),
        steps: recipe.steps, minutes: recipe.minutes, tags: recipe.tags.slice(),
        matched, missing, urgent,
        score: round(urgencyScore + coverage * 4 - missing.length * 1.5, 2),
        coverage: round(coverage),
      });
    }
    out.sort((a, b) =>
      (b.score - a.score) || (b.matched.length - a.matched.length) ||
      (a.minutes - b.minutes) || a.name.localeCompare(b.name, "zh-CN"));
    return out.slice(0, Math.max(0, limit));
  }
  function buildShoppingList(items, staples, today) {
    const usable = activeItems(items).filter((i) => daysLeft(i, today) >= 0);
    const entries = [];
    for (const staple of staples) {
      const have = usable.filter((i) => findMatching(i.name, staple.name))
        .reduce((a, i) => a + Number(i.quantity || 0), 0);
      if (have + 1e-9 < staple.min_quantity) {
        const needed = round(staple.min_quantity - have);
        const fmt = (n) => String(Number(n.toFixed(4)));
        entries.push({
          name: staple.name, category: staple.category, needed, unit: staple.unit,
          reason: `现有 ${fmt(have)}${staple.unit}，常备 ${fmt(staple.min_quantity)}${staple.unit}`,
        });
      }
    }
    entries.sort((a, b) => a.category.localeCompare(b.category, "zh-CN") || a.name.localeCompare(b.name, "zh-CN"));
    return entries;
  }

  const IDB_NAME = "freshkeeper_local";
  const IDB_STORE = "state";

  /** IndexedDB 后端：容量更大、不易被浏览器「清理缓存」误删。 */
  function createIndexedDBBackend() {
    const idb = typeof indexedDB === "undefined" ? null : indexedDB;
    if (!idb) return null;
    let conn;
    const open = () => {
      if (conn) return Promise.resolve(conn);
      return new Promise((resolve, reject) => {
        const req = idb.open(IDB_NAME, 1);
        req.onupgradeneeded = () => {
          const db = req.result;
          if (!db.objectStoreNames.contains(IDB_STORE)) db.createObjectStore(IDB_STORE);
        };
        req.onsuccess = () => { conn = req.result; resolve(conn); };
        req.onerror = () => reject(req.error);
      });
    };
    return {
      async load() {
        const db = await open();
        const raw = await new Promise((resolve, reject) => {
          const tx = db.transaction(IDB_STORE, "readonly");
          const req = tx.objectStore(IDB_STORE).get("main");
          req.onsuccess = () => resolve(req.result);
          req.onerror = () => reject(req.error);
        });
        if (raw) return raw;
        // 一次性迁移旧版 localStorage 数据
        const legacy = typeof localStorage !== "undefined" ? localStorage.getItem(DB_KEY) : null;
        if (legacy) {
          try {
            const parsed = JSON.parse(legacy);
            await this.save(parsed);
            return parsed;
          } catch { /* 忽略损坏的旧数据 */ }
        }
        return null;
      },
      async save(value) {
        const db = await open();
        return new Promise((resolve, reject) => {
          const tx = db.transaction(IDB_STORE, "readwrite");
          tx.objectStore(IDB_STORE).put(value, "main");
          tx.oncomplete = () => resolve();
          tx.onerror = () => reject(tx.error);
        });
      },
    };
  }

  class LocalEngine {
    constructor(backend) {
      this.idb = null;
      this.readyPromise = Promise.resolve();
      if (backend) {
        this.backend = backend;
        this.db = this.load();
      } else if (typeof indexedDB !== "undefined") {
        this.backend = null;
        this.db = this.emptyDb();
        this.idb = createIndexedDBBackend();
        this.readyPromise = this.idb.load().then((data) => {
          if (data) this.db = this.normalizeDb(data);
          // 迁移完成后清理旧 localStorage 副本，释放空间
          if (typeof localStorage !== "undefined" && localStorage.getItem(DB_KEY)) {
            localStorage.removeItem(DB_KEY);
          }
        }).catch(() => {
          this.idb = null;
          this.backend = typeof localStorage !== "undefined" ? localStorage : null;
          this.db = this.load();
        });
      } else {
        this.backend = typeof localStorage !== "undefined" ? localStorage : null;
        this.db = this.load();
      }
      this._pending = Promise.resolve();
    }
    ready() { return this.readyPromise; }
    emptyDb() {
      return { items: [], staples: [], events: [], next_id: 1, next_event_id: 1, meta: {} };
    }
    normalizeDb(db) {
      if (!db || !Array.isArray(db.items) || !Array.isArray(db.staples) || !Array.isArray(db.events)) {
        return this.emptyDb();
      }
      db.next_id = Number(db.next_id) || (db.items.reduce((m, i) => Math.max(m, Number(i.id) || 0), 0) + 1);
      db.next_event_id = Number(db.next_event_id) || (db.events.reduce((m, e) => Math.max(m, Number(e.id) || 0), 0) + 1);
      db.meta = db.meta || {};
      return db;
    }
    load() {
      try {
        const raw = this.backend && this.backend.getItem(DB_KEY);
        if (!raw) return this.emptyDb();
        return this.normalizeDb(JSON.parse(raw));
      } catch { return this.emptyDb(); }
    }
    save() {
      if (this.idb) {
        this._pending = this._pending.then(() => this.idb.save(this.db)).catch(() => {
          fail(507, "本机存储空间不足，请先导出备份并清理旧数据");
        });
        return;
      }
      if (!this.backend) return;
      try { this.backend.setItem(DB_KEY, JSON.stringify(this.db)); }
      catch (e) { fail(507, "本机存储空间不足，请先导出备份并清理旧数据"); }
    }
    markBackedUp() {
      const at = todayISO();
      this.db.meta = { ...(this.db.meta || {}), last_backup_at: at, backup_version: 2 };
      this.save();
      return at;
    }
    sortedEvents() {
      return this.db.events.slice().sort((a, b) =>
        String(b.happened_at).localeCompare(String(a.happened_at)) || (b.id - a.id));
    }
    pushEvent(name, category, action, quantity, unit, amount, day, reason = "") {
      this.db.events.push({
        id: this.db.next_event_id++, item_name: name, category, action,
        quantity: Number(quantity), unit, amount: round(amount, 4),
        happened_at: day, reason: str(reason),
      });
    }
    snapshot(days = 30) {
      const today = todayISO();
      days = Math.max(1, Math.min(365, Number(days) || 30));
      const events = this.sortedEvents().slice(0, 200);
      const stats = computeStats(this.db.items, events, today, days);
      return {
        version: FK_DATA.version, today, days,
        categories: FK_DATA.categories.slice(), locations: FK_DATA.locations.slice(),
        preset_count: Object.keys(FK_DATA.presetData).length,
        items: this.db.items.filter((i) => !i.consumed_at).map((i) => serializeItem(i, today)),
        consumed_count: this.db.items.filter((i) => Boolean(i.consumed_at)).length,
        staples: this.db.staples.map((s) => ({ ...s })),
        stats,
        events,
        alerts: alertItems(this.db.items, today, 7).slice(0, 12)
          .map((a) => ({ item: serializeItem(a.item, today), status: a.status })),
        suggestions: suggestRecipes(this.db.items, today, 6),
        shopping: buildShoppingList(this.db.items, this.db.staples, today),
        shopping_alert_names: alertItems(this.db.items, today, 2).map((a) => a.item.name),
        storage_engine: this.idb ? "indexeddb" : "localstorage",
        last_backup_at: (this.db.meta && this.db.meta.last_backup_at) || null,
      };
    }
    normalizeItem(payload) {
      if (!payload || typeof payload !== "object") fail(400, "请求体必须是 JSON 对象");
      const name = str(payload.name);
      if (!name) fail(400, "食材名称不能为空");
      if (name.length > 60) fail(400, "食材名称不能超过 60 个字符");
      const preset = suggestPreset(name, payload.category || null);
      const quantity = num(payload.quantity, 1);
      const price = num(payload.price, 0);
      if (!Number.isFinite(quantity) || quantity < 0) fail(400, "数量不能为负数且必须是数字");
      if (!Number.isFinite(price) || price < 0) fail(400, "价格不能为负数且必须是数字");
      const purchasedAt = str(payload.purchased_at) || todayISO();
      if (!validDate(purchasedAt)) fail(400, "购买日期格式不正确");
      let days = payload.days;
      if (days === null || days === undefined || days === "") {
        days = payload.expires_at ? null : preset.shelf_life_days;
      }
      if (days !== null && days !== undefined && days !== "") {
        days = Number(days);
        if (!Number.isInteger(days) || days < 0) fail(400, "保质期天数不能为负数");
      }
      const expiresAt = str(payload.expires_at)
        || (days !== null && days !== undefined && days !== "" ? addDays(purchasedAt, days) : "");
      if (!validDate(expiresAt)) fail(400, "到期日格式不正确");
      const openedAt = str(payload.opened_at);
      let openedDays = payload.opened_days;
      if (openedDays === undefined || openedDays === null || openedDays === "") {
        openedDays = payload.opened_shelf_life_days;
      }
      if (openedAt && (openedDays === undefined || openedDays === null || openedDays === "")) {
        openedDays = preset.opened_shelf_life_days;
      }
      let openedExpiresAt = str(payload.opened_expires_at);
      if (openedAt && !openedExpiresAt && openedDays !== undefined && openedDays !== null && openedDays !== "") {
        openedDays = Number(openedDays);
        if (!Number.isInteger(openedDays) || openedDays < 0) fail(400, "开封后保质期天数不能为负数");
        openedExpiresAt = addDays(openedAt.slice(0, 10), openedDays);
      }
      if (openedAt && !validDate(openedAt)) fail(400, "开封日期格式不正确");
      if (openedExpiresAt && !validDate(openedExpiresAt)) fail(400, "开封后到期日格式不正确");
      return {
        name,
        category: str(payload.category, "其他") || preset.category,
        quantity, unit: str(payload.unit, "份") || "份",
        purchased_at: purchasedAt.slice(0, 10),
        expires_at: expiresAt.slice(0, 10),
        shelf_life_days: days,
        opened_at: openedAt ? openedAt.slice(0, 10) : null,
        opened_shelf_life_days: openedAt && openedDays !== undefined && openedDays !== null && openedDays !== "" ? Number(openedDays) : null,
        opened_expires_at: openedAt ? (openedExpiresAt ? openedExpiresAt.slice(0, 10) : null) : null,
        location: str(payload.location, "冷藏") || preset.location,
        price, note: str(payload.note),
        id: null, consumed_at: null, waste_reason: "",
      };
    }
    addItem(payload) {
      const today = todayISO();
      const item = this.normalizeItem(payload);
      item.id = this.db.next_id++;
      this.db.items.push(item);
      this.pushEvent(item.name, item.category, "add", item.quantity, item.unit, item.price, today);
      this.save();
      return serializeItem(item, today);
    }
    updateItem(id, payload) {
      const today = todayISO();
      const idx = this.db.items.findIndex((i) => i.id === id);
      if (idx < 0) fail(404, "食材不存在");
      const merged = { ...this.db.items[idx], ...(payload || {}) };
      if (payload && payload.days !== undefined && payload.days !== null && payload.days !== "") {
        const purchased = str(payload.purchased_at) || merged.purchased_at;
        merged.expires_at = addDays(purchased, Number(payload.days));
      }
      if (payload && payload.opened === true) {
        const today = todayISO();
        merged.opened_at = today;
        const od = payload.opened_days ?? openedDaysFor(merged.name, merged.category);
        merged.opened_shelf_life_days = od;
        merged.opened_expires_at = od ? addDays(today, Number(od)) : null;
      }
      if (payload && payload.opened_days !== undefined && payload.opened_days !== null && payload.opened_days !== "") {
        const at = str(payload.opened_at) || str(merged.opened_at) || todayISO();
        merged.opened_at = at;
        merged.opened_shelf_life_days = Number(payload.opened_days);
        merged.opened_expires_at = addDays(at, Number(payload.opened_days));
      }
      delete merged.days;
      delete merged.opened;
      delete merged.opened_days;
      delete merged.id;
      delete merged.consumed_at;
      delete merged.waste_reason;
      const clean = this.normalizeItem(merged);
      clean.id = id;
      this.db.items[idx] = clean;
      this.save();
      return serializeItem(clean, today);
    }
    deleteItem(id) {
      const idx = this.db.items.findIndex((i) => i.id === id);
      if (idx < 0) fail(404, "食材不存在");
      this.db.items.splice(idx, 1);
      this.save();
      return { deleted: id };
    }
    consumeItem(id, payload = {}) {
      const today = todayISO();
      const idx = this.db.items.findIndex((i) => i.id === id);
      if (idx < 0 || this.db.items[idx].consumed_at) fail(404, "食材不存在或已处理完");
      const item = this.db.items[idx];
      const wasted = Boolean(payload.wasted);
      const reason = str(payload.reason);
      const q = payload.quantity;
      const used = (q === "" || q === null || q === undefined) ? item.quantity : num(q, NaN);
      if (!Number.isFinite(used) || used <= 0) fail(400, "消耗数量必须大于 0");
      if (used > item.quantity + 1e-9) fail(400, `消耗数量超过库存（当前 ${item.quantity}${item.unit}）`);
      const unitPrice = item.quantity > 0 && item.price > 0 ? item.price / item.quantity : 0;
      const amount = round(unitPrice * used, 4);
      const finished = used >= item.quantity - 1e-9;
      item.quantity = finished ? 0 : round(item.quantity - used, 6);
      item.price = finished ? 0 : round(item.price - amount, 4);
      item.consumed_at = finished ? today : null;
      item.waste_reason = wasted ? reason : "";
      this.pushEvent(item.name, item.category, wasted ? "waste" : "consume",
        used, item.unit, amount, today, wasted ? reason : "");
      this.save();
      return serializeItem(item, today);
    }
    cookRecipe(payload = {}) {
      const name = str(payload.name);
      const recipe = FK_DATA.recipes.find((r) => r.name === name);
      if (!recipe) fail(404, "未找到该菜谱");
      const today = todayISO();
      const used = [], skippedExpired = [];
      for (const ing of recipe.ingredients) {
        const candidates = activeItems(this.db.items).filter((i) => findMatching(i.name, ing));
        if (!candidates.length) continue;
        const item = candidates[0];
        if (daysLeft(item, today) < 0) { skippedExpired.push(item.name); continue; }
        const qty = Math.min(item.quantity, 1.0);
        if (qty <= 0) continue;
        const after = this.consumeItem(item.id, { quantity: qty, today });
        used.push({ name: item.name, quantity: qty, unit: item.unit, finished: !after || Boolean(after.consumed_at) });
      }
      return { recipe: recipe.name, used, skipped_expired: skippedExpired };
    }
    addStaple(payload = {}) {
      const name = str(payload.name);
      if (!name) fail(400, "常备食材名称不能为空");
      const preset = suggestPreset(name, payload.category || null);
      const minQty = num(payload.min_quantity, 1);
      if (!Number.isFinite(minQty) || minQty < 0) fail(400, "最低库存不能为负数");
      const staple = {
        name,
        category: str(payload.category, "其他") || preset.category,
        min_quantity: minQty,
        unit: str(payload.unit, "份") || "份",
      };
      const idx = this.db.staples.findIndex((s) => s.name === staple.name);
      if (idx >= 0) this.db.staples[idx] = staple;
      else this.db.staples.push(staple);
      this.save();
      return staple;
    }
    removeStaple(name) {
      const target = decodeURIComponent(String(name || ""));
      const idx = this.db.staples.findIndex((s) => s.name === target);
      if (idx < 0) fail(404, "常备项不存在");
      this.db.staples.splice(idx, 1);
      this.save();
      return { removed: target };
    }
    purchase(payload) { return this.addItem(payload); }
    exportBackup() {
      return {
        format: "freshkeeper-backup", version: 2,
        exported_at: new Date().toISOString().slice(0, 19),
        items: this.db.items.map((i) => ({ ...i })),
        staples: this.db.staples.map((s) => ({ ...s })),
        events: this.sortedEvents().map((e) => ({ ...e })),
      };
    }
    importBackup(payload, merge = true) {
      if (!payload || payload.format !== "freshkeeper-backup") fail(400, "不是有效的 FreshKeeper 备份文件");
      if (!merge) this.db = this.emptyDb();
      const counts = { items: 0, staples: 0, events: 0 };
      for (const raw of payload.items || []) {
        const item = this.normalizeItem(raw);
        item.id = this.db.next_id++;
        item.consumed_at = validDate(raw.consumed_at) ? str(raw.consumed_at).slice(0, 10) : null;
        item.waste_reason = str(raw.waste_reason);
        this.db.items.push(item);
        counts.items++;
      }
      for (const raw of payload.staples || []) {
        this.addStaple({
          name: raw.name, category: raw.category,
          min_quantity: raw.min_quantity, unit: raw.unit,
        });
        counts.staples++;
      }
      for (const raw of payload.events || []) {
        this.pushEvent(
          str(raw.item_name), str(raw.category, "其他") || "其他",
          str(raw.action, "consume"), num(raw.quantity, 0), str(raw.unit, "份"),
          num(raw.amount, 0), validDate(raw.happened_at) ? str(raw.happened_at).slice(0, 10) : todayISO(),
          str(raw.reason));
        counts.events++;
      }
      this.save();
      return counts;
    }
    resetData() {
      const counts = { items: this.db.items.length, staples: this.db.staples.length };
      this.db = this.emptyDb();
      this.save();
      return counts;
    }
    seedDemo() {
      const today = todayISO();
      this.db = this.emptyDb();
      for (const [name, cat, qty, unit, days, loc, price] of FK_DATA.demoSamples) {
        this.addItem({
          name, category: cat, quantity: qty, unit, location: loc, price,
          purchased_at: today, expires_at: addDays(today, days),
        });
      }
      for (const [name, cat, minQty, unit] of FK_DATA.demoStaples) {
        this.addStaple({ name, category: cat, min_quantity: minQty, unit });
      }
      const history = FK_DATA.demoHistory;
      for (let back = 14; back >= 1; back--) {
        const day = addDays(today, -back);
        const start = (back * 3) % history.length;
        const picks = history.slice(start, start + 2);
        if (!picks.length) picks.push(history[0]);
        for (const [name, cat, qty, unit, amount] of picks) {
          this.pushEvent(name, cat, "add", qty, unit, round(amount * 1.2), day);
          const wasted = (back === 11 || back === 6 || back === 2) && (name === "青菜" || name === "牛奶");
          this.pushEvent(name, cat, wasted ? "waste" : "consume", qty, unit, amount, day,
            wasted ? "忘记及时吃" : "");
        }
      }
      this.pushEvent("西红柿", "蔬菜", "consume", 1, "个", 2.8, today);
      this.pushEvent("青菜", "蔬菜", "waste", 1, "把", 4.0, today, "放太久");
      this.save();
      return { items: FK_DATA.demoSamples.length, staples: FK_DATA.demoStaples.length };
    }
    handle(method, path, query = {}, body = {}) {
      method = String(method).toUpperCase();
      const parts = String(path).split("?")[0].split("/").filter(Boolean);
      const val = (k, d = "") => Array.isArray(query[k]) ? query[k][0] : (query[k] ?? d);
      const payload = body && typeof body === "object" ? body : {};
      if (parts[0] !== "api") fail(404, "未找到接口");
      const key = parts.join("/");

      if (key === "api/state" && method === "GET") return this.snapshot(val("days", 30));
      if (key === "api/presets" && method === "GET") {
        const q = str(val("q"));
        if (q && val("mode") === "search") {
          const hits = Object.entries(FK_DATA.presetData)
            .filter(([name]) => aliasMatches(q, name))
            .map(([name, [days, location, category]]) => ({
              name, days, location, category, opened_days: openedDaysFor(name, category),
            }))
            .sort((a, b) =>
              (canonicalName(q) === a.name ? 0 : 1) - (canonicalName(q) === b.name ? 0 : 1) ||
              (a.name.includes(q) ? 0 : 1) - (b.name.includes(q) ? 0 : 1) ||
              a.name.length - b.name.length)
            .slice(0, 30);
          return { query: q, items: hits };
        }
        if (q) {
          const p = suggestPreset(q);
          return { query: q, preset: p, description: describePreset(p) };
        }
        return { presets: Object.entries(FK_DATA.presetData)
          .map(([name, [days, location, category]]) => ({
            name, days, location, category, opened_days: openedDaysFor(name, category),
          })) };
      }
      if (key === "api/stats" && method === "GET") {
        return computeStats(this.db.items, this.sortedEvents(), todayISO(), val("days", 30));
      }
      if (key === "api/events" && method === "GET") return this.sortedEvents().slice(0, 100);
      if (key === "api/recipes" && method === "GET") return FK_DATA.recipes.map((r) => ({ ...r }));
      if (key === "api/backup" && method === "GET") return this.exportBackup();
      if (key === "api/backup" && method === "POST") {
        return this.importBackup("payload" in payload ? payload.payload : payload, payload.merge !== false);
      }
      if (key === "api/demo" && method === "POST") return this.seedDemo();
      if (key === "api/reset" && method === "POST") return this.resetData();
      if (key === "api/items" && method === "GET") {
        const today = todayISO();
        return this.db.items.filter((i) => !i.consumed_at).map((i) => serializeItem(i, today));
      }
      if (key === "api/items" && method === "POST") return this.addItem(payload);
      if (parts.length === 3 && parts[1] === "items" && /^\d+$/.test(parts[2])) {
        const id = Number(parts[2]);
        if (method === "PUT") return this.updateItem(id, payload);
        if (method === "DELETE") return this.deleteItem(id);
      }
      if (parts.length === 4 && parts[1] === "items" && /^\d+$/.test(parts[2]) && parts[3] === "consume" && method === "POST") {
        return this.consumeItem(Number(parts[2]), payload);
      }
      if (key === "api/cook" && method === "POST") return this.cookRecipe(payload);
      if (key === "api/staples" && method === "GET") return this.db.staples.map((s) => ({ ...s }));
      if (key === "api/staples" && method === "POST") return this.addStaple(payload);
      if (parts.length === 3 && parts[1] === "staples" && method === "DELETE") return this.removeStaple(parts[2]);
      if (key === "api/shopping" && method === "GET") return buildShoppingList(this.db.items, this.db.staples, todayISO());
      if (key === "api/shopping/purchase" && method === "POST") return this.purchase(payload);
      if (key === "api/shopping/manual" && method === "POST") return this.addStaple(payload);
      fail(404, `未知接口：${method} ${path}`);
    }
  }

  const createMemoryStorage = () => {
    const map = new Map();
    return {
      getItem: (k) => (map.has(k) ? map.get(k) : null),
      setItem: (k, v) => map.set(k, String(v)),
      removeItem: (k) => map.delete(k),
    };
  };

  return { LocalEngine, createMemoryStorage, DB_KEY, FK_DATA };
});
