// Money is stored in whole paisa (1/100), tax in 1/100 of a percent, times as UTC ISO text.
// `day` is the restaurant's own calendar day, so late-night sales land on the right date.
export const SCHEMA = [
  `CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    salt TEXT NOT NULL, password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('admin', 'manager', 'cashier')),
    is_active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL)`,
  `CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), expires_at TEXT NOT NULL)`,
  `CREATE TABLE IF NOT EXISTS login_failures (id INTEGER PRIMARY KEY, username TEXT NOT NULL, ip TEXT NOT NULL, at TEXT NOT NULL)`,
  `CREATE INDEX IF NOT EXISTS login_failures_at ON login_failures (at)`,
  `CREATE TABLE IF NOT EXISTS settings (id INTEGER PRIMARY KEY CHECK (id = 1), data TEXT NOT NULL)`,
  `CREATE TABLE IF NOT EXISTS categories (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE)`,
  `CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, category_id INTEGER NOT NULL REFERENCES categories(id),
    price INTEGER NOT NULL CHECK (price >= 0), tax_rate INTEGER NOT NULL DEFAULT 0 CHECK (tax_rate BETWEEN 0 AND 10000),
    is_active INTEGER NOT NULL DEFAULT 1)`,
  `CREATE TABLE IF NOT EXISTS order_counters (day TEXT PRIMARY KEY, last_number INTEGER NOT NULL)`,
  `CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY, client_ref TEXT NOT NULL UNIQUE, order_number TEXT NOT NULL UNIQUE,
    order_type TEXT NOT NULL CHECK (order_type IN ('dine-in', 'takeaway', 'delivery')), table_no TEXT, customer_name TEXT,
    subtotal INTEGER NOT NULL, tax INTEGER NOT NULL, total INTEGER NOT NULL, paid INTEGER NOT NULL, change_due INTEGER NOT NULL,
    payment_method TEXT NOT NULL CHECK (payment_method IN ('cash', 'card')),
    cashier_id INTEGER NOT NULL REFERENCES users(id), day TEXT NOT NULL, created_at TEXT NOT NULL)`,
  `CREATE INDEX IF NOT EXISTS orders_day ON orders (day)`,
  `CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders(id), item_id INTEGER NOT NULL REFERENCES items(id),
    name TEXT NOT NULL, qty INTEGER NOT NULL CHECK (qty > 0), unit_price INTEGER NOT NULL, tax INTEGER NOT NULL, note TEXT)`,
  `CREATE INDEX IF NOT EXISTS order_items_order ON order_items (order_id)`,
  `CREATE TABLE IF NOT EXISTS held_orders (
    id INTEGER PRIMARY KEY, order_type TEXT NOT NULL, table_no TEXT, customer_name TEXT, cart TEXT NOT NULL,
    cashier_id INTEGER NOT NULL REFERENCES users(id), created_at TEXT NOT NULL)`,
];

export const DEFAULT_SETTINGS = {
  company_name: "My Restaurant", address: "", phone: "", email: "", tax_number: "",
  currency: "Rs", footer_message: "Thank you, please come again!", time_zone: "Asia/Karachi",
};

export const SAMPLE_MENU = [
  ["Drinks", "Tea", 12000, 500], ["Drinks", "Coffee", 18000, 500], ["Drinks", "Fresh lime", 15000, 500],
  ["Meals", "Burger", 45000, 1000], ["Meals", "Chicken rice", 52000, 1000], ["Meals", "Chicken karahi", 140000, 1000],
  ["Desserts", "Cake slice", 25000, 500], ["Desserts", "Kheer", 20000, 500],
];
