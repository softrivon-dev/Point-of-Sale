-- Safe to run more than once: it adds what is missing and never changes your
-- existing menu, users, passwords, company details or sales.
CREATE DATABASE IF NOT EXISTS pos_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE pos_db;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('admin', 'manager', 'cashier') NOT NULL DEFAULT 'cashier',
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_users_role (role)
);

CREATE TABLE IF NOT EXISTS categories (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    category_id INT NOT NULL,
    price DECIMAL(10,2) NOT NULL,
    tax_percent DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    image_path VARCHAR(255) DEFAULT NULL,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_items_category FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE RESTRICT,
    INDEX idx_items_name (name),
    INDEX idx_items_category (category_id),
    INDEX idx_items_active (is_active)
);

CREATE TABLE IF NOT EXISTS orders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_number VARCHAR(50) NOT NULL UNIQUE,
    order_type ENUM('dine-in', 'takeaway', 'delivery') NOT NULL,
    table_no VARCHAR(20) DEFAULT NULL,
    customer_name VARCHAR(120) DEFAULT NULL,
    subtotal DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    tax DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    discount DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    total DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    paid_amount DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    change_amount DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    payment_method ENUM('cash', 'card') NOT NULL DEFAULT 'cash',
    cashier_id INT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_orders_cashier FOREIGN KEY (cashier_id) REFERENCES users(id) ON DELETE RESTRICT,
    INDEX idx_orders_order_number (order_number),
    INDEX idx_orders_cashier (cashier_id),
    INDEX idx_orders_created_at (created_at)
);

CREATE TABLE IF NOT EXISTS order_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_id INT NOT NULL,
    item_id INT NOT NULL,
    item_name VARCHAR(150) NOT NULL,
    qty INT NOT NULL,
    unit_price DECIMAL(10,2) NOT NULL,
    line_total DECIMAL(10,2) NOT NULL,
    notes VARCHAR(255) DEFAULT NULL,
    CONSTRAINT fk_order_items_order FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
    CONSTRAINT fk_order_items_item FOREIGN KEY (item_id) REFERENCES items(id) ON DELETE RESTRICT,
    INDEX idx_order_items_order (order_id)
);

-- Last order number used each day. The row is locked while an order is saved,
-- so two tills can never get the same number.
CREATE TABLE IF NOT EXISTS order_counters (
    order_day DATE PRIMARY KEY,
    last_number INT NOT NULL
);

-- Orders put aside with "Hold Order" until they are resumed or deleted.
CREATE TABLE IF NOT EXISTS held_orders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_type ENUM('dine-in', 'takeaway', 'delivery') NOT NULL,
    table_no VARCHAR(20) DEFAULT NULL,
    customer_name VARCHAR(120) DEFAULT NULL,
    cart_json JSON NOT NULL,
    total DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    cashier_id INT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_held_orders_cashier FOREIGN KEY (cashier_id) REFERENCES users(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS company_settings (
    id INT PRIMARY KEY DEFAULT 1,
    company_name VARCHAR(150) NOT NULL,
    logo_path VARCHAR(255) DEFAULT NULL,
    address VARCHAR(255) DEFAULT NULL,
    phone VARCHAR(50) DEFAULT NULL,
    email VARCHAR(120) DEFAULT NULL,
    tax_number VARCHAR(100) DEFAULT NULL,
    currency VARCHAR(10) NOT NULL DEFAULT 'PKR',
    footer_message VARCHAR(255) DEFAULT NULL,
    website VARCHAR(150) DEFAULT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- Sample menu, only for a new, empty database.
INSERT INTO categories (name)
SELECT s.name FROM (
    SELECT 'Beverages' AS name UNION ALL SELECT 'Meals' UNION ALL SELECT 'Desserts'
) AS s
WHERE NOT EXISTS (SELECT 1 FROM categories);

INSERT INTO items (name, category_id, price, tax_percent)
SELECT s.name, c.id, s.price, s.tax_percent FROM (
    SELECT 'Tea' AS name, 'Beverages' AS category, 120.00 AS price, 5.00 AS tax_percent
    UNION ALL SELECT 'Coffee', 'Beverages', 180.00, 5.00
    UNION ALL SELECT 'Burger', 'Meals', 450.00, 10.00
    UNION ALL SELECT 'Chicken Rice', 'Meals', 520.00, 10.00
    UNION ALL SELECT 'Cake', 'Desserts', 250.00, 5.00
) AS s
JOIN categories c ON c.name = s.category
WHERE NOT EXISTS (SELECT 1 FROM items);

-- No user is created here: the app asks for the administrator's own username
-- and password the first time it starts.

-- Starting company details. The shop fills in its own in Settings.
INSERT IGNORE INTO company_settings (id, company_name, currency, footer_message, website)
VALUES (1, 'Softrivon', 'PKR', 'Thank you for shopping with us!', 'softrivon.pages.dev');

-- Databases made by older versions: replace the old sample details, but only
-- where they were never edited.
UPDATE company_settings SET
    address    = IF(address = 'Main Market, Lahore, Pakistan', NULL, address),
    phone      = IF(phone = '+92 300 1234567', NULL, phone),
    email      = IF(email = 'hello@ardevhub.com', NULL, email),
    tax_number = IF(tax_number = 'NTN-1234567', NULL, tax_number),
    website    = IF(website = 'www.ardevhub.com', 'softrivon.pages.dev', website),
    company_name = 'Softrivon'
WHERE company_name = 'AR Developers Hub';
