// Runs the real Worker and a throwaway database on this computer.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, test } from "node:test";

const PORT = 8799, URL_ = `http://127.0.0.1:${PORT}`;
const KEY = (letter) => letter.repeat(64);
let server;

async function call(method, path, body, cookie, headers = {}) {
  const response = await fetch(`${URL_}/api/${path}`, {
    method, body: body && JSON.stringify(body),
    headers: { Origin: URL_, "Content-Type": "application/json", ...(cookie && { Cookie: cookie }), ...headers },
  });
  return { status: response.status, data: await response.json(), cookie: response.headers.get("Set-Cookie")?.split(";")[0], raw: response.headers.get("Set-Cookie") };
}

before(async () => {
  const folder = mkdtempSync(join(tmpdir(), "pos-"));
  server = spawn("npx", ["wrangler", "dev", "--port", PORT, "--persist-to", folder, "--var", "SETUP_CODE:open-sesame"], { stdio: "ignore", detached: true });
  for (let i = 0; i < 80; i++) {
    try { if ((await fetch(`${URL_}/api/state`)).ok) return; } catch { /* still starting */ }
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw new Error("The server did not start");
});
after(() => process.kill(-server.pid));

let admin, cashier, manager, menu;
const setup = { username: "Owner", password_key: KEY("a"), company_name: "Test Cafe" };
const order = (extra = {}) => ({ client_ref: crypto.randomUUID(), order_type: "dine-in", table_no: "4", payment_method: "cash", paid: 200000, expected_total: 111600, items: [{ id: menu.Tea, qty: 1 }, { id: menu.Burger, qty: 2, note: "No onions" }], ...extra });

test("setup needs the code and works once", async () => {
  assert.equal((await call("GET", "state")).data.needs_setup, true);
  assert.equal((await call("POST", "setup", { ...setup, setup_code: "guess" })).status, 403);
  const tries = await Promise.all([1, 2, 3].map(() => call("POST", "setup", { ...setup, setup_code: "open-sesame" })));
  assert.deepEqual(tries.map((t) => t.status).sort(), [200, 409, 409]);
  const done = tries.find((t) => t.status === 200);
  admin = done.cookie;
  assert.match(done.raw, /HttpOnly; Secure; SameSite=Strict/);
  menu = Object.fromEntries((await call("GET", "menu", null, admin)).data.items.map((i) => [i.name, i.id]));
  assert.equal(Object.keys(menu).length, 8);
});

test("logins and roles", async () => {
  for (const role of ["cashier", "manager"]) assert.equal((await call("POST", "users", { username: role, role, password_key: KEY("b") }, admin)).status, 200);
  assert.equal((await call("POST", "users", { username: "CASHIER", role: "admin", password_key: KEY("b") }, admin)).status, 409);
  cashier = (await call("POST", "login", { username: "Cashier", password_key: KEY("b") })).cookie;
  manager = (await call("POST", "login", { username: "manager", password_key: KEY("b") })).cookie;
  for (const [method, path] of [["GET", "report"], ["POST", "items"], ["DELETE", "items/1"], ["PUT", "settings"], ["GET", "users"], ["POST", "users"], ["GET", "orders/1"]]) {
    assert.equal((await call(method, path, method === "GET" ? null : {}, cashier)).status, 403, `${method} ${path}`);
    assert.equal((await call(method, path, method === "GET" ? null : {})).status, 401, `${method} ${path}`);
  }
  assert.equal((await call("GET", "users", null, manager)).status, 403);
  assert.ok(!JSON.stringify((await call("GET", "users", null, admin)).data).includes("hash"));
});

test("requests from other sites are refused", async () => {
  assert.equal((await call("POST", "orders", order(), cashier, { Origin: "https://evil.example" })).status, 403);
  assert.equal((await call("POST", "orders", order(), cashier, { "Content-Type": "text/plain" })).status, 415);
});

test("a sale is exact and is saved once", async () => {
  const sale = order();
  const results = await Promise.all([1, 2, 3].map(() => call("POST", "orders", sale, cashier)));
  assert.deepEqual(results.map((r) => r.status), [200, 200, 200]);
  assert.equal(new Set(results.map((r) => r.data.order_number)).size, 1);
  const { data } = results[0];
  assert.deepEqual([data.subtotal, data.tax, data.total, data.change_due, data.items.length], [102000, 9600, 111600, 88400, 2]);
  assert.match(data.order_number, /^ORD-\d{8}-0001$/);
});

test("bad orders are refused", async () => {
  const bad = [
    { items: [] }, { items: [{ id: menu.Tea, qty: 0 }] }, { items: [{ id: menu.Tea, qty: -5 }] }, { items: [{ id: menu.Tea, qty: 1.5 }] },
    { items: [{ id: 9999, qty: 1 }] }, { items: [{ id: menu.Tea, qty: 1 }, { id: menu.Tea, qty: 1 }] }, { paid: 100 }, { paid: "9999999" },
    { expected_total: 1 }, { payment_method: "free" }, { order_type: "x" }, { table_no: "x".repeat(50) },
  ];
  for (const extra of bad) assert.ok([400, 409].includes((await call("POST", "orders", order(extra), cashier)).status), JSON.stringify(extra));
});

test("40 sales at once all get different numbers", async () => {
  const results = await Promise.all(Array.from({ length: 40 }, () => call("POST", "orders", order({ payment_method: "card" }), cashier)));
  assert.ok(results.every((r) => r.status === 200 && r.data.paid === 111600));
  assert.equal(new Set(results.map((r) => r.data.order_number)).size, 40);
});

test("a held order can only be opened once", async () => {
  assert.equal((await call("POST", "held", order(), cashier)).status, 200);
  const [held] = (await call("GET", "held", null, cashier)).data;
  const taken = await Promise.all([1, 2].map(() => call("DELETE", `held/${held.id}`, null, cashier)));
  assert.deepEqual(taken.map((t) => t.status).sort(), [200, 409]);
  assert.equal(taken.find((t) => t.status === 200).data.cart[1].note, "No onions");
});

test("menu changes, and the report adds up", async () => {
  const item = { name: "Naan", category: "Bread", price: 4000, tax_rate: 0 };
  assert.equal((await call("POST", "items", item, manager)).status, 200);
  for (const extra of [{ price: -1 }, { price: "40" }, { tax_rate: 10001 }, { name: " " }]) assert.equal((await call("POST", "items", { ...item, ...extra }, manager)).status, 400);
  await call("PUT", `items/${menu.Tea}`, { name: "Tea", category: "Drinks", price: 13000, tax_rate: 500 }, manager);
  assert.equal((await call("POST", "orders", order(), cashier)).status, 409); // the till still shows the old price
  await call("DELETE", `items/${menu.Burger}`, null, manager);
  const { data } = await call("GET", "report", null, manager);
  assert.equal(data.orders.length, 41);
  assert.equal(data.totals.reduce((sum, t) => sum + t.total, 0), 41 * 111600);
  assert.deepEqual([data.top[0].name, data.top[0].qty], ["Burger", 82]);
});

test("changing or blocking a login ends its sessions", async () => {
  assert.equal((await call("POST", "my-password", { old_key: KEY("f"), password_key: KEY("c") }, cashier)).status, 400);
  const other = (await call("POST", "login", { username: "cashier", password_key: KEY("b") })).cookie;
  assert.equal((await call("POST", "my-password", { old_key: KEY("b"), password_key: KEY("c") }, cashier)).status, 200);
  assert.equal((await call("GET", "menu", null, other)).status, 401);
  assert.equal((await call("GET", "menu", null, cashier)).status, 200);
  const users = (await call("GET", "users", null, admin)).data;
  const id = (name) => users.find((u) => u.username.toLowerCase() === name).id;
  assert.equal((await call("POST", `users/${id("owner")}/active`, { is_active: false }, admin)).status, 400);
  await call("POST", `users/${id("cashier")}/active`, { is_active: false }, admin);
  assert.equal((await call("GET", "menu", null, cashier)).status, 401);
  assert.equal((await call("POST", "login", { username: "cashier", password_key: KEY("c") })).status, 401);
  await call("POST", "logout", {}, manager);
  assert.equal((await call("GET", "menu", null, manager)).status, 401);
});

test("password guessing is stopped", async () => {
  const codes = [];
  for (let i = 0; i < 10; i++) codes.push((await call("POST", "login", { username: "owner", password_key: KEY("0") })).status);
  assert.deepEqual([codes[0], codes[9]], [401, 429]);
});
