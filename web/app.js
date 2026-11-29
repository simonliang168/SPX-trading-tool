const YANG = "#1F8A65";
const YIN = "#E10600";
const LOCAL_KEY = "iching-risk-journal-v1";

const state = {
  data: null,
  journal: {},
  journalSource: "local",
};

function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (key === "class") node.className = value;
    else if (key === "style" && value && typeof value === "object") Object.assign(node.style, value);
    else if (key.startsWith("on") && typeof value === "function") node.addEventListener(key.slice(2), value);
    else if (value === false || value == null) continue;
    else node.setAttribute(key, value);
  }
  for (const child of [].concat(children)) {
    if (child == null || child === false) continue;
    node.append(child.nodeType ? child : document.createTextNode(child));
  }
  return node;
}

function tone(text, good) {
  return el("span", { class: good ? "good" : "bad" }, text);
}

function isFollowed(row, action) {
  if (!action) return false;
  if (row.risk === "低") return action === "加倉";
  if (row.risk === "高") return action === "減倉" || action === "觀望";
  return false;
}

function overlay(daily, journal) {
  const data = { ...daily, history: (daily.history || []).map((row) => ({ ...row })) };
  let sum = 0;
  let n = 0;
  for (const row of data.history) {
    const entry = journal[row.date] || {};
    row.action = entry.action || "—";
    row.pnl = entry.pnl == null || entry.pnl === "" ? null : Number(entry.pnl);
    if (isFollowed(row, entry.action) && row.pnl != null && !Number.isNaN(row.pnl)) {
      sum += row.pnl;
      n += 1;
    }
  }
  const today = journal[data.date] || {};
  data.today_action = today.action || null;
  data.today_pnl = today.pnl == null || today.pnl === "" ? null : today.pnl;
  data.followed_sum = sum;
  data.followed_n = n;
  data.conclusion_allowed = n >= 30;
  return data;
}

function readLocalJournal() {
  try {
    const data = JSON.parse(localStorage.getItem(LOCAL_KEY) || "{}");
    return data && typeof data === "object" ? data : {};
  } catch {
    return {};
  }
}

function writeLocalJournal(journal) {
  localStorage.setItem(LOCAL_KEY, JSON.stringify(journal));
}

async function api(path, opts) {
  const res = await fetch(path, opts);
  if (!res.ok) {
    let message = res.statusText || "市場數據暫時無法取得";
    try {
      const body = await res.json();
      message = body.error || message;
    } catch {
      /* ignore */
    }
    const error = new Error(message);
    error.status = res.status;
    throw error;
  }
  return res.json();
}

async function loadJournal() {
  try {
    const res = await fetch("/api/journal", { cache: "no-store" });
    if (res.status === 401) {
      return { source: "local", data: readLocalJournal() };
    }
    if (!res.ok) throw new Error("journal");
    return { source: "server", data: await res.json() };
  } catch {
    return { source: "local", data: readLocalJournal() };
  }
}

async function saveJournal(payload) {
  if (state.journalSource === "local") {
    const next = { ...state.journal };
    const entry = { ...(next[payload.date] || {}) };
    if (payload.action) entry.action = payload.action;
    if (payload.pnl != null && payload.pnl !== "") entry.pnl = payload.pnl;
    next[payload.date] = entry;
    writeLocalJournal(next);
    state.journal = next;
  } else {
    state.journal = await api("/api/journal", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }
  const daily = await api("/api/daily");
  state.data = overlay(daily, state.journal);
  render();
}

function yaoColor(line) {
  return line.color || (line.up ? "#9A9A9A" : "#F4F4F5");
}

function renderChart(data) {
  const chart = el("div", { class: "chart" });
  data.lines.forEach((line, i) => {
    const color = yaoColor(line);
    const barInner = line.up
      ? el("div", { class: "bar-yang", style: { background: color } })
      : el("div", { class: "bar-yin" }, [
          el("span", { style: { background: color } }),
          el("span", { style: { background: color } }),
        ]);
    const row = el("div", { class: i === 3 ? "yao split" : "yao" }, [
      el("div", { class: "trigram", style: line.trigram ? undefined : { visibility: "hidden" } }, line.trigram || "乾"),
      el("div", { class: "bar", "data-bar": String(i) }, barInner),
      el("div", { class: "mark", "data-fade": String(i), style: { color } }, line.label),
      el("div", { class: "px", "data-fade": String(i), style: { color } }, `${line.close_text}${line.up ? " ↑" : " ↓"}`),
    ]);
    chart.append(row);
  });
  return el("div", { class: "chart-row" }, [chart, el("div", { class: "hex-name" }, data.name)]);
}

function renderYaoCi(data) {
  const rows = [
    el("p", { class: "block-title" }, "爻辭"),
    el("p", { class: "yao-judgment" }, data.classic),
  ];
  for (const line of data.lines || []) {
    rows.push(
      el("p", { class: "yao-ci", "data-fade": "ci" }, [
        el("span", { class: "yao-ci-title", style: { color: yaoColor(line) } }, line.title || line.yao),
        el("span", { class: "yao-ci-text" }, line.text || ""),
      ]),
    );
  }
  return el("section", { class: "card yao-ci-card" }, rows);
}

function revealLines() {
  let step = 0;
  const tick = () => {
    if (step >= 6) return;
    const i = 5 - step;
    document.querySelectorAll(`[data-bar="${i}"]`).forEach((n) => n.classList.add("on"));
    document.querySelectorAll(`[data-fade="${i}"]`).forEach((n) => n.classList.add("on"));
    step += 1;
    setTimeout(tick, 420);
  };
  setTimeout(tick, 80);
}

function render() {
  const data = state.data;
  const app = document.getElementById("app");
  const status = document.getElementById("status");
  app.hidden = false;
  status.hidden = true;
  app.replaceChildren();

  const pnlInput = el("input", {
    type: "text",
    value: data.today_pnl == null ? "" : String(data.today_pnl),
    placeholder: "-0.4",
  });
  pnlInput.addEventListener("change", async () => {
    const raw = pnlInput.value.trim();
    if (raw === "") return;
    const num = Number(raw.replace("%", ""));
    if (Number.isNaN(num)) return;
    await saveJournal({ date: data.date, pnl: num });
  });

  app.append(
    el("section", { class: "card" }, [
      el("div", { class: "head" }, [
        el("div", { class: "head-left" }, [
          el("p", { class: "date" }, `今日：${data.date_label}`),
          el("p", { style: { fontWeight: 600, color: data.spx_color } }, `SPX：${data.spx_text}`),
          el("p", { style: { fontWeight: 600, color: data.vix_color || undefined } }, `VIX：${data.vix_text}`),
          el("p", { class: "big" }, [
            "卦相：",
            tone(data.cast, data.cast === "吉"),
            `（${data.name}）`,
          ]),
          el("p", { class: "big" }, ["風險：", tone(data.risk, data.risk === "低")]),
        ]),
        el("div", { class: "head-right" }, [
          el("p", { class: "block-title" }, "古文卦辭"),
          el("p", { class: "block-body" }, data.classic_display),
          el("p", { class: "block-title" }, "白話卦辭"),
          el("p", { class: "block-body" }, data.vernacular),
          el("p", { class: "block-title" }, "股市解讀"),
          el("p", { class: "block-body" }, data.market),
        ]),
      ]),
    ]),
    renderChart(data),
    renderYaoCi(data),
    el("h2", {}, "今日操作"),
    el(
      "div",
      { class: "actions" },
      ["加倉", "減倉", "觀望"].map((name) =>
        el(
          "button",
          {
            class: data.today_action === name ? "primary" : "",
            onclick: () => saveJournal({ date: data.date, action: name }),
          },
          name,
        ),
      ),
    ),
    el("hr"),
    el("h2", {}, "復盤"),
    el("div", { class: "stat" }, [
      el("strong", {}, `${Number(data.followed_sum).toFixed(1)}%`),
      el("span", {}, `照做 ${data.followed_n} 日次日 P&L`),
    ]),
  );

  const table = el("table");
  table.append(
    el("thead", {}, [
      el("tr", {}, ["日", "卦", "吉凶", "風險", "操作", "P&L"].map((h) => el("th", {}, h))),
    ]),
  );
  const tbody = el("tbody");
  for (const row of data.history.slice(-12)) {
    const pnlText = row.pnl == null ? "—" : `${Number(row.pnl).toFixed(1)}%`;
    tbody.append(
      el("tr", {}, [
        el("td", {}, row.date_short),
        el("td", {}, row.name),
        el("td", {}, tone(row.cast, row.cast === "吉")),
        el("td", {}, tone(row.risk, row.risk === "低")),
        el("td", {}, row.action),
        el("td", {}, pnlText),
      ]),
    );
  }
  table.append(tbody);
  app.append(el("div", { class: "table-wrap" }, table));

  app.append(
    el("div", { class: "pnl-row" }, [el("span", {}, "次日 P&L"), pnlInput]),
    el("aside", { class: "callout" }, [
      el("strong", {}, "免責"),
      el("p", {}, "不保證盈利。未滿 30 個照做日不下結論。"),
    ]),
  );
  revealLines();
}

async function boot() {
  const status = document.getElementById("status");
  try {
    const [daily, journal] = await Promise.all([api("/api/daily"), loadJournal()]);
    state.journal = journal.data;
    state.journalSource = journal.source;
    state.data = overlay(daily, state.journal);
    render();
  } catch (err) {
    status.textContent = `載入失敗：${err.message || "市場數據暫時無法取得"}`;
  }
}

boot();
