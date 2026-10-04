# Restaurant POS Application

This project is a pure-Python desktop POS system for a restaurant or retail business. It uses Tkinter for the desktop UI, MySQL for persistent data, bcrypt for password hashing, and ReportLab for receipt PDF generation. The application stores database credentials in a `.env` file rather than in source code.

## Architecture overview

The application is organized into distinct modules:

- `pos/main.py`: app entry point
- `pos/config.py`: reads `.env` values
- `pos/database/connection.py`: MySQL connection pool
- `pos/database/schema.sql`: full schema and seed data
- `pos/services/`: authentication, item, order, and printing logic
- `pos/ui/`: login, main sales screen, item editor, cart, settings

## Requirements

- Python 3.10+
- MySQL 8.0+
- Tkinter (built into Python on most systems)
- pip and virtual environment

## Setup steps

1. Install MySQL Server and create the database and user.
2. Create a virtual environment.
3. Install Python dependencies.
4. Create or update a `.env` file with your MySQL credentials.
5. Run the database schema script.
6. Start the POS app with `python -m pos.main` or `python pos/main.py`.

## Installation

```bash
python -m venv .venv
. .venv/bin/activate  # Linux/macOS
# or .venv\Scripts\activate on Windows
pip install -r requirements.txt
```

## Database setup

Log in to MySQL and run the schema script:

```sql
CREATE DATABASE IF NOT EXISTS pos_db;
USE pos_db;
SOURCE pos/database/schema.sql;
```

Alternatively, from Python you can run the script after connecting to MySQL.

## .env example

```env
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=pos_db
APP_LOG_PATH=logs/pos_app.log
```

## Run the app

```bash
python pos/main.py
```

## Default admin login

- Username: `admin`
- Password: `admin123`

## Windows .exe packaging with PyInstaller

Install PyInstaller:

```bash
pip install pyinstaller
```

Create a PyInstaller spec or run directly:

```bash
pyinstaller --noconsole --onefile --icon=pos/assets/logo.ico pos/main.py
```

If the app needs bundled assets or `.env` files, include them in the build and place the `.env` next to the executable or in the working directory.

## Notes

- Passwords are never stored in plain text; bcrypt is used.
- Orders are saved in a transaction to avoid partial writes.
- The app provides a customer, counter, and kitchen receipt flow.
- Soft delete is used for item removal so historical data remains intact.
