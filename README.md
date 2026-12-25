# Restaurant POS Application

This project is a pure-Python desktop POS system for a restaurant or retail business. It uses Tkinter for the desktop UI, MySQL for persistent data, bcrypt for password hashing, and ReportLab for receipt PDF generation. The application stores database credentials in a `.env` file rather than in source code.

There is also an **online version** that runs in the browser: see [`web/`](web/README.md).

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
SOURCE pos/database/schema.sql;
```

The script is safe to run again. **When you update the app, run it once more**: it adds the new tables and keeps your menu, users and sales.

## .env example

```env
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=pos_db
APP_LOG_PATH=logs/pos_app.log
RECEIPT_PRINTER=
KITCHEN_PRINTER=
POWERED_BY=Softrivon
```

## Run the app

```bash
python pos/main.py
```

## Logins

There is no default password. The first time the app starts it asks you to choose the administrator's username and password. Add managers and cashiers under **Users**. A login that still has the password of older versions must change it before it can continue.

| Role | Can do |
|---|---|
| Cashier | Sell, hold and resume orders |
| Manager | Also edit the menu, settings and see sales reports |
| Administrator | Also manage users |

## Printing

Choose the receipt and kitchen printers in **Settings** (they are remembered per computer). Slips are sent as plain text to an ESC/POS receipt printer, 80 mm wide. Every slip is also saved as a PDF in `exports/`. Without a printer, only the PDFs are made.

## Tests

```bash
python -m unittest discover -s tests
```

## Windows .exe

GitHub builds it: **Actions → Build Windows app → Run workflow**, then download `Restaurant-POS-Windows` from the finished run. To build on your own Windows computer:

```bash
pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm --noconsole --onefile --name Restaurant-POS --collect-submodules mysql.connector --collect-data mysql.connector main.py
```

On the restaurant's computer:

1. Install MySQL 8 and run `schema.sql`.
2. Copy the folder somewhere the staff can write to, such as `C:\RestaurantPOS` (not Program Files).
3. Rename `.env.example` to `.env` and fill in the MySQL login. Use a separate MySQL user, not `root`.
4. Open `Restaurant-POS.exe` and create the administrator login.

`.env`, `logs/` and `exports/` stay next to the `.exe`.

## Notes

- Passwords are never stored in plain text; bcrypt is used.
- Orders are saved in a transaction to avoid partial writes.
- The app makes customer, counter and kitchen slips. The kitchen slip shows the table and order type, and no prices.
- Soft delete is used for item removal so historical data remains intact.
