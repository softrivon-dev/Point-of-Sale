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

INSERT INTO categories (name) VALUES
    ('Beverages'),
    ('Meals'),
    ('Desserts')
ON DUPLICATE KEY UPDATE name = VALUES(name);

INSERT INTO items (name, category_id, price, tax_percent, image_path, is_active) VALUES
    ('Tea', 1, 120.00, 5.00, NULL, 1),
    ('Coffee', 1, 180.00, 5.00, NULL, 1),
    ('Burger', 2, 450.00, 10.00, NULL, 1),
    ('Chicken Rice', 2, 520.00, 10.00, NULL, 1),
    ('Cake', 3, 250.00, 5.00, NULL, 1)
ON DUPLICATE KEY UPDATE
    price = VALUES(price),
    tax_percent = VALUES(tax_percent),
    image_path = VALUES(image_path),
    is_active = VALUES(is_active);

INSERT INTO users (username, password_hash, role, is_active) VALUES
    ('admin', '$2b$12$CSNT73FfSFjmiKGFBygxT.N94uEVU44jLDfYS4GeQ67W7pHlOdLL6', 'admin', 1)
ON DUPLICATE KEY UPDATE
    password_hash = VALUES(password_hash),
    role = VALUES(role),
    is_active = VALUES(is_active);

INSERT INTO company_settings (
    id,
    company_name,
    logo_path,
    address,
    phone,
    email,
    tax_number,
    currency,
    footer_message,
    website
) VALUES (
    1,
    'AR Developers Hub',
    NULL,
    'Main Market, Lahore, Pakistan',
    '+92 300 1234567',
    'hello@ardevhub.com',
    'NTN-1234567',
    'PKR',
    'Thank you for shopping with us!',
    'www.ardevhub.com'
) ON DUPLICATE KEY UPDATE
    company_name = VALUES(company_name),
    address = VALUES(address),
    phone = VALUES(phone),
    email = VALUES(email),
    tax_number = VALUES(tax_number),
    currency = VALUES(currency),
    footer_message = VALUES(footer_message),
    website = VALUES(website);

CREATE INDEX idx_items_name ON items(name);
CREATE INDEX idx_categories_name ON categories(name);
