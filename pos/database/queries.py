"""Common SQL queries used throughout the POS application."""

GET_COMPANY_SETTINGS = "SELECT * FROM company_settings WHERE id = 1 LIMIT 1"
GET_ACTIVE_ITEMS = "SELECT i.*, c.name AS category_name FROM items i JOIN categories c ON c.id = i.category_id WHERE i.is_active = 1 ORDER BY i.name ASC"
GET_USERS = "SELECT id, username, role, is_active, created_at FROM users ORDER BY username ASC"
GET_SALES_BY_DATE = "SELECT * FROM orders WHERE DATE(created_at) = %s ORDER BY created_at DESC"
