/* FreshKeeper 2.0 前端应用 —— 零依赖、离线运行 */
(() => {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  const COLORS = {
    expired: "#dc5b5b", today: "#e29622", urgent: "#ef9a3d",
    soon: "#e9be4c", fresh: "#278765", consume: "#278765", waste: "#dc5b5b", add: "#5b9bd5",
  };
  // 分类 -> 专属实拍图片，严格一一对应（由 data.js 从 Python 分类目录导出）
  const catImg = (cat, cls = "cat-img") => {
    const file = (window.FK_DATA && window.FK_DATA.categoryImages && window.FK_DATA.categoryImages[cat])
      || "57-other.svg";
    return `<img class="${cls}" src="/categories/${esc(file)}" alt="${esc(cat || "其他")}" loading="lazy">`;
  };
  const catGroups = () => Object.keys((window.FK_DATA && window.FK_DATA.categoryGroups) || {});
  const groupOf = (cat) => (window.FK_DATA && window.FK_DATA.categoryGroup && window.FK_DATA.categoryGroup[cat]) || "其他";
  const credit = () => (window.FK_DATA && window.FK_DATA.imageCredit) || "分类图片来源：TheMealDB · Twemoji";

  const PAGE_META = {
    dashboard: ["总览", "把每一份新鲜，都好好吃掉"],
    inventory: ["我的库存", "按紧急度排序，先看快过期的"],
    recipes: ["今天吃什么", "优先帮你消耗临期食材"],
    shopping: ["采购清单", "缺什么、买什么，不重复囤货"],
    insights: ["数据统计", "看清消耗与浪费，慢慢省下钱"],
    presets: ["保质期速查", "240+ 常见食材的家庭存放参考"],
    atlas: ["食物图鉴", "57 个分类，每张图片都对应它自己"],
  };
  const STATUS_LABEL = {
    all: "全部", expired: "已过期", today: "今天到期",
    urgent: "紧急 1-2天", soon: "临期 3-7天", fresh: "新鲜",
  };

  const localEngine = window.FK_LOCAL && window.FK_DATA
    ? new window.FK_LOCAL.LocalEngine() : null;

  const state = {
    view: "dashboard",
    data: null,
    presets: [],
    mode: localStorage.getItem("fk_mode") || "auto", // auto | server | local
    filters: { status: "all", category: "全部", location: "全部", q: "", mode: "card" },
    days: 30,
    insightDays: 30,
    manual: JSON.parse(localStorage.getItem("fk_manual") || "[]"),
    theme: localStorage.getItem("fk_theme") || "light",
    editingId: null,
    useTarget: null,
    purchaseTarget: null,
    atlasGroup: "全部",
    atlasQuery: "",
    presetGroup: "全部",
    presetCat: "全部",
  };

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const icon = (id, cls = "ic") => `<svg class="${cls}"><use href="#i-${id}"/></svg>`;
  const money = (n) => `¥${Number(n || 0).toFixed(2)}`;
  const qty = (n, u) => `${Number(n || 0).toFixed(Number(n) % 1 ? 1 : 0)}${u || ""}`;
  const saveManual = () => localStorage.setItem("fk_manual", JSON.stringify(state.manual));

  // 别名与拼音首字母检索（数据与 Python 端 aliases.py 保持一致）
  const FK = window.FK_DATA || {};
  const ALIASES = FK.aliases || {};
  const CHAR_INITIALS = FK.charInitials || {};
  const ALT_INITIALS = FK.altInitials || {};
  function canonicalName(name) {
    const clean = String(name || "").trim();
    for (const [canonical, list] of Object.entries(ALIASES)) {
      if (clean === canonical || list.includes(clean)) return canonical;
    }
    return clean;
  }
  function initialVariants(text) {
    const chars = Array.from(String(text || "").toLowerCase());
    const toInit = (c) => CHAR_INITIALS[c] || (c.charCodeAt(0) < 128 && /[a-z0-9]/.test(c) ? c : "");
    const out = new Set([chars.map(toInit).join("")]);
    chars.forEach((ch, idx) => {
      if (ALT_INITIALS[ch]) {
        const alt = chars.slice(); alt[idx] = ALT_INITIALS[ch];
        out.add(alt.map(toInit).join(""));
      }
    });
    return [...out].filter(Boolean);
  }
  function termsFor(name) {
    const clean = String(name || "").trim();
    if (!clean) return [];
    const base = canonicalName(clean);
    const raw = new Set([clean.toLowerCase(), base.toLowerCase()]);
    (ALIASES[base] || []).forEach((a) => raw.add(a.toLowerCase()));
    const out = new Set(raw);
    raw.forEach((t) => initialVariants(t).forEach((v) => out.add(v)));
    return [...out];
  }
  function aliasMatches(query, name) {
    const q = String(query || "").trim().toLowerCase();
    if (!q) return true;
    const qv = initialVariants(q);
    return termsFor(name).some((t) => t.includes(q) || qv.some((v) => t.includes(v)))
      || String(name || "").toLowerCase().includes(q);
  }

  function toast(msg, err = false) {
    const el = document.createElement("div");
    el.className = "toast" + (err ? " err" : "");
    el.innerHTML = icon(err ? "alert" : "check") + `<span>${esc(msg)}</span>`;
    $("#toasts").appendChild(el);
    setTimeout(() => { el.style.opacity = "0"; el.style.transition = ".25s"; setTimeout(() => el.remove(), 260); }, 3200);
  }

  function parseQuery(path) {
    const q = {};
    const idx = String(path).indexOf("?");
    if (idx < 0) return q;
    for (const [k, v] of new URLSearchParams(path.slice(idx + 1))) {
      (q[k] ||= []).push(v);
    }
    return q;
  }

  async function detectMode() {
    if (state.mode === "local" || state.mode === "server" || !localEngine) {
      if (!localEngine && state.mode === "local") state.mode = "auto";
      return;
    }
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 1200);
      const resp = await fetch("/api/state?days=1", { signal: ctrl.signal, cache: "no-store" });
      clearTimeout(timer);
      const json = await resp.json();
      state.mode = (resp.ok && json.ok && json.data && json.data.version) ? "server" : "local";
    } catch {
      state.mode = "local";
    }
  }

  function setMode(mode) {
    if (mode !== "local" && mode !== "server") return;
    state.mode = mode;
    localStorage.setItem("fk_mode", mode);
    toast(mode === "local" ? "已切换到手机本地模式，数据存在这台设备" : "已切换到电脑服务模式");
    closeModals();
    refresh().catch((err) => toast("切换失败：" + err.message, true));
  }

  async function api(method, path, body) {
    if (state.mode === "local" && localEngine) {
      return localEngine.handle(method, path, parseQuery(path), body || {});
    }
    const opt = { method, headers: {} };
    if (body !== undefined) {
      opt.headers["Content-Type"] = "application/json";
      opt.body = JSON.stringify(body);
    }
    const resp = await fetch(path, opt);
    let json;
    try { json = await resp.json(); } catch { throw new Error("服务器返回异常"); }
    if (resp.status === 401 && json.pair_required) {
      openModal("modal-pair");
      throw new Error("需要输入电脑端显示的配对码");
    }
    if (!json.ok) throw new Error(json.error || "请求失败");
    return json.data;
  }

  async function refresh() {
    const [stateData, presets] = await Promise.all([
      api("GET", `/api/state?days=${state.days}`),
      state.presets.length ? Promise.resolve(state.presets) : api("GET", "/api/presets").then((d) => d.presets),
    ]);
    state.data = stateData;
    state.presets = presets;
    renderAll();
    showBackupBanner(stateData);
  }

  function showBackupBanner(d) {
    const banner = $("#backup-banner");
    if (state.mode !== "local" || !d || localStorage.getItem("fk_backup_dismiss") === "1") {
      banner.hidden = true;
      return;
    }
    const last = d.last_backup_at;
    const days = last ? Math.round((new Date(d.today) - new Date(last)) / 86400000) : 999;
    if (days < 14) { banner.hidden = true; return; }
    $("#backup-tip").textContent = last
      ? `上次备份是 ${last}（${days} 天前），浏览器清理缓存可能丢失本地数据`
      : "浏览器清理缓存可能丢失本地数据，建议下载一份 JSON 备份";
    banner.hidden = false;
  }

  function applyTheme() {
    document.documentElement.dataset.theme = state.theme;
    $("#theme-toggle").innerHTML = icon(state.theme === "dark" ? "sun" : "moon");
    document.querySelector('meta[name="theme-color"]').content = state.theme === "dark" ? "#0d1411" : "#f6f8f5";
  }

  // ---------- 图表（高 DPI Canvas 自绘） ----------
  function prepCanvas(canvas, height, fixedWidth = 0) {
    const dpr = window.devicePixelRatio || 1;
    const width = fixedWidth || Math.max(120, Math.round(canvas.parentElement.clientWidth));
    canvas.style.height = height + "px";
    canvas.width = width * dpr;
    canvas.height = height * dpr;
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, width, height);
    return { ctx, width, height };
  }

  function drawDonut(canvas, segments) {
    const { ctx } = prepCanvas(canvas, 176, 176);
    const total = segments.reduce((a, s) => a + s.value, 0);
    const cx = 88, cy = 88, r = 68, lw = 20;
    ctx.lineWidth = lw; ctx.lineCap = "butt";
    let angle = -Math.PI / 2;
    if (!total) {
      ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.strokeStyle = getComputedStyle(document.documentElement).getPropertyValue("--surface-3").trim();
      ctx.stroke();
    } else {
      for (const seg of segments) {
        if (!seg.value) continue;
        const span = (seg.value / total) * Math.PI * 2;
        ctx.beginPath(); ctx.arc(cx, cy, r, angle, angle + span - 0.015);
        ctx.strokeStyle = seg.color; ctx.stroke();
        angle += span;
      }
    }
    ctx.fillStyle = getComputedStyle(document.documentElement).getPropertyValue("--text").trim();
    ctx.textAlign = "center";
    ctx.font = "700 26px Inter, system-ui, sans-serif";
    ctx.fillText(String(total), cx, cy + 2);
    ctx.font = "500 11px Inter, system-ui, sans-serif";
    ctx.fillStyle = getComputedStyle(document.documentElement).getPropertyValue("--muted").trim();
    ctx.fillText("项在库食材", cx, cy + 22);
  }

  function dailySeries(events, days) {
    const today = new Date();
    const localKey = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    const dayList = [];
    const map = {};
    for (let i = days - 1; i >= 0; i--) {
      const d = new Date(today.getFullYear(), today.getMonth(), today.getDate() - i);
      dayList.push({ label: `${d.getMonth() + 1}/${d.getDate()}`, key: localKey(d) });
      map[localKey(d)] = { consume: 0, waste: 0, add: 0 };
    }
    for (const e of events) {
      const bucket = map[e.happened_at];
      if (bucket && bucket[e.action] !== undefined) bucket[e.action] += Number(e.amount || 0);
    }
    return {
      labels: dayList.map((d) => d.label),
      consume: dayList.map((d) => map[d.key].consume),
      waste: dayList.map((d) => map[d.key].waste),
    };
  }

  function drawTrend(canvas, events, days) {
    const { ctx, width, height } = prepCanvas(canvas, 190);
    const s = dailySeries(events, days);
    const pad = { l: 34, r: 10, t: 14, b: 26 };
    const w = width - pad.l - pad.r, h = height - pad.t - pad.b;
    const max = Math.max(4, ...s.consume, ...s.waste) * 1.15;
    const grid = getComputedStyle(document.documentElement).getPropertyValue("--chart-grid").trim();
    const muted = getComputedStyle(document.documentElement).getPropertyValue("--faint").trim();
    ctx.font = "10px Inter, system-ui, sans-serif"; ctx.textAlign = "right";
    for (let i = 0; i <= 4; i++) {
      const y = pad.t + (h * i / 4);
      ctx.strokeStyle = grid; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(width - pad.r, y); ctx.stroke();
      ctx.fillStyle = muted;
      ctx.fillText(Math.round(max * (1 - i / 4)) + "", pad.l - 7, y + 3);
    }
    const px = (i) => pad.l + (w * i / Math.max(1, days - 1));
    const py = (v) => pad.t + h - (v / max) * h;
    const area = (arr, color) => {
      const grad = ctx.createLinearGradient(0, pad.t, 0, pad.t + h);
      grad.addColorStop(0, color + "3d"); grad.addColorStop(1, color + "00");
      ctx.beginPath(); ctx.moveTo(px(0), pad.t + h);
      arr.forEach((v, i) => ctx.lineTo(px(i), py(v)));
      ctx.lineTo(px(arr.length - 1), pad.t + h); ctx.closePath();
      ctx.fillStyle = grad; ctx.fill();
      ctx.beginPath();
      arr.forEach((v, i) => i ? ctx.lineTo(px(i), py(v)) : ctx.moveTo(px(i), py(v)));
      ctx.strokeStyle = color; ctx.lineWidth = 2.2; ctx.lineJoin = "round"; ctx.stroke();
    };
    area(s.consume, COLORS.consume);
    area(s.waste, COLORS.waste);
    ctx.fillStyle = muted; ctx.textAlign = "center";
    const step = Math.max(1, Math.ceil(days / 7));
    for (let i = 0; i < s.labels.length; i += step) ctx.fillText(s.labels[i], px(i), height - 6);
  }

  function drawBars(canvas, rows) {
    const { ctx, width } = prepCanvas(canvas, Math.max(90, rows.length * 34 + 16));
    if (!rows.length) return;
    const labelW = 76, padR = 52, barH = 16;
    const max = Math.max(1, ...rows.map((r) => r.value));
    const w = width - labelW - padR;
    const muted = getComputedStyle(document.documentElement).getPropertyValue("--muted").trim();
    rows.forEach((row, i) => {
      const y = 8 + i * 34;
      ctx.fillStyle = muted; ctx.font = "12px Inter, system-ui, sans-serif"; ctx.textAlign = "left";
      ctx.fillText(row.label, 0, y + 13);
      ctx.fillStyle = getComputedStyle(document.documentElement).getPropertyValue("--surface-3").trim();
      ctx.beginPath(); ctx.roundRect(labelW, y, w, barH, 6); ctx.fill();
      ctx.fillStyle = row.color || COLORS.fresh;
      ctx.beginPath(); ctx.roundRect(labelW, y, Math.max(3, (row.value / max) * w), barH, 6); ctx.fill();
      ctx.textAlign = "right"; ctx.fillStyle = muted; ctx.font = "600 11px Inter, system-ui, sans-serif";
      ctx.fillText(money(row.value), width - 2, y + 13);
    });
  }

  // ---------- 渲染 ----------
  function renderAll() {
    const d = state.data;
    if (!d) return;
    $("#ver").textContent = "v" + d.version;
    $("#today-chip").textContent = d.today;
    $("#nav-inv-count").textContent = d.items.length;
    $("#nav-rec-count").textContent = d.suggestions.length;
    $("#nav-shop-count").textContent = d.shopping.length + state.manual.length;
    $("#bn-inv-count").textContent = d.items.length;
    $("#bn-shop-count").textContent = d.shopping.length + state.manual.length;
    $$("#mode-switch .mode-opt").forEach((b) => b.classList.toggle("active", b.dataset.mode === state.mode));
    $("#data-mode-desc").textContent = state.mode === "local"
      ? "数据只保存在这台设备的浏览器里，离线可用，不联网不外传"
      : "数据只保存在运行 FreshKeeper 的电脑 SQLite 数据库里";

    // 冰箱健康度
    const s = d.stats;
    const score = Math.max(0, Math.min(100, Math.round(
      100 - d.alerts.filter((a) => a.status === "已过期").length * 12
        - d.alerts.filter((a) => a.status === "紧急(1-2天)").length * 6
        - s.waste_rate * 40
    )));
    $("#health-score").textContent = score;
    $("#health-fill").style.width = score + "%";
    $("#health-tip").textContent = score >= 85 ? "状态很好，食材都在被好好利用"
      : score >= 60 ? "有几样快到期了，今天先吃掉它们" : "临期偏多，建议看看「今天吃什么」";

    renderDashboard();
    renderInventory();
    renderRecipes();
    renderShopping();
    renderInsights();
    renderPresets();
    renderAtlas();
    requestAnimationFrame(drawVisibleCharts);
  }

  function drawVisibleCharts() {
    const d = state.data;
    if (!d) return;
    const counts = [
      { label: "已过期", value: d.stats.expired_count, color: COLORS.expired },
      { label: "今天 / 紧急", value: d.items.filter((i) => i.status_key === "today" || i.status_key === "urgent").length, color: COLORS.today },
      { label: "临期 3-7天", value: d.items.filter((i) => i.status_key === "soon").length, color: COLORS.soon },
      { label: "新鲜", value: d.items.filter((i) => i.status_key === "fresh").length, color: COLORS.fresh },
    ];
    const donut = $("#chart-donut");
    if (donut && donut.offsetParent) drawDonut(donut, counts);
    const trend = $("#chart-trend");
    if (trend && trend.offsetParent) drawTrend(trend, d.events, 14);
    const cats = $("#chart-cats");
    if (cats && cats.offsetParent) {
      const byCat = {};
      d.items.forEach((i) => { byCat[i.category] = (byCat[i.category] || 0) + Number(i.price || 0); });
      drawBars(cats, Object.entries(byCat).sort((a, b) => b[1] - a[1])
        .map(([label, value]) => ({ label, value, color: COLORS.fresh })));
    }
    const trend2 = $("#chart-trend-insight");
    if (trend2 && trend2.offsetParent) drawTrend(trend2, d.events, state.insightDays);
    const waste = $("#chart-waste");
    if (waste && waste.offsetParent) {
      const arr = Object.entries(d.stats.top_waste_categories || {})
        .map(([label, value]) => ({ label, value, color: COLORS.waste }));
      drawBars(waste, arr.length ? arr : [{ label: "暂无浪费", value: 0, color: COLORS.fresh }]);
    }
  }

  function renderDashboard() {
    const d = state.data, s = d.stats;
    const urgent = d.alerts.filter((a) => a.status !== "已过期").slice(0, 4);
    const expired = d.alerts.filter((a) => a.status === "已过期");
    const topRec = d.suggestions.slice(0, 3);
    $("#view-dashboard").innerHTML = `
      ${urgent.length || expired.length ? `<div class="alert-banner">${icon("alert")}
        <span>有 <b>${expired.length}</b> 项已过期、<b>${urgent.length}</b> 项即将到期，今天优先处理它们吧</span>
        <button class="btn sm soft" data-goto="inventory">去处理</button></div>` : ""}
      <div class="section-head"><div><h2>早安，今天冰箱里有什么？</h2>
        <p>${d.today} · ${state.mode === "local" ? "数据只存在这台手机里，离线也能用" : "数据只存在你的电脑里"}</p></div>
        <button class="btn ghost sm" id="btn-data-top">${icon("download")} 数据与备份</button></div>
      <div class="grid kpi-grid">
        <div class="kpi"><div class="kpi-top"><span class="kpi-icon">${icon("box")}</span>在库食材</div>
          <div class="kpi-val">${d.items.length}<small>项</small></div><div class="kpi-note">已处理 ${d.consumed_count} 项历史记录</div></div>
        <div class="kpi accent"><div class="kpi-top"><span class="kpi-icon">${icon("chart")}</span>库存估值</div>
          <div class="kpi-val">${money(s.total_value)}</div><div class="kpi-note">按购买价格估算</div></div>
        <div class="kpi warn"><div class="kpi-top"><span class="kpi-icon">${icon("alert")}</span>需要尽快吃</div>
          <div class="kpi-val">${s.expiring_count + s.expired_count}<small>项</small></div><div class="kpi-note">过期 ${s.expired_count} · 7天内到期 ${s.expiring_count}</div></div>
        <div class="kpi ${s.waste_rate > 0.15 ? "danger" : ""}"><div class="kpi-top"><span class="kpi-icon">${icon("spark")}</span>近 ${s.days} 天浪费率</div>
          <div class="kpi-val">${(s.waste_rate * 100).toFixed(1)}<small>%</small></div><div class="kpi-note">浪费 ${money(s.waste_amount)} / 消耗 ${money(s.consumed_amount)}</div></div>
      </div>
      <div class="grid dash-grid">
        <div class="card"><div class="card-head"><div><h3>保质期分布</h3><div class="sub">一眼看清冰箱的新鲜度</div></div></div>
          <div class="card-body"><div class="donut-wrap"><canvas id="chart-donut"></canvas>
            <div class="donut-stats" id="donut-legend"></div></div></div></div>
        <div class="card"><div class="card-head"><div><h3>近 14 天消耗与浪费</h3><div class="sub">金额趋势 · 绿色为吃掉，红色为浪费</div></div>
          <span class="pill neutral">按天统计</span></div>
          <div class="card-body"><div class="chart-box"><canvas id="chart-trend"></canvas></div>
            <div class="legend"><span><i style="background:${COLORS.consume}"></i>正常消耗</span><span><i style="background:${COLORS.waste}"></i>浪费</span></div></div></div>
      </div>
      <div class="grid dash-grid-2">
        <div class="card"><div class="card-head"><div><h3>最该先吃的东西</h3><div class="sub">按紧急度自动排序</div></div>
          <button class="btn ghost sm" data-goto="inventory">全部库存</button></div>
          <div class="card-body">${urgent.length ? urgent.map((a) => `
            <div class="shop-row"><span class="pill ${a.item.status_key}"><i class="dot"></i>${esc(a.status)}</span>
              <div><div class="shop-name">${esc(a.item.name)}</div><div class="shop-reason">${qty(a.item.quantity, a.item.unit)} · ${esc(a.item.location)}</div></div>
              <span class="shop-qty">${a.item.days_left === 0 ? "今天" : "剩 " + a.item.days_left + " 天"}</span>
              <button class="btn soft sm" data-quick-use="${a.item.id}">吃掉</button></div>`).join("")
            : `<div class="empty"><span class="emoji">🌿</span><h3>没有临期食材</h3><p>冰箱状态很棒，继续保持</p></div>`}</div></div>
        <div class="card"><div class="card-head"><div><h3>今日推荐菜谱</h3><div class="sub">优先消耗快过期的食材</div></div>
          <button class="btn ghost sm" data-goto="recipes">全部推荐</button></div>
          <div class="card-body">${topRec.length ? topRec.map((r) => `
            <div class="shop-row"><span class="recipe-emoji" style="width:36px;height:36px;font-size:18px">🍳</span>
              <div><div class="shop-name">${esc(r.name)}</div><div class="shop-reason">已有 ${esc(r.matched.join("、"))}${r.missing.length ? " · 缺 " + esc(r.missing.join("、")) : ""}</div></div>
              <span class="pill fresh">${Math.round(r.coverage * 100)}% 匹配</span>
              <button class="btn soft sm" data-cook="${esc(r.name)}">做了这道</button></div>`).join("")
            : `<div class="empty"><span class="emoji">🍳</span><h3>先记几样食材吧</h3><p>有了库存就能推荐今晚吃什么</p>
               <button class="btn primary sm" data-open-add>记一笔食材</button></div>`}</div></div>
      </div>`;
    // 填充环形图图例
    const counts = [
      { label: "已过期", value: s.expired_count, color: COLORS.expired },
      { label: "今天 / 紧急", value: d.items.filter((i) => i.status_key === "today" || i.status_key === "urgent").length, color: COLORS.today },
      { label: "临期 3-7天", value: d.items.filter((i) => i.status_key === "soon").length, color: COLORS.soon },
      { label: "新鲜", value: d.items.filter((i) => i.status_key === "fresh").length, color: COLORS.fresh },
    ];
    $("#donut-legend").innerHTML = counts.map((c) => `
      <div class="donut-row"><span class="left"><i style="width:9px;height:9px;border-radius:3px;background:${c.color};display:inline-block"></i>${c.label}</span><b>${c.value}</b></div>`).join("");
  }

  function filteredItems() {
    const f = state.filters;
    const q = (f.q || "").trim().toLowerCase();
    return state.data.items.filter((i) => {
      if (f.status !== "all" && i.status_key !== f.status) return false;
      if (f.category !== "全部" && i.category !== f.category) return false;
      if (f.location !== "全部" && i.location !== f.location) return false;
      if (q && !aliasMatches(q, i.name) && !(i.category + i.location + i.note).toLowerCase().includes(q)) return false;
      return true;
    });
  }

  function itemActions(i) {
    return `<div class="item-foot">
      ${i.opened_at ? "" : `<button class="btn soft sm" data-open-item="${i.id}">开封</button>`}
      <button class="btn soft sm" data-use="${i.id}" data-wasted="0">吃掉</button>
      <button class="btn danger sm" data-use="${i.id}" data-wasted="1">丢弃</button>
      <button class="icon-btn" title="编辑" data-edit="${i.id}">${icon("edit")}</button>
      <button class="icon-btn" title="删除" data-del="${i.id}">${icon("trash")}</button>
    </div>`;
  }

  function renderInventory() {
    const d = state.data, f = state.filters;
    const list = filteredItems();
    const statusChip = (key) => `<button class="chip ${f.status === key ? "active" : ""}" data-filter="status" data-val="${key}">${STATUS_LABEL[key]}</button>`;
    const pct = (i) => {
      const total = Math.max(1, (new Date(i.expires_at) - new Date(i.purchased_at)) / 86400000);
      return Math.max(4, Math.min(100, Math.round((i.days_left / total) * 100)));
    };
    const colorOf = (key) => COLORS[key] || COLORS.fresh;
    const leftText = (i) => i.days_left < 0 ? `过期 ${-i.days_left} 天` : (i.days_left === 0 ? "今天到期" : `剩 ${i.days_left} 天`);

    let body = "";
    if (!list.length) {
      body = `<div class="empty"><span class="emoji">🧺</span><h3>没有找到符合条件的食材</h3>
        <p>${d.items.length ? "换个筛选条件试试，或者记一笔新食材" : "冰箱还是空的，从今天开始记录吧"}</p>
        <button class="btn primary" data-open-add>${icon("plus")} 记一笔食材</button></div>`;
    } else if (f.mode === "card") {
      body = `<div class="item-grid">${list.map((i) => `
        <div class="item-card" style="--sc:${colorOf(i.status_key)}">
          <div class="item-top"><div class="cat-icon">${catImg(i.category)}</div>
            <div><h3 class="item-name">${esc(i.name)}</h3><div class="item-meta">${esc(i.category)} · ${esc(i.location)}${i.opened_at ? " · 已开封" : ""}${i.note ? " · " + esc(i.note) : ""}</div></div>
            <span class="item-status pill ${i.status_key}"><i class="dot"></i>${leftText(i)}</span></div>
          <div class="item-qty"><strong>${Number(i.quantity).toFixed(Number(i.quantity) % 1 ? 1 : 0)}</strong><span>${esc(i.unit)}</span>
            <em>${money(i.price)}</em></div>
          <div class="shelf-track"><i style="width:${pct(i)}%"></i></div>
          ${itemActions(i)}</div>`).join("")}</div>`;
    } else {
      body = `<div class="table-wrap"><table><thead><tr><th>食材</th><th>分类</th><th>数量</th><th>存放</th><th>到期日</th><th>状态</th><th>估值</th><th></th></tr></thead><tbody>
        ${list.map((i) => `<tr><td><b>${esc(i.name)}</b></td><td><span class="cat-cell">${catImg(i.category, "cat-img xs")} ${esc(i.category)}</span></td>
          <td class="num">${qty(i.quantity, i.unit)}</td><td>${esc(i.location)}${i.opened_at ? " · 已开封" : ""}</td><td class="num">${esc(i.effective_expires_at || i.expires_at)}</td>
          <td><span class="pill ${i.status_key}">${esc(i.status)}</span></td><td class="num">${money(i.price)}</td>
          <td><div class="row-actions">${i.opened_at ? "" : `<button class="btn soft sm" data-open-item="${i.id}">开封</button>`}
            <button class="btn soft sm" data-use="${i.id}" data-wasted="0">吃掉</button>
            <button class="btn danger sm" data-use="${i.id}" data-wasted="1">丢弃</button>
            <button class="icon-btn" data-edit="${i.id}">${icon("edit")}</button>
            <button class="icon-btn" data-del="${i.id}">${icon("trash")}</button></div></td></tr>`).join("")}
      </tbody></table></div>`;
    }

    $("#view-inventory").innerHTML = `
      <div class="section-head"><div><h2>全部库存 · ${list.length} 项</h2><p>双击卡片或点编辑可修改；到期越近排得越前</p></div>
        <div class="seg"><button class="${f.mode === "card" ? "active" : ""}" data-filter="mode" data-val="card">卡片</button>
          <button class="${f.mode === "table" ? "active" : ""}" data-filter="mode" data-val="table">表格</button></div></div>
      <div class="filter-bar"><div class="chips">${["all", "expired", "today", "urgent", "soon", "fresh"].map(statusChip).join("")}</div>
        <span class="grow"></span>
        <select class="select-sm" data-filter="category"><option>全部</option>${d.categories.map((c) => `<option ${f.category === c ? "selected" : ""}>${c}</option>`).join("")}</select>
        <select class="select-sm" data-filter="location"><option>全部</option>${d.locations.map((l) => `<option ${f.location === l ? "selected" : ""}>${l}</option>`).join("")}</select>
      </div>${body}`;
  }

  function renderRecipes() {
    const d = state.data;
    const emojiFor = (name) => /汤|粥/.test(name) ? "🍲" : /面|饭|饼/.test(name) ? "🍜" : /凉拌|水果|酸奶/.test(name) ? "🥗" : "🍳";
    $("#view-recipes").innerHTML = `
      <div class="section-head"><div><h2>今晚就吃这个吧</h2><p>综合「先用掉临期食材」与「材料齐不齐」排序 · 共 ${d.suggestions.length} 道推荐</p></div>
        <button class="btn ghost sm" data-goto="presets">查食材保质期</button></div>
      ${d.suggestions.length ? `<div class="recipe-grid">${d.suggestions.map((r) => `
        <div class="recipe-card"><div class="recipe-head"><div class="recipe-emoji">${emojiFor(r.name)}</div>
          <div><h3>${esc(r.name)}</h3><div class="recipe-tags"><span class="tag">约 ${r.minutes} 分钟</span>
            ${r.tags.map((t) => `<span class="tag">${esc(t)}</span>`).join("")}</div></div>
          <div class="match-ring"><b>${Math.round(r.coverage * 100)}%</b><span>材料齐备</span></div></div>
          <div class="ing-list">
            ${r.matched.map((m) => `<span class="ing ${r.urgent.includes(m) ? "urgent" : "have"}">✓ ${esc(m)}${r.urgent.includes(m) ? " · 快吃" : ""}</span>`).join("")}
            ${r.missing.map((m) => `<span class="ing miss">缺 ${esc(m)}</span>`).join("")}
          </div>
          <div class="recipe-steps">${esc(r.steps)}</div>
          <div class="recipe-foot">
            <button class="btn primary sm" data-cook="${esc(r.name)}">${icon("check")} 做了这道菜</button>
            ${r.missing.length ? `<button class="btn ghost sm" data-add-missing="${esc(r.missing.join(","))}">缺料加采购</button>` : ""}
          </div></div>`).join("")}</div>`
        : `<div class="empty"><span class="emoji">🍳</span><h3>库存信息还不足</h3><p>先添加几样食材，我就能帮你配出今晚的菜</p>
           <button class="btn primary" data-open-add>记一笔食材</button></div>`}`;
  }

  function renderShopping() {
    const d = state.data;
    const all = [...d.shopping.map((e) => ({ ...e, manual: false })), ...state.manual.map((n) => ({ name: n, category: "手动添加", needed: 1, unit: "份", reason: "手动加入", manual: true }))];
    const groups = {};
    all.forEach((e) => { (groups[e.category] ||= []).push(e); });
    $("#view-shopping").innerHTML = `
      <div class="section-head"><div><h2>采购清单 · ${all.length} 项</h2><p>按常备量自动生成缺口，买回来一键入库</p></div>
        <button class="btn ghost sm" data-goto="inventory">查看库存</button></div>
      ${d.shopping_alert_names.length ? `<div class="alert-banner">${icon("alert")}
        <span>冰箱里还有临期的 <b>${esc(d.shopping_alert_names.join("、"))}</b>，先吃完再买同类哦</span></div>` : ""}
      <div class="shop-layout">
        <div class="card"><div class="card-head"><div><h3>需要买</h3><div class="sub">勾选后可一键入库并套用保质期建议</div></div>
          ${all.length ? `<button class="btn primary sm" id="btn-purchase-all">${icon("check")} 已买的全部入库</button>` : ""}</div>
          <div class="card-body">${all.length ? Object.entries(groups).map(([cat, rows]) => `
            <div style="margin-bottom:8px"><div class="shop-reason" style="font-weight:700;margin:8px 0 2px">${esc(cat)}</div>
              ${rows.map((e, idx) => {
                const key = `${e.name}|${e.manual ? "m" : "s"}`;
                return `<div class="shop-row"><input type="checkbox" class="shop-check" data-shop="${esc(key)}">
                  <span class="cat-icon" style="width:30px;height:30px">${catImg(e.category)}</span>
                  <div><div class="shop-name">${esc(e.name)}</div><div class="shop-reason">${esc(e.reason)}</div></div>
                  <span class="shop-qty">${qty(e.needed, e.unit)}</span>
                  <button class="btn soft sm" data-buy="${esc(e.name)}" data-buy-qty="${e.needed}" data-buy-unit="${esc(e.unit)}" data-cat="${esc(e.category)}">买入库</button>
                  ${e.manual ? `<button class="icon-btn" data-rm-manual="${esc(e.name)}" title="移除">${icon("close")}</button>` : ""}
                </div>`;
              }).join("")}</div>`).join("")
            : `<div class="empty"><span class="emoji">✅</span><h3>暂时不用采购</h3><p>常备食材都还充足</p></div>`}
            <div class="inline-form"><input id="manual-shop-input" placeholder="临时想买点什么？例如：西兰花" maxlength="60">
              <button class="btn soft" id="btn-add-manual">${icon("plus")} 加一项</button></div>
          </div></div>
        <div class="card"><div class="card-head"><div><h3>常备清单</h3><div class="sub">低于设定数量会自动进入采购清单</div></div></div>
          <div class="card-body">${d.staples.length ? d.staples.map((s) => `
            <div class="staple-row"><span class="cat-cell">${catImg(s.category, "cat-img xs")}</span><b>${esc(s.name)}</b>
              <span class="shop-reason">≥ ${qty(s.min_quantity, s.unit)}</span>
              <button class="icon-btn" data-rm-staple="${esc(s.name)}" title="移除">${icon("trash")}</button></div>`).join("")
            : `<p class="shop-reason">还没有常备项，在下面添加吧</p>`}
            <form class="inline-form" id="form-staple">
              <input name="name" placeholder="常备食材名" required maxlength="60">
              <input name="min_quantity" type="number" step="any" min="0.01" value="1" style="max-width:66px" title="最低库存">
              <input name="unit" value="份" style="max-width:56px" title="单位">
              <button class="btn soft" type="submit">${icon("plus")}</button>
            </form>
          </div></div>
      </div>`;
  }

  function renderInsights() {
    const d = state.data, s = d.stats;
    $("#view-insights").innerHTML = `
      <div class="section-head"><div><h2>消耗与浪费洞察</h2><p>周期 ${s.days} 天 · 基于 ${d.events.length} 条流水记录</p></div>
        <div class="chips">${[7, 30, 90].map((n) => `<button class="chip ${state.insightDays === n ? "active" : ""}" data-insight-days="${n}">近 ${n} 天</button>`).join("")}</div></div>
      <div class="grid kpi-grid">
        <div class="kpi"><div class="kpi-top"><span class="kpi-icon">${icon("check")}</span>正常消耗</div><div class="kpi-val">${money(s.consumed_amount)}</div><div class="kpi-note">${s.consume_count} 次，好样的</div></div>
        <div class="kpi danger"><div class="kpi-top"><span class="kpi-icon">${icon("alert")}</span>浪费金额</div><div class="kpi-val">${money(s.waste_amount)}</div><div class="kpi-note">${s.waste_count} 次</div></div>
        <div class="kpi accent"><div class="kpi-top"><span class="kpi-icon">${icon("spark")}</span>浪费占比</div><div class="kpi-val">${(s.waste_rate * 100).toFixed(1)}<small>%</small></div><div class="kpi-note">${s.waste_rate <= 0.05 ? "非常节约" : s.waste_rate <= 0.15 ? "还有进步空间" : "临期食材需要更及时吃"}</div></div>
        <div class="kpi"><div class="kpi-top"><span class="kpi-icon">${icon("cart")}</span>入库次数</div><div class="kpi-val">${s.add_count}<small>次</small></div><div class="kpi-note">当前库存估值 ${money(s.total_value)}</div></div>
      </div>
      <div class="grid dash-grid">
        <div class="card"><div class="card-head"><div><h3>金额趋势</h3><div class="sub">近 ${state.insightDays} 天的消耗与浪费</div></div></div>
          <div class="card-body"><div class="chart-box"><canvas id="chart-trend-insight"></canvas></div>
            <div class="legend"><span><i style="background:${COLORS.consume}"></i>正常消耗</span><span><i style="background:${COLORS.waste}"></i>浪费</span></div></div></div>
        <div class="card"><div class="card-head"><div><h3>最容易浪费的分类</h3><div class="sub">近 ${s.days} 天 · 金额排行</div></div></div>
          <div class="card-body"><div class="chart-box"><canvas id="chart-waste"></canvas></div></div></div>
      </div>
      <div class="card" style="margin-top:16px"><div class="card-head"><div><h3>库存价值分布</h3><div class="sub">钱都花在哪些分类上了</div></div></div>
        <div class="card-body"><div class="chart-box"><canvas id="chart-cats"></canvas></div></div></div>
      <div class="card" style="margin-top:16px"><div class="card-head"><div><h3>最近流水</h3><div class="sub">入库、消耗与浪费的完整记录</div></div></div>
        <div class="card-body" style="padding:0 20px 20px"><div class="table-wrap" style="box-shadow:none"><table><thead><tr><th>日期</th><th>食材</th><th>分类</th><th>动作</th><th>数量</th><th>金额</th><th>备注</th></tr></thead><tbody>
          ${d.events.slice(0, 40).map((e) => `<tr><td class="num">${esc(e.happened_at)}</td><td><b>${esc(e.item_name)}</b></td>
            <td>${esc(e.category)}</td><td><span class="pill ${e.action === "waste" ? "expired" : e.action === "add" ? "neutral" : "fresh"}">${{ add: "入库", consume: "吃掉", waste: "浪费" }[e.action] || e.action}</span></td>
            <td class="num">${qty(e.quantity, e.unit)}</td><td class="num">${money(e.amount)}</td><td class="shop-reason">${esc(e.reason || "")}</td></tr>`).join("")}
        </tbody></table></div></div></div>`;
  }

  function renderPresets() {
    const q = (state.presetQuery || "").trim().toLowerCase();
    const groups = ["全部", ...catGroups()];
    if (!groups.includes(state.presetGroup)) state.presetGroup = "全部";
    const groupCats = state.presetGroup === "全部"
      ? state.data.categories
      : ((window.FK_DATA.categoryGroups || {})[state.presetGroup] || []);
    const rows = state.presets.filter((p) =>
      (!q || aliasMatches(q, p.name)) &&
      (state.presetCat === "全部" || p.category === state.presetCat)
    );
    $("#view-presets").innerHTML = `
      <div class="section-head"><div><h2>常见食材保质期速查</h2><p>${state.presets.length} 种食材的家庭存放经验值 · 实际请以包装标注为准</p></div>
        <button class="btn ghost sm" data-goto="atlas">${icon("spark")} 浏览食物图鉴</button></div>
      <div class="filter-bar"><input class="select-sm" id="preset-search" style="flex:1;max-width:280px;height:36px" placeholder="搜食材，如 牛奶、青菜…" value="${esc(state.presetQuery || "")}">
        <select class="select-sm" data-preset-select><option value="全部">全部分类</option>${groupCats.map((c) => `<option value="${esc(c)}" ${state.presetCat === c ? "selected" : ""}>${esc(c)}</option>`).join("")}</select></div>
      <div class="chips" style="margin-bottom:12px">${groups.map((g) => `<button class="chip ${state.presetGroup === g ? "active" : ""}" data-preset-group="${esc(g)}">${esc(g)}</button>`).join("")}</div>
      <div class="item-grid">${rows.map((p) => `
        <div class="item-card" style="--sc:${COLORS.fresh};padding:14px 16px"><div class="item-top">
          <div class="cat-icon" style="width:36px;height:36px">${catImg(p.category)}</div>
          <div><h3 class="item-name">${esc(p.name)}</h3><div class="item-meta">${esc(p.category)} · ${esc(p.location)}</div></div>
          <span class="pill fresh">约 ${p.days} 天</span></div>
          ${p.opened_days ? `<div class="item-meta" style="margin-top:6px">开封后约 ${p.opened_days} 天</div>` : ""}
          <div class="item-foot" style="margin-top:10px"><button class="btn soft sm" data-preset-use="${esc(p.name)}">用它记一笔</button></div></div>`).join("") || `<div class="empty"><span class="emoji">🔍</span><h3>没查到这个食材</h3><p>仍然可以直接添加，手动填保质期即可</p></div>`}</div>
      <p class="credit-line">${esc(credit())}</p>`;
  }

  function renderAtlas() {
    const groups = window.FK_DATA && window.FK_DATA.categoryGroups ? window.FK_DATA.categoryGroups : {};
    const images = (window.FK_DATA && window.FK_DATA.categoryImages) || {};
    const q = (state.atlasQuery || "").trim().toLowerCase();
    const stockByCat = {};
    state.data.items.forEach((i) => { stockByCat[i.category] = (stockByCat[i.category] || 0) + 1; });
    const presetByCat = {};
    state.presets.forEach((p) => { presetByCat[p.category] = (presetByCat[p.category] || 0) + 1; });
    const visibleGroups = Object.keys(groups).filter((g) => state.atlasGroup === "全部" || g === state.atlasGroup);
    const totalCats = Object.keys(images).length;

    const cardsHtml = visibleGroups.map((g) => {
      const list = groups[g].filter((c) => !q || c.toLowerCase().includes(q) || groupOf(c).toLowerCase().includes(q));
      if (!list.length) return "";
      return `<div class="atlas-group"><div class="atlas-group-head"><h3>${esc(g)}</h3><span>${list.length} 个分类</span></div>
        <div class="atlas-grid">${list.map((c) => `
          <button class="atlas-card" data-atlas-cat="${esc(c)}" title="查看「${esc(c)}」的库存">
            <div class="atlas-img">${catImg(c)}</div>
            <div class="atlas-name">${esc(c)}</div>
            <div class="atlas-meta"><span>在库 ${stockByCat[c] || 0}</span><span>预设 ${presetByCat[c] || 0}</span></div>
          </button>`).join("")}</div></div>`;
    }).join("");

    $("#view-atlas").innerHTML = `
      <div class="section-head"><div><h2>食物图鉴 · ${totalCats} 个分类</h2><p>每张图片与分类一一对应；点开即可筛选该分类库存或查看保质期</p></div>
        <button class="btn ghost sm" data-goto="presets">${icon("book")} 食材保质期速查</button></div>
      <div class="filter-bar"><input class="select-sm" id="atlas-search" style="flex:1;max-width:300px;height:36px" placeholder="搜索分类，如 叶菜、浆果、贝类…" value="${esc(state.atlasQuery || "")}">
        <div class="chips">${["全部", ...Object.keys(groups)].map((g) => `<button class="chip ${state.atlasGroup === g ? "active" : ""}" data-atlas-group="${esc(g)}">${esc(g)}</button>`).join("")}</div></div>
      ${cardsHtml || `<div class="empty"><span class="emoji">🔍</span><h3>没有这个分类</h3><p>换个关键词看看</p></div>`}
      <p class="credit-line">${esc(credit())}</p>`;
  }

  // ---------- 弹窗与交互 ----------
  function openModal(id) { $("#" + id).hidden = false; }
  function closeModals() { $$(".modal-backdrop").forEach((m) => { m.hidden = true; }); }

  function fillSelects() {
    $("#f-cat").innerHTML = state.data.categories.map((c) => `<option>${c}</option>`).join("");
    $("#f-loc").innerHTML = state.data.locations.map((l) => `<option>${l}</option>`).join("");
    $("#p-loc").innerHTML = state.data.locations.map((l) => `<option>${l}</option>`).join("");
    $("#f-purchased").value = state.data.today;
  }

  function applyPresetHint() {
    const name = $("#f-name").value.trim();
    if (!name || state.editingId) { $("#preset-hint").textContent = ""; return; }
    api("GET", "/api/presets?q=" + encodeURIComponent(name)).then((d) => {
      const p = d.preset;
      $("#preset-hint").textContent = d.description + " · 已自动填入，可随时修改";
      if (!$("#f-days").dataset.touched) $("#f-days").value = p.shelf_life_days;
      if (!$("#f-opened-days").dataset.touched) $("#f-opened-days").value = p.opened_shelf_life_days ?? "";
      if (!$("#f-cat").dataset.touched) $("#f-cat").value = p.category;
      if (!$("#f-loc").dataset.touched) $("#f-loc").value = p.location;
    }).catch(() => {});
  }

  function openAdd(prefill = "") {
    state.editingId = null;
    $("#form-item").reset();
    ["f-days", "f-opened-days", "f-cat", "f-loc"].forEach((id) => delete $("#" + id).dataset.touched);
    $("#item-modal-title").textContent = "记一笔食材";
    $("#btn-save-item").textContent = "保存到冰箱";
    $("#preset-hint").textContent = "";
    $("#f-name").value = prefill;
    fillSelects();
    openModal("modal-item");
    if (prefill) applyPresetHint();
    setTimeout(() => $("#f-name").focus(), 50);
  }

  function openEdit(id) {
    const item = state.data.items.find((i) => i.id === id);
    if (!item) return;
    state.editingId = id;
    fillSelects();
    $("#item-modal-title").textContent = "编辑食材";
    $("#btn-save-item").textContent = "保存修改";
    $("#preset-hint").textContent = "";
    const map = {
      "f-name": item.name, "f-qty": item.quantity, "f-unit": item.unit,
      "f-days": "", "f-expires": item.expires_at, "f-cat": item.category,
      "f-opened-at": item.opened_at || "", "f-opened-days": item.opened_shelf_life_days ?? "",
      "f-loc": item.location, "f-price": item.price,
      "f-purchased": item.purchased_at, "f-note": item.note,
    };
    Object.entries(map).forEach(([k, v]) => { $("#" + k).value = v; });
    openModal("modal-item");
  }

  function openUse(id, wasted) {
    const item = state.data.items.find((i) => i.id === id);
    if (!item) return;
    state.useTarget = { id, wasted };
    $("#use-title").textContent = wasted ? "标记为浪费" : "标记吃掉";
    $("#use-sub").textContent = `${item.name} · 当前 ${qty(item.quantity, item.unit)}（${money(item.price)}）`;
    $("#u-qty").value = "";
    $("#u-qty").max = item.quantity;
    $("#u-reason").value = "";
    $("#btn-confirm-use").textContent = wasted ? "确认浪费" : "确认吃掉";
    openModal("modal-use");
  }

  function openPurchase(payload) {
    state.purchaseTarget = payload;
    $("#purchase-sub").textContent = `${payload.name} · 买回来直接记入冰箱`;
    api("GET", "/api/presets?q=" + encodeURIComponent(payload.name)).then((d) => {
      const p = d.preset;
      $("#p-days").value = p.shelf_life_days;
      $("#p-loc").value = p.location;
      $("#p-unit").value = payload.unit || "份";
    }).catch(() => {});
    $("#p-qty").value = payload.needed || 1;
    $("#p-price").value = "";
    openModal("modal-purchase");
  }

  function goto(view) {
    if (!PAGE_META[view]) return;
    state.view = view;
    $$(".nav-item, .bn-item").forEach((n) => n.classList.toggle("active", n.dataset.view === view));
    $$(".view").forEach((v) => v.classList.toggle("active", v.id === "view-" + view));
    $("#page-title").textContent = PAGE_META[view][0];
    $("#page-sub").textContent = PAGE_META[view][1];
    $("#sidebar").classList.remove("open");
    $("#search-box").classList.remove("open");
    requestAnimationFrame(drawVisibleCharts);
  }

  let installPrompt = null;
  function setupPwa() {
    const banner = $("#install-banner");
    const standalone = window.matchMedia("(display-mode: standalone)").matches || navigator.standalone;
    const dismissed = localStorage.getItem("fk_install_dismiss") === "1";
    const isPhone = window.matchMedia("(max-width: 860px)").matches;
    const showBanner = () => { if (!standalone && !dismissed && isPhone) banner.hidden = false; };

    window.addEventListener("beforeinstallprompt", (e) => {
      e.preventDefault();
      installPrompt = e;
      $("#install-tip").textContent = "点「安装」即可添加到桌面，离线也能记食材";
      $("#btn-install").textContent = "安装";
      showBanner();
    });
    $("#btn-install").addEventListener("click", async () => {
      if (installPrompt) {
        installPrompt.prompt();
        await installPrompt.userChoice.catch(() => {});
        installPrompt = null;
        banner.hidden = true;
      } else {
        const ios = /iPhone|iPad|iPod/i.test(navigator.userAgent);
        toast(ios ? "Safari 底部「分享」→「添加到主屏幕」" : "浏览器菜单 →「安装应用」或「添加到主屏幕」");
      }
    });
    $("#btn-install-close").addEventListener("click", () => {
      banner.hidden = true;
      localStorage.setItem("fk_install_dismiss", "1");
    });
    if (isPhone) setTimeout(showBanner, 2500);
    if ("serviceWorker" in navigator &&
        (location.protocol === "https:" || ["127.0.0.1", "localhost"].includes(location.hostname))) {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    }
  }

  function bindEvents() {
    $("#nav").addEventListener("click", (e) => {
      const btn = e.target.closest(".nav-item");
      if (btn) goto(btn.dataset.view);
    });
    $("#bottom-nav").addEventListener("click", (e) => {
      const btn = e.target.closest(".bn-item");
      if (btn) goto(btn.dataset.view);
    });
    $("#theme-toggle").addEventListener("click", () => {
      state.theme = state.theme === "dark" ? "light" : "dark";
      localStorage.setItem("fk_theme", state.theme);
      applyTheme(); requestAnimationFrame(drawVisibleCharts);
    });
    $("#menu-toggle").addEventListener("click", () => $("#sidebar").classList.toggle("open"));
    $("#sidebar-scrim").addEventListener("click", () => $("#sidebar").classList.remove("open"));
    $("#search-toggle").addEventListener("click", () => {
      $("#search-box").classList.add("open");
      $("#global-search").focus();
    });
    $("#search-close").addEventListener("click", () => {
      $("#search-box").classList.remove("open");
      $("#global-search").value = "";
      state.filters.q = "";
      renderInventory();
    });
    $("#mode-switch").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-mode]");
      if (btn && btn.dataset.mode !== state.mode) setMode(btn.dataset.mode);
    });
    $("#btn-add").addEventListener("click", () => openAdd());
    $("#btn-data").addEventListener("click", () => openModal("modal-data"));
    $$("[data-close]").forEach((b) => b.addEventListener("click", closeModals));
    $$(".modal-backdrop").forEach((m) => m.addEventListener("click", (e) => { if (e.target === m) closeModals(); }));

    $("#global-search").addEventListener("input", (e) => {
      state.filters.q = e.target.value;
      if (state.view !== "inventory") goto("inventory");
      renderInventory();
    });

    // 内容区事件委托
    $("#content").addEventListener("click", async (e) => {
      const t = e.target.closest("button, label");
      if (!t) return;
      const d = t.dataset;
      if (d.goto) return goto(d.goto);
      if ("openAdd" in d) return openAdd();
      if (d.filter) {
        state.filters[d.filter] = d.val;
        renderInventory(); return requestAnimationFrame(drawVisibleCharts);
      }
      if (d.insightDays) {
        state.insightDays = Number(d.insightDays);
        // 统计数据按当前周期刷新
        state.days = state.insightDays;
        await refresh(); return goto("insights");
      }
      if (d.presetGroup !== undefined) {
        state.presetGroup = d.presetGroup;
        state.presetCat = "全部";
        return renderPresets();
      }
      if (d.atlasGroup !== undefined) { state.atlasGroup = d.atlasGroup; return renderAtlas(); }
      if (d.atlasPreset) {
        state.presetGroup = groupOf(d.atlasPreset);
        state.presetCat = d.atlasPreset;
        return goto("presets");
      }
      if (d.atlasCat !== undefined) {
        state.filters.category = d.atlasCat;
        state.filters.status = "all";
        state.filters.q = "";
        goto("inventory");
        return renderInventory();
      }
      if (d.presetUse) { closeModals(); return openAdd(d.presetUse); }
      if (d.edit) return openEdit(Number(d.edit));
      if (d.openItem) {
        try {
          const updated = await api("PUT", `/api/items/${d.openItem}`, { opened: true });
          toast(`已标记开封，新到期日 ${updated.effective_expires_at || updated.expires_at}`);
          await refresh();
        } catch (err) { toast(err.message, true); }
        return;
      }
      if (d.use) return openUse(Number(d.use), d.wasted === "1");
      if (d.quickUse) {
        try { await api("POST", `/api/items/${d.quickUse}/consume`, {}); toast("已记下：吃掉一份"); await refresh(); }
        catch (err) { toast(err.message, true); }
        return;
      }
      if (d.del) {
        if (!confirm("确定删除这条食材记录吗？")) return;
        try { await api("DELETE", `/api/items/${d.del}`); toast("已删除"); await refresh(); }
        catch (err) { toast(err.message, true); }
        return;
      }
      if (d.cook) {
        try {
          const res = await api("POST", "/api/cook", { name: d.cook });
          const names = res.used.map((u) => u.name).join("、");
          toast(names ? `「${res.recipe}」已完成，消耗了 ${names}` : `「${res.recipe}」已记下，没有可扣减的库存`);
          await refresh();
        } catch (err) { toast(err.message, true); }
        return;
      }
      if (d.addMissing) {
        d.addMissing.split(",").filter(Boolean).forEach((n) => {
          if (!state.manual.includes(n)) state.manual.push(n);
        });
        saveManual(); toast("已加入采购清单"); await refresh(); return goto("shopping");
      }
      if (d.buy) {
        return openPurchase({ name: d.buy, needed: Number(d.buyQty) || 1, unit: d.buyUnit, category: d.cat });
      }
      if (d.rmManual) {
        state.manual = state.manual.filter((n) => n !== d.rmManual);
        saveManual(); await refresh(); return;
      }
      if (d.rmStaple) {
        try { await api("DELETE", "/api/staples/" + encodeURIComponent(d.rmStaple)); toast("已移除常备项"); await refresh(); }
        catch (err) { toast(err.message, true); }
        return;
      }
      if (t.id === "btn-add-manual") {
        const inp = $("#manual-shop-input");
        const val = inp.value.trim();
        if (!val) return;
        if (!state.manual.includes(val)) state.manual.push(val);
        inp.value = ""; saveManual(); await refresh(); return goto("shopping");
      }
      if (t.id === "btn-purchase-all") {
        const checked = $$(".shop-check:checked").map((c) => c.dataset.shop);
        if (!checked.length) return toast("请先勾选已买回来的项");
        for (const key of checked) {
          const [name, kind] = key.split("|");
          const entry = state.data.shopping.find((e) => e.name === name) ||
            { name, needed: 1, unit: "份", category: "其他" };
          try { await api("POST", "/api/shopping/purchase", { name, quantity: entry.needed, unit: entry.unit, category: entry.category }); }
          catch (err) { toast(err.message, true); }
          if (kind === "m") { state.manual = state.manual.filter((n) => n !== name); saveManual(); }
        }
        toast("已全部入库"); await refresh(); return;
      }
      if (t.id === "btn-data-top") return openModal("modal-data");
    });

    $("#content").addEventListener("change", (e) => {
      const el = e.target;
      if (el.dataset.filter && (el.tagName === "SELECT")) {
        state.filters[el.dataset.filter] = el.value; renderInventory();
      }
      if (el.dataset.presetSelect !== undefined) {
        state.presetCat = el.value;
        if (el.value !== "全部") state.presetGroup = groupOf(el.value);
        renderPresets();
      }
    });
    $("#content").addEventListener("submit", async (e) => {
      e.preventDefault();
      if (e.target.id === "form-staple") {
        const fd = new FormData(e.target);
        try {
          await api("POST", "/api/staples", {
            name: fd.get("name"), min_quantity: fd.get("min_quantity"), unit: fd.get("unit"),
          });
          toast("常备清单已更新"); await refresh();
        } catch (err) { toast(err.message, true); }
      }
    });
    $("#content").addEventListener("dblclick", (e) => {
      const card = e.target.closest(".item-card");
      if (card) {
        const btn = card.querySelector("[data-edit]");
        if (btn) openEdit(Number(btn.dataset.edit));
      }
    });
    $("#content").addEventListener("input", (e) => {
      if (e.target.id === "preset-search") { state.presetQuery = e.target.value; renderPresets(); const inp = $("#preset-search"); inp.focus(); inp.setSelectionRange(inp.value.length, inp.value.length); }
      if (e.target.id === "atlas-search") { state.atlasQuery = e.target.value; renderAtlas(); const inp = $("#atlas-search"); inp.focus(); inp.setSelectionRange(inp.value.length, inp.value.length); }
    });

    // 表单提交
    $("#f-name").addEventListener("input", applyPresetHint);
    ["f-days", "f-opened-days", "f-cat", "f-loc"].forEach((id) => $("#" + id).addEventListener("change", (e) => { e.target.dataset.touched = "1"; }));
    $("#form-item").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const payload = Object.fromEntries(fd.entries());
      if (!payload.expires_at) delete payload.expires_at;
      if (!payload.days) delete payload.days;
      if (!payload.opened_at) delete payload.opened_at;
      if (!payload.opened_days) delete payload.opened_days;
      try {
        if (state.editingId) await api("PUT", `/api/items/${state.editingId}`, payload);
        else await api("POST", "/api/items", payload);
        closeModals(); toast(state.editingId ? "已保存修改" : `已记下「${payload.name}」`);
        await refresh();
      } catch (err) { toast(err.message, true); }
    });
    $("#form-use").addEventListener("submit", async (e) => {
      e.preventDefault();
      const q = $("#u-qty").value;
      const payload = { wasted: state.useTarget.wasted, reason: $("#u-reason").value };
      if (q !== "") payload.quantity = q;
      try {
        await api("POST", `/api/items/${state.useTarget.id}/consume`, payload);
        closeModals(); toast(payload.wasted ? "已记录为浪费" : "已记下消耗");
        await refresh();
      } catch (err) { toast(err.message, true); }
    });
    $("#form-purchase").addEventListener("submit", async (e) => {
      e.preventDefault();
      const t = state.purchaseTarget;
      try {
        await api("POST", "/api/shopping/purchase", {
          name: t.name, category: t.category, quantity: $("#p-qty").value,
          unit: $("#p-unit").value, price: $("#p-price").value,
          days: $("#p-days").value, location: $("#p-loc").value,
        });
        if (t.manual) { state.manual = state.manual.filter((n) => n !== t.name); saveManual(); }
        closeModals(); toast(`「${t.name}」已入库`); await refresh();
      } catch (err) { toast(err.message, true); }
    });

    // 数据管理
    const downloadBackup = async () => {
      try {
        const data = await api("GET", "/api/backup");
        const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = `freshkeeper-backup-${state.data.today}.json`;
        a.click(); URL.revokeObjectURL(a.href);
        if (state.mode === "local" && localEngine) localEngine.markBackedUp();
        if (state.data) state.data.last_backup_at = state.data.today;
        $("#backup-banner").hidden = true;
        toast("备份已下载（含版本号与时间戳）");
      } catch (err) { toast(err.message, true); }
    };
    $("#btn-backup").addEventListener("click", downloadBackup);
    $("#btn-backup-now").addEventListener("click", downloadBackup);
    $("#btn-backup-dismiss").addEventListener("click", () => {
      $("#backup-banner").hidden = true;
      localStorage.setItem("fk_backup_dismiss", "1");
    });
    $("#form-pair").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const resp = await fetch("/api/pair", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ pin: $("#pair-pin").value.trim() }),
        });
        const json = await resp.json();
        if (!resp.ok || !json.ok) throw new Error(json.error || "配对失败");
        closeModals(); $("#pair-pin").value = ""; toast("配对成功，正在加载数据…");
        await refresh();
      } catch (err) { toast(err.message, true); }
    });
    $("#file-import").addEventListener("change", async (e) => {
      const file = e.target.files[0];
      if (!file) return;
      try {
        const payload = JSON.parse(await file.text());
        const res = await api("POST", "/api/backup", { payload, merge: true });
        closeModals(); toast(`已恢复 ${res.items} 项食材、${res.events} 条流水`); await refresh();
      } catch (err) { toast(err.message, true); }
      e.target.value = "";
    });
    $("#btn-demo").addEventListener("click", async () => {
      if (!confirm("载入示例数据会替换当前数据，确定吗？")) return;
      try { await api("POST", "/api/demo", {}); closeModals(); toast("示例数据已载入"); await refresh(); }
      catch (err) { toast(err.message, true); }
    });
    $("#btn-reset").addEventListener("click", async () => {
      if (!confirm("确定清空全部数据？此操作不可撤销，建议先下载备份。")) return;
      try { await api("POST", "/api/reset", {}); state.manual = []; saveManual(); closeModals(); toast("数据已清空"); await refresh(); }
      catch (err) { toast(err.message, true); }
    });

    // 快捷键
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") { closeModals(); $("#sidebar").classList.remove("open"); return; }
      if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) return;
      if (e.key === "n" || e.key === "N") { e.preventDefault(); openAdd(); }
      if (e.key === "/") { e.preventDefault(); goto("inventory"); $("#global-search").focus(); }
      const idx = "4873265".indexOf(e.key);
      if (idx >= 0) goto(["dashboard", "inventory", "recipes", "shopping", "insights", "presets", "atlas"][idx]);
    });
    window.addEventListener("resize", () => requestAnimationFrame(drawVisibleCharts));
  }

  async function init() {
    applyTheme();
    try {
      bindEvents();
      setupPwa();
      if (localEngine && localEngine.ready) await localEngine.ready();
      await detectMode();
      await refresh();
      fillSelects();
      const params = new URLSearchParams(location.search);
      if (params.get("view") && PAGE_META[params.get("view")]) goto(params.get("view"));
      if (params.get("new") === "1") openAdd();
    } catch (err) {
      console.error("FreshKeeper init error:", err);
      toast("加载失败：" + err.message, true);
    }
  }
  init();
})();
