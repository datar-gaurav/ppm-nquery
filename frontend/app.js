// Chat UI wiring + render of table / bar_chart / line_chart blocks.
const messagesEl = document.getElementById("messages");
const form = document.getElementById("composer");
const input = document.getElementById("input");
const sendBtn = document.getElementById("send");
const adapterSelect = document.getElementById("adapter-select");

let conversationId = null;

function el(tag, className, text) {
  const e = document.createElement(tag);
  if (className) e.className = className;
  if (text !== undefined) e.textContent = text;
  return e;
}

function addMessage(role, text) {
  const wrap = el("div", `msg ${role}`);
  const bubble = el("div", "bubble", text);
  wrap.appendChild(bubble);
  messagesEl.appendChild(wrap);
  messagesEl.scrollTop = messagesEl.scrollHeight;
  return wrap;
}

const CURRENCY_COLS = new Set(["Approved Budget", "Est. Total", "Variance", "Old", "New"]);

function fmt(value, column) {
  if (value === null || value === undefined) return "—";
  if (typeof value === "number" && CURRENCY_COLS.has(column)) {
    const sign = value < 0 ? "-" : "";
    return `${sign}$${Math.abs(value).toLocaleString()}`;
  }
  return String(value);
}

function renderTable(render) {
  const container = el("div", "render");
  const table = el("table");
  const thead = el("thead");
  const htr = el("tr");
  render.columns.forEach((c) => htr.appendChild(el("th", null, c)));
  thead.appendChild(htr);
  table.appendChild(thead);

  const tbody = el("tbody");
  render.rows.forEach((row) => {
    const tr = el("tr");
    row.forEach((cell, idx) => {
      const col = render.columns[idx];
      const td = el("td", null, fmt(cell, col));
      if (col === "Health" && cell) td.className = `health-${cell}`;
      if (col === "Variance" && typeof cell === "number" && cell < 0) td.className = "neg";
      tr.appendChild(td);
    });
    tbody.appendChild(tr);
  });
  table.appendChild(tbody);
  container.appendChild(table);
  return container;
}

const PALETTE = ["#5b8cff", "#34d399", "#fbbf24", "#f87171", "#a78bfa"];

function renderChart(render, kind) {
  const container = el("div", "render");
  if (render.title) {
    const t = el("div", "meta", render.title);
    container.appendChild(t);
  }
  const canvas = el("canvas");
  container.appendChild(canvas);
  const datasets = render.series.map((s, i) => ({
    label: s.name,
    data: s.values,
    borderColor: PALETTE[i % PALETTE.length],
    backgroundColor: PALETTE[i % PALETTE.length],
    tension: 0.25,
  }));
  // Defer until the canvas is in the DOM.
  setTimeout(() => {
    new Chart(canvas, {
      type: kind === "line_chart" ? "line" : "bar",
      data: { labels: render.labels, datasets },
      options: {
        responsive: true,
        plugins: { legend: { labels: { color: "#5a6478" } } },
        scales: {
          x: { ticks: { color: "#5a6478" }, grid: { color: "#d6dbe8" } },
          y: { ticks: { color: "#5a6478" }, grid: { color: "#d6dbe8" } },
        },
      },
    });
  }, 0);
  return container;
}

function renderBlock(parentWrap, render) {
  if (!render || render.type === "none") return;
  if (render.type === "table") parentWrap.appendChild(renderTable(render));
  else if (render.type === "bar_chart") parentWrap.appendChild(renderChart(render, "bar_chart"));
  else if (render.type === "line_chart") parentWrap.appendChild(renderChart(render, "line_chart"));
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

async function send(message) {
  addMessage("user", message);
  const botWrap = addMessage("bot", "");
  const bubble = botWrap.querySelector(".bubble");
  bubble.classList.add("typing");
  bubble.textContent = "Thinking…";
  sendBtn.disabled = true;

  try {
    const resp = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, conversation_id: conversationId }),
    });
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}));
      throw new Error(err.detail || `HTTP ${resp.status}`);
    }
    const data = await resp.json();
    conversationId = data.conversation_id;
    bubble.classList.remove("typing");
    bubble.textContent = data.answer;
    renderBlock(botWrap, data.render);
    if (data.tools_used && data.tools_used.length) {
      botWrap.appendChild(el("div", "meta", `tools: ${data.tools_used.join(", ")} · ${data.latency_ms}ms`));
    }
  } catch (e) {
    bubble.classList.remove("typing");
    bubble.textContent = `⚠️ ${e.message}`;
  } finally {
    sendBtn.disabled = false;
    input.focus();
  }
}

form.addEventListener("submit", (e) => {
  e.preventDefault();
  const message = input.value.trim();
  if (!message) return;
  input.value = "";
  send(message);
});

document.getElementById("suggestions").addEventListener("click", (e) => {
  const q = e.target.getAttribute("data-q");
  if (q) send(q);
});

async function loadAdapters() {
  try {
    const resp = await fetch("/api/adapters");
    if (!resp.ok) return;
    const data = await resp.json();
    adapterSelect.innerHTML = "";
    data.available.forEach((name) => {
      const opt = el("option", null, name);
      opt.value = name;
      adapterSelect.appendChild(opt);
    });
    adapterSelect.value = data.active;
  } catch (e) {
    // Data-source switching is a non-essential UI affordance; fail silently.
  }
}

adapterSelect.addEventListener("change", async () => {
  const name = adapterSelect.value;
  adapterSelect.disabled = true;
  try {
    const resp = await fetch("/api/adapters", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    });
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}));
      throw new Error(err.detail || `HTTP ${resp.status}`);
    }
    // A new backend can have a different idea roster/schema, so don't mix its
    // tool results into a conversation started against the old one.
    conversationId = null;
    messagesEl.innerHTML = "";
    addMessage("bot", `Switched data source to "${name}". Starting a new conversation.`);
  } catch (e) {
    addMessage("bot", `⚠️ Could not switch data source: ${e.message}`);
    await loadAdapters();
  } finally {
    adapterSelect.disabled = false;
  }
});

loadAdapters();
