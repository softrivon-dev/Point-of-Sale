import { DEFAULT_SETTINGS, SAMPLE_MENU, SCHEMA } from "./schema.js";

const SESSION_HOURS = 12;
const COOKIE = "pos_session";
const ROLES = ["cashier", "manager", "admin"];
const MAX_MONEY = 10_000_000_00;

class HttpError extends Error {
  constructor(status, message) { super(message); this.status = status; }
}
const fail = (message, status = 400) => { throw new HttpError(status, message); };

// ---------- small helpers ----------
const hex = (buffer) => [...new Uint8Array(buffer)].map((b) => b.toString(16).padStart(2, "0")).join("");
const sha256 = async (text) => hex(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text)));
const randomHex = (bytes) => hex(crypto.getRandomValues(new Uint8Array(bytes)));
const now = () => new Date().toISOString();

function sameText(a, b) {
  let difference = a.length ^ b.length;
  for (let i = 0; i < a.length; i++) difference |= a.charCodeAt(i) ^ b.charCodeAt(i % b.length);
  return difference === 0;
}

function text(value, label, { max = 120, required = false } = {}) {
  const result = typeof value === "string" ? value.trim() : "";
  if (required && !result) fail(`${label} is required.`);
  if (result.length > max) fail(`${label} can have at most ${max} characters.`);
  return result;
}

function whole(value, label, min, max) {
  if (!Number.isInteger(value) || value < min || value > max) fail(`${label} is not valid.`);
  return value;
}

const oneOf = (value, options, label) => (options.includes(value) ? value : fail(`${label} is not valid.`));

// The browser turns the password into this key (PBKDF2, 600,000 rounds) and never sends
// the password itself. That slow step would not fit in the free plan's CPU time here.
function passwordKey(value) {
  if (typeof value !== "string" || !/^[0-9a-f]{64}$/.test(value)) fail("The password could not be read. Refresh the page and try again.");
  return value;
}
const hashKey = (key, salt) => sha256(`${salt}:${key}`);

let schemaReady;
function ensureSchema(db) {
  schemaReady ??= db.batch(SCHEMA.map((sql) => db.prepare(sql))).catch((error) => { schemaReady = undefined; throw error; });
  return schemaReady;
}

async function getSettings(db) {
  const row = await db.prepare("SELECT data FROM settings WHERE id = 1").first();
  return { ...DEFAULT_SETTINGS, ...(row ? JSON.parse(row.data) : {}) };
}

const localDay = (timeZone, date = new Date()) =>
  new Intl.DateTimeFormat("en-CA", { timeZone, year: "numeric", month: "2-digit", day: "2-digit" }).format(date);

// ---------- sessions ----------
async function startSession(db, userId) {
  const token = randomHex(32);
  const expires = new Date(Date.now() + SESSION_HOURS * 3600_000).toISOString();
  await db.batch([
    db.prepare("DELETE FROM sessions WHERE expires_at < ?").bind(now()),
    db.prepare("INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)").bind(await sha256(token), userId, expires),
  ]);
  return `${COOKIE}=${token}; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=${SESSION_HOURS * 3600}`;
}

const readToken = (request) => (request.headers.get("Cookie") || "").match(/(?:^|;\s*)pos_session=([0-9a-f]{64})(?:;|$)/)?.[1];

async function currentUser(request, db) {
  const token = readToken(request);
  if (!token) return null;
  return db.prepare(
    `SELECT u.id, u.username, u.role FROM sessions s JOIN users u ON u.id = s.user_id
      WHERE s.token_hash = ? AND s.expires_at > ? AND u.is_active = 1`,
  ).bind(await sha256(token), now()).first();
}

// ---------- routes: [method, path, lowest role (null = no login), handler] ----------
const routes = [
  ["GET", "/api/state", null, async ({ db, request }) => {
    const user = await currentUser(request, db);
    if (user) return { user, settings: await getSettings(db) };
    const anyUser = await db.prepare("SELECT 1 FROM users LIMIT 1").first();
    return { user: null, needs_setup: !anyUser, company_name: anyUser ? (await getSettings(db)).company_name : null };
  }],

  ["POST", "/api/setup", null, async ({ db, env, body, ip }) => {
    if (!env.SETUP_CODE) fail("Add a secret named SETUP_CODE to this Worker in Cloudflare first.", 403);
    await checkLoginLimit(db, "(setup)", ip);
    if (!sameText(await sha256(String(body.setup_code ?? "")), await sha256(env.SETUP_CODE))) {
      await db.prepare("INSERT INTO login_failures (username, ip, at) VALUES ('(setup)', ?, ?)").bind(ip, now()).run();
      fail("The setup code is not right.", 403);
    }
    const username = text(body.username, "Username", { max: 50, required: true });
    const settings = { ...DEFAULT_SETTINGS, company_name: text(body.company_name, "Restaurant name", { required: true }) };
    const salt = randomHex(16);
    const hash = await hashKey(passwordKey(body.password_key), salt);
    // One statement, so two people can't both become the first administrator.
    const created = await db.prepare(
      `INSERT INTO users (username, salt, password_hash, role, created_at)
       SELECT ?, ?, ?, 'admin', ? WHERE NOT EXISTS (SELECT 1 FROM users) RETURNING id, username, role`,
    ).bind(username, salt, hash, now()).first();
    if (!created) fail("This restaurant is already set up. Log in instead.", 409);
    await db.batch([
      db.prepare("INSERT OR REPLACE INTO settings (id, data) VALUES (1, ?)").bind(JSON.stringify(settings)),
      ...[...new Set(SAMPLE_MENU.map((row) => row[0]))].map((name) => db.prepare("INSERT OR IGNORE INTO categories (name) VALUES (?)").bind(name)),
      ...SAMPLE_MENU.map(([category, name, price, tax]) => db.prepare(
        "INSERT INTO items (name, category_id, price, tax_rate) SELECT ?, id, ?, ? FROM categories WHERE name = ?",
      ).bind(name, price, tax, category)),
    ]);
    return { data: { user: created, settings }, cookie: await startSession(db, created.id) };
  }],

  ["POST", "/api/login", null, async ({ db, body, ip }) => {
    const username = text(body.username, "Username", { max: 50, required: true });
    const key = passwordKey(body.password_key);
    await checkLoginLimit(db, username, ip);
    const user = await db.prepare("SELECT * FROM users WHERE username = ?").bind(username).first();
    const matches = sameText(await hashKey(key, user?.salt ?? "none"), user?.password_hash ?? "0".repeat(64));
    if (!user || !matches || !user.is_active) {
      await db.prepare("INSERT INTO login_failures (username, ip, at) VALUES (?, ?, ?)").bind(username.toLowerCase(), ip, now()).run();
      fail("Wrong username or password, or the login is blocked.", 401);
    }
    await db.prepare("DELETE FROM login_failures WHERE username = ? AND ip = ?").bind(username.toLowerCase(), ip).run();
    return {
      data: { user: { id: user.id, username: user.username, role: user.role }, settings: await getSettings(db) },
      cookie: await startSession(db, user.id),
    };
  }],

  ["POST", "/api/logout", null, async ({ db, request }) => {
    const token = readToken(request);
    if (token) await db.prepare("DELETE FROM sessions WHERE token_hash = ?").bind(await sha256(token)).run();
    return { data: { ok: true }, cookie: `${COOKIE}=; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=0` };
  }],

  ["POST", "/api/my-password", "cashier", async ({ db, user, body, request }) => {
    const row = await db.prepare("SELECT salt, password_hash FROM users WHERE id = ?").bind(user.id).first();
    if (!sameText(await hashKey(passwordKey(body.old_key), row.salt), row.password_hash)) fail("Your current password is not right.");
    await setPassword(db, user.id, body.password_key, await sha256(readToken(request)));
    return { ok: true };
  }],

  // ----- selling -----
  ["GET", "/api/menu", "cashier", async ({ db }) => {
    const [categories, items] = await db.batch([
      db.prepare("SELECT id, name FROM categories ORDER BY id"),
      db.prepare("SELECT id, name, category_id, price, tax_rate FROM items WHERE is_active = 1 ORDER BY name"),
    ]);
    return { categories: categories.results, items: items.results };
  }],

  ["POST", "/api/orders", "cashier", async ({ db, user, body }) => {
    const clientRef = text(body.client_ref, "Order reference", { max: 64, required: true });
    const existing = await readOrder(db, "o.client_ref = ?", clientRef);
    if (existing) return existing; // the same payment was sent twice: never charge twice

    const info = orderInfo(body);
    const method = oneOf(body.payment_method, ["cash", "card"], "Payment method");
    const lines = await priceCart(db, body.items);
    const subtotal = lines.reduce((sum, line) => sum + line.price * line.qty, 0);
    const tax = lines.reduce((sum, line) => sum + line.tax, 0);
    const total = subtotal + tax;
    if (total > MAX_MONEY) fail("This order is too large.");
    if (body.expected_total !== total) fail("A price on the menu has changed. Check the new total and take payment again.", 409);
    const paid = method === "card" ? total : whole(body.paid, "Cash received", 0, MAX_MONEY);
    if (paid < total) fail("The cash received is less than the total.");

    const { time_zone } = await getSettings(db);
    const day = localDay(time_zone);
    // A D1 batch is one transaction, so the number and the order are saved together or not at all.
    try {
      await db.batch([
        db.prepare("INSERT INTO order_counters (day, last_number) VALUES (?, 1) ON CONFLICT (day) DO UPDATE SET last_number = last_number + 1").bind(day),
        db.prepare(
          `INSERT INTO orders (client_ref, order_number, order_type, table_no, customer_name, subtotal, tax, total, paid, change_due, payment_method, cashier_id, day, created_at)
           SELECT ?, ? || printf('%04d', last_number), ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ? FROM order_counters WHERE day = ?`,
        ).bind(clientRef, `ORD-${day.replaceAll("-", "")}-`, info.order_type, info.table_no, info.customer_name,
          subtotal, tax, total, paid, paid - total, method, user.id, day, now(), day),
        ...lines.map((line) => db.prepare(
          `INSERT INTO order_items (order_id, item_id, name, qty, unit_price, tax, note)
           SELECT id, ?, ?, ?, ?, ?, ? FROM orders WHERE client_ref = ?`,
        ).bind(line.id, line.name, line.qty, line.price, line.tax, line.note, clientRef)),
      ]);
    } catch (error) {
      const saved = await readOrder(db, "o.client_ref = ?", clientRef);
      if (saved) return saved;
      throw error;
    }
    return readOrder(db, "o.client_ref = ?", clientRef);
  }],

  ["GET", "/api/held", "cashier", async ({ db }) => {
    const { results } = await db.prepare(
      "SELECT h.*, u.username AS cashier FROM held_orders h JOIN users u ON u.id = h.cashier_id ORDER BY h.id",
    ).all();
    return results.map((row) => ({ ...row, cart: JSON.parse(row.cart) }));
  }],

  ["POST", "/api/held", "cashier", async ({ db, user, body }) => {
    const info = orderInfo(body);
    const lines = await priceCart(db, body.items);
    await db.prepare("INSERT INTO held_orders (order_type, table_no, customer_name, cart, cashier_id, created_at) VALUES (?, ?, ?, ?, ?, ?)")
      .bind(info.order_type, info.table_no, info.customer_name, JSON.stringify(lines.map(({ id, name, qty, note }) => ({ id, name, qty, note }))), user.id, now()).run();
    return { ok: true };
  }],

  // Taking an order off hold deletes it, so two tills can't both open it.
  ["DELETE", "/api/held/:id", "cashier", async ({ db, id }) => {
    const row = await db.prepare("DELETE FROM held_orders WHERE id = ? RETURNING *").bind(id).first();
    if (!row) fail("Someone else has already opened this order.", 409);
    return { ...row, cart: JSON.parse(row.cart) };
  }],

  // ----- manager -----
  ["GET", "/api/report", "manager", async ({ db, url }) => {
    const { time_zone } = await getSettings(db);
    const day = url.searchParams.get("day") || localDay(time_zone);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) fail("Choose a date.");
    const [totals, top, orders] = await db.batch([
      db.prepare("SELECT payment_method, COUNT(*) AS orders, SUM(total) AS total, SUM(tax) AS tax FROM orders WHERE day = ? GROUP BY payment_method").bind(day),
      db.prepare(
        `SELECT oi.name, SUM(oi.qty) AS qty, SUM(oi.qty * oi.unit_price) AS sales FROM order_items oi
           JOIN orders o ON o.id = oi.order_id WHERE o.day = ? GROUP BY oi.item_id, oi.name ORDER BY qty DESC, sales DESC LIMIT 10`,
      ).bind(day),
      db.prepare("SELECT o.*, u.username AS cashier FROM orders o JOIN users u ON u.id = o.cashier_id WHERE o.day = ? ORDER BY o.id DESC").bind(day),
    ]);
    return { day, totals: totals.results, top: top.results, orders: orders.results };
  }],

  ["GET", "/api/orders/:id", "manager", async ({ db, id }) => (await readOrder(db, "o.id = ?", id)) ?? fail("Order not found.", 404)],

  ["POST", "/api/items", "manager", async ({ db, body }) => {
    const item = await itemFields(db, body);
    await db.prepare("INSERT INTO items (name, category_id, price, tax_rate) VALUES (?, ?, ?, ?)").bind(...item).run();
    return { ok: true };
  }],
  ["PUT", "/api/items/:id", "manager", async ({ db, body, id }) => {
    const item = await itemFields(db, body);
    const result = await db.prepare("UPDATE items SET name = ?, category_id = ?, price = ?, tax_rate = ? WHERE id = ?").bind(...item, id).run();
    if (!result.meta.changes) fail("Item not found.", 404);
    return { ok: true };
  }],
  // Old orders keep pointing at the item, so it is hidden rather than deleted.
  ["DELETE", "/api/items/:id", "manager", async ({ db, id }) => {
    await db.prepare("UPDATE items SET is_active = 0 WHERE id = ?").bind(id).run();
    return { ok: true };
  }],

  ["PUT", "/api/settings", "manager", async ({ db, body }) => {
    const settings = {
      company_name: text(body.company_name, "Restaurant name", { required: true }),
      address: text(body.address, "Address", { max: 200 }), phone: text(body.phone, "Phone", { max: 50 }),
      email: text(body.email, "Email"), tax_number: text(body.tax_number, "Tax number", { max: 50 }),
      currency: text(body.currency, "Currency", { max: 5, required: true }),
      footer_message: text(body.footer_message, "Message on receipts", { max: 200 }),
      time_zone: text(body.time_zone, "Time zone", { max: 60, required: true }),
    };
    try { localDay(settings.time_zone); } catch { fail("That time zone is not known. Use a name like Asia/Karachi."); }
    await db.prepare("INSERT OR REPLACE INTO settings (id, data) VALUES (1, ?)").bind(JSON.stringify(settings)).run();
    return settings;
  }],

  // ----- administrator -----
  ["GET", "/api/users", "admin", async ({ db }) =>
    (await db.prepare("SELECT id, username, role, is_active FROM users ORDER BY username").all()).results],
  ["POST", "/api/users", "admin", async ({ db, body }) => {
    const username = text(body.username, "Username", { max: 50, required: true });
    const role = oneOf(body.role, ROLES, "Role");
    const salt = randomHex(16);
    const hash = await hashKey(passwordKey(body.password_key), salt);
    const created = await db.prepare(
      "INSERT INTO users (username, salt, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?) ON CONFLICT DO NOTHING RETURNING id",
    ).bind(username, salt, hash, role, now()).first();
    if (!created) fail("That username is already used.", 409);
    return { ok: true };
  }],
  ["POST", "/api/users/:id/password", "admin", async ({ db, body, id }) => {
    await setPassword(db, id, body.password_key);
    return { ok: true };
  }],
  ["POST", "/api/users/:id/active", "admin", async ({ db, user, body, id }) => {
    if (id === user.id) fail("You can't block your own login.");
    const active = body.is_active === true;
    await db.batch([
      db.prepare("UPDATE users SET is_active = ? WHERE id = ?").bind(active ? 1 : 0, id),
      ...(active ? [] : [db.prepare("DELETE FROM sessions WHERE user_id = ?").bind(id)]),
    ]);
    return { ok: true };
  }],
];

// ---------- shared by routes ----------
async function checkLoginLimit(db, username, ip) {
  const since = new Date(Date.now() - 15 * 60_000).toISOString();
  const [, counts] = await db.batch([
    db.prepare("DELETE FROM login_failures WHERE at < ?").bind(since),
    db.prepare("SELECT SUM(username = ?1 AND ip = ?2) AS pair, SUM(ip = ?2) AS ip, SUM(username = ?1) AS name FROM login_failures").bind(username.toLowerCase(), ip),
  ]);
  const { pair, ip: byIp, name } = counts.results[0];
  if (pair >= 8 || byIp >= 30 || name >= 60) fail("Too many wrong tries. Wait 15 minutes and try again.", 429);
}

async function setPassword(db, userId, key, keepSession = "") {
  const salt = randomHex(16);
  const hash = await hashKey(passwordKey(key), salt);
  // A new password logs that person out everywhere else.
  await db.batch([
    db.prepare("UPDATE users SET salt = ?, password_hash = ? WHERE id = ?").bind(salt, hash, userId),
    db.prepare("DELETE FROM sessions WHERE user_id = ? AND token_hash <> ?").bind(userId, keepSession),
  ]);
}

const orderInfo = (body) => ({
  order_type: oneOf(body.order_type, ["dine-in", "takeaway", "delivery"], "Order type"),
  table_no: text(body.table_no, "Table", { max: 20 }) || null,
  customer_name: text(body.customer_name, "Customer") || null,
});

/** Prices always come from the menu in the database, never from the browser. */
async function priceCart(db, cart) {
  if (!Array.isArray(cart) || !cart.length) fail("Add at least one item.");
  if (cart.length > 60) fail("An order can have at most 60 different items.");
  const wanted = cart.map((line) => ({
    id: whole(line?.id, "Item", 1, Number.MAX_SAFE_INTEGER), qty: whole(line?.qty, "Quantity", 1, 999), note: text(line?.note, "Note", { max: 100 }) || null,
  }));
  if (new Set(wanted.map((line) => line.id)).size !== wanted.length) fail("The same item is in the order twice.");
  const { results } = await db.prepare(
    `SELECT id, name, price, tax_rate FROM items WHERE is_active = 1 AND id IN (${wanted.map(() => "?").join(",")})`,
  ).bind(...wanted.map((line) => line.id)).all();
  const menu = new Map(results.map((item) => [item.id, item]));
  return wanted.map((line) => {
    const item = menu.get(line.id) ?? fail("An item in this order is no longer on the menu. Remove it and try again.", 409);
    return { ...line, name: item.name, price: item.price, tax: Math.round((item.price * line.qty * item.tax_rate) / 10000) };
  });
}

async function readOrder(db, where, value) {
  const order = await db.prepare(`SELECT o.*, u.username AS cashier FROM orders o JOIN users u ON u.id = o.cashier_id WHERE ${where}`).bind(value).first();
  if (!order) return null;
  const { results } = await db.prepare("SELECT name, qty, unit_price, tax, note FROM order_items WHERE order_id = ? ORDER BY id").bind(order.id).all();
  return { ...order, items: results };
}

async function itemFields(db, body) {
  const name = text(body.name, "Item name", { required: true });
  const price = whole(body.price, "Price", 0, MAX_MONEY / 10);
  const taxRate = whole(body.tax_rate, "Tax %", 0, 10000);
  const category = text(body.category, "Category", { max: 60, required: true });
  await db.prepare("INSERT OR IGNORE INTO categories (name) VALUES (?)").bind(category).run();
  const { id } = await db.prepare("SELECT id FROM categories WHERE name = ?").bind(category).first();
  return [name, id, price, taxRate];
}

// ---------- entry point ----------
const reply = (data, status = 200, cookie) => new Response(JSON.stringify(data), {
  status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store", ...(cookie && { "Set-Cookie": cookie }) },
});

function findRoute(method, path) {
  for (const [routeMethod, pattern, role, handler] of routes) {
    const match = path.match(new RegExp(`^${pattern.replace(":id", "(\\d{1,15})")}$`));
    if (match && routeMethod === method) return { role, handler, id: Number(match[1]) };
  }
  return null;
}

async function handleApi(request, env, url) {
  const route = findRoute(request.method, url.pathname) ?? fail("Not found.", 404);
  let body = {};
  if (request.method !== "GET") {
    // Only pages of this site may change anything.
    if (request.headers.get("Origin") !== url.origin) fail("This request did not come from the POS.", 403);
    if (request.method !== "DELETE") {
      if (!(request.headers.get("Content-Type") || "").startsWith("application/json")) fail("Unsupported request.", 415);
      body = await request.json().catch(() => fail("The request could not be read."));
      if (!body || typeof body !== "object") fail("The request could not be read.");
    }
  }
  await ensureSchema(env.DB);
  let user = null;
  if (route.role) {
    user = (await currentUser(request, env.DB)) ?? fail("Please log in again.", 401);
    if (ROLES.indexOf(user.role) < ROLES.indexOf(route.role)) fail("Your login is not allowed to do this.", 403);
  }
  const ip = request.headers.get("CF-Connecting-IP") || "local";
  const result = await route.handler({ db: env.DB, env, request, url, body, user, ip, id: route.id });
  return result?.cookie ? reply(result.data, 200, result.cookie) : reply(result);
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (!url.pathname.startsWith("/api/")) return env.ASSETS.fetch(request);
    try {
      return await handleApi(request, env, url);
    } catch (error) {
      if (error instanceof HttpError) return reply({ error: error.message }, error.status);
      console.error(error);
      return reply({ error: "Something went wrong on the server. Please try again." }, 500);
    }
  },
};
