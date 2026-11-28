const YANG = "#1F8A65";
const YIN = "#E10600";

const state = {
  data: null,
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

async function api(path, opts) {
  const res = await fetch(path, opts);
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const body = await res.json();
      msg = body.error || msg;
    } catch {
      /* ignore */
    }
    throw new Error(msg);
  }
  return res.json();
}

async function saveJournal(payload) {
  await api("/api/journal", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  state.data = await api("/api/daily");
  render();
}

function renderChart(data) {
  const chart = el("div", { class: "chart" });
  data.lines.forEach((line, i) => {
    const color = line.up ? YANG : YIN;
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
    state.data = await api("/api/daily");
    render();
  } catch (err) {
    status.textContent = `載入失敗：${err.message}`;
  }
}

boot();
