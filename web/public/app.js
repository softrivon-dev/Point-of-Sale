const $ = (selector, root = document) => root.querySelector(selector);
const app = $("#app"), dialog = $("#dialog"), toastBox = $("#toast");

const ROLE_NAMES = { cashier: "Cashier", manager: "Manager", admin: "Administrator" };
const TYPE_NAMES = { "dine-in": "Dine in", takeaway: "Takeaway", delivery: "Delivery" };
const RANK = { cashier: 0, manager: 1, admin: 2 };

const state = { user: null, settings: null, menu: { categories: [], items: [] }, page: "sell", category: null, search: "", open: false, order: null, heldCount: 0 };

// ---------- helpers ----------
const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const number = (paisa, decimals = 2) => (paisa / 100).toLocaleString("en-US", { minimumFractionDigits: decimals, maximumFractionDigits: 2 });
const money = (paisa) => `${state.settings.currency} ${number(paisa)}`;
const shortMoney = (paisa) => `${state.settings.currency} ${number(paisa, paisa % 100 ? 2 : 0)}`;
const newRef = () => crypto.randomUUID();
const emptyOrder = () => ({ ref: newRef(), type: "dine-in", table: "", customer: "", lines: [] });
const time = (iso, options = { hour: "2-digit", minute: "2-digit" }) => new Date(iso).toLocaleString("en-GB", { timeZone: state.settings.time_zone, ...options });
const can = (role) => RANK[state.user.role] >= RANK[role];

/** "1,250.50" → 125050 paisa. Returns null when it is not a proper amount. */
function toPaisa(value) {
  const match = String(value).replace(/[,\s]/g, "").match(/^(\d{1,9})(?:\.(\d{0,2}))?$/);
  return match ? Number(match[1]) * 100 + Number((match[2] || "").padEnd(2, "0")) : null;
}

let toastTimer;
function toast(message) {
  toastBox.textContent = message;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (toastBox.textContent = ""), 4000);
}

async function api(method, path, body) {
  let response;
  try {
    response = await fetch(`/api/${path}`, { method, headers: body ? { "Content-Type": "application/json" } : {}, body: body && JSON.stringify(body) });
  } catch {
    throw new Error("No internet connection. Check it and try again.");
  }
  const data = await response.json().catch(() => ({ error: "The server did not answer properly. Try again." }));
  if (response.status === 401 && state.user) { state.user = null; dialog.close(); start("You were logged out. Please log in again."); }
  if (!response.ok) throw Object.assign(new Error(data.error), { status: response.status });
  return data;
}

/** The password never leaves this browser; only a key made from it does. */
async function passwordKey(username, password) {
  const encoder = new TextEncoder();
  const base = await crypto.subtle.importKey("raw", encoder.encode(password), "PBKDF2", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits(
    { name: "PBKDF2", hash: "SHA-256", iterations: 600_000, salt: encoder.encode(`softrivon-pos:${username.trim().toLowerCase()}`) }, base, 256);
  return [...new Uint8Array(bits)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function checkNewPassword(data) {
  if (data.password.length < 8) throw new Error("The password must have at least 8 characters.");
  if (["admin123", "password", "12345678", "123456789"].includes(data.password.toLowerCase())) throw new Error("That password is too easy to guess.");
  if (data.password !== data.repeat) throw new Error("The two passwords are not the same.");
}

/** Runs `save` with the form's values; shows errors in the form and blocks double clicks. */
function onSubmit(form, save) {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = $("button.go", form), error = $(".error", form);
    if (button.disabled) return;
    button.disabled = true;
    error.textContent = "";
    try { await save(Object.fromEntries(new FormData(form))); } catch (problem) { error.textContent = problem.message; }
    button.disabled = false;
  });
}

function openDialog(html, save) {
  dialog.innerHTML = html;
  for (const button of dialog.querySelectorAll("[data-close]")) button.onclick = () => dialog.close();
  if (save) onSubmit($("form", dialog), save);
  if (!dialog.open) dialog.showModal();
}

const field = (label, name, value = "", extra = "", hint = "") =>
  `<label>${label}${hint && `<small>${hint}</small>`}<input name="${name}" value="${esc(value)}" ${extra}></label>`;
const passwordFields = `${field("New password", "password", "", 'type="password" autocomplete="new-password" required', "At least 8 characters")}
  ${field("Repeat password", "repeat", "", 'type="password" autocomplete="new-password" required')}`;

function confirmDialog(title, message, action, run) {
  openDialog(`<h2>${esc(title)}</h2><form class="form"><p>${esc(message)}</p><p class="error"></p>
    <div class="acts"><button type="button" class="btn" data-close>Keep it</button><button class="btn go">${esc(action)}</button></div></form>`,
  async () => { await run(); dialog.close(); });
}

// ---------- start, login, first setup ----------
async function start(message = "") {
  let status;
  try { status = await api("GET", "state"); } catch (error) {
    app.innerHTML = `<p class="loading">${esc(error.message)}<br><br><button class="btn">Try again</button></p>`;
    $("button", app).onclick = () => start();
    return;
  }
  if (status.user) return enter(status);
  const setup = status.needs_setup;
  app.innerHTML = `<main class="door"><form class="slip form">
    <div><h1>${setup ? "Set up your restaurant" : esc(status.company_name)}</h1>
    <p>${setup ? "Create the administrator login. You can add staff afterwards." : esc(message || "Log in to open the till.")}</p></div>
    ${setup ? field("Setup code", "setup_code", "", 'type="password" autocomplete="off" required', "The SETUP_CODE secret from Cloudflare") + field("Restaurant name", "company_name", "", "required") : ""}
    ${field("Username", "username", "", 'autocomplete="username" autocapitalize="none" required')}
    ${setup ? passwordFields : field("Password", "password", "", 'type="password" autocomplete="current-password" required')}
    <p class="error" role="alert"></p><button class="btn go">${setup ? "Create and open" : "Log in"}</button></form></main>`;
  $("input", app).focus();
  onSubmit($("form", app), async (data) => {
    if (setup) checkNewPassword(data);
    const password_key = await passwordKey(data.username, data.password);
    const { password, repeat, ...rest } = data;
    enter(await api("POST", setup ? "setup" : "login", { ...rest, password_key }));
  });
}

async function enter({ user, settings }) {
  state.user = user;
  state.settings = settings;
  state.order = emptyOrder();
  state.page = "sell";
  state.open = false;
  state.search = "";
  state.category = null;
  document.title = settings.company_name;
  show("sell");
}

async function show(page) {
  state.page = page;
  try {
    if (page === "sell" || page === "menu") state.menu = await api("GET", "menu");
    if (page === "sell") state.heldCount = (await api("GET", "held")).length;
    await pages[page]();
  } catch (error) { if (state.user) toast(error.message); }
}

function frame(html) {
  const links = [["sell", "Sell"], ["held", `Held orders${state.heldCount ? ` (${state.heldCount})` : ""}`]];
  if (can("manager")) links.push(["report", "Sales report"], ["menu", "Menu"], ["settings", "Settings"]);
  if (can("admin")) links.push(["users", "Staff"]);
  app.innerHTML = `<nav class="rail" aria-label="Main"><strong>${esc(state.settings.company_name)}</strong>
    ${links.map(([id, name]) => `<button data-page="${id}" ${id === state.page ? 'aria-current="page"' : ""}>${name}</button>`).join("")}
    <button class="end" data-me>${esc(state.user.username)}</button></nav>${html}`;
  for (const button of app.querySelectorAll("[data-page]")) button.onclick = () => show(button.dataset.page);
  $("[data-me]", app).onclick = accountDialog;
}

function accountDialog() {
  openDialog(`<h2>${esc(state.user.username)}</h2><p>${ROLE_NAMES[state.user.role]}</p>
    <div class="acts"><button class="btn" data-close>Close</button><button class="btn" data-password>Change password</button><button class="btn go" data-out>Log out</button></div>`);
  $("[data-out]", dialog).onclick = async () => {
    try { await api("POST", "logout", {}); } catch (error) { return toast(error.message); }
    state.user = null; dialog.close(); start("You are logged out.");
  };
  $("[data-password]", dialog).onclick = () => openDialog(`<h2>Change password</h2><form class="form">
    ${field("Current password", "old", "", 'type="password" autocomplete="current-password" required')}${passwordFields}<p class="error"></p>
    <div class="acts"><button type="button" class="btn" data-close>Cancel</button><button class="btn go">Save password</button></div></form>`,
  async (data) => {
    checkNewPassword(data);
    await api("POST", "my-password", { old_key: await passwordKey(state.user.username, data.old), password_key: await passwordKey(state.user.username, data.password) });
    dialog.close(); toast("Password saved.");
  });
}

// ---------- selling ----------
const tint = (categoryId) => `t${Math.max(0, state.menu.categories.findIndex((c) => c.id === categoryId)) % 6}`;
const itemById = (id) => state.menu.items.find((item) => item.id === id);
const count = () => state.order.lines.reduce((sum, line) => sum + line.qty, 0);

function totals() {
  let subtotal = 0, tax = 0;
  for (const line of state.order.lines) {
    const item = itemById(line.id);
    if (!item) continue;
    subtotal += item.price * line.qty;
    tax += Math.round((item.price * line.qty * item.tax_rate) / 10000);
  }
  return { subtotal, tax, total: subtotal + tax };
}

function drawKeys() {
  const search = state.search.toLowerCase();
  const items = state.menu.items.filter((item) => (!state.category || item.category_id === state.category) && item.name.toLowerCase().includes(search));
  $(".keys").innerHTML = items.map((item) => {
    const line = state.order.lines.find((l) => l.id === item.id);
    return `<button class="key ${tint(item.category_id)}" data-id="${item.id}"><b>${esc(item.name)}</b><span>${shortMoney(item.price)}</span>${line ? `<i>${line.qty}</i>` : ""}</button>`;
  }).join("") || `<p class="empty">${state.menu.items.length ? "Nothing on the menu matches." : "The menu is empty. A manager can add items under Menu."}</p>`;
}

function drawOrder() {
  const { order } = state, sum = totals(), empty = !order.lines.length;
  $(".lines").innerHTML = order.lines.map((line) => {
    const item = itemById(line.id);
    return `<li><b>${esc(item?.name ?? line.name)}</b><b>${item ? number(item.price * line.qty) : "Not on menu"}</b>
      <div class="step"><button data-step="-1" data-id="${line.id}" aria-label="One less">−</button><output>${line.qty}</output><button data-step="1" data-id="${line.id}" aria-label="One more">+</button></div>
      <button class="note" data-note="${line.id}">${line.note ? "Edit note" : "Add note"}</button>${line.note ? `<em>${esc(line.note)}</em>` : ""}</li>`;
  }).join("") || '<li class="empty">Tap an item to add it to the order.</li>';
  $(".sums").innerHTML = `<span>Subtotal</span><span>${number(sum.subtotal)}</span><span>Tax</span><span>${number(sum.tax)}</span><strong>Total</strong><strong>${money(sum.total)}</strong>`;
  for (const button of app.querySelectorAll("[data-needs-items]")) button.disabled = empty;
  $(".peek").innerHTML = `<span>${count()} ${count() === 1 ? "item" : "items"}</span><span>${empty ? "Order is empty" : `View order  ${money(sum.total)}`}</span>`;
}

function changeQty(id, by) {
  const line = state.order.lines.find((l) => l.id === id);
  if (line) line.qty = Math.min(999, line.qty + by);
  else state.order.lines.push({ id, name: itemById(id).name, qty: 1, note: "" });
  state.order.lines = state.order.lines.filter((l) => l.qty > 0);
  drawKeys(); drawOrder();
}

const orderBody = () => ({
  order_type: state.order.type, table_no: state.order.table, customer_name: state.order.customer,
  items: state.order.lines.map(({ id, qty, note }) => ({ id, qty, note })),
});

function drawSell() {
  const { order } = state;
  frame(`<main class="till ${state.open ? "open" : ""}">
    <section class="menu" aria-label="Menu">
      <div class="filters"><button aria-pressed="${!state.category}" data-cat="">All</button>
        ${state.menu.categories.filter((c) => state.menu.items.some((i) => i.category_id === c.id)).map((c) => `<button class="${tint(c.id)}" aria-pressed="${state.category === c.id}" data-cat="${c.id}">${esc(c.name)}</button>`).join("")}
        <input type="search" placeholder="Find an item" aria-label="Find an item" value="${esc(state.search)}"></div>
      <div class="keys"></div>
    </section>
    <section class="slip order" aria-label="Order">
      <div class="types">${Object.entries(TYPE_NAMES).map(([id, name]) => `<button data-type="${id}" aria-pressed="${order.type === id}">${name}</button>`).join("")}</div>
      <div class="who"><input name="table" maxlength="20" placeholder="Table" aria-label="Table" value="${esc(order.table)}"><input name="customer" maxlength="120" placeholder="Customer name" aria-label="Customer name" value="${esc(order.customer)}"></div>
      <ul class="lines"></ul><div class="sums"></div>
      <button class="btn go" data-pay data-needs-items>Take payment</button>
      <div class="pair"><button class="btn" data-hold data-needs-items>Hold order</button><button class="btn stop" data-clear data-needs-items>Clear</button></div>
      <button class="btn back" style="margin-top:8px">Back to menu</button>
    </section>
    <button class="peek" data-needs-items></button></main>`);
  drawKeys(); drawOrder();

  for (const button of app.querySelectorAll("[data-cat]")) button.onclick = () => { state.category = Number(button.dataset.cat) || null; drawSell(); };
  $("[type=search]").oninput = (event) => { state.search = event.target.value.trim(); drawKeys(); };
  $(".keys").onclick = (event) => { const key = event.target.closest(".key"); if (key) changeQty(Number(key.dataset.id), 1); };
  for (const button of app.querySelectorAll("[data-type]")) button.onclick = () => {
    order.type = button.dataset.type;
    for (const other of app.querySelectorAll("[data-type]")) other.setAttribute("aria-pressed", other === button);
  };
  $("[name=table]").oninput = (event) => (order.table = event.target.value);
  $("[name=customer]").oninput = (event) => (order.customer = event.target.value);
  $(".lines").onclick = (event) => {
    const step = event.target.closest("[data-step]"), note = event.target.closest("[data-note]");
    if (step) changeQty(Number(step.dataset.id), Number(step.dataset.step));
    if (note) noteDialog(Number(note.dataset.note));
  };
  $(".peek").onclick = () => { state.open = true; $(".till").classList.add("open"); scrollTo(0, 0); };
  $(".back").onclick = () => { state.open = false; $(".till").classList.remove("open"); };
  $("[data-pay]").onclick = payDialog;
  $("[data-clear]").onclick = () => confirmDialog("Clear this order?", "All items will be removed.", "Clear order", async () => resetOrder());
  $("[data-hold]").onclick = async (event) => {
    event.target.disabled = true;
    try { await api("POST", "held", orderBody()); state.heldCount++; resetOrder(); toast("Order held. Open it from Held orders."); }
    catch (error) { toast(error.message); event.target.disabled = false; }
  };
}

function resetOrder() { state.order = emptyOrder(); state.open = false; if (state.page === "sell") drawSell(); }

function noteDialog(id) {
  const line = state.order.lines.find((l) => l.id === id);
  openDialog(`<h2>Note for the kitchen</h2><form class="form">${field(esc(line.name), "note", line.note, 'maxlength="100" placeholder="No onions" autofocus')}<p class="error"></p>
    <div class="acts"><button type="button" class="btn" data-close>Cancel</button><button class="btn go">Save note</button></div></form>`,
  async ({ note }) => { line.note = note.trim(); drawOrder(); dialog.close(); });
}

function payDialog() {
  const { total } = totals();
  if (state.order.lines.some((line) => !itemById(line.id))) return toast("Remove the item that is no longer on the menu first.");
  const notes = [...new Set([total, ...[50000, 100000, 500000].map((n) => Math.ceil(total / n) * n)])].slice(0, 4);
  let method = "cash";
  openDialog(`<h2>Take payment</h2><form class="form"><p class="due">${money(total)}</p>
    <div class="types" style="grid-template-columns:1fr 1fr"><button type="button" data-method="cash" aria-pressed="true">Cash</button><button type="button" data-method="card" aria-pressed="false">Card</button></div>
    <div class="form cash">${field("Cash received", "paid", "", 'inputmode="decimal" autocomplete="off" autofocus')}
      <div class="tender">${notes.map((n, i) => `<button type="button" class="btn" data-note="${n}">${i ? number(n, 0) : "Exact"}</button>`).join("")}</div>
      <p class="change"><span>Change</span><b></b></p></div>
    <p class="error" role="alert"></p><div class="acts"><button type="button" class="btn" data-close>Cancel</button><button class="btn go">Payment received</button></div></form>`,
  async () => {
    const paid = method === "card" ? total : toPaisa(input.value);
    if (paid === null) throw new Error("Type the cash as a number, for example 1500.");
    if (paid < total) throw new Error("The cash received is less than the total.");
    let saved;
    try {
      saved = await api("POST", "orders", { ...orderBody(), client_ref: state.order.ref, payment_method: method, paid, expected_total: total });
    } catch (error) {
      if (error.status === 409) { state.menu = await api("GET", "menu"); drawSell(); }
      throw error;
    }
    resetOrder(); doneDialog(saved);
  });
  const input = $("[name=paid]", dialog), change = $(".change b", dialog);
  const update = () => { const paid = toPaisa(input.value); change.textContent = paid !== null && paid >= total ? money(paid - total) : "–"; };
  input.oninput = update;
  update();
  for (const button of dialog.querySelectorAll("[data-note]")) button.onclick = () => { input.value = number(Number(button.dataset.note)); update(); };
  for (const button of dialog.querySelectorAll("[data-method]")) button.onclick = () => {
    method = button.dataset.method;
    for (const other of dialog.querySelectorAll("[data-method]")) other.setAttribute("aria-pressed", other === button);
    $(".cash", dialog).hidden = method === "card";
    $(".cash", dialog).style.display = method === "card" ? "none" : "";
  };
}

function doneDialog(order) {
  openDialog(`<h2>Order ${esc(order.order_number)} is paid</h2><div class="form">
    ${order.payment_method === "cash" ? `<p>Give change</p><p class="due">${money(order.change_due)}</p>` : `<p>Card payment of ${money(order.total)}</p>`}
    <div class="acts"><button class="btn" data-print="kitchen">Kitchen slip</button><button class="btn" data-print="customer">Receipt</button><button class="btn" data-print="all">Print both</button><button class="btn go" data-close autofocus>Next order</button></div></div>`);
  bindPrint(order);
}

// ---------- slips ----------
function bindPrint(order) {
  for (const button of dialog.querySelectorAll("[data-print]")) button.onclick = () => {
    const kind = button.dataset.print;
    $("#print").innerHTML = (kind !== "kitchen" ? receipt(order) : "") + (kind !== "customer" ? kitchenSlip(order) : "");
    window.print();
  };
}

function slipHead(order) {
  return `<div><span>Order</span><b>${esc(order.order_number)}</b></div><div><span>Time</span><span>${time(order.created_at, { dateStyle: "medium", timeStyle: "short" })}</span></div>
    <div><span>${TYPE_NAMES[order.order_type]}</span><b>${order.table_no ? `Table ${esc(order.table_no)}` : ""}</b></div>${order.customer_name ? `<div><span>Customer</span><span>${esc(order.customer_name)}</span></div>` : ""}`;
}

function receipt(order) {
  const s = state.settings;
  return `<section class="rcpt"><h2>${esc(s.company_name)}</h2>${[s.address, s.phone, s.email, s.tax_number && `Tax no. ${s.tax_number}`].filter(Boolean).map((t) => `<p>${esc(t)}</p>`).join("")}
    <hr>${slipHead(order)}<div><span>Cashier</span><span>${esc(order.cashier)}</span></div><hr>
    ${order.items.map((i) => `<div><span>${i.qty} × ${esc(i.name)}</span><span>${number(i.qty * i.unit_price)}</span></div>`).join("")}
    <hr><div><span>Subtotal</span><span>${number(order.subtotal)}</span></div><div><span>Tax</span><span>${number(order.tax)}</span></div>
    <div class="big"><span>Total</span><span>${money(order.total)}</span></div><div><span>Paid (${order.payment_method})</span><span>${number(order.paid)}</span></div><div><span>Change</span><span>${number(order.change_due)}</span></div>
    <hr><p>${esc(s.footer_message)}</p><p><small>Powered by Softrivon</small></p></section>`;
}

const kitchenSlip = (order) => `<section class="rcpt"><h2>Kitchen</h2><hr>${slipHead(order)}<hr>
  ${order.items.map((i) => `<div class="big"><span>${i.qty} × ${esc(i.name)}</span></div>${i.note ? `<small>Note: ${esc(i.note)}</small>` : ""}`).join("")}</section>`;

// ---------- pages ----------
const pages = {
  sell: drawSell,

  async held() {
    const held = await api("GET", "held");
    state.heldCount = held.length;
    frame(`<main class="page"><div class="head"><h1>Held orders</h1></div><div class="sheet">${held.length ? `<table><thead><tr><th>Items</th><th>Type</th><th>Table</th><th>Customer</th><th>Held by</th><th></th></tr></thead><tbody>
      ${held.map((h) => `<tr><td>${esc(h.cart.map((l) => `${l.qty} × ${l.name}`).join(", "))}</td><td>${TYPE_NAMES[h.order_type]}</td><td>${esc(h.table_no)}</td><td>${esc(h.customer_name)}</td><td>${esc(h.cashier)}, ${time(h.created_at)}</td>
      <td class="do"><button class="btn small go" data-open="${h.id}">Open</button><button class="btn small stop" data-delete="${h.id}">Delete</button></td></tr>`).join("")}</tbody></table>` : '<p class="empty">No orders on hold. Use “Hold order” on the Sell page when a table isn’t ready to pay.</p>'}</div></main>`);
    for (const button of app.querySelectorAll("[data-open]")) button.onclick = async () => {
      if (state.order.lines.length) return toast("Finish or hold the current order first.");
      try {
        const h = await api("DELETE", `held/${button.dataset.open}`);
        state.order = { ref: newRef(), type: h.order_type, table: h.table_no || "", customer: h.customer_name || "", lines: h.cart.map((l) => ({ ...l, note: l.note || "" })) };
        state.open = true;
        show("sell");
      } catch (error) { toast(error.message); show("held"); }
    };
    for (const button of app.querySelectorAll("[data-delete]")) button.onclick = () =>
      confirmDialog("Delete this held order?", "It has not been paid. This can’t be undone.", "Delete order", async () => { await api("DELETE", `held/${button.dataset.delete}`); show("held"); });
  },

  async report(day = "") {
    const r = await api("GET", `report?day=${day}`);
    const by = (method) => r.totals.find((t) => t.payment_method === method)?.total ?? 0;
    const total = by("cash") + by("card"), tax = r.totals.reduce((sum, t) => sum + t.tax, 0);
    frame(`<main class="page"><div class="head"><h1>Sales report</h1><div><input type="date" aria-label="Day" value="${r.day}"><button class="btn" data-csv ${r.orders.length ? "" : "disabled"}>Download for Excel</button></div></div>
      <div class="sheet pad day"><strong>${money(total)}</strong><span>${r.orders.length} ${r.orders.length === 1 ? "order" : "orders"}</span><span>Cash ${number(by("cash"))}</span><span>Card ${number(by("card"))}</span><span>Tax included ${number(tax)}</span></div>
      ${r.orders.length ? `<div class="split"><div class="sheet"><table><thead><tr><th>Order</th><th>Time</th><th>Type</th><th>Cashier</th><th>Paid by</th><th class="num">Total</th><th></th></tr></thead><tbody>
        ${r.orders.map((o) => `<tr><td>${esc(o.order_number)}</td><td>${time(o.created_at)}</td><td>${TYPE_NAMES[o.order_type]}${o.table_no ? `, table ${esc(o.table_no)}` : ""}</td><td>${esc(o.cashier)}</td><td>${o.payment_method === "cash" ? "Cash" : "Card"}</td><td class="num">${number(o.total)}</td><td class="do"><button class="btn small" data-view="${o.id}">View</button></td></tr>`).join("")}</tbody></table></div>
        <div class="sheet"><table><thead><tr><th>Best sellers</th><th class="num">Sold</th><th class="num">Sales</th></tr></thead><tbody>${r.top.map((t) => `<tr><td>${esc(t.name)}</td><td class="num">${t.qty}</td><td class="num">${number(t.sales)}</td></tr>`).join("")}</tbody></table></div></div>` : '<p class="empty">No sales on this day.</p>'}</main>`);
    $("[type=date]").onchange = (event) => pages.report(event.target.value).catch((error) => toast(error.message));
    $("[data-csv]").onclick = () => downloadCsv(r);
    for (const button of app.querySelectorAll("[data-view]")) button.onclick = async () => {
      try {
        const order = await api("GET", `orders/${button.dataset.view}`);
        openDialog(`<h2>${esc(order.order_number)}</h2><table><tbody>${order.items.map((i) => `<tr><td>${i.qty} × ${esc(i.name)}${i.note ? `<br><small>${esc(i.note)}</small>` : ""}</td><td class="num">${number(i.qty * i.unit_price)}</td></tr>`).join("")}
          <tr><td>Tax</td><td class="num">${number(order.tax)}</td></tr><tr><td><b>Total</b></td><td class="num"><b>${money(order.total)}</b></td></tr></tbody></table>
          <div class="acts"><button class="btn" data-close>Close</button><button class="btn" data-print="kitchen">Kitchen slip</button><button class="btn go" data-print="customer">Print receipt</button></div>`);
        bindPrint(order);
      } catch (error) { toast(error.message); }
    };
  },

  menu() {
    const name = (id) => state.menu.categories.find((c) => c.id === id)?.name;
    frame(`<main class="page"><div class="head"><h1>Menu</h1><button class="btn go" data-add>Add item</button></div><div class="sheet"><table><thead><tr><th>Item</th><th>Category</th><th class="num">Price</th><th class="num">Tax</th><th></th></tr></thead><tbody>
      ${state.menu.items.map((i) => `<tr><td>${esc(i.name)}</td><td>${esc(name(i.category_id))}</td><td class="num">${number(i.price)}</td><td class="num">${i.tax_rate / 100}%</td><td class="do"><button class="btn small" data-edit="${i.id}">Edit</button><button class="btn small stop" data-remove="${i.id}">Remove</button></td></tr>`).join("") || '<tr><td class="empty">Add your first item.</td></tr>'}</tbody></table></div></main>`);
    const edit = (item) => openDialog(`<h2>${item ? "Edit item" : "Add item"}</h2><form class="form">${field("Name", "name", item?.name, 'maxlength="120" required autofocus')}
      ${field("Category", "category", item ? name(item.category_id) : "", 'list="cats" maxlength="60" autocomplete="off" required', "Choose one or type a new one")}<datalist id="cats">${state.menu.categories.map((c) => `<option value="${esc(c.name)}">`).join("")}</datalist>
      <div class="two">${field("Price", "price", item ? item.price / 100 : "", 'inputmode="decimal" required')}${field("Tax %", "tax", item ? item.tax_rate / 100 : "0", 'inputmode="decimal" required')}</div>
      <p class="error"></p><div class="acts"><button type="button" class="btn" data-close>Cancel</button><button class="btn go">Save item</button></div></form>`,
    async (data) => {
      const price = toPaisa(data.price), tax_rate = toPaisa(data.tax);
      if (price === null) throw new Error("Type the price as a number, for example 250.");
      if (tax_rate === null || tax_rate > 10000) throw new Error("Tax must be a number from 0 to 100.");
      await api(item ? "PUT" : "POST", item ? `items/${item.id}` : "items", { name: data.name, category: data.category, price, tax_rate });
      dialog.close(); toast("Item saved."); show("menu");
    });
    $("[data-add]").onclick = () => edit();
    for (const button of app.querySelectorAll("[data-edit]")) button.onclick = () => edit(itemById(Number(button.dataset.edit)));
    for (const button of app.querySelectorAll("[data-remove]")) button.onclick = () =>
      confirmDialog(`Remove ${itemById(Number(button.dataset.remove)).name}?`, "It leaves the menu. Past sales stay in your reports.", "Remove item", async () => { await api("DELETE", `items/${button.dataset.remove}`); show("menu"); });
  },

  settings() {
    const s = state.settings;
    frame(`<main class="page"><div class="head"><h1>Settings</h1></div><form class="sheet pad two">
      ${field("Restaurant name", "company_name", s.company_name, "required")}${field("Phone", "phone", s.phone)}${field("Address", "address", s.address)}${field("Email", "email", s.email)}
      ${field("Tax number (NTN / STRN)", "tax_number", s.tax_number)}${field("Currency", "currency", s.currency, 'maxlength="5" required')}${field("Message on receipts", "footer_message", s.footer_message)}${field("Time zone", "time_zone", s.time_zone, "required")}
      <p class="error wide"></p><div class="acts wide"><button class="btn go">Save settings</button></div></form></main>`);
    onSubmit($("form", app), async (data) => { state.settings = await api("PUT", "settings", data); document.title = state.settings.company_name; pages.settings(); toast("Settings saved."); });
  },

  async users() {
    const users = await api("GET", "users");
    frame(`<main class="page"><div class="head"><h1>Staff</h1><button class="btn go" data-add>Add login</button></div><div class="sheet"><table><thead><tr><th>Username</th><th>Role</th><th>Status</th><th></th></tr></thead><tbody>
      ${users.map((u) => `<tr><td>${esc(u.username)}</td><td>${ROLE_NAMES[u.role]}</td><td>${u.is_active ? "Can log in" : "Blocked"}</td><td class="do">${u.id === state.user.id ? "This is you" : `<button class="btn small" data-reset="${u.id}">Reset password</button><button class="btn small ${u.is_active ? "stop" : ""}" data-active="${u.id}">${u.is_active ? "Block" : "Allow"}</button>`}</td></tr>`).join("")}</tbody></table></div></main>`);
    const find = (id) => users.find((u) => u.id === Number(id));
    $("[data-add]").onclick = () => openDialog(`<h2>Add login</h2><form class="form">${field("Username", "username", "", 'maxlength="50" autocomplete="off" autocapitalize="none" required autofocus')}
      <label>Role<select name="role"><option value="cashier">Cashier: sells and holds orders</option><option value="manager">Manager: also menu, settings, reports</option><option value="admin">Administrator: also staff logins</option></select></label>
      ${passwordFields}<p class="error"></p><div class="acts"><button type="button" class="btn" data-close>Cancel</button><button class="btn go">Add login</button></div></form>`,
    async (data) => {
      checkNewPassword(data);
      await api("POST", "users", { username: data.username, role: data.role, password_key: await passwordKey(data.username, data.password) });
      dialog.close(); toast("Login added."); show("users");
    });
    for (const button of app.querySelectorAll("[data-reset]")) button.onclick = () => {
      const user = find(button.dataset.reset);
      openDialog(`<h2>New password for ${esc(user.username)}</h2><form class="form">${passwordFields}<p class="error"></p><div class="acts"><button type="button" class="btn" data-close>Cancel</button><button class="btn go">Save password</button></div></form>`,
        async (data) => { checkNewPassword(data); await api("POST", `users/${user.id}/password`, { password_key: await passwordKey(user.username, data.password) }); dialog.close(); toast("Password saved."); });
    };
    for (const button of app.querySelectorAll("[data-active]")) button.onclick = async () => {
      const user = find(button.dataset.active);
      try { await api("POST", `users/${user.id}/active`, { is_active: !user.is_active }); show("users"); } catch (error) { toast(error.message); }
    };
  },
};

function downloadCsv(report) {
  // A leading ' stops Excel from running text that starts with = + - or @ as a formula.
  const cell = (value) => { let t = String(value ?? ""); if (/^[=+\-@\t\r]/.test(t)) t = `'${t}`; return `"${t.replaceAll('"', '""')}"`; };
  const rows = [["Order", "Date", "Time", "Type", "Table", "Customer", "Cashier", "Paid by", "Subtotal", "Tax", "Total"],
    ...report.orders.map((o) => [o.order_number, o.day, time(o.created_at), TYPE_NAMES[o.order_type], o.table_no, o.customer_name, o.cashier, o.payment_method, o.subtotal / 100, o.tax / 100, o.total / 100])];
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob(["\ufeff" + rows.map((row) => row.map(cell).join(",")).join("\r\n")], { type: "text/csv" }));
  link.download = `sales-${report.day}.csv`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

addEventListener("beforeunload", (event) => { if (state.user && state.order?.lines.length) event.preventDefault(); });
start();
